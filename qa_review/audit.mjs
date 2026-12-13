import {chromium} from '../frontend/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises';
import path from 'node:path';
import {createHash} from 'node:crypto';

const out=path.resolve('qa_review');
await fs.mkdir(path.join(out,'screenshots'),{recursive:true});
const campus=JSON.parse(await fs.readFile('frontend/public/campus/campus.json','utf8'));
const metadata=JSON.parse(await fs.readFile('frontend/public/campus/metadata.json','utf8'));
const sceneData=JSON.parse(await fs.readFile('data/processed/scene.json','utf8'));
async function hashes(){
 const files=[];
 for(const root of ['frontend/src','frontend/public/campus','contracts'])for(const entry of await fs.readdir(root,{recursive:true,withFileTypes:true}))if(entry.isFile())files.push(path.join(entry.parentPath,entry.name));
 files.push('frontend/package.json','frontend/package-lock.json','frontend/vite.config.ts','frontend/tsconfig.json','frontend/index.html','README.md','.gitignore');
 const values={};for(const file of files.sort())values[file.replaceAll('\\','/')]=createHash('sha256').update(await fs.readFile(file)).digest('hex');return values;
}
const baseline=await hashes();await fs.writeFile(path.join(out,'source_hashes_before.json'),JSON.stringify(baseline,null,2));
const report={startedAt:new Date().toISOString(),url:'http://127.0.0.1:5173/',method:'Independent Playwright Chromium browser audit; normal inputs for gameplay, CDP runtime pose inspection for camera coverage. No source changes.',environment:{},tests:[],captures:[],performance:[],console:[],networkFailures:[],notes:[]};
const browser=await chromium.launch({executablePath:path.join(out,'.browser-cache/chromium-1259/chrome-win64/chrome.exe'),headless:true,args:['--enable-unsafe-swiftshader']});
const context=await browser.newContext({viewport:{width:2560,height:1440},deviceScaleFactor:1});
const page=await context.newPage();const cdp=await context.newCDPSession(page);const scripts=[];
cdp.on('Debugger.scriptParsed',s=>scripts.push(s));await cdp.send('Debugger.enable');
page.on('pageerror',e=>report.console.push({type:'pageerror',message:e.message}));
page.on('console',msg=>{if(['error','warning'].includes(msg.type()))report.console.push({type:msg.type(),message:msg.text().slice(0,1600)});});
page.on('response',r=>{if(r.status()>=400)report.networkFailures.push({url:r.url(),status:r.status()});});
page.on('requestfailed',r=>report.networkFailures.push({url:r.url(),error:r.failure()?.errorText}));
await page.route('**/*',route=>{const url=route.request().url();return /^https?:/.test(url)&&!url.startsWith(report.url)?route.abort('blockedbyclient'):route.continue();});
const save=()=>fs.writeFile(path.join(out,'audit_results.json'),JSON.stringify(report,null,2));
const state=()=>page.evaluate(()=>window.bounverse.getState());
async function inspect(body){
 const main=scripts.filter(s=>/\/src\/main\.ts(?:\?|$)/.test(s.url)).at(-1);
 const {scriptSource}=await cdp.send('Debugger.getScriptSource',{scriptId:main.scriptId});
 const line=scriptSource.split('\n').findIndex(l=>l.includes('function frame(now)'))+1;
 const pause=new Promise(resolve=>cdp.once('Debugger.paused',resolve));
 const bp=await cdp.send('Debugger.setBreakpoint',{location:{scriptId:main.scriptId,lineNumber:line}});
 const paused=await pause;
 try{const result=await cdp.send('Debugger.evaluateOnCallFrame',{callFrameId:paused.callFrames[0].callFrameId,expression:`(()=>{${body}})()`,returnByValue:true});if(result.exceptionDetails)throw Error(result.exceptionDetails.text+': '+result.exceptionDetails.exception?.description);return result.result.value;}
 finally{await cdp.send('Debugger.removeBreakpoint',{breakpointId:bp.breakpointId});await cdp.send('Debugger.resume');}
}
async function pose({x,z,y,heading=0,pitch=0,held=false,mode='mesh',aerial=false}){
 await page.evaluate(mode=>window.bounverse.setReconstructionMode(mode),mode);
 return inspect(`const terrain=world.streamed[0].root;terrain?.updateWorldMatrix(true,true);const hits=terrain?new T.Raycaster(new T.Vector3(${x},350,${z}),new T.Vector3(0,-1,0)).intersectObject(terrain,true):[];const groundY=hits[0]?.point.y??0;const bodyY=${y??'groundY+.91'};keys.clear();horizontal.set(0,0,0);velocityY=0;jumpBuffer=0;accumulator=0;current.set(${x},bodyY,${z});previous.copy(current);body.setTranslation({x:${x},y:bodyY,z:${z}},true);body.setNextKinematicTranslation(body.translation());yaw=${heading};pitch=${pitch};comparisonHeld=${held};camera.position.copy(current);camera.position.y+=.72;camera.rotation.set(pitch,yaw,0);return {groundY,bodyY,held:${held},aerial:${aerial}};`);
}
function headingTo(x,z,tx,tz){return Math.atan2(-(tx-x),-(tz-z));}
async function perf(name,seconds=4){
 const sample=await page.evaluate(seconds=>new Promise(resolve=>{const deltas=[];let first,last;function frame(t){if(first===undefined){first=t;last=t;}else{deltas.push(t-last);last=t;}if(t-first<seconds*1000)requestAnimationFrame(frame);else{const sorted=[...deltas].sort((a,b)=>a-b);resolve({fps:deltas.length/((t-first)/1000),frames:deltas.length,elapsedMs:t-first,medianFrameMs:sorted[Math.floor(sorted.length*.5)],p95FrameMs:sorted[Math.floor(sorted.length*.95)],over50ms:deltas.filter(d=>d>50).length});}}requestAnimationFrame(frame);}),seconds);
 const snapshot=await state();const result={name,...sample,camera:snapshot.camera,reconstruction:snapshot.reconstruction,colliders:snapshot.colliders};report.performance.push(result);console.log('PERFORMANCE',name,JSON.stringify(sample));await save();return result;
}
async function shot(name,description,{measure=false,instrumented=false}={}){
 await page.waitForTimeout(1200);
 const snapshot=await state();
 const file=`screenshots/${name}.png`;await page.screenshot({path:path.join(out,file)});
 const runtime=await inspect('return {drawCalls:renderer.info.render.calls,triangles:renderer.info.render.triangles,geometries:renderer.info.memory.geometries,textures:renderer.info.memory.textures,loadedAssets:world.streamed.filter(i=>i.root).length,shadowMap:sun.shadow.mapSize.toArray(),shadows:renderer.shadowMap.enabled};');
 report.captures.push({file,description,instrumented,snapshot,runtime});console.log('CAPTURE',name);await save();if(measure)await perf(name);
}
async function check(name,fn){try{const result=await fn();report.tests.push({name,...result});console.log('TEST',name,JSON.stringify(result));}catch(error){report.tests.push({name,pass:false,error:error.stack});console.log('FAILED',name,error.message);}await save();}
async function move(key,ms){await page.keyboard.down(key);await page.waitForTimeout(ms);await page.keyboard.up(key);await page.waitForTimeout(180);return state();}
const distance=(a,b)=>Math.hypot(a.x-b.x,a.z-b.z);
async function traverse(pathData,reverse=false){
 const points=reverse?[...pathData.points].reverse():pathData.points;const first=points[0],last=points.at(-1);const length=points.slice(1).reduce((n,p,i)=>n+Math.hypot(p[0]-points[i][0],p[2]-points[i][2]),0);
 await pose({x:first[0],z:first[2],heading:headingTo(first[0],first[2],last[0],last[2])});await page.waitForTimeout(600);const start=await state(),samples=[];await page.keyboard.down('KeyW');
 const count=Math.ceil((length/4.5+.5)*4);for(let i=0;i<count;i++){await page.waitForTimeout(250);samples.push(await state());}
 await page.keyboard.up('KeyW');await page.waitForTimeout(500);const end=await state();return {pass:distance(start.position,end.position)>length*.65,start,end,pathId:pathData.id,length,samples,groundedFraction:samples.filter(s=>s.grounded).length/samples.length};
}
try{
 console.log('STAGE cold load');const begun=Date.now();await page.goto(report.url,{waitUntil:'domcontentloaded'});report.domContentLoadedMs=Date.now()-begun;
 await page.waitForFunction(()=>window.bounverse&&window.bounverse.getState().grounded,null,{timeout:120000});report.physicsReadyMs=Date.now()-begun;
 await page.waitForFunction(()=>window.bounverse.getState().reconstruction.state==='ready',null,{timeout:120000});report.nativeReadyMs=Date.now()-begun;
 report.environment=await page.evaluate(()=>{const canvas=document.querySelector('#world'),gl=canvas.getContext('webgl2'),ext=gl.getExtension('WEBGL_debug_renderer_info');return {browser:navigator.userAgent,viewport:[innerWidth,innerHeight],canvas:[canvas.width,canvas.height],devicePixelRatio,renderer:ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER),vendor:ext?gl.getParameter(ext.UNMASKED_VENDOR_WEBGL):gl.getParameter(gl.VENDOR),hardwareConcurrency:navigator.hardwareConcurrency,deviceMemory:navigator.deviceMemory};});
 await shot('00-cold-start-native','Default spawn, native mode, untouched welcome overlay.');
 await page.click('#explore');await page.waitForFunction(()=>!!document.pointerLockElement);await page.keyboard.press('KeyF');
 await shot('01-spawn-native-ground','Default spawn in native mode after mouse capture.',{measure:true});
 console.log('STAGE controls');
 for(const key of ['KeyW','KeyS','KeyA','KeyD'])await check(`${key} movement`,async()=>{await pose({x:115,z:75});await page.waitForTimeout(500);const before=await state(),after=await move(key,1000);return {pass:distance(before.position,after.position)>2,metres:distance(before.position,after.position),before,after};});
 await check('mouse yaw and pitch',async()=>{const before=await state();await page.mouse.move(1200,650);await page.mouse.move(1370,710);await page.waitForTimeout(100);const after=await state();return {pass:Math.abs(after.camera.rotation[1]-before.camera.rotation[1])>.05&&Math.abs(after.camera.rotation[0]-before.camera.rotation[0])>.01,before:before.camera,after:after.camera};});
 await check('sprint',async()=>{await pose({x:115,z:75});await page.waitForTimeout(400);const before=await state();await page.keyboard.down('ShiftLeft');const after=await move('KeyW',1000);await page.keyboard.up('ShiftLeft');return {pass:distance(before.position,after.position)>6,metres:distance(before.position,after.position)};});
 await check('jump and terrain landing',async()=>{await pose({x:115,z:75});await page.waitForTimeout(500);const before=await state();await page.keyboard.press('Space');await page.waitForTimeout(220);const apexSample=await state();await page.waitForTimeout(1300);const landed=await state();return {pass:apexSample.position.y>before.position.y+.4&&landed.grounded,before,apexSample,landed};});
 await check('Anderson east wall collision',async()=>{const x=62.2,z=50.5;await pose({x,z,heading:headingTo(x,z,57.24,49.64)});await page.waitForTimeout(700);const start=await state();const first=await move('KeyW',1800),second=await move('KeyW',1800);await shot('04-anderson-wall-collision','Player held against Anderson Hall east facade; verifies solid wall.');return {pass:distance(first.position,second.position)<.5,travel:distance(start.position,second.position),secondPush:distance(first.position,second.position),start,first,second};});
 await check('Hamlin-Washburn separate collision in native mode',async()=>{await page.evaluate(()=>window.bounverse.visitPassage());await page.waitForTimeout(700);const start=await state();const first=await move('KeyD',1800),second=await move('KeyD',1800);const count=second.colliders;await page.evaluate(()=>window.bounverse.setReconstructionMode('mesh'));await page.waitForTimeout(400);const mesh=await state();return {pass:distance(first.position,second.position)<.6&&count===mesh.colliders,secondPush:distance(first.position,second.position),start,first,second,mesh};});
 console.log('STAGE ground coverage');
 await pose({x:114,z:79,heading:headingTo(114,79,205,60),mode:'mesh'});await page.waitForTimeout(500);await page.evaluate(()=>window.bounverse.holdComparison(true));await shot('02-guney-meydan-mesh-ground','Güney Meydan central lawn, procedural/mesh reference.',{measure:true});
 await page.evaluate(()=>window.bounverse.setReconstructionMode('splat'));await shot('03-guney-meydan-native-ground','Same central quadrangle camera, native reconstruction extending into procedural surroundings.',{measure:true});
 await pose({x:75,z:49,heading:headingTo(75,49,44,45),mode:'mesh'});await page.waitForTimeout(700);await page.evaluate(()=>window.bounverse.holdComparison(true));await shot('05-anderson-hall-ground','Anderson Hall and its east-facing slope/paths.',{measure:true});
 await page.evaluate(()=>window.bounverse.visitPassage());await page.waitForTimeout(1200);await page.evaluate(()=>window.bounverse.holdComparison(true));await page.evaluate(()=>window.bounverse.setReconstructionMode('mesh'));await shot('06-hamlin-washburn-mesh-ground','Passage textured mesh reference, fixed camera.',{measure:true});const meshPose=(await state()).camera;
 await page.evaluate(()=>window.bounverse.setReconstructionMode('splat'));await shot('07-hamlin-washburn-native-ground','Identical passage camera, native 524,288-Gaussian SPZ.',{measure:true});report.tests.push({name:'same passage camera mesh versus splat',pass:JSON.stringify(meshPose)===JSON.stringify((await state()).camera)});
 await pose({x:165,z:140,heading:headingTo(165,140,205,70),mode:'splat'});await page.waitForTimeout(600);await page.evaluate(()=>window.bounverse.holdComparison(true));await shot('08-reconstruction-procedural-transition','Ground-level join between native capture and procedural terrain/materials.',{measure:true});
 for(const [id,x] of [['09-native-range-inside',-17],['10-native-range-outside',-23]]){await pose({x,z:80,heading:headingTo(x,80,200,80),mode:'splat'});await page.waitForTimeout(700);await page.evaluate(()=>window.bounverse.holdComparison(true));await shot(id,'West approach on opposite sides of native visibility radius; no source edits.');}
 console.log('STAGE stairs and slopes');const stair=campus.paths.find(p=>p.id==='osm-way-162767847');
 await check('staircase descent',()=>traverse(stair,false));await shot('11-staircase-lower-ground','Foot of the long stair route west of the quadrangle.');
 await check('staircase ascent',()=>traverse(stair,true));await shot('12-staircase-upper-ground','Upper end after climbing the same stair route.');
 await pose({x:-110,z:-50,heading:headingTo(-110,-50,-155,-30),mode:'mesh'});await page.waitForTimeout(700);await page.evaluate(()=>window.bounverse.holdComparison(true));await shot('13-northwest-hill-vegetation','Hillside and procedural vegetation, looking toward the western high ground.',{measure:true});
 await check('hillside walking terrain follow',async()=>{await pose({x:-110,z:-50,heading:headingTo(-110,-50,-155,-30)});await page.waitForTimeout(700);const start=await state(),samples=[];await page.keyboard.down('KeyW');for(let i=0;i<16;i++){await page.waitForTimeout(250);samples.push(await state());}await page.keyboard.up('KeyW');const end=await state();return {pass:distance(start.position,end.position)>6,start,end,groundedFraction:samples.filter(s=>s.grounded).length/samples.length,samples};});
 console.log('STAGE map and geometry');
 report.minimap=await page.evaluate(()=>{const c=document.querySelector('#minimap'),r=c.getBoundingClientRect();return {intrinsic:[c.width,c.height],display:[r.width,r.height],horizontalScale:r.width/c.width,verticalScale:r.height/c.height,label:document.querySelector('#location').textContent};});
 report.geometry=await inspect(`return {assets:world.streamed.filter(i=>i.root?.userData.assetId).map(i=>{const root=i.root;const bounds=new T.Box3().setFromObject(root);return {id:root.userData.assetId,position:root.position.toArray(),bounds:[bounds.min.toArray(),bounds.max.toArray()],visible:root.visible};}),terrainBounds:(()=>{const b=new T.Box3().setFromObject(world.streamed[0].root);return [b.min.toArray(),b.max.toArray()]})(),lights:scene.children.filter(o=>o.isLight).map(l=>({type:l.type,intensity:l.intensity,color:l.color.getHexString(),castShadow:l.castShadow})),render:renderer.info.render,memory:renderer.info.memory};`);
 const small=Object.values(metadata.buildings);report.geographicEvidence={origin:campus.origin,buildingCount:campus.buildings.length,heights:small.reduce((o,b)=>{const k=b.height.source;o[k]=(o[k]??0)+1;return o;},{}),roofShapes:small.reduce((o,b)=>{o[b.roof.shape]=(o[b.roof.shape]??0)+1;return o;},{}),terrainSource:metadata.sources.filter(s=>s.used_for?.includes('terrain')),boundary:sceneData.boundary,extent:metadata.coordinateSystem.terrainExtentXZ};
 console.log('STAGE aerial coverage');
 await inspect('for(const item of world.streamed)item.persistent=true;return world.streamed.length;');
 await pose({x:115,z:75,y:180,heading:0,pitch:-Math.PI/2,held:true,aerial:true,mode:'mesh'});await page.waitForTimeout(4500);await shot('14-guney-meydan-above','Central quadrangle from above. All assets made resident for inspection only.',{instrumented:true});
 await pose({x:50,z:45,y:95,heading:0,pitch:-1.4,held:true,aerial:true,mode:'mesh'});await shot('15-anderson-hall-above','Anderson footprint, building mass and surrounding terrain from above.',{instrumented:true});
 await pose({x:200,z:80,y:65,heading:0,pitch:-1.4,held:true,aerial:true,mode:'mesh'});await shot('16-hamlin-washburn-above-mesh','Hamlin–Washburn geometry and passage layout from above.',{instrumented:true});
 await page.evaluate(()=>window.bounverse.setReconstructionMode('splat'));await shot('17-hamlin-washburn-above-native','Same aerial reconstruction view, untrimmed native SPZ.',{instrumented:true});
 await pose({x:15,z:85,y:1080,heading:0,pitch:-Math.PI/2,held:true,aerial:true,mode:'mesh'});await page.waitForTimeout(3000);await shot('18-entire-campus-above','Full terrain extent and entire campus from above; 244 streamed items forced resident only for coverage.',{instrumented:true});
 await pose({x:15,z:460,y:430,heading:0,pitch:-1.0,held:true,aerial:true,mode:'mesh'});await shot('19-campus-oblique-above','Oblique overview of campus relief and building height relationships.',{instrumented:true});
 console.log('STAGE artifact coverage');
 await pose({x:550,z:400,heading:headingTo(550,400,200,80),mode:'mesh'});await page.waitForTimeout(700);await page.evaluate(()=>window.bounverse.holdComparison(true));await shot('20-water-coastline-ground','Sea/coastline ground inspection, no swimming mechanics assumed.');
 report.waterInspection=await state();
 await pose({x:142.69,z:111.6,heading:0,mode:'splat'});await page.waitForTimeout(600);await page.evaluate(()=>window.bounverse.holdComparison(true));await shot('21-unrealistic-native-outside-capture','Default approach outside the best capture corridor: large splat artifacts and transition quality.');
 await page.evaluate(()=>window.bounverse.setReconstructionMode('mesh'));await shot('22-unrealistic-procedural-reference','Same spawn view in mesh mode: baseline flat architecture/materials.');
 report.resources=await page.evaluate(()=>({navigation:performance.getEntriesByType('navigation').map(n=>({domContentLoaded:n.domContentLoadedEventEnd,load:n.loadEventEnd,transferSize:n.transferSize})),resources:performance.getEntriesByType('resource').map(r=>({url:r.name,duration:r.duration,transferSize:r.transferSize,decodedBodySize:r.decodedBodySize}))}));
 const after=await hashes();await fs.writeFile(path.join(out,'source_hashes_after.json'),JSON.stringify(after,null,2));const changed=Object.keys({...baseline,...after}).filter(k=>baseline[k]!==after[k]);report.sourceIntegrity={pass:changed.length===0,files:Object.keys(baseline).length,changed};report.finishedAt=new Date().toISOString();await save();console.log('AUDIT COMPLETE',JSON.stringify({tests:report.tests.length,captures:report.captures.length,integrity:report.sourceIntegrity}));
}catch(error){report.fatal=error.stack;await save();throw error;}finally{await browser.close();}
