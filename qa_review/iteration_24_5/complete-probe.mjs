import {chromium} from '../../frontend/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises';import path from 'node:path';
const root=path.resolve('qa_review/iteration_24_5'),phase=process.argv[2],output=path.join(root,phase);await fs.mkdir(output,{recursive:true});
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
 await page.route('**/favicon.ico',r=>r.fulfill({status:204,body:''}));await page.goto('http://127.0.0.1:5173/?production=1&dev=1'+(process.env.LEGACY245?'&legacyPerformance245=1&legacyNight245=1':''));
 await page.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:120000});await page.waitForFunction(()=>!window.bounverse.getState().transition.busy,null,{timeout:150000});await page.click('#explore',{timeout:120000});await page.evaluate(()=>{const q=document.getElementById('quality');q.value='high';q.dispatchEvent(new Event('change'));});await page.waitForFunction(()=>!window.bounverse.getState().transition.busy,null,{timeout:150000});
 await page.waitForFunction(()=>{const p=window.bounverse.getState().environment.production;if(p.error||p.ground.error)throw Error(JSON.stringify([p.error,p.ground.error,p.ground.supportValidation?.perMesh,p.ground.supportValidation?.outliers.slice(0,3)]));return p.ground.ready&&p.base.vegetation.meadow.native.state==='ready'&&!p.loading.preparation.pending},null,{timeout:180000});
 report.ready=await page.evaluate(()=>performance.now());
 await page.addStyleTag({content:'#app>*:not(#world){visibility:hidden!important}'});
 await page.waitForTimeout(2500);
await page.waitForFunction(()=>window.bounverse.getState().environment.production.atmosphere.geographic,null,{timeout:90000});await page.waitForFunction(()=>{const a=window.bounverse.getState().environment.production.atmosphere.scenery23;if(a?.error)throw Error(a.error);return a?.committed},null,{timeout:240000});await page.waitForFunction(()=>{const a=window.bounverse.getState().environment.production.atmosphere;if(a.contextError)throw Error(a.contextError);const e=a.environment24;if(e?.errors.length)throw Error(JSON.stringify(e.errors));return e?.ready;},null,{timeout:480000});report.assets24Ready=await page.evaluate(()=>performance.now());
await pose({x:163.75,z:66.06},-2.26);await inspect('pitch=.22;return true;');
 await page.waitForTimeout(6500);
 const run=async(name,body)=>{await inspect(body+';return true');await capture(name)};

 report.windows=[];
 const points=[['square',140.94,63.19,-2.26,.08],['passage',178.53,64.61,-1.57,-.055],['court',226.8,77.5,1.55,-.12],['terrace',204.5,86.335,-1.68,.025],['overlook',218.69,98.64,-1.6,-.04],['anderson',98,53.5,1.7,.14],['woodland',110,56,.8,.1]];
 for(const mode of ['production','production-sunset','production-bosphorus-night']){
  await page.evaluate(m=>window.bounverse.setVisualMode(m),mode);
  for(const [name,x,z,y,p]of points){await pose({x,z},y);await inspect(`pitch=${p};return true`);await page.waitForTimeout(1400);await capture(mode+'-'+name);}
  await inspect('current.set(895,-96,75);previous.copy(current);yaw=-1.58;pitch=-.14;return true');await capture(mode+'-istanbul');
  await pose({x:204.5,z:86.335},-1.68);await inspect('pitch=.025;return true');const frames=await page.evaluate(()=>new Promise(resolve=>{let a=[],last,start=performance.now();function tick(t){if(last)a.push(t-last);last=t;if(t-start<12000)requestAnimationFrame(tick);else resolve(a)}requestAnimationFrame(tick)}));
  report.windows.push({mode,frames,diagnostics:await inspect(`const gl=renderer.getContext(),e=gl.getExtension('WEBGL_debug_renderer_info');let cells=0,draws=0,tri=0;scene.traverse(o=>{if(o.name.startsWith('23A ')){cells++;if(o.isMesh&&o.visible){draws++;tri+=(o.geometry.index?.count??o.geometry.attributes.position.count)/3*(o.count??1);}}});return {resources:{...renderer.info.memory,programs:renderer.info.programs.length},calls:renderer.info.render.calls,triangles:renderer.info.render.triangles,distantObjects:cells,distantEligibleDraws:draws,distantEligibleTriangles:tri,gpu:e?gl.getParameter(e.UNMASKED_RENDERER_WEBGL):'',transfers:performance.getEntriesByType('resource').reduce((n,r)=>n+r.transferSize,0)};`),state:await state()});await save();
 }
 await page.evaluate(()=>window.bounverse.setVisualMode('production'));await pose({x:204.5,z:86.335},-1.68);await inspect('pitch=-.22;return true');await page.evaluate(()=>window.bounverse.setEnvironmentalWind({enabled:false}));await capture('audit-ground-baseline');
 report.renderDiagnostics=await page.evaluate(()=>window.bounverse.getRenderDiagnostics());
 await page.evaluate(()=>window.bounverse.setVisualMode('production-bosphorus-night'));await pose({x:204.5,z:86.335},-1.68);await inspect('pitch=.025;return true');await capture('control-night-default');
 await inspect('world.production.night24.fixtures.forEach(f=>{f.savedPower=f.power;f.power=0});return true');await page.waitForTimeout(1000);await capture('control-night-practicals-off');
 await inspect('world.production.night24.fixtures.forEach(f=>f.power=f.savedPower*.5);return true');await page.waitForTimeout(1000);await capture('control-night-half-practicals');
 await inspect('world.production.night24.fixtures.forEach(f=>f.power=f.savedPower);return true');await page.waitForTimeout(1000);await capture('control-night-restored');
 report.nightOK=true;
 report.pass=!report.errors.length&&!report.consoleErrors.length&&!report.failures.length;
}finally{await save();await browser.close()}

