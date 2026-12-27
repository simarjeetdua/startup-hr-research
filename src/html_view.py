"""Browser view of the workbook.  python -m src.html_view  writes output/view.html and opens it (--no-open to skip)."""
import json
import sys
import webbrowser

import pandas as pd

import config

PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Startup HR and job database</title><style>
*{box-sizing:border-box}body{margin:0;font:14px/1.45 "Segoe UI",system-ui,sans-serif;color:#1c2430;background:#f5f7fa;height:100vh;display:flex;flex-direction:column}
header{background:#1f3864;color:#fff;padding:12px 16px}h1{font-size:18px;margin:0}
nav{display:flex;flex-wrap:wrap;gap:6px;padding:10px 16px 0}button{font:inherit;padding:6px 12px;border:1px solid #b9c3d3;background:#fff;border-radius:6px;cursor:pointer}
button[aria-pressed=true]{background:#1f3864;color:#fff;border-color:#1f3864}
#bar{display:flex;flex-wrap:wrap;gap:12px;align-items:center;padding:10px 16px}#q{font:inherit;padding:7px 10px;width:min(340px,100%);border:1px solid #b9c3d3;border-radius:6px}
#wrap{flex:1;overflow:auto;margin:0 16px 16px;background:#fff;border:1px solid #d5dce6;min-height:0}
table{border-collapse:separate;border-spacing:0}th,td{padding:8px 10px;border-bottom:1px solid #e3e8ef;text-align:left;vertical-align:top;min-width:130px;max-width:340px;overflow-wrap:anywhere}
th{position:sticky;top:0;background:#1f3864;color:#fff;cursor:pointer;z-index:2;white-space:nowrap}tr:nth-child(even) td{background:#f3f6fb}
.data th:first-child,.data td:first-child{position:sticky;left:0;z-index:1;font-weight:600}.data td:first-child{background:#fff}.data tr:nth-child(even) td:first-child{background:#f3f6fb}.data th:first-child{z-index:3}
.data td{min-width:170px}td.mail,tr:nth-child(even) td.mail{background:#fff2cc}td.pay,tr:nth-child(even) td.pay{background:#e2efda;font-weight:600}
td.s85,tr:nth-child(even) td.s85{background:#63be7b}td.s70,tr:nth-child(even) td.s70{background:#a9d08e}td.s50,tr:nth-child(even) td.s50{background:#ffe699}a{color:#0b57b0}
</style></head><body><header><h1>Startup HR and job database: Indore and Bangalore</h1></header><nav id="tabs"></nav>
<div id="bar"><input id="q" type="search" placeholder="Search company, skill, job..." aria-label="Search this sheet"><label><input type="checkbox" id="m"> Only with an email</label><span id="n"></span></div>
<div id="wrap"><table id="t"></table></div><script>
const D=__DATA__,$=i=>document.getElementById(i);let cur=Object.keys(D)[0],sort=null,dir=1;
for(const k in D){const b=document.createElement('button');b.textContent=k;b.onclick=()=>{cur=k;sort=null;draw();$('wrap').scrollTo(0,0)};$('tabs').append(b)}
function draw(){const {cols,rows}=D[cur],data=cols.length>2,mi=cols.indexOf('HR email'),q=$('q').value.toLowerCase();
[...$('tabs').children].forEach(b=>b.setAttribute('aria-pressed',b.textContent===cur));
let r=rows.filter(x=>x.join(' ').toLowerCase().includes(q)&&(!data||!$('m').checked||x[mi].includes('@')));
if(sort!==null)r=[...r].sort((a,b)=>dir*a[sort].localeCompare(b[sort],undefined,{numeric:true}));
$('n').textContent=r.length+' of '+rows.length+' rows';const t=$('t');t.className=data?'data':'';t.replaceChildren();
const h=t.createTHead().insertRow();cols.forEach((c,i)=>{const e=document.createElement('th');e.textContent=c+(sort===i?(dir>0?' ▲':' ▼'):'');e.onclick=()=>{dir=sort===i?-dir:1;sort=i;draw()};h.append(e)});
const b=t.createTBody();for(const x of r){const w=b.insertRow();x.forEach((v,i)=>{const d=w.insertCell(),mail=i===mi&&v.includes('@');
if(/^https?:/.test(v)||mail){const a=document.createElement('a');a.textContent=v;a.href=mail?'mailto:'+v:v;a.target='_blank';a.rel='noopener';d.append(a)}else d.textContent=v;
if(mail)d.className='mail';if(cols[i]==='Salary range (LPA)'&&/^[0-9]/.test(v))d.className='pay';
if(cols[i]==='Resume match score'&&+v>=50)d.className=+v>=85?'s85':+v>=70?'s70':'s50'})}}
$('q').oninput=$('m').onchange=draw;draw();</script></body></html>"""


def main():
    sheets = pd.read_excel(config.WORKBOOK, sheet_name=None, dtype=str, keep_default_na=False)
    data = {n: {"cols": list(d.columns), "rows": d.values.tolist()} for n, d in sheets.items()}
    out = config.OUTPUT / "view.html"
    out.write_text(PAGE.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")), encoding="utf-8")
    print("saved", out)
    if "--no-open" not in sys.argv:
        webbrowser.open(out.as_uri())


if __name__ == "__main__":
    main()
