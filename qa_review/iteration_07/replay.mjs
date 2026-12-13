import {chromium} from '../../frontend/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises';import path from 'node:path';
const root=path.resolve('qa_review/iteration_07'),phase=process.argv[2]||'before';await fs.mkdir(path.join(root,phase),{recursive:true});
const views=JSON.parse(await fs.readFile(path.join(root,'inputs/qa_views.json'),'utf8'));
const browser=await chromium.launch({executablePath:path.resolve('qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'),headless:true,args:['--enable-unsafe-swiftshader']});
const page=await browser.newPage({viewport:{width:2560,height:1440},deviceScaleFactor:1});const cdp=await page.context().newCDPSession(page),scripts=[];
cdp.on('Debugger.scriptParsed',s=>scripts.push(s));await cdp.send('Debugger.enable');
const report={phase,started:new Date().toISOString(),dataset:'Archived pre-change dataset for paired rendering evidence; source dataset is not modified.',captures:[],errors:[],failures:[]};
page.on('pageerror',e=>report.errors.push(e.message));page.on('response',r=>{if(r.status()>=400)report.failures.push({url:r.url(),status:r.status()});});
page.on('console',m=>{if(m.type()==='error')report.errors.push(m.text());});
await page.route('**/campus/**',async route=>{const u=new URL(route.request().url());const rel=decodeURIComponent(u.pathname.slice('/campus/'.length));try{const bytes=await fs.readFile(path.join(root,'inputs/campus',rel));const ext=path.extname(rel);await route.fulfill({body:bytes,contentType:({'.json':'application/json','.png':'image/png','.jpg':'image/jpeg','.glb':'model/gltf-binary','.txt':'text/plain'})[ext]||'application/octet-stream'});}catch{await route.fulfill({status:404,body:'Not present in fixed QA dataset'});}});
const state=()=>page.evaluate(()=>window.bounverse.getState());const save=()=>fs.writeFile(path.join(root,`${phase}.json`),JSON.stringify(report,null,2));
await page.route('**/infrastructure/topography.json',async r=>r.fulfill({body:await fs.readFile(path.join(root,'inputs/adapter.json')),contentType:'application/json'}));
async function inspect(body){const main=scripts.filter(s=>/\/src\/main\.ts(?:\?|$)/.test(s.url)).at(-1);const {scriptSource}=await cdp.send('Debugger.getScriptSource',{scriptId:main.scriptId});const line=scriptSource.split('\n').findIndex(l=>l.includes('function frame(now)'))+1;const pending=new Promise(resolve=>cdp.once('Debugger.paused',resolve));const bp=await cdp.send('Debugger.setBreakpoint',{location:{scriptId:main.scriptId,lineNumber:line}});const event=await pending;try{const r=await cdp.send('Debugger.evaluateOnCallFrame',{callFrameId:event.callFrames[0].callFrameId,expression:`(()=>{${body}})()`,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description);return r.result.value;}finally{await cdp.send('Debugger.removeBreakpoint',{breakpointId:bp.breakpointId});await cdp.send('Debugger.resume');}}
async function perf(){return page.evaluate(()=>new Promise(resolve=>{const samples=[];let start,last;function frame(t){if(start===undefined)start=t;else samples.push(t-last);last=t;if(t-start<4000)requestAnimationFrame(frame);else{const sorted=[...samples].sort((a,b)=>a-b);resolve({fps:samples.length/((t-start)/1000),p95:sorted[Math.floor(sorted.length*.95)],frames:samples.length,over50ms:samples.filter(x=>x>50).length});}}requestAnimationFrame(frame);}));}
try{
 const start=Date.now();await page.goto('http://127.0.0.1:5173/',{waitUntil:'domcontentloaded'});await page.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:120000});report.groundedMs=Date.now()-start;
 await page.click('#explore');await page.keyboard.press('KeyF');
 report.environment=await page.evaluate(()=>{const gl=document.querySelector('#world').getContext('webgl2'),e=gl.getExtension('WEBGL_debug_renderer_info');return {browser:navigator.userAgent,renderer:e?gl.getParameter(e.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER),viewport:[innerWidth,innerHeight],dpr:devicePixelRatio};});
 for(const view of views){
  const [x,y,z]=view.snapshot.camera.position,[p,yaw]=view.snapshot.camera.rotation;await page.evaluate(()=>window.bounverse.setReconstructionMode('splat'));
  await inspect(`keys.clear();horizontal.set(0,0,0);velocityY=0;accumulator=0;comparisonHeld=true;current.set(${x},${y-.72},${z});previous.copy(current);body.setTranslation({x:current.x,y:current.y,z:current.z},true);body.setNextKinematicTranslation(body.translation());yaw=${yaw};pitch=${p};camera.fov=${view.snapshot.camera.fov};camera.updateProjectionMatrix();${/(14-|15-|17-)/.test(view.file)?'for(const item of world.streamed)item.persistent=true;':''}return true;`);
  if(view.file.includes('07-'))await page.waitForFunction(()=>window.bounverse.getState().reconstruction.state==='ready',null,{timeout:120000});
  await page.waitForTimeout(4000);const performance=await perf();const name=path.basename(view.file),file=`${phase}/${name}`;await page.screenshot({path:path.join(root,file)});const snapshot=await state();report.captures.push({file,name,originalQA:view.file,performance,snapshot,requestedCamera:view.snapshot.camera});await save();console.log(phase,name,JSON.stringify({fps:performance.fps,vegetation:snapshot.environment?.vegetation.ready,errors:report.errors.length}));
 }
 report.finished=new Date().toISOString();await save();
}catch(error){report.fatal=error.stack;await save();throw error;}finally{await browser.close();}

