import {chromium} from '../../frontend/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises';import path from 'node:path';
const root=path.resolve('qa_review/iteration_23b'),phase=process.argv[2],output=path.join(root,phase);await fs.mkdir(output,{recursive:true});
const headings=JSON.parse(await fs.readFile(path.resolve('qa_review/iteration_10/inputs/final_publication/viewing_regions.json'))).observed_headings;
const report={started:new Date().toISOString(),dataset:'Actual current local campus publication; source hashes saved separately. QHD playable application.',captures:[],walks:[],errors:[],failures:[]};
const browser=await chromium.launch({executablePath:path.resolve('qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'),headless:true,args:['--enable-unsafe-swiftshader','--enable-precise-memory-info']});
const context=await browser.newContext({viewport:{width:2560,height:1440},}),page=await context.newPage(),cdp=await context.newCDPSession(page),scripts=[];cdp.on('Debugger.scriptParsed',s=>scripts.push(s));await cdp.send('Debugger.enable');
report.consoleErrors=[];page.on('console',m=>{if(m.type()==='error')report.consoleErrors.push(m.text());});page.on('pageerror',e=>report.errors.push(e.message));page.on('response',r=>{if(r.status()>=400)report.failures.push({url:r.url(),status:r.status()});});
const state=()=>page.evaluate(()=>window.bounverse.getState()),save=()=>fs.writeFile(path.join(root,phase+'.json'),JSON.stringify(report,null,2));
async function inspect(body){const main=scripts.filter(s=>/\/src\/main\.ts(?:\?|$)/.test(s.url)).at(-1),{scriptSource}=await cdp.send('Debugger.getScriptSource',{scriptId:main.scriptId});const line=scriptSource.split('\n').findIndex(l=>l.includes('function frame(now)'))+1,pending=new Promise(resolve=>cdp.once('Debugger.paused',resolve)),bp=await cdp.send('Debugger.setBreakpoint',{location:{scriptId:main.scriptId,lineNumber:line}}),event=await pending;try{const r=await cdp.send('Debugger.evaluateOnCallFrame',{callFrameId:event.callFrames[0].callFrameId,expression:`(()=>{${body}})()`,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description);return r.result.value;}finally{await cdp.send('Debugger.removeBreakpoint',{breakpointId:bp.breakpointId});await cdp.send('Debugger.resume');}}
async function pose(p,yaw=-p.yaw_deg*Math.PI/180,held=true){return inspect(`keys.clear();horizontal.set(0,0,0);velocityY=0;accumulator=0;comparisonHeld=${held};const g=world.sampleWalkableHeight(${p.x},${p.z});if(g===undefined)throw Error('no physical ground');current.set(${p.x},g+.9,${p.z});previous.copy(current);body.setTranslation(current,true);body.setNextKinematicTranslation(current);yaw=${yaw};pitch=-.055;camera.fov=62;camera.updateProjectionMatrix();return {ground:g};`);}
async function capture(name){await page.evaluate(()=>window.bounverse.resetPerformance());await page.waitForTimeout(900);const s=await state();await page.screenshot({path:path.join(output,name+'.png')});report.captures.push({name,state:s});await save();console.log('CAPTURE',name,Math.round(s.performance.fps),s.reconstruction.preview?.groundGap);}
try{
 if(process.env.PREVIOUS)await page.route('**/campus/production/manifest.json',r=>r.fulfill({path:path.join(root,'snapshot/manifest.json'),contentType:'application/json'}));
 await page.route('**/favicon.ico',r=>r.fulfill({status:204,body:''}));await page.goto('http://127.0.0.1:5173/?production=1&dev=1');
 await page.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:120000});await page.waitForFunction(()=>!window.bounverse.getState().transition.busy,null,{timeout:150000});await page.click('#explore',{timeout:120000});await page.evaluate(()=>{const q=document.getElementById('quality');q.value='high';q.dispatchEvent(new Event('change'));});await page.waitForFunction(()=>!window.bounverse.getState().transition.busy,null,{timeout:150000});
 await page.waitForFunction(()=>{const p=window.bounverse.getState().environment.production;if(p.error||p.ground.error)throw Error(JSON.stringify([p.error,p.ground.error,p.ground.supportValidation?.perMesh,p.ground.supportValidation?.outliers.slice(0,3)]));return p.ground.ready&&p.base.vegetation.meadow.native.state==='ready'&&!p.loading.preparation.pending},null,{timeout:180000});
 report.ready=await page.evaluate(()=>performance.now());
 await page.addStyleTag({content:'#app>*:not(#world){visibility:hidden!important}'});
 await page.waitForTimeout(2500);
await page.waitForFunction(()=>window.bounverse.getState().environment.production.atmosphere.geographic,null,{timeout:90000});await pose({x:163.75,z:66.06},-2.26);await inspect('pitch=.22;return true;');
 await page.waitForTimeout(6500);
 const run=async(name,body)=>{await inspect(body+';return true');await capture(name)};

 await page.waitForFunction(()=>{const s=window.bounverse.getState().environment.production.atmosphere.scenery23;if(s?.error)throw Error(s.error);return s?.committed},null,{timeout:240000});report.checks=[];
 const physical=async()=>inspect(`const a=[];physics.colliders.forEach(c=>{if(c.parent()?.handle!==body.handle)a.push({shape:c.shape,position:c.translation(),rotation:c.rotation()});});return JSON.stringify(a);`);
 const {createHash}=await import('node:crypto');
 for(const mode of ['production','production-morning','production-sunset','production-bluehour','production-bosphorus-night','production-night','architectural','nextgen','production-reference','production']){
  const start=Date.now();await page.evaluate(m=>window.bounverse.setVisualMode(m),mode);const bytes=await physical(),hash=createHash('sha256').update(bytes).digest('hex');report.checks.push({mode,ms:Date.now()-start,hash,state:await state()});await save();
 }
 report.qualities=[];for(const q of ['low','medium','high','ultra','high']){await page.evaluate(q=>{const e=document.getElementById('quality');e.value=q;e.dispatchEvent(new Event('change'))},q);await page.waitForFunction(()=>!window.bounverse.getState().transition.busy,null,{timeout:150000});await page.waitForTimeout(1500);report.qualities.push({quality:q,state:await state(),hash:createHash('sha256').update(await physical()).digest('hex')});await save();}
 report.gpu=await inspect(`const gl=renderer.getContext(),e=gl.getExtension('WEBGL_debug_renderer_info');return {vendor:e?gl.getParameter(e.UNMASKED_VENDOR_WEBGL):null,renderer:e?gl.getParameter(e.UNMASKED_RENDERER_WEBGL):null};`);
 report.pass=report.qualities.every(c=>c.hash===report.checks[0].hash)&&report.checks.every(c=>c.hash===report.checks[0].hash&&!c.state.transition.busy&&c.state.transition.committed.mode===c.mode)&&!report.errors.length&&!report.consoleErrors.length&&!report.failures.length;
}finally{await save();await browser.close()}
