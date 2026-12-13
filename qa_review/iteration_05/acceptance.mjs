import {chromium} from '../../frontend/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises';import path from 'node:path';
const root=path.resolve('qa_review/iteration_05'),phase=process.argv[2]||'before';await fs.mkdir(path.join(root,phase),{recursive:true});
const views=JSON.parse(await fs.readFile(path.join(root,'inputs/qa_views.json'),'utf8'));
const browser=await chromium.launch({executablePath:path.resolve('qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'),headless:true,args:['--enable-unsafe-swiftshader']});
const page=await browser.newPage({viewport:{width:2560,height:1440},deviceScaleFactor:1});const cdp=await page.context().newCDPSession(page),scripts=[];
cdp.on('Debugger.scriptParsed',s=>scripts.push(s));await cdp.send('Debugger.enable');
const report={phase,started:new Date().toISOString(),dataset:'Archived pre-change dataset for paired rendering evidence; source dataset is not modified.',captures:[],errors:[],failures:[]};
page.on('pageerror',e=>report.errors.push(e.message));page.on('response',r=>{if(r.status()>=400)report.failures.push({url:r.url(),status:r.status()});});
page.on('console',m=>{if(m.type()==='error')report.errors.push(m.text());});
await page.route('**/campus/**',async route=>{const u=new URL(route.request().url());const rel=decodeURIComponent(u.pathname.slice('/campus/'.length));try{const bytes=await fs.readFile(path.join(root,'inputs/campus',rel));const ext=path.extname(rel);await route.fulfill({body:bytes,contentType:({'.json':'application/json','.png':'image/png','.jpg':'image/jpeg','.glb':'model/gltf-binary','.txt':'text/plain'})[ext]||'application/octet-stream'});}catch{await route.fulfill({status:404,body:'Not present in fixed QA dataset'});}});
const state=()=>page.evaluate(()=>window.bounverse.getState());const save=()=>fs.writeFile(path.join(root,`${phase}.json`),JSON.stringify(report,null,2));
async function inspect(body){const main=scripts.filter(s=>/\/src\/main\.ts(?:\?|$)/.test(s.url)).at(-1);const {scriptSource}=await cdp.send('Debugger.getScriptSource',{scriptId:main.scriptId});const line=scriptSource.split('\n').findIndex(l=>l.includes('function frame(now)'))+1;const pending=new Promise(resolve=>cdp.once('Debugger.paused',resolve));const bp=await cdp.send('Debugger.setBreakpoint',{location:{scriptId:main.scriptId,lineNumber:line}});const event=await pending;try{const r=await cdp.send('Debugger.evaluateOnCallFrame',{callFrameId:event.callFrames[0].callFrameId,expression:`(()=>{${body}})()`,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description);return r.result.value;}finally{await cdp.send('Debugger.removeBreakpoint',{breakpointId:bp.breakpointId});await cdp.send('Debugger.resume');}}
async function perf(){return page.evaluate(()=>new Promise(resolve=>{const samples=[];let start,last;function frame(t){if(start===undefined)start=t;else samples.push(t-last);last=t;if(t-start<4000)requestAnimationFrame(frame);else{const sorted=[...samples].sort((a,b)=>a-b);resolve({fps:samples.length/((t-start)/1000),p95:sorted[Math.floor(sorted.length*.95)],frames:samples.length,over50ms:samples.filter(x=>x>50).length});}}requestAnimationFrame(frame);}));}

import assert from 'node:assert/strict';
report.tests=[];
const check=(name,pass,details={})=>{report.tests.push({name,pass,...details});console.log(pass?'PASS':'FAIL',name);};
const distance=(a,b)=>Math.hypot(a.x-b.x,a.z-b.z);
async function exact(view){const [x,y,z]=view.snapshot.camera.position,[p,angle]=view.snapshot.camera.rotation;await inspect(`keys.clear();horizontal.set(0,0,0);velocityY=0;accumulator=0;comparisonHeld=true;current.set(${x},${y-.72},${z});previous.copy(current);body.setTranslation({x:current.x,y:current.y,z:current.z},true);body.setNextKinematicTranslation(body.translation());yaw=${angle};pitch=${p};return true;`);await page.waitForTimeout(4000);}
async function shot(name){await page.screenshot({path:path.join(root,phase,name+'.png')});}
try{
 await page.goto('http://127.0.0.1:5173/',{waitUntil:'domcontentloaded'});await page.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:120000});await page.click('#explore');
 await page.evaluate(()=>window.bounverse.visitPassage());await page.waitForFunction(()=>window.bounverse.getState().reconstruction.state==='ready',null,{timeout:120000});await page.waitForTimeout(4000);await page.evaluate(()=>window.bounverse.holdComparison(true));
 const base=await state();check('Passage native visual ready and damaged fallback hidden',base.reconstruction.splatVisible&&!base.reconstruction.damagedMeshVisible&&base.reconstruction.region.opacity===1,{snapshot:base});
 await page.evaluate(()=>window.bounverse.setReconstructionOverrides({groundMaskEnabled:false}));await page.waitForTimeout(500);await shot('ground-mask-disabled');
 await page.evaluate(()=>window.bounverse.setReconstructionOverrides({groundMaskEnabled:true}));await page.waitForTimeout(500);await shot('ground-mask-enabled');
 await page.evaluate(()=>window.bounverse.setReconstructionOverrides({filtersEnabled:false}));await page.waitForTimeout(500);await shot('filters-disabled');
 await page.evaluate(()=>window.bounverse.setReconstructionOverrides({filtersEnabled:true}));await page.waitForTimeout(500);await shot('filters-enabled');
 const restored=await state();check('Runtime filtering and ground masking are reversible without collider changes',restored.reconstruction.filtersEnabled&&restored.reconstruction.groundMaskEnabled&&base.colliders===restored.colliders,{baseColliders:base.colliders,restoredColliders:restored.colliders});
 for(const view of views.slice(0,2)){await exact(view);const s=await state();check('Warm reconstruction hidden outside valid region: '+path.basename(view.file),!s.reconstruction.splatVisible&&!s.reconstruction.damagedMeshVisible&&s.reconstruction.cleanFallbackVisible,{snapshot:s});await shot('warm-'+path.basename(view.file));}
 await page.evaluate(()=>window.bounverse.visitPassage());await page.waitForTimeout(4500);const wallStart=await state();await page.keyboard.down('KeyD');await page.waitForTimeout(1800);const push1=await state();await page.waitForTimeout(1800);const push2=await state();await page.keyboard.up('KeyD');
 check('Native passage wall collision remains independent of visuals',push2.reconstruction.splatVisible&&distance(push1.position,push2.position)<.6,{wallStart,push1,push2,secondPush:distance(push1.position,push2.position)});
 await inspect(`const t=world.streamed[0].root;t.updateWorldMatrix(true,true);const hit=new T.Raycaster(new T.Vector3(171,350,72),new T.Vector3(0,-1,0)).intersectObject(t,true)[0];current.set(171,hit.point.y+.91,72);previous.copy(current);body.setTranslation({x:current.x,y:current.y,z:current.z},true);body.setNextKinematicTranslation(body.translation());horizontal.set(0,0,0);velocityY=0;keys.clear();comparisonHeld=false;yaw=Math.PI/2;pitch=0;return true;`);
 await page.waitForTimeout(4500);const walks=[];
 for(const key of ['KeyW','KeyS']){const samples=[];await page.keyboard.down(key);for(let i=0;i<65;i++){await page.waitForTimeout(100);samples.push(await state());}await page.keyboard.up(key);await page.waitForTimeout(400);walks.push({key,samples});}
 const samples=walks.flatMap(w=>w.samples),alphas=samples.map(s=>s.reconstruction.region.opacity),steps=walks.flatMap(w=>w.samples.slice(1).map((s,i)=>({distance:distance(s.position,w.samples[i].position),alpha:Math.abs(s.reconstruction.region.opacity-w.samples[i].reconstruction.region.opacity)})));
 check('Continuous keyboard approach/departure uses intermediate fades and no teleport',Math.min(...alphas)<.01&&Math.max(...alphas)>.95&&alphas.some(a=>a>.15&&a<.85)&&Math.max(...steps.map(s=>s.distance))<1.5&&Math.max(...steps.map(s=>s.alpha))<.3,{walks,maxStep:Math.max(...steps.map(s=>s.distance)),maxOpacityStep:Math.max(...steps.map(s=>s.alpha)),groundedFraction:samples.filter(s=>s.grounded).length/samples.length});
 check('No damaged mesh during normal reconstruction transition',samples.every(s=>!s.reconstruction.damagedMeshVisible));
 check('No shader or JavaScript errors',report.errors.length===0,{errors:report.errors});
 await save();assert.ok(report.tests.every(t=>t.pass),'acceptance checks');
}catch(error){report.fatal=error.stack;await save();throw error;}finally{await browser.close();}
