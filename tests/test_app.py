import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from datetime import date,timedelta
import pandas as pd
from fastapi.testclient import TestClient
from app.main import app
from app.forecast import forecast,scenario
from scripts.import_blinkit import prepare
from scripts.import_mandi import prepare as prepare_mandi

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{"SENTINEL_DB":self.tmp.name+"/audit.sqlite"})
        self.env.start()
        self.client=TestClient(app)
        self.catalog=self.client.get("/api/catalog").json()
        self.req={"item_id":self.catalog["items"][0]["id"],"on_hand":0,"inbound":0,"lead_days":7,"review_days":7,"safety_days":3}
    def tearDown(self):
        self.env.stop();self.tmp.cleanup()
    def test_forecast_holdout(self):
        f=forecast([i%7+1 for i in range(196)])
        self.assertEqual(f["model"],"seasonal-naive")
        self.assertEqual(f["holdout"]["mae"],0)
        self.assertEqual(len(f["forecast"]),28)
    def test_zero_series(self):
        f=forecast([0]*196)
        self.assertIsNone(f["holdout"]["wape"])
        self.assertEqual(scenario(f,0,0,7,7,3)["order_qty"],0)
    def test_inventory(self):
        f={"forecast":[10]*28}
        s=scenario(f,20,10,7,7,3,2)
        self.assertEqual(s["risk"],"critical")
        self.assertEqual(s["first_shortage_day"],3)
        self.assertEqual(s["order_qty"],140)
        self.assertEqual(s["estimated_value"],280)
    def test_plan(self):
        r=self.client.post("/api/plan",json=self.req)
        self.assertEqual(r.status_code,200,r.text)
        p=r.json();self.assertGreater(p["scenario"]["order_qty"],0)
        self.assertEqual(len(p["forecast_dates"]),28)
    def test_approval_and_duplicate(self):
        p=self.client.post("/api/plan",json=self.req).json()
        d={**self.req,"plan_id":p["plan_id"],"decision":"approved","note":"Simulated shortage"}
        self.assertEqual(self.client.post("/api/decision",json=d).status_code,200)
        self.assertEqual(self.client.post("/api/decision",json=d).status_code,409)
        self.assertTrue(self.client.get("/api/audit").json()[0]["payload"]["simulated"])
    def test_stale_plan_rejected(self):
        p=self.client.post("/api/plan",json=self.req).json()
        self.assertEqual(self.client.post("/api/decision",json={**self.req,"on_hand":15,"plan_id":p["plan_id"],"decision":"rejected","note":"changed"}).status_code,409)
    def test_validation(self):
        self.assertEqual(self.client.post("/api/plan",json={**self.req,"lead_days":99}).status_code,422)
    def test_coach_minimizes_data(self):
        with patch("app.main.coach",return_value={"advice":"Review lead time","status":"test"}) as mock:
            r=self.client.post("/api/coach",json=self.req)
            self.assertEqual(r.status_code,200)
            sent=mock.call_args.args[0]
            self.assertNotIn("item_id",sent)
            self.assertNotIn("sales",sent)
            self.assertEqual(r.json()["advice"],"Review lead time")
    def test_blinkit_import(self):
        root=Path(self.tmp.name)
        dates=[str(date(2025,1,1)+timedelta(days=i)) for i in range(120)]
        pd.DataFrame({"order_id":range(120),"order_date":dates,"store_id":"A","customer_email":"private@example.test"}).to_csv(root/"blinkit_orders.csv",index=False)
        pd.DataFrame({"order_id":range(120),"product_id":"P1","quantity":4,"unit_price":25}).to_csv(root/"blinkit_order_items.csv",index=False)
        result=prepare(root,root/"out.json")
        self.assertEqual(result["series"][0]["sales"],[4]*120)
        self.assertEqual(result["series"][0]["price"],25)
        self.assertNotIn("private@example.test",(root/"out.json").read_text())
    def test_market_import(self):
        root=Path(self.tmp.name)
        pd.DataFrame([{"state":"Karnataka","district":"Bengaluru","market":"Test","commodity":"Tomato","arrival_date":"10/12/2025","modal_price":3000}]).to_csv(root/"market.csv",index=False)
        result=prepare_mandi(root/"market.csv",root/"market.json","INR/quintal")
        self.assertEqual(result["rows"][0]["modal_price"],3000)
        self.assertEqual(result["as_of"],"2025-12-10")
    def test_expiry_and_transfer(self):
        s=scenario({"forecast":[10]*28},40,0,2,3,1,10,30,1,25,10)
        self.assertEqual(s["expiry_risk_units"],20)
        self.assertEqual(s["order_qty"],40)
        self.assertEqual(s["transfer_units"],15)
        self.assertEqual(s["purchase_units"],25)
    def test_invalid_expiry(self):
        self.assertEqual(self.client.post("/api/plan",json={**self.req,"expiring_units":5}).status_code,422)
    def test_market_empty(self):
        self.assertEqual(self.client.get("/api/market").status_code,200)

if __name__=="__main__":unittest.main()
