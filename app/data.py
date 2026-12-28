"""Synthetic examples and user-imported, aggregated order history."""
from pathlib import Path
import json,os
from datetime import date,timedelta
import numpy as np

def demo():
    rng=np.random.default_rng(47)
    series=[]
    dates=[str(date(2025,1,1)+timedelta(days=i)) for i in range(196)]
    products=[("Tomato","Produce",35),("Banana","Produce",45),("Milk","Dairy",32),("Bread","Bakery",40),("Eggs","Dairy",72),("Onion","Produce",30)]
    for i,(item,category,price) in enumerate(products):
        for j,store in enumerate(["Koramangala (demo)","HSR Layout (demo)","Whitefield (demo)"]):
            base=10+i*3+j*4
            values=rng.poisson(np.maximum(1,base+4*np.sin(np.arange(196)*2*np.pi/7)+np.arange(196)*.02)).tolist()
            series.append({"id":f"DEMO-{i}-{j}","item":item,"store":store,"category":category,"sales":values,"price":price})
    return {"source":"synthetic demo","dates":dates,"series":series,"selection":"18 fictional Bengaluru product/store series"}

def load_data():
    path=Path(os.getenv("SENTINEL_DATA","data/processed/orders.json"))
    if not path.exists():return demo()
    d=json.loads(path.read_text())
    if d.get("source")!="Third-party Blinkit-labeled practice data (unverified)" or not d.get("series") or len(d.get("dates",[]))<112:
        raise ValueError("Invalid order dataset; run scripts/import_blinkit.py")
    return d

def market():
    path=Path(os.getenv("SENTINEL_MARKET","data/processed/market.json"))
    if not path.exists():return {"source":"No wholesale data imported","rows":[]}
    return json.loads(path.read_text())
