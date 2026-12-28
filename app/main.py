from pathlib import Path
import hashlib,json,os
from functools import lru_cache
from datetime import date,timedelta
from fastapi import FastAPI,HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from typing import Literal
from .data import load_data,market
from .forecast import forecast,scenario
from .audit import decide,entries
from .coach import coach

app=FastAPI(title="DarkStore Sentinel AI",version="1.0.0")
DATA=load_data()
BY_ID={s["id"]:s for s in DATA["series"]}
class Scenario(BaseModel):
    item_id:str
    on_hand:int=Field(ge=0,le=10000000)
    inbound:int=Field(default=0,ge=0,le=10000000)
    lead_days:int=Field(default=7,ge=1,le=14)
    review_days:int=Field(default=7,ge=1,le=14)
    safety_days:int=Field(default=3,ge=0,le=14)
    expiring_units:int=Field(default=0,ge=0,le=10000000)
    expiry_days:int=Field(default=2,ge=1,le=28)
    donor_stock:int=Field(default=0,ge=0,le=10000000)
    donor_reserved:int=Field(default=0,ge=0,le=10000000)
class Decision(Scenario):
    decision:Literal["approved","rejected"]
    note:str=Field(min_length=1,max_length=500)
    plan_id:str

@lru_cache(maxsize=128)
def model(item_id):return forecast(BY_ID[item_id]["sales"])

def plan(req):
    if req.item_id not in BY_ID:raise HTTPException(404,"Unknown item")
    if req.expiring_units>req.on_hand:raise HTTPException(422,"Expiring stock cannot exceed on-hand stock.")
    if req.donor_reserved>req.donor_stock:raise HTTPException(422,"Donor reserve cannot exceed donor stock.")
    item=BY_ID[req.item_id]
    fc=model(req.item_id)
    params=Scenario(**req.model_dump()).model_dump()
    risk=scenario(fc,req.on_hand,req.inbound,req.lead_days,req.review_days,req.safety_days,item["price"],req.expiring_units,req.expiry_days,req.donor_stock,req.donor_reserved)
    signature={"params":params,"source":DATA["source"],"as_of":DATA["dates"][-1],"forecast":fc["forecast"]}
    pid=hashlib.sha256(json.dumps(signature,sort_keys=True).encode()).hexdigest()[:24]
    asof=date.fromisoformat(DATA["dates"][-1])
    return {"plan_id":pid,"source":DATA["source"],"as_of":str(asof),"item":{k:v for k,v in item.items() if k!="sales"},
            "params":params,"forecast_dates":[str(asof+timedelta(days=i)) for i in range(1,29)],"forecast":fc,"scenario":risk}

@app.get("/api/catalog")
def catalog():
    return {"source":DATA["source"],"date_start":DATA["dates"][0],"date_end":DATA["dates"][-1],"selection":DATA.get("selection","fictional quick-commerce series"),
            "items":[{k:v for k,v in r.items() if k!="sales"} for r in DATA["series"]]}
@app.post("/api/plan")
def analyze(req:Scenario):return plan(req)
@app.post("/api/decision")
def approval(req:Decision):
    current=plan(req)
    if req.plan_id!=current["plan_id"]:raise HTTPException(409,"Scenario has changed. Re-run the plan.")
    if not req.note.strip():raise HTTPException(422,"Explain your decision.")
    if req.decision=="approved" and current["scenario"]["order_qty"]==0:raise HTTPException(422,"No replenishment draft needed")
    try:return decide(req.plan_id,req.decision,req.note.strip(),{"item":req.item_id,"source":DATA["source"],"params":current["params"],"scenario":current["scenario"],"simulated":True})
    except ValueError as e:raise HTTPException(409,str(e)) from e
@app.post("/api/coach")
def review_coach(req:Scenario):
    p=plan(req)
    # No item ID, date, raw sales, repository data or user notes are sent.
    fields=("risk","order_qty","first_shortage_day","cover_days","lead_demand")
    summary={k:p["scenario"][k] for k in fields}
    summary.update({k:getattr(req,k) for k in ("on_hand","inbound","lead_days","review_days","safety_days")})
    return coach(summary)

@app.get("/api/market")
def wholesale():return market()

@app.get("/api/audit")
def audit():return entries()
@app.get("/api/health")
def health():return {"status":"ok","source":DATA["source"]}
static=Path(os.getenv("SENTINEL_STATIC","frontend/dist"))
if static.is_dir():app.mount("/",StaticFiles(directory=static,html=True),name="ui")
