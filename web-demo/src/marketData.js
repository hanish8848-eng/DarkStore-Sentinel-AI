import snapshot from './marketSnapshot.json'
const KEY='darkstore-market-import-v1'
export function getMarketData(){
 try{const x=JSON.parse(localStorage.getItem(KEY)||'null');if(Array.isArray(x)&&x.length)return {rows:x,imported:true}}catch{}
 return {rows:snapshot,imported:false}
}
export function clearImport(){localStorage.removeItem(KEY);return getMarketData()}
export function splitCSV(text){
 const rows=[];let row=[],cell='',q=false
 for(let i=0;i<text.length;i++){
  const c=text[i]
  if(c==='"'){if(q&&text[i+1]==='"'){cell+='"';i++}else q=!q}
  else if(c===','&&!q){row.push(cell);cell=''}
  else if((c==='\n'||c==='\r')&&!q){if(c==='\r'&&text[i+1]==='\n')i++;row.push(cell);if(row.some(x=>x.trim()))rows.push(row);row=[];cell=''}
  else cell+=c
 }
 if(q)throw Error('CSV contains an unclosed quoted field.')
 row.push(cell);if(row.some(x=>x.trim()))rows.push(row)
 return rows
}
const norm=s=>s.replace(/^\uFEFF/,'').toLowerCase().trim().replace(/_?x0020_?/g,'_').replace(/[^a-z0-9]+/g,'_').replace(/^_|_$/g,'')
function dateISO(v){
 let m=v.match(/^(\d{4})-(\d{2})-(\d{2})$/),date
 if(m)date=v
 else if((m=v.match(/^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$/)))date=m[3]+'-'+m[2].padStart(2,'0')+'-'+m[1].padStart(2,'0')
 else return null
 const t=new Date(date+'T00:00:00Z');return !isNaN(t.getTime())&&t.toISOString().slice(0,10)===date?date:null
}
export function parseMarketCSV(text,unit){
 if(!unit?.trim())throw Error('Choose the price unit from your source.')
 const rows=splitCSV(text);if(rows.length<2)throw Error('CSV has no records.')
 if(rows.length>10001)throw Error('Please import at most 10,000 data rows.')
 const headers=rows.shift().map(norm)
 const required=['state','district','market','commodity','arrival_date','modal_price']
 if(required.some(k=>!headers.includes(k)))throw Error('Required columns: State, District, Market, Commodity, Arrival_Date and Modal_Price.')
 const parsed=[];let rejected=0
 for(const r of rows){
  const get=k=>(r[headers.indexOf(k)]||'').trim()
  const d=dateISO(get('arrival_date'))
  const price=k=>{const raw=get(k);if(!raw)return null;const n=Number(raw.replace(/,/g,''));return Number.isFinite(n)&&n>=0?n:NaN}
  const modal=price('modal_price'),min=price('min_price'),max=price('max_price')
  if(!d||required.slice(0,4).some(k=>!get(k))||modal===null||!Number.isFinite(modal)||(min!==null&&(!Number.isFinite(min)||min>modal))||(max!==null&&(!Number.isFinite(max)||max<modal))){rejected++;continue}
  parsed.push({state:get('state'),district:get('district'),market:get('market'),commodity:get('commodity'),variety:get('variety')||'Not provided',grade:get('grade')||'Not provided',arrival_date:d,min_price:min,max_price:max,modal_price:modal,source:'User-imported CSV (unverified)',source_url:'',unit})
 }
 if(!parsed.length)throw Error('No valid price observations found. Check date and price formats.')
 return {rows:parsed,rejected}
}
export function saveImport(rows){localStorage.setItem(KEY,JSON.stringify(rows));return {rows,imported:true}}
