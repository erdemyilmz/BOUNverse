// Records every response the app fetches during a cold load (read-only). usage: node netlog.mjs <url-query> <out.json> [settleSeconds]
import {chromium} from '../../frontend/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs';
const [q='?dev&production=baked', out='net.json', settle='40'] = process.argv.slice(2);
const b=await chromium.launch({executablePath:'C:/Users/serha/Documents/ChatGPT/bogazici openworld/qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe',args:['--use-angle=d3d11']});
const ctx=await b.newContext({viewport:{width:1600,height:900}}); const p=await ctx.newPage(); const rec=[]; const t0=Date.now();
p.on('requestfinished', async r=>{try{const s=await r.sizes(); const res=await r.response(); rec.push({url:r.url().replace(/^https?:\/\/[^/]+/,''), status:res?.status(), bytes:s.responseBodySize, t:(Date.now()-t0)/1000, type:r.resourceType()});}catch(e){}});
await p.goto('http://127.0.0.1:5173/'+q); await p.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:600000});
const tg=(Date.now()-t0)/1000; await p.waitForTimeout(+settle*1000);
await p.screenshot({path:out.replace('.json','.png')});
fs.writeFileSync(out, JSON.stringify({query:q, groundedAt:tg, requests:rec},null,1)); 
const tot=rec.reduce((a,r)=>a+(r.bytes||0),0); console.log('requests',rec.length,'MB',(tot/1e6).toFixed(1),'grounded',tg); await b.close();
