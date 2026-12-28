"""Aggregate third-party Blinkit-labeled CSVs; do not retain customer fields."""
import argparse,json
from pathlib import Path
import pandas as pd

def columns(df,aliases,required=True):
    normalized={str(c).lower().strip():c for c in df.columns}
    found=next((normalized[a] for a in aliases if a in normalized),None)
    if found is None and required:raise ValueError(f"Missing one of {aliases}")
    return found

def prepare(folder,out,limit=60):
    orders=pd.read_csv(folder/"blinkit_orders.csv",dtype=str)
    items=pd.read_csv(folder/"blinkit_order_items.csv",dtype=str)
    oid=columns(orders,["order_id"]); iid=columns(items,["order_id"])
    dt=columns(orders,["order_date","order_timestamp","order_datetime","created_at","order_time"])
    store=columns(orders,["store_id","dark_store_id","warehouse_id"],False)
    status=columns(orders,["order_status","status"],False)
    if status:
        orders=orders[orders[status].str.lower().str.strip().isin(["delivered","completed","fulfilled"])]
        if orders.empty:raise ValueError("No delivered/completed orders found; check status values")
    o=pd.DataFrame({"order_id":orders[oid],"day":pd.to_datetime(orders[dt],errors="coerce").dt.normalize(),"store":orders[store].fillna("not-specified") if store else "not-specified"})
    if o.order_id.duplicated().any() or o.day.isna().any():raise ValueError("Invalid dates or duplicate order IDs")
    product=columns(items,["product_id","item_id"]); q=columns(items,["quantity","qty"])
    price=columns(items,["unit_price","price","selling_price"],False)
    i=pd.DataFrame({"order_id":items[iid],"product":items[product],"qty":pd.to_numeric(items[q],errors="coerce"),"price":pd.to_numeric(items[price],errors="coerce") if price else float("nan")})
    if i.qty.isna().any() or (i.qty<0).any() or i["product"].isna().any():raise ValueError("Invalid quantity or product ID")
    df=i.merge(o,on="order_id",how="inner",validate="many_to_one")
    if df.empty:raise ValueError("No matching product orders")
    dates=pd.date_range(o.day.min(),o.day.max(),freq="D")
    if len(dates)<112:raise ValueError("Need at least 112 calendar days of complete order history")
    if len(dates)>3653:raise ValueError("Date range exceeds ten years; check order dates")
    meta={}
    p=folder/"blinkit_products.csv"
    if p.exists():
        prod=pd.read_csv(p,dtype=str).fillna("")
        pid=columns(prod,["product_id","item_id"]); name=columns(prod,["product_name","name","item_name"],False); cat=columns(prod,["category","product_category","category_name"],False)
        meta={r[pid]:(r[name] if name else r[pid],r[cat] if cat else "Unspecified") for _,r in prod.iterrows()}
    series=[]
    for (sku,shop),group in sorted(df.groupby(["product","store"]),key=lambda kv: -kv[1].qty.sum())[:limit]:
        sales=group.groupby("day").qty.sum().reindex(dates,fill_value=0).tolist()
        prices=group.loc[group.price>=0,"price"]
        name,cat=meta.get(sku,(sku,"Unspecified"))
        series.append({"id":f"SKU-{len(series)+1:04}","item":name,"category":cat,"store":str(shop),"sales":sales,"price":round(float(prices.median()),2) if len(prices) else None})
    result={"source":"Third-party Blinkit-labeled practice data (unverified)","selection":f"Top {len(series)} items/stores by observed units; no-order days assumed zero; "+("explicit store IDs" if store else "store unavailable, pooled demand")+("; delivered/completed only" if status else "; status unavailable"),"dates":[str(d.date()) for d in dates],"series":series}
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,allow_nan=False));return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--folder",type=Path,required=True);p.add_argument("--out",type=Path,default=Path("data/processed/orders.json"));p.add_argument("--limit",type=int,default=60,choices=range(1,201),metavar="1..200");a=p.parse_args();r=prepare(a.folder,a.out,a.limit);print(r["selection"])
