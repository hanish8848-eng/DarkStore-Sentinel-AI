"""Leakage-safe daily demand forecasts and bounded replenishment simulations."""
import math
import numpy as np
from sklearn.linear_model import Ridge

HORIZON=28

def _features(x,day):
    return [x[-1],x[-7],x[-14],x[-28],np.mean(x[-7:]),np.mean(x[-28:]),
            math.sin(2*math.pi*day/7),math.cos(2*math.pi*day/7)]

def predict(values,method,horizon=HORIZON):
    y=np.asarray(values,dtype=float)
    if method=="seasonal-naive":
        return np.resize(y[-7:],horizon)
    if method=="moving-average":
        return np.full(horizon,np.mean(y[-28:]))
    if method!="ridge":raise ValueError("Unknown model")
    X=[_features(y[:i],i) for i in range(28,len(y))]
    model=Ridge(alpha=10).fit(X,y[28:])
    history=list(y)
    out=[]
    for _ in range(horizon):
        v=max(0,float(model.predict([_features(history,len(history))])[0]))
        out.append(v); history.append(v)
    return np.array(out)

def metrics(actual,pred):
    a,p=np.asarray(actual),np.asarray(pred)
    error=np.abs(a-p)
    return {"mae":round(float(error.mean()),3),
            "rmse":round(float(np.sqrt(np.mean((a-p)**2))),3),
            "wape":round(float(error.sum()/a.sum()*100),2) if a.sum()>0 else None}

def forecast(values):
    y=np.asarray(values,dtype=float)
    if len(y)<112 or not np.isfinite(y).all() or (y<0).any():
        raise ValueError("Need at least 112 finite nonnegative daily sales observations")
    # Train to T-56, tune on 28 days, untouched holdout on final 28 days.
    methods=["seasonal-naive","moving-average","ridge"]
    validation={m:metrics(y[-56:-28],predict(y[:-56],m)) for m in methods}
    chosen=min(methods,key=lambda m:validation[m]["mae"])
    backtest=predict(y[:-28],chosen)
    future=predict(y,chosen)
    return {"model":chosen,"validation":validation,"holdout":metrics(y[-28:],backtest),
            "holdout_actual":y[-28:].tolist(),"holdout_predicted":np.round(backtest,2).tolist(),
            "forecast":np.round(future,2).tolist(),"history":y[-56:].tolist()}

def scenario(fc,on_hand,inbound,lead_days,review_days,safety_days,price=None,expiring_units=0,expiry_days=2,donor_stock=0,donor_reserved=0):
    demand=np.array(fc["forecast"])
    avg=float(demand.mean())
    # Inbound is assumed received at lead time. This is not real inventory.
    lead_need=float(demand[:lead_days].sum())
    target=float(demand[:lead_days+review_days].sum()+avg*safety_days)
    expiry_risk=max(0,expiring_units-math.floor(float(demand[:expiry_days].sum())))
    qty=max(0,math.ceil(target-on_hand-inbound+expiry_risk))
    transfer=min(qty,max(0,donor_stock-donor_reserved))
    remain=on_hand
    first_short=None
    for day,v in enumerate(demand,1):
        if day==lead_days+1:remain+=inbound
        remain-=v
        if day==expiry_days:remain-=expiry_risk
        if remain<0 and first_short is None:first_short=day
    risk="critical" if first_short is not None and first_short<=lead_days else "watch" if first_short is not None else "healthy"
    return {"risk":risk,"first_shortage_day":first_short,"lead_demand":round(lead_need,2),
            "cover_days":round(on_hand/avg,1) if avg>0 else None,
            "order_qty":qty,"expiry_risk_units":expiry_risk,"transfer_units":transfer,"purchase_units":qty-transfer,"order_up_to":math.ceil(target),"estimated_value":round(qty*price,2) if price is not None else None,
            "explanation":f"At {avg:.1f} predicted units/day, target stock covers lead time, review period and {safety_days} safety days. Replenish {qty} units after subtracting available inventory and expected expiry loss: {transfer} via hypothetical transfer, {qty-transfer} via purchase. A new order is assumed to arrive after day {lead_days}; it cannot prevent earlier shortages.",
            "assumptions":"Inventory, expiry and donor reserve are scenario inputs. Expiry uses first-expiring-first-out expected demand; transfer timing and execution are not modeled. Price is a retail-value proxy, not supplier cost."}
