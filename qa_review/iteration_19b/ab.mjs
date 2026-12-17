import {chromium} from '../../frontend/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises';import path from 'node:path';
const root=path.resolve('qa_review/iteration_19b'),phase=process.argv[2],output=path.join(root,phase);await fs.mkdir(output,{recursive:true});
const headings=JSON.parse(await fs.readFile(path.resolve('qa_review/iteration_10/inputs/final_publication/viewing_regions.json'))).observed_headings;
const report={started:new Date().toISOString(),dataset:'Actual current local campus publication; source hashes saved separately. QHD playable application.',captures:[],walks:[],errors:[],failures:[]};
const browser=await chromium.launch({executablePath:path.resolve('qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'),headless:true,args:['--enable-unsafe-swiftshader']});
const context=await browser.newContext({viewport:{width:2560,height:1440},}),page=await context.newPage(),cdp=await context.newCDPSession(page),scripts=[];cdp.on('Debugger.scriptParsed',s=>scripts.push(s));await cdp.send('Debugger.enable');
await page.route('**/favicon.ico',r=>r.fulfill({status:204,body:''}));report.consoleErrors=[];page.on('console',m=>{if(m.type()==='error')report.consoleErrors.push(m.text());});page.on('pageerror',e=>report.errors.push(e.message));page.on('response',r=>{if(r.status()>=400)report.failures.push({url:r.url(),status:r.status()});});
const state=()=>page.evaluate(()=>window.bounverse.getState()),save=()=>fs.writeFile(path.join(root,phase+'.json'),JSON.stringify(report,null,2));
async function inspect(body){const main=scripts.filter(s=>/\/src\/main\.ts(?:\?|$)/.test(s.url)).at(-1),{scriptSource}=await cdp.send('Debugger.getScriptSource',{scriptId:main.scriptId});const line=scriptSource.split('\n').findIndex(l=>l.includes('function frame(now)'))+1,pending=new Promise(resolve=>cdp.once('Debugger.paused',resolve)),bp=await cdp.send('Debugger.setBreakpoint',{location:{scriptId:main.scriptId,lineNumber:line}}),event=await pending;try{const r=await cdp.send('Debugger.evaluateOnCallFrame',{callFrameId:event.callFrames[0].callFrameId,expression:`(()=>{${body}})()`,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description);return r.result.value;}finally{await cdp.send('Debugger.removeBreakpoint',{breakpointId:bp.breakpointId});await cdp.send('Debugger.resume');}}
async function pose(p,yaw=-p.yaw_deg*Math.PI/180,held=true){return inspect(`keys.clear();horizontal.set(0,0,0);velocityY=0;accumulator=0;comparisonHeld=${held};const g=world.sampleWalkableHeight(${p.x},${p.z});if(g===undefined)throw Error('no physical ground');current.set(${p.x},g+.9,${p.z});previous.copy(current);body.setTranslation(current,true);body.setNextKinematicTranslation(current);yaw=${yaw};pitch=-.055;camera.fov=68;camera.updateProjectionMatrix();return {ground:g};`);}
async function capture(name){await page.evaluate(()=>window.bounverse.resetPerformance());await page.waitForTimeout(1500);const s=await state();await page.screenshot({path:path.join(output,name+'.png')});report.captures.push({name,state:s});await save();console.log('CAPTURE',name,Math.round(s.performance.fps),s.reconstruction.preview?.groundGap);}
try{
 await page.goto('http://127.0.0.1:5173/?production=1&dev=1');
 await page.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:120000});await page.click('#explore');
 await page.waitForFunction(()=>{const p=window.bounverse.getState().environment.production;return p.ground.ready&&p.base.vegetation.meadow.native.state==='ready'&&!p.loading.preparation.pending},null,{timeout:180000});
 const old=JSON.parse(await fs.readFile('qa_review/iteration_18b/after.json'));
 for(const [name,p,look,heading] of old.poses.filter(x=>['tree-backlit','passage-0'].includes(x[0]))){
   await pose(p,heading);await inspect('pitch='+look+';return true;');
   await page.evaluate(()=>window.bounverse.setEnvironmentalWind({enabled:false}));
   await page.waitForTimeout(3500);
   await capture(name);
   if(name==='tree-backlit'){
     report.materials=await inspect(`const set=new Set();world.production.library.group.traverse(o=>{if(o.isMesh)for(const m of Array.isArray(o.material)?o.material:[o.material])if(m.userData.calibratedLeaf)set.add(m)});
     window.leaves=[...set].map(m=>[m,m.normalScale.clone(),m.onBeforeCompile,m.customProgramCacheKey()]);return window.leaves.map(([m])=>[m.name,m.userData.livingTransmission]);`);
     await inspect('for(const [m] of window.leaves)m.normalScale.set(0,0);return true;');
     await capture('no-normal-map');
     await inspect(`for(const [m,n,fn,key] of window.leaves){m.normalScale.copy(n);m.onBeforeCompile=(s,r)=>{fn.call(m,s,r);s.uniforms.livingLeafGain.value=0;};m.customProgramCacheKey=()=>key+'-qa-zero';m.needsUpdate=true;}return true;`);
     await capture('no-transmission');
     await inspect('for(const [m,n,fn,key] of window.leaves){m.onBeforeCompile=fn;m.customProgramCacheKey=()=>key;m.needsUpdate=true;}return true;');
   }else{
     report.pcf=await inspect('const r=lighting.sun.shadow.radius;lighting.sun.shadow.radius=.7;return r;');
     await capture('narrow-pcf');
     report.specular=await inspect(`lighting.sun.shadow.radius=${report.pcf};const glass=new Set();world.production.group.traverse(o=>{if(o.isMesh)for(const m of Array.isArray(o.material)?o.material:[o.material])if(m.isMeshPhysicalMaterial)glass.add(m)});window.glass=[...glass].map(m=>[m,m.envMapIntensity]);for(const [m]of window.glass)m.envMapIntensity=.6;return window.glass.map(([m,i])=>[m.name,i]);`);
     await capture('glass-06');
     report.probe=await inspect(`const target=new T.WebGLCubeRenderTarget(128,{type:T.HalfFloatType,generateMipmaps:true,minFilter:T.LinearMipmapLinearFilter});
       const probe=new T.CubeCamera(.3,500,target);probe.position.copy(camera.position);
       const t=performance.now();probe.update(renderer,scene);const pm=new T.PMREMGenerator(renderer),map=pm.fromCubemap(target.texture);
       for(const [m,i] of window.glass){m.envMapIntensity=i;m.envMap=map.texture;m.needsUpdate=true;}
       return {submissionMs:performance.now()-t,count:window.glass.length};`);
     await capture('local-probe');
   }
 }
 report.pass=!report.errors.length&&!report.consoleErrors.length&&!report.failures.length;await save();
}finally{await browser.close()}
