import {chromium} from '../../frontend/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises';import path from 'node:path';
const root=path.resolve('qa_review/iteration_22b'),phase=process.argv[2],output=path.join(root,phase);await fs.mkdir(output,{recursive:true});
const headings=JSON.parse(await fs.readFile(path.resolve('qa_review/iteration_10/inputs/final_publication/viewing_regions.json'))).observed_headings;
const report={started:new Date().toISOString(),dataset:'Actual current local campus publication; source hashes saved separately. QHD playable application.',captures:[],walks:[],errors:[],failures:[]};
const browser=await chromium.launchPersistentContext(await fs.mkdtemp(path.join((await import('node:os')).tmpdir(),'boun21-')),{viewport:{width:2560,height:1440},executablePath:path.resolve('qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'),headless:true,args:['--enable-unsafe-swiftshader','--enable-precise-memory-info']});
const context=browser,page=await context.newPage(),cdp=await context.newCDPSession(page),scripts=[];cdp.on('Debugger.scriptParsed',s=>scripts.push(s));await cdp.send('Debugger.enable');
report.consoleErrors=[];page.on('console',m=>{if(m.type()==='error')report.consoleErrors.push(m.text());});page.on('pageerror',e=>report.errors.push(e.message));page.on('response',r=>{if(r.status()>=400)report.failures.push({url:r.url(),status:r.status()});});
const state=()=>page.evaluate(()=>window.bounverse.getState()),save=()=>fs.writeFile(path.join(root,phase+'.json'),JSON.stringify(report,null,2));
async function inspect(body){const main=scripts.filter(s=>/\/src\/main\.ts(?:\?|$)/.test(s.url)).at(-1),{scriptSource}=await cdp.send('Debugger.getScriptSource',{scriptId:main.scriptId});const line=scriptSource.split('\n').findIndex(l=>l.includes('function frame(now)'))+1,pending=new Promise(resolve=>cdp.once('Debugger.paused',resolve)),bp=await cdp.send('Debugger.setBreakpoint',{location:{scriptId:main.scriptId,lineNumber:line}}),event=await pending;try{const r=await cdp.send('Debugger.evaluateOnCallFrame',{callFrameId:event.callFrames[0].callFrameId,expression:`(()=>{${body}})()`,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description);return r.result.value;}finally{await cdp.send('Debugger.removeBreakpoint',{breakpointId:bp.breakpointId});await cdp.send('Debugger.resume');}}
async function pose(p,yaw=-p.yaw_deg*Math.PI/180,held=true){return inspect(`keys.clear();horizontal.set(0,0,0);velocityY=0;accumulator=0;comparisonHeld=${held};const g=world.sampleWalkableHeight(${p.x},${p.z});if(g===undefined)throw Error('no physical ground');current.set(${p.x},g+.9,${p.z});previous.copy(current);body.setTranslation(current,true);body.setNextKinematicTranslation(current);yaw=${yaw};pitch=-.055;camera.fov=62;camera.updateProjectionMatrix();return {ground:g};`);}
async function capture(name){await page.evaluate(()=>window.bounverse.resetPerformance());await page.waitForTimeout(900);const s=await state();await page.screenshot({path:path.join(output,name+'.png')});report.captures.push({name,state:s});await save();console.log('CAPTURE',name,Math.round(s.performance.fps),s.reconstruction.preview?.groundGap);}
try{
 report.runs=[];
 const saveState=async name=>{
  const s=await state();const p=s.environment.production;
  const timing=await page.evaluate(()=>({ms:performance.now(),bytes:performance.getEntriesByType('resource').reduce((n,r)=>n+r.transferSize,0)}));
  const m={name,...timing,transition:s.transition,position:s.position,camera:s.camera,memory:s.performance.memory,production:p?.enabled,ground:p?.ground?.ready,lighting:s.environment.lighting,loading:p?.loading?.preparation,atmosphere:p?.atmosphere,colliders:s.colliders};
  report.captures.push(m);console.log(name,Math.round(m.ms),s.transition.stage,s.transition.error?.slice(0,90),m.ground);await save();
  await page.screenshot({path:path.join(output,name+'.png')});
 };
 const ready=()=>page.waitForFunction(()=>window.bounverse&&!window.bounverse.getState().transition.busy,null,{timeout:155000});
 const go=async mode=>{await page.evaluate(v=>window.bounverse.setVisualMode(v),mode);await ready()};
 page.setDefaultTimeout(140000);
 for(const kind of ['fresh','repeat']){
  await page.goto('http://127.0.0.1:5173/?production=1&dev=1');
  await page.waitForFunction(()=>window.bounverse);
  if(kind==='fresh')await saveState('opening');
  await ready();await saveState(kind);
  if(process.env.SHORT)break;
 }
 await page.click('#explore');await page.waitForTimeout(500);
 await saveState('spawn');
 for(const m of ['production-night','production','production-night','production']){
  await go(m);await saveState(m+report.captures.length);
 }
 await page.evaluate(()=>{const b=window.bounverse;b.setVisualMode('production-night');b.setVisualMode('nextgen');b.setVisualMode('production')});await ready();await saveState('rapid');
 await page.evaluate(()=>{window.bounverse.setVisualMode('production-night');document.querySelector('#loading button').click()});await ready();await saveState('cancel');
 for(const quality of ['low','high','medium']){
  await page.evaluate(q=>{const el=document.querySelector('#quality');el.value=q;el.dispatchEvent(new Event('change'))},quality);
  await ready();await saveState(quality);
 }
 if(!process.env.SHORT){
  for(const mode of ['architectural','nextgen','production']){await go(mode);await saveState(mode)}
  for(const value of [false,true]){
   await page.evaluate(v=>{const el=document.querySelector('#compression');el.checked=v;el.dispatchEvent(new Event('change'))},value);
   await ready();await saveState('compression-'+value);
  }
 }
 report.pass=!report.errors.length&&!report.consoleErrors.length&&!report.failures.length&&!report.captures.some(c=>c.transition.error);
}finally{await save();await browser.close()}
