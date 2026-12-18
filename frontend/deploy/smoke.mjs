import {serve} from './static.mjs';
import {chromium} from '@playwright/test';
import path from 'node:path';
import fs from 'node:fs';
import assert from 'node:assert/strict';
process.chdir(path.resolve(import.meta.dirname,'..'));
const [name='test',folder='site-project',kind='normal']=process.argv.slice(2);
const base=folder==='site-project'?'/BOUNverse/':'/';
const q='../qa_review/iteration_22c/'+name;
fs.mkdirSync(q,{recursive:true});
const {server,url}=await serve(folder,base);
const cdn=kind==='cdn'?await serve(folder,'/',8190):null;
const browser=await chromium.launch({executablePath:kind==='edge'?undefined:process.env.BOUNVERSE_CHROMIUM,channel:kind==='edge'?'msedge':undefined,headless:true,args:['--enable-unsafe-swiftshader','--enable-precise-memory-info']});
// Hosted Linux uses software WebGL. Keep real inputs and assertions but allow
// slow frames and avoid synchronous capture readbacks on the CPU-only runner.
const hosted=process.env.GITHUB_ACTIONS==='true';
const page=await browser.newPage({viewport:hosted?{width:640,height:400}:{width:1440,height:900}});
if(hosted){
 page.setDefaultTimeout(300000);
 // Exercise the genuine low-core path on software WebGL.
 const cdp=await page.context().newCDPSession(page);
 await cdp.send('Emulation.setHardwareConcurrencyOverride',{hardwareConcurrency:2});
}
const r={base,kind,version:browser.version(),states:[],errors:[],bad:[],logs:[]};
page.on('pageerror',e=>r.errors.push(e.message));
page.on('console',m=>{if(m.type()==='error')r.logs.push(m.text().slice(0,220))});
page.on('response',v=>{if(v.status()>=400)r.bad.push(v.url())});
page.on('requestfailed',v=>r.bad.push(v.url()+v.failure()?.errorText));
const save=()=>fs.writeFileSync(q+'/report.json',JSON.stringify(r,null,2));
const shot=async label=>{
 const a=await page.evaluate(()=>{
  const s=window.bounverse?.getState(),entries=performance.getEntriesByType('resource');
  return {ms:Math.round(performance.now()),bytes:entries.reduce((n,v)=>n+v.transferSize,0),resources:entries.length,transition:s?.transition,position:s?.position,memory:s?.performance.memory,grounded:s?.grounded,demo:s?.isDemo,colliders:s?.colliders,quality:document.querySelector('#quality')?.value,status:document.querySelector('#loading')?.innerText};
 });
 r.states.push({label,...a});console.log(label,a.ms,a.bytes,a.transition?.stage,a.transition?.error,a.demo,r.bad.length,r.errors.slice(0,2));save();
 if(!hosted)await page.screenshot({path:q+'/'+label+'.png'});
};
const ready=()=>page.waitForFunction(()=>window.bounverse&&!window.bounverse.getState().transition.busy,null,{timeout:hosted?480000:180000});
try{
 if(kind==='slow'){
  const c=await page.context().newCDPSession(page);
  await c.send('Network.enable');await c.send('Network.emulateNetworkConditions',{offline:false,latency:80,downloadThroughput:20e6/8,uploadThroughput:5e6/8});
 }
 if(kind==='unsupported')await page.addInitScript(()=>{HTMLCanvasElement.prototype.getContext=()=>null});
 if(kind==='missing')await page.route('**/campus/campus.json',route=>route.fulfill({status:503,body:'offline'}),{times:1});
 await page.goto(url,{waitUntil:'domcontentloaded',timeout:65000});
 if(kind==='unsupported'){
  await page.waitForSelector('.unsupported');await shot('unsupported');
 }else{
  await page.waitForTimeout(800);await shot('opening');await ready();await shot('fresh');if(kind!=='missing')assert.equal(r.states.at(-1).transition.committed.mode,'production');
  assert.equal(r.states.at(-1).demo,kind==='missing');
  if(kind==='missing'||!hosted&&!['edge','cdn'].includes(kind)){
   await page.reload({waitUntil:'domcontentloaded',timeout:60000});await ready();await shot('repeat');
  }
  assert(!r.states.at(-1).demo);assert.equal(r.states.at(-1).transition.committed.mode,'production');
  await page.click('#explore');await page.waitForTimeout(500);
  await shot('play');
  await page.evaluate(()=>{window.steps=[];let last=performance.now();function run(t){if(t>last)window.steps.push(t-last);last=t;window.frameId=requestAnimationFrame(run)}window.frameId=requestAnimationFrame(run)});
  async function move(key){
   const origin=await page.evaluate(()=>window.bounverse.getState().position);
   await page.keyboard.down(key);
   try{
    if(hosted)await page.waitForFunction(p=>{
     const v=window.bounverse.getState().position;
     return Math.hypot(v.x-p.x,v.z-p.z)>1.2;
    },origin,{timeout:300000});
    else await page.waitForTimeout(2300);
   }finally{await page.keyboard.up(key)}
  }
  await move('w');await shot('walk');
  const a=r.states.at(-2).position,b=r.states.at(-1).position;
  assert(Math.hypot(a.x-b.x,a.z-b.z)>1);
  await move('s');await shot('return');
  r.frames=await page.evaluate(()=>{cancelAnimationFrame(window.frameId);return window.steps});
  await page.keyboard.press('Escape');
  for(const [id,value] of [['visual-mode','production-night'],['quality','low'],['visual-mode','production']]){
   await page.evaluate(([id,v])=>{const s=document.getElementById(id);s.value=v;s.dispatchEvent(new Event('change'))},[id,value]);
   await ready();await shot(value);
   const a=r.states.at(-1).transition;
   assert.equal(a.committed[id==='quality'?'quality':'mode'],value);assert(!a.error);
  }
 }
 assert.equal(r.errors.length,0);assert.equal(r.bad.length,kind==='missing'?1:0);
 r.pass=true;
}catch(e){await shot('failure').catch(()=>{});console.log(r.bad.slice(0,5),r.logs.slice(0,2));throw e}
finally{save();await browser.close();server.close();cdn?.server.close()}
