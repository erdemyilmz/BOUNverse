// Matched in-game captures for the Güney Meydan pass. Usage (from the project root, Vite dev server on 5173):
//   node pipeline/guney/qa/capture.mjs <phase> [viewsJson]
// Places the walking body at each view's feet position with the frame-loop debugger hook (same method as
// qa_review/iteration_08/replay.mjs), holds the camera and screenshots. Reads the live campus.json.
import {chromium} from '../../../frontend/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises'; import path from 'node:path';
const phase=process.argv[2]||'before', viewsFile=process.argv[3]||'pipeline/guney/qa/views.json';
const out=path.resolve('data/guney_meydan/screens',phase); await fs.mkdir(out,{recursive:true});
const views=JSON.parse(await fs.readFile(viewsFile,'utf8'));
const browser=await chromium.launch({executablePath:path.resolve('qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'),headless:true,args:['--enable-unsafe-swiftshader','--use-angle=d3d11']});
const page=await browser.newPage({viewport:{width:1600,height:900}});const cdp=await page.context().newCDPSession(page),scripts=[];
cdp.on('Debugger.scriptParsed',s=>scripts.push(s));await cdp.send('Debugger.enable');
const errors=[];page.on('pageerror',e=>errors.push(e.message));
async function inspect(body){const main=scripts.filter(s=>/\/src\/main\.ts(?:\?|$)/.test(s.url)).at(-1);const {scriptSource}=await cdp.send('Debugger.getScriptSource',{scriptId:main.scriptId});const line=scriptSource.split('\n').findIndex(l=>l.includes('function frame(now)'))+1;const pending=new Promise(r=>cdp.once('Debugger.paused',r));const bp=await cdp.send('Debugger.setBreakpoint',{location:{scriptId:main.scriptId,lineNumber:line}});const ev=await pending;try{const r=await cdp.send('Debugger.evaluateOnCallFrame',{callFrameId:ev.callFrames[0].callFrameId,expression:`(()=>{${body}})()`,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description);return r.result.value;}finally{await cdp.send('Debugger.removeBreakpoint',{breakpointId:bp.breakpointId});await cdp.send('Debugger.resume');}}
await page.goto('http://127.0.0.1:5173/',{waitUntil:'domcontentloaded'});
await page.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:180000});
await page.click('#explore').catch(()=>{});
const report=[];
for(const v of views){
  const [x,g,z]=v.feet;
  await inspect(`keys.clear();horizontal.set(0,0,0);velocityY=0;accumulator=0;comparisonHeld=true;current.set(${x},${g+0.9},${z});previous.copy(current);body.setTranslation({x:current.x,y:current.y,z:current.z},true);body.setNextKinematicTranslation(body.translation());yaw=${v.yaw};pitch=${v.pitch};camera.fov=70;camera.updateProjectionMatrix();for(const item of world.streamed)item.persistent=true;return true;`);
  await page.waitForTimeout(9000);
  await page.addStyleTag({content:'#welcome,#hud,.hud,#minimap,#map,#notice{visibility:hidden!important}'}).catch(()=>{});
  await page.screenshot({path:path.join(out,`${v.name}.png`)});
  const st=await page.evaluate(()=>window.bounverse.getState());
  report.push({name:v.name,camera:st.camera,infrastructure:st.infrastructure,colliders:st.colliders});
  console.log('shot',phase,v.name);
}
await fs.writeFile(path.join(out,'capture.json'),JSON.stringify({phase,at:new Date().toISOString(),errors,report},null,1));
await browser.close();
