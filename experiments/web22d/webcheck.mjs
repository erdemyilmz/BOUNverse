// Cold-loads the app, optionally serving /campus/* (and listed roots) from a web package dir instead of frontend/public;
// records every byte, then renders saved cameras. Read-only: no app source or public file is changed.
// usage: node webcheck.mjs <tag> [packageDir|-] [strict]
import {chromium} from '../../frontend/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs'; import path from 'node:path';
const [tag, pkg='-', strict=''] = process.argv.slice(2);
const cams=JSON.parse(fs.readFileSync('cams22d.json','utf8')); fs.mkdirSync(`out/${tag}`,{recursive:true});
const b=await chromium.launch({executablePath:'C:/Users/serha/Documents/ChatGPT/bogazici openworld/qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe',args:['--use-angle=d3d11']});
const ctx=await b.newContext({viewport:{width:1280,height:720}});
await ctx.addInitScript(c=>localStorage.setItem('bounverse.cameras.v1',c), JSON.stringify(cams));
const served=[]; const missing=[];
if(pkg!=='-'){
  const roots=JSON.parse(fs.readFileSync(path.join(pkg,'mount.json'),'utf8')).mount; // {"/campus/": "campus", ...}
  await ctx.route('**/*', async route=>{
    const u=new URL(route.request().url()); const pth=decodeURIComponent(u.pathname);
    const root=Object.keys(roots).find(r=>pth.startsWith(r));
    if(!root) return route.continue();
    const f=path.join(pkg, roots[root], pth.slice(root.length));
    if(fs.existsSync(f)&&fs.statSync(f).isFile()){const body=fs.readFileSync(f); served.push({url:pth,bytes:body.length});
      const ct=f.endsWith('.json')?'application/json':f.endsWith('.wasm')?'application/wasm':f.endsWith('.js')?'text/javascript':'application/octet-stream';
      return route.fulfill({status:200,body,headers:{'content-type':ct,'cache-control':'no-store'}});}
    missing.push(pth); return strict?route.fulfill({status:404,body:'missing in package'}):route.continue();
  });
}
const p=await ctx.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message)); p.on('console',m=>{if(m.type()==='error')errs.push(m.text().slice(0,300))});
const net=[]; p.on('requestfinished',async r=>{try{const s=await r.sizes();net.push({url:new URL(r.url()).pathname,bytes:s.responseBodySize});}catch{}});
const t0=Date.now();
await p.goto('http://127.0.0.1:5173/?dev&production=baked'); await p.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:600000});
const grounded=(Date.now()-t0)/1000;
if(process.env.FREEZE){await p.evaluate(()=>{const w=window.bounverse;w.setEnvironmentalWind?.({enabled:false,strength:0,gusts:0});w.setProductionWind?.(false);});
 await p.addStyleTag({content:'body *{visibility:hidden !important} canvas{visibility:visible !important}'});}
await p.waitForTimeout(45000);
const coldBytes=net.reduce((a,r)=>a+(r.bytes||0),0); const coldCount=net.length;
for(const c of cams){await p.evaluate(n=>window.bounverse.restoreCamera(n),c.name); await p.waitForTimeout(9000); await p.screenshot({path:`out/${tag}/${c.name}.png`});}
const st=await p.evaluate(()=>{const s=window.bounverse.getState();const pr=s.environment.production;return {source:document.getElementById('source')?.textContent,buildingErrors:(pr?.buildings??[]).filter(b=>b.error).map(b=>[b.id??b.assetId,b.error]),groundError:pr?.ground?.error,lightmaps:pr?.lightmaps,compression:pr?.compression,error:pr?.error,render:s.environment.render,memory:s.performance.memory}});
const totalBytes=net.reduce((a,r)=>a+(r.bytes||0),0);
const uniq=(list)=>{const m=new Map();for(const r of list)m.set(r.url,r.bytes||0);return [...m.values()].reduce((a,b)=>a+b,0);};
const coldList=net.slice(0,coldCount); const coldUnique=uniq(coldList), totalUnique=uniq(net);
fs.writeFileSync(`out/${tag}/state.json`,JSON.stringify({tag,pkg,grounded,coldBytes,totalBytes,coldUnique,totalUnique,errors:errs.slice(0,30),missing:[...new Set(missing)],served:served.length,servedBytes:served.reduce((a,r)=>a+r.bytes,0),state:st,net},null,1));
console.log(tag,'grounded',grounded,'cold MB',(coldBytes/1e6).toFixed(1),'total MB',(totalBytes/1e6).toFixed(1),'cold unique MB',(coldUnique/1e6).toFixed(1),'total unique MB',(totalUnique/1e6).toFixed(1),'errors',errs.length,'missing',new Set(missing).size,'|',st.source); await b.close();
