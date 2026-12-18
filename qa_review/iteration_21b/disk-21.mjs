import {chromium} from '../../frontend/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises';import path from 'node:path';
const root=path.resolve('qa_review/iteration_21b'),phase=process.argv[2],output=path.join(root,phase);await fs.mkdir(output,{recursive:true});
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
 for(const kind of ['fresh','reload']){
  await page.goto('http://127.0.0.1:5173/?production=1&dev=1');
  await page.evaluate(()=>performance.setResourceTimingBufferSize(2000));
  await page.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:120000});
  const walk=await page.evaluate(()=>performance.now());
  await page.click('#explore');
  await page.waitForFunction(()=>{const p=window.bounverse.getState().environment.production;return p.ground.ready&&p.landscape.meshes.length===4&&p.landscape.meshes.every(m=>m.lod&&!m.pending)&&p.base.vegetation.grassReady&&p.base.vegetation.meadow.native.state==='ready'&&p.buildings.every(m=>m.loaded)&&!p.loading.inFlight&&!p.loading.queued&&!p.loading.preparation.pending&&!p.library.assets.some(a=>a.loading.length)},null,{timeout:180000});
  const timing=await page.evaluate(()=>({ready:performance.now(),bytes:performance.getEntriesByType('resource').reduce((n,r)=>n+r.transferSize,0)}));
  const resources=await page.evaluate(()=>performance.getEntriesByType('resource').map(a=>[new URL(a.name).pathname,a.transferSize,a.encodedBodySize,Math.round(a.duration),Math.round(a.startTime)]));
  const memory=await inspect('return {heap:performance.memory.usedJSHeapSize,renderer:renderer.info.memory,programs:renderer.info.programs.length}');
  await fs.writeFile(path.join(output,kind+'.json'),JSON.stringify({memory,resources}));
  report.runs.push({kind,walk,...timing,env:(await state()).environment.production});console.log(kind,walk,timing);await save();
 }
}finally{await save();await browser.close()}
