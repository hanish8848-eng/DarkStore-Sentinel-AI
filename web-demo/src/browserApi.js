import demo from './demo.json'
const key='darkstore-sentinel-audit-v1'
const audit=()=>{try{return JSON.parse(localStorage.getItem(key)||'[]')}catch{return []}}
const round=(n,d=2)=>Math.round(n*10**d)/10**d
const sum=a=>a.reduce((a,b)=>a+b,0)
async function plan(p){
 const item=demo.items.find(x=>x.id===p.item_id)
 if(!item)throw Error('Select a product and store.')
 const ranges={on_hand:[0,10000000],inbound:[0,10000000],lead_days:[1,14],review_days:[1,14],safety_days:[0,14],expiring_units:[0,10000000],expiry_days:[1,28],donor_stock:[0,10000000],donor_reserved:[0,10000000]}
 for(const [k,[lo,hi]] of Object.entries(ranges))if(!Number.isInteger(p[k])||p[k]<lo||p[k]>hi)throw Error('Invalid '+k.replaceAll('_',' ')+'.')
 if(p.expiring_units>p.on_hand)throw Error('Expiring stock cannot exceed on-hand stock.')
 if(p.donor_reserved>p.donor_stock)throw Error('Donor reserve cannot exceed donor stock.')
 const fc=demo.forecasts[p.item_id], a=fc.forecast,avg=sum(a)/a.length,lead=sum(a.slice(0,p.lead_days))
 const target=sum(a.slice(0,p.lead_days+p.review_days))+avg*p.safety_days
 const expiry=Math.max(0,p.expiring_units-Math.floor(sum(a.slice(0,p.expiry_days))))
 const qty=Math.max(0,Math.ceil(target-p.on_hand-p.inbound+expiry)),transfer=Math.min(qty,Math.max(0,p.donor_stock-p.donor_reserved))
 let remain=p.on_hand,first=null
 for(let day=1;day<=a.length;day++){if(day===p.lead_days+1)remain+=p.inbound;remain-=a[day-1];if(day===p.expiry_days)remain-=expiry;if(remain<0&&first===null)first=day}
 const risk=first===null?'healthy':first<=p.lead_days?'critical':'watch'
 const params={item_id:p.item_id,...Object.fromEntries(Object.keys(ranges).map(k=>[k,p[k]]))}
 const bytes=new TextEncoder().encode(JSON.stringify(params))
 const id=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))).map(x=>x.toString(16).padStart(2,'0')).join('').slice(0,24)
 return {plan_id:id,item,params,as_of:demo.date_end,source:demo.source,forecast:fc,scenario:{risk,first_shortage_day:first,lead_demand:round(lead),cover_days:avg>0?round(p.on_hand/avg,1):null,order_qty:qty,expiry_risk_units:expiry,transfer_units:transfer,purchase_units:qty-transfer,order_up_to:Math.ceil(target),estimated_value:round(qty*item.price),explanation:`At ${avg.toFixed(1)} predicted units/day, target stock covers lead time, review period and ${p.safety_days} safety days. Replenish ${qty} units: ${transfer} via hypothetical transfer and ${qty-transfer} via purchase. An order cannot prevent earlier shortages.`,assumptions:'Inventory and donor inputs are hypothetical. Expiry assumes first-expiring-first-out; transfer timing and execution are not modeled. Retail price is not supplier cost.'}}
}
export async function api(path,data){
 if(path==='catalog'){const {forecasts,...catalog}=demo;return catalog}
 if(path==='plan')return plan(data)
 if(path==='audit')return audit()
 if(path==='market')return {source:'No wholesale data imported in this hosted demo',rows:[]}
 if(path==='coach'){
  const {scenario:s}=await plan(data)
  return {status:'Deterministic review checklist · no external LLM connection in hosted demo',advice:`1. Validate stock counts and expiry dates.\n2. Confirm supplier lead time and donor reserve before transferring ${s.transfer_units} units.\n3. Review holdout error and adjust safety days; the planned quantities are illustrative.`}
 }
 if(path==='decision'){
  const p=await plan(data),a=audit()
  if(data.plan_id!==p.plan_id)throw Error('Scenario changed. Run the plan again.')
  if(!data.note?.trim())throw Error('Explain your decision.')
  if(a.some(x=>x.plan_id===p.plan_id))throw Error('This exact scenario has already been reviewed.')
  if(data.decision==='approved'&&p.scenario.order_qty===0)throw Error('No replenishment draft needed.')
  a.unshift({id:crypto.randomUUID(),plan_id:p.plan_id,decision:data.decision,note:data.note.trim(),created_at:new Date().toISOString(),payload:{item:p.item.item,source:p.source,params:p.params,scenario:p.scenario,simulated:true}})
  localStorage.setItem(key,JSON.stringify(a.slice(0,100)));return {plan_id:p.plan_id,decision:data.decision}
 }
 throw Error('Unknown operation')
}
