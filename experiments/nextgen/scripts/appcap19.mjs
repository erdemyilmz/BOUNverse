// In-app matched captures (Codex's running app, dev server 127.0.0.1:5173, ?dev&production=baked).
// usage: node appcap19.mjs <refs.json> <outdir> [mode=baked] [wait_ms=12000]
import {chromium} from '../../../frontend/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises'; import path from 'node:path';
const [refsFile,outDir,mode='baked',waitMs='12000']=process.argv.slice(2);
const refs=JSON.parse(await fs.readFile(refsFile,'utf8')); await fs.mkdir(outDir,{recursive:true});
const cams=refs.map(r=>({...r.app,position:[r.app.position[0],r.app.position[1],r.app.position[2]]}));
const exe=path.resolve('../../../qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe');
const browser=await chromium.launch({executablePath:exe,headless:true,args:['--use-angle=d3d11','--ignore-gpu-blocklist','--enable-gpu-rasterization']});
const page=await browser.newPage({viewport:{width:1280,height:720}});
const errors=[];page.on('pageerror',e=>errors.push(e.message));
await page.addInitScript(c=>localStorage.setItem('bounverse.cameras.v1',JSON.stringify(c)),cams);
await page.goto(`http://127.0.0.1:5173/?dev&production=${mode}`,{waitUntil:'domcontentloaded'});
await page.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:300000});
const info=await page.evaluate(()=>{const s=window.bounverse.getState();return {gpu:(()=>{const c=document.createElement('canvas').getContext('webgl2');const d=c.getExtension('WEBGL_debug_renderer_info');return d?c.getParameter(d.UNMASKED_RENDERER_WEBGL):'?';})(),env:s.environment?.lighting};});
console.log(JSON.stringify(info).slice(0,300));
await page.click('#explore').catch(()=>{});
await page.addStyleTag({content:'#welcome,#hud,.hud,#minimap,#map,#notice,#fps,#toast,.toast{visibility:hidden!important}'}).catch(()=>{});
const report=[];
for(const c of cams){
  const ok=await page.evaluate(n=>window.bounverse.restoreCamera(n),c.name);
  await page.waitForTimeout(+waitMs);
  await page.screenshot({path:path.join(outDir,`${c.name}.png`)});
  const st=await page.evaluate(()=>window.bounverse.getState());
  report.push({name:c.name,ok,camera:st.camera,want:c});console.log('shot',c.name,ok,st.camera.position.map(v=>v.toFixed(2)).join(','));
}
await fs.writeFile(path.join(outDir,'capture.json'),JSON.stringify({at:new Date().toISOString(),mode,info,errors,report},null,1));
await browser.close();
