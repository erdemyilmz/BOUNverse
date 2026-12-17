import {chromium} from '../../frontend/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises';import path from 'node:path';
const root=path.resolve('qa_review/iteration_20b'),phase=process.argv[2],output=path.join(root,phase);await fs.mkdir(output,{recursive:true});
const headings=JSON.parse(await fs.readFile(path.resolve('qa_review/iteration_10/inputs/final_publication/viewing_regions.json'))).observed_headings;
const report={started:new Date().toISOString(),dataset:'Actual current local campus publication; source hashes saved separately. QHD playable application.',captures:[],walks:[],errors:[],failures:[]};
const browser=await chromium.launch({executablePath:path.resolve('qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'),headless:true,args:['--enable-unsafe-swiftshader']});
const context=await browser.newContext({viewport:{width:1600,height:900},}),page=await context.newPage(),cdp=await context.newCDPSession(page),scripts=[];cdp.on('Debugger.scriptParsed',s=>scripts.push(s));await cdp.send('Debugger.enable');
await page.route('**/favicon.ico',r=>r.fulfill({status:204,body:''}));report.consoleErrors=[];page.on('console',m=>{if(m.type()==='error')report.consoleErrors.push(m.text());});page.on('pageerror',e=>report.errors.push(e.message));page.on('response',r=>{if(r.status()>=400)report.failures.push({url:r.url(),status:r.status()});});
const state=()=>page.evaluate(()=>window.bounverse.getState()),save=()=>fs.writeFile(path.join(root,phase+'.json'),JSON.stringify(report,null,2));
async function inspect(body){const main=scripts.filter(s=>/\/src\/main\.ts(?:\?|$)/.test(s.url)).at(-1),{scriptSource}=await cdp.send('Debugger.getScriptSource',{scriptId:main.scriptId});const line=scriptSource.split('\n').findIndex(l=>l.includes('function frame(now)'))+1,pending=new Promise(resolve=>cdp.once('Debugger.paused',resolve)),bp=await cdp.send('Debugger.setBreakpoint',{location:{scriptId:main.scriptId,lineNumber:line}}),event=await pending;try{const r=await cdp.send('Debugger.evaluateOnCallFrame',{callFrameId:event.callFrames[0].callFrameId,expression:`(()=>{${body}})()`,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description);return r.result.value;}finally{await cdp.send('Debugger.removeBreakpoint',{breakpointId:bp.breakpointId});await cdp.send('Debugger.resume');}}
async function pose(p,yaw=-p.yaw_deg*Math.PI/180,held=true){return inspect(`keys.clear();horizontal.set(0,0,0);velocityY=0;accumulator=0;comparisonHeld=${held};const g=world.sampleWalkableHeight(${p.x},${p.z});if(g===undefined)throw Error('no physical ground');current.set(${p.x},g+.9,${p.z});previous.copy(current);body.setTranslation(current,true);body.setNextKinematicTranslation(current);yaw=${yaw};pitch=-.055;camera.fov=62;camera.updateProjectionMatrix();return {ground:g};`);}
async function capture(name){await page.evaluate(()=>window.bounverse.resetPerformance());await page.waitForTimeout(900);const s=await state();await page.screenshot({path:path.join(output,name+'.png')});report.captures.push({name,state:s});await save();console.log('CAPTURE',name,Math.round(s.performance.fps),s.reconstruction.preview?.groundGap);}
try{
 if(process.env.PREVIOUS)await page.route('**/campus/production/manifest.json',r=>r.fulfill({path:path.join(root,'snapshot/manifest.json'),contentType:'application/json'}));
 await page.goto('http://127.0.0.1:5173/?production=1&dev=1');
 await page.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:120000});await page.click('#explore');
 await page.waitForFunction(()=>{const p=window.bounverse.getState().environment.production;if(p.error||p.ground.error)throw Error(JSON.stringify([p.error,p.ground.error,p.ground.supportValidation?.perMesh,p.ground.supportValidation?.outliers.slice(0,3)]));return p.ground.ready&&p.base.vegetation.meadow.native.state==='ready'&&!p.loading.preparation.pending},null,{timeout:180000});
 report.ready=await page.evaluate(()=>performance.now());
 await page.addStyleTag({content:'#app>*:not(#world){visibility:hidden!important}'});
 await page.waitForTimeout(2500);
 const fit=JSON.parse(await fs.readFile('experiments/nextgen/work/v20/night_pose.json')).camera;
 report.fit=fit;
 const vfov=2*Math.atan(4025/(2*fit.f_px))*180/Math.PI;
 const yaw=-fit.yaw_deg*Math.PI/180;
 const ph=fit.pitch_deg*Math.PI/180;
 const samples=[['default',fit.x,fit.z,yaw,ph,62],['day16',133.501,67.35,1.34175,.13679,27.77233],['photo',fit.x,fit.z,yaw,ph,vfov],['evening',fit.x,fit.z,yaw,ph,vfov],['stairs-lit',96,55,1.386,.165,68],['day',95,55,1.386,.30,56],['detail',64,40,1.65,.55,62],['return',fit.x,fit.z,yaw,ph,vfov],['washburn',163.75,66.06,-1.416,.18],['baked',96,55,1.386,.165,68]];
 for(const [name,x,z,h,p,fov] of samples){
  if(['evening','day','baked'].includes(name))await page.evaluate(mode=>window.bounverse.setVisualMode(mode),name==='evening'?'production-night':name==='day'?'production':'production-baked');
  await page.setViewportSize(['default','detail','day16'].includes(name)?{width:1920,height:1080}:name==='day'?{width:1080,height:1094}:{width:1200,height:1597});
  const g=await pose({x,z},h);
  report.ground??={};report.ground[name]=g;
  await inspect('pitch='+p+';camera.fov='+fov+';camera.updateProjectionMatrix();'+(['photo','evening','return'].includes(name)?'current.y=previous.y='+ (fit.y-.72)+';':'')+'return true;');
  if(name==='baked')await page.waitForFunction(()=>{const l=window.bounverse.getState().environment.production.lightmaps;return l.applied>0&&!l.pending},null,{timeout:90000});
  await page.waitForTimeout(1400);if(name==='evening'){
   await page.evaluate(()=>document.getElementById('anderson-view').click());await page.waitForTimeout(500);
  }
  await capture(name);
 }
 report.pass=!report.errors.length&&!report.consoleErrors.length&&!report.failures.length;
}finally{await save();await browser.close();}
