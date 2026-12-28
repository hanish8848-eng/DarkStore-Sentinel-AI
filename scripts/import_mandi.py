"""Import user-provided AGMARKNET market CSV without mixing it into order demand."""
import argparse,json
from pathlib import Path
import pandas as pd

def prepare(file,out,unit):
    df=pd.read_csv(file)
    df.columns=[str(c).strip().lower().replace(" ","_") for c in df.columns]
    req=["state","district","market","commodity","arrival_date","modal_price"]
    if not set(req)<=set(df):raise ValueError("Required columns: "+", ".join(req))
    df["arrival_date"]=pd.to_datetime(df.arrival_date,dayfirst=True,errors="coerce")
    df["modal_price"]=pd.to_numeric(df.modal_price,errors="coerce")
    df=df.dropna(subset=req);df=df[df.modal_price>=0]
    if df.empty:raise ValueError("No valid price rows")
    latest=df.arrival_date.max();df=df[df.arrival_date==latest]
    rows=df.groupby(["state","district","market","commodity"],as_index=False).modal_price.median().sort_values(["state","market","commodity"]).head(500).to_dict("records")
    result={"source":"User-provided AGMARKNET CSV (source declared, not independently verified)","as_of":str(latest.date()),"unit":unit,"rows":rows}
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,allow_nan=False));return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--file",type=Path,required=True);p.add_argument("--out",type=Path,default=Path("data/processed/market.json"));p.add_argument("--unit",required=True,help="Use the source-declared unit, e.g. INR/quintal");a=p.parse_args();r=prepare(a.file,a.out,a.unit);print(f"{len(r['rows'])} market records, {r['as_of']}")
