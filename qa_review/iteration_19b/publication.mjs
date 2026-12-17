import {chromium} from '../../frontend/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises';
import path from 'node:path';
const root='qa_review/iteration_19b/'+process.argv[2];
await fs.mkdir(root);
const refs=JSON.parse(await fs.readFile('experiments/nextgen/work/v19/refs/refs19.json'));
const browser=await chromium.launch({executablePath:path.resolve('qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'),args:['--use-angle=d3d11','--ignore-gpu-blocklist']});
const context=await browser.newContext({viewport:{width:1280,height:720}});
const page=await context.newPage(),errors=[],report={errors,runs:[],shots:[]};
const save=()=>fs.writeFile(root+'/report.json',JSON.stringify(report,null,1));
page.on('response',r=>{if(r.status()>=400&&!r.url().endsWith('favicon.ico'))errors.push(r.status()+' '+r.url())});
page.on('pageerror',e=>{errors.push(e.message);console.log(e.message.slice(0,400))});
page.on('console',m=>{if((m.type()==='error'&&!m.text().includes('404'))||/INVALID|too many|Shader Error/i.test(m.text())){if(errors.length<10)console.log(m.text().slice(0,650));errors.push(m.text().slice(0,3000))}});
await page.addInitScript(c=>localStorage.setItem('bounverse.cameras.v1',JSON.stringify(c)),refs.map(r=>r.app));
await page.addInitScript(()=>performance.setResourceTimingBufferSize(4000));
const state=()=>page.evaluate(()=>window.bounverse.getState());
async function settle(){
 await page.waitForFunction(()=>{const p=window.bounverse.getState().environment.production;return p.error||p.ground.ready&&(p.setts.loaded||p.setts.error)&&p.batching.court!=='loading'&&p.buildings.every(m=>m.loaded||m.error)&&!p.loading.inFlight&&!p.loading.queued&&!p.loading.preparation.pending&&p.library.assets.every(a=>!a.loading.length)&&['ready','error'].includes(p.base.vegetation.meadow.native.state)},null,{timeout:140000});
}
try{
 for(const name of ['fresh','reload']){
 const start=Date.now();
 await page.setViewportSize({width:2560,height:1440});await page.goto('http://127.0.0.1:5173/?production=1&dev=1');
 await page.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:100000});
 const walk=Date.now()-start;await page.click('#explore');
 await settle();const ready=Date.now()-start;
 const s=await state(),timing=await page.evaluate(()=>{const gl=document.querySelector('canvas').getContext('webgl2');return {gpu:gl?.getParameter(gl.getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL),samples:gl?.getParameter(gl.SAMPLES),resources:performance.getEntriesByType('resource').map(r=>[r.name,r.transferSize,r.decodedBodySize])}});
 console.log(s.environment.production.error,s.environment.production.setts,s.environment.production.batching.court,s.environment.production.buildings.length);console.log(name,walk,ready,s.audio,s.environment.materials,errors.length);
 report.runs.push({name,walk,ready,timing,s});await save();
 if(process.argv[3]==='probe'||errors.length)break;
 }
 await page.setViewportSize({width:1280,height:720});
 await page.addStyleTag({content:'#app>*:not(#world),#welcome,#hud,.hud,#minimap,#map,#notice,#fps,#toast,.toast{visibility:hidden!important}'});
 for(const mode of ['production','production-baked']){
 await page.evaluate(m=>window.bounverse.setVisualMode(m),mode);
 for(const r of refs){
 const ok=await page.evaluate(n=>window.bounverse.restoreCamera(n),r.id);
 await page.waitForTimeout(1200);await settle();
 if(mode.endsWith('baked'))await page.waitForFunction(()=>{let l=window.bounverse.getState().environment.production.lightmaps;return l.applied&&l.pending===0});
 await page.waitForTimeout(700);const s=await state();
 await page.screenshot({path:root+'/'+r.id+'-'+mode+'.png'});
 report.shots.push({id:r.id,mode,ok,camera:s.camera,want:r.app,lightmaps:s.environment.production.lightmaps});await save();console.log(mode,r.id,ok);
 if(process.argv[3]==='probe'||errors.length)break;
 }
 if(process.argv[3]==='probe'||errors.length)break;
 }
}finally{await save();await browser.close()}
