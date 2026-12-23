import {chromium} from '../../frontend/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises';import path from 'node:path';
const hold24=await fs.readFile('qa_review/iteration_24_5/PAUSE_QA','utf8').catch(()=>'');if(hold24&&!hold24.startsWith('RESUMED')){console.log('QA paused before recording');process.exit(77);}
const video=!!process.env.BOUNVERSE_VIDEO;
const root=path.resolve('qa_review/iteration_24_5/'+(process.env.BOUNVERSE_PHASE||'after')),output=path.join(root,process.env.BOUNVERSE_VIDEO?'walking-recorded':'walking-interactive');await fs.mkdir(output,{recursive:true});
const original=JSON.parse(await fs.readFile(path.resolve('qa_review/iteration_10/inputs/final_publication/viewing_regions.json'))).observed_headings;
const approach=process.env.ROUTE==='hall';
const headings=approach?[[110,56],[104,54.5],[98,53.5],[94,51],[90,48],[85,44],[80.573,41.652],[77.68,41.26],[74.787,40.868],[71.894,40.476],[69,40.084],[66.108,39.692],[63.215,39.301],[60.32,38.909]].map(([x,z])=>({x,z})):process.env.SHORT?original.slice(84):original;
const report={started:new Date().toISOString(),dataset:'Actual local production campus. High QHD, daylight, no campus fixtures; existing continuous route in both directions.',captures:[],walks:[],errors:[],failures:[]};
const browser=await chromium.launch({executablePath:path.resolve('qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'),headless:true,args:['--enable-unsafe-swiftshader','--enable-precise-memory-info',...(process.env.UNCAPPED?['--disable-frame-rate-limit','--disable-gpu-vsync']:[])]});
const context=await browser.newContext({viewport:{width:2560,height:1440},}),page=await context.newPage(),cdp=await context.newCDPSession(page),scripts=[];cdp.on('Debugger.scriptParsed',s=>scripts.push(s));await cdp.send('Debugger.enable');
report.consoleErrors=[];page.on('console',m=>{if(m.type()==='error')report.consoleErrors.push(m.text());});page.on('pageerror',e=>report.errors.push(e.message));page.on('response',r=>{if(r.status()>=400)report.failures.push({url:r.url(),status:r.status()});});
const deadline=(p,ms=20000,label='browser RPC')=>{let timer;return Promise.race([p,new Promise((_,reject)=>timer=setTimeout(()=>reject(Error('Timeout: '+label)),ms))]).finally(()=>clearTimeout(timer));};
const state=()=>deadline(page.evaluate(()=>({...window.bounverse.getState(),qaTime:performance.now(),heap:performance.memory.usedJSHeapSize})),20000,'game state'),save=()=>fs.writeFile(path.join(root,process.env.BOUNVERSE_VIDEO?'walking-recorded.json':'walking-interactive.json'),JSON.stringify(report,null,2));
const raw=path.join(output,'raw-frames');await fs.mkdir(raw,{recursive:true});const media=[],writes=new Set(),captureErrors=[];let lastFrame=-Infinity,sequence=0,recording=false;
cdp.on('Page.screencastFrame',event=>{void cdp.send('Page.screencastFrameAck',{sessionId:event.sessionId}).catch(()=>{});const t=event.metadata.timestamp??Date.now()/1000;if(!recording||t-lastFrame<1/15||writes.size>=4)return;lastFrame=t;const file='frame-'+String(++sequence).padStart(6,'0')+'.jpg',write=fs.writeFile(path.join(raw,file),Buffer.from(event.data,'base64')).catch(e=>captureErrors.push(String(e))).finally(()=>writes.delete(write));writes.add(write);media.push({file,t});});
const watchdog=setTimeout(()=>{void fs.writeFile(path.join(output,'watchdog.json'),JSON.stringify({timeout:true,frames:media.length,lastFrame:media.at(-1)})).finally(()=>process.exit(124));},540000);watchdog.unref();
async function inspect(body){const main=scripts.filter(s=>/\/src\/main\.ts(?:\?|$)/.test(s.url)).at(-1),{scriptSource}=await cdp.send('Debugger.getScriptSource',{scriptId:main.scriptId});const line=scriptSource.split('\n').findIndex(l=>l.includes('function frame(now)'))+1,pending=new Promise(resolve=>cdp.once('Debugger.paused',resolve)),bp=await cdp.send('Debugger.setBreakpoint',{location:{scriptId:main.scriptId,lineNumber:line}}),event=await deadline(pending,20000,'debugger pause');try{const r=await cdp.send('Debugger.evaluateOnCallFrame',{callFrameId:event.callFrames[0].callFrameId,expression:`(()=>{${body}})()`,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description);return r.result.value;}finally{await cdp.send('Debugger.removeBreakpoint',{breakpointId:bp.breakpointId});await cdp.send('Debugger.resume');}}
async function pose(p,yaw=-p.yaw_deg*Math.PI/180,held=true){return inspect(`keys.clear();horizontal.set(0,0,0);velocityY=0;accumulator=0;comparisonHeld=${held};const g=world.sampleWalkableHeight(${p.x},${p.z});if(g===undefined)throw Error('no physical ground');current.set(${p.x},g+.9,${p.z});previous.copy(current);body.setTranslation(current,true);body.setNextKinematicTranslation(current);yaw=${yaw};pitch=${approach?.21:-.055};camera.fov=62;camera.updateProjectionMatrix();return {ground:g};`);}
async function capture(name){const collecting=await page.evaluate(()=>{const old=window.qaCollect;window.qaCollect=false;return old;});await page.evaluate(()=>window.bounverse.resetPerformance());await page.waitForTimeout(700);const s=await state();await page.screenshot({path:path.join(output,name+'.png')});report.captures.push({name,state:s});await save();console.log('CAPTURE',name,Math.round(s.performance.fps),s.reconstruction.preview?.groundGap);await page.evaluate(v=>{window.qaCollect=v;window.qaSkipNext=true;},collecting);}
let mouseX=1280;
async function rotate(delta){mouseX-=delta/.002;await page.mouse.move(mouseX,720);await page.waitForTimeout(900);}
async function walk(reverse,setup=true){const points=reverse?[...headings].reverse():headings;if(setup)await pose(points[0],Math.atan2(-(points[1].x-points[0].x),-(points[1].z-points[0].z)),false);await page.waitForTimeout(1500);const sampleStart=await page.evaluate(()=>performance.now());const samples=[],start=Date.now();let i=1,best=Infinity,last=Date.now(),stalled=false,printed=-1;while(Date.now()-start<180000){const s=await state();const coverage=samples.length%8===0?await page.evaluate(()=>window.bounverse.samplePhotographicCoverage()):undefined;samples.push({t:s.qaTime,heap:s.heap,coverage,elapsed:Date.now()-start,audio:s.audio,position:s.position,grounded:s.grounded,colliders:s.colliders,inside:s.navigation.inside,preview:s.reconstruction.preview,visible:s.reconstruction.splatVisible,fps:s.performance.fps});if(i%15===0&&printed!==i){printed=i;console.log('PROGRESS',reverse,i,s.position.x.toFixed(2),s.position.z.toFixed(2));}const t=points[i],d=Math.hypot(t.x-s.position.x,t.z-s.position.z);if(d<(i===points.length-1?.68:.85)){if(!reverse&&(approach?[2,10]:(process.env.SHORT?[12,24,40]:[28,95,108])).includes(i)){await page.keyboard.up('KeyW');const lateralOrigin=(await state()).position;if(i===28){await page.keyboard.down('KeyD');await page.waitForTimeout(2200);await page.keyboard.up('KeyD');await capture('lawn-lateral');}if(i===108){const origin=(await state()).position;await page.keyboard.down('KeyD');await page.waitForTimeout(1000);await page.keyboard.up('KeyD');await capture('wall-lateral-approach');const p=(await state()).position;if(Math.hypot(p.x-origin.x,p.z-origin.z)>.55){await page.keyboard.down('KeyA');for(let tick=0;tick<20;tick++){await page.waitForTimeout(100);const s=(await state()).position;if(Math.hypot(s.x-origin.x,s.z-origin.z)<.55)break;}await page.keyboard.up('KeyA');}}else {
 const initial=(await state()).camera.rotation[1],start=Date.now();
 for(let turn=0;turn<144;turn++){mouseX-=Math.PI/72/.002;await page.mouse.move(mouseX,720);await page.waitForTimeout(57);}
 const final=(await state()).camera.rotation[1];
 (report.rotations??=[]).push({i,initial,final,start,end:Date.now()});
 };await capture('rotation-360-'+i);if(i===28){const p=(await state()).position;if(Math.hypot(p.x-lateralOrigin.x,p.z-lateralOrigin.z)>.55){await page.keyboard.down('KeyA');for(let tick=0;tick<35;tick++){await page.waitForTimeout(100);const p=(await state()).position;if(Math.hypot(p.x-lateralOrigin.x,p.z-lateralOrigin.z)<.55)break;}await page.keyboard.up('KeyA');}}}if(i===points.length-1)break;i++;best=Infinity;last=Date.now();continue;}if(d<best-.07){best=d;last=Date.now();}if(Date.now()-last>12000){stalled=true;break;}const desired=Math.atan2(-(t.x-s.position.x),-(t.z-s.position.z)),delta=Math.atan2(Math.sin(desired-s.camera.rotation[1]),Math.cos(desired-s.camera.rotation[1]));if(Math.abs(delta)>.27)await page.keyboard.up('KeyW');else await page.keyboard.down('KeyW');mouseX-=Math.max(-.6,Math.min(.6,delta))/.002;await page.mouse.move(mouseX,720);await page.waitForTimeout(120);}await page.keyboard.up('KeyW');const sampleEnd=await page.evaluate(()=>performance.now()),frames=await page.evaluate(([a,b])=>window.qaFrames.filter(f=>f.t>=a&&f.t<=b).map(f=>f.dt),[sampleStart,sampleEnd]);const end=await state(),distance=Math.hypot(end.position.x-points.at(-1).x,end.position.z-points.at(-1).z);let contacts;if(stalled)contacts=await inspect(`const a=[];for(let i=0;i<controller.numComputedCollisions();i++){const h=controller.computedCollision(i);a.push({normal:h.normal1,point:h.witness1,asset:world.streamed.find(s=>s.colliders.some(c=>c.handle===h.collider?.handle))?.root.userData.assetId});}return a;`);report.walks.push({memory:await inspect("return {...renderer.info.memory,programs:renderer.info.programs.length}"),sampleStart,sampleEnd,reverse,stalled,distance,waypoints:i,total:points.length,pass:distance<1.1&&!stalled,contacts,samples,frames});await capture('continuous-'+(reverse?'reverse':'forward')+'-end');console.log('WALK',reverse,distance,stalled);await save();}


function sweptDistance(t,a,b){if(!a)return Infinity;const dx=b.x-a.x,dz=b.z-a.z,u=Math.max(0,Math.min(1,((t[0]-a.x)*dx+(t[1]-a.z)*dz)/(dx*dx+dz*dz||1)));return Math.hypot(a.x+u*dx-t[0],a.z+u*dz-t[1]);}
async function courtVisit(){const points=[[214.58,90.67],[215.94,89.20],[217.30,87.73],[226.8,77.5],[217.30,87.73],[215.94,89.20],[214.58,90.67],[218.69,98.64]],samples=[],start=Date.now();let previousSample;let i=0,best=Infinity,last=Date.now(),stalled=false;while(Date.now()-start<45000){const s=await state(),t=points[i],d=Math.hypot(s.position.x-t[0],s.position.z-t[1]);samples.push({elapsed:Date.now()-start,audio:s.audio,position:s.position,grounded:s.grounded,inside:s.navigation.inside,photo:s.reconstruction.splatVisible});const crossed=sweptDistance(t,previousSample,s.position)<.5;previousSample=s.position;if(d<.55||crossed){await page.keyboard.up('KeyW');if(i===3&&!report.courtCentre){await capture('basketball-court-centre');report.courtCentre=await state();}if(i===points.length-1)break;i++;best=Infinity;last=Date.now();continue;}if(d<best-.06){best=d;last=Date.now();}if(Date.now()-last>4000){stalled=true;break;}const yaw=Math.atan2(-(t[0]-s.position.x),-(t[1]-s.position.z)),delta=Math.atan2(Math.sin(yaw-s.camera.rotation[1]),Math.cos(yaw-s.camera.rotation[1]));if(Math.abs(delta)>.2)await page.keyboard.up('KeyW');else await page.keyboard.down('KeyW');mouseX-=Math.max(-.5,Math.min(.5,delta))/.002;await page.mouse.move(mouseX,720);await page.waitForTimeout(120);}await page.keyboard.up('KeyW');report.courtVisit={pass:!stalled&&i===points.length-1,stalled,waypointsReached:i,points,samples};await capture('court-visit-return');await save();console.log('COURT',!stalled,i);}
try{
 await page.goto((process.env.BOUNVERSE_URL||'http://127.0.0.1:5173')+'/?production=1&dev=1'+(process.env.LEGACY?'&legacyEnvironment23=1':'')+(process.env.LEGACY245?'&legacyPerformance245=1&legacyNight245=1':''));await page.waitForFunction(()=>window.bounverse?.getState().grounded&&window.bounverse.getState().environment.vegetation.ready,null,{timeout:120000});await page.waitForFunction(()=>!window.bounverse.getState().transition.busy,null,{timeout:150000});await page.click('#explore');await page.waitForFunction(()=>{const p=window.bounverse.getState().environment.production,n=p.base.vegetation.meadow?.native;return p.manifestReady&&(!n||['ready','error','unpublished'].includes(n.state));},null,{timeout:180000});await page.evaluate(()=>{window.bounverse.setVisualMode('production');const q=document.getElementById('quality');q.value='high';q.dispatchEvent(new Event('change'));});await page.waitForFunction(()=>!window.bounverse.getState().transition.busy&&window.bounverse.getState().environment.production.base.vegetation.grassReady&&window.bounverse.getState().environment.production.ground.ready&&window.bounverse.getState().environment.production.buildings.every(m=>m.loaded),null,{timeout:120000});await page.waitForFunction(()=>{const p=window.bounverse.getState().environment.production;return p.loading.inFlight===0&&p.loading.queued===0&&p.loading.preparation.pending===0&&p.library.assets.every(a=>a.loading.length===0);},null,{timeout:180000});await page.waitForTimeout(6000);await page.mouse.move(mouseX,720);
 await page.evaluate(()=>{window.qaFrames=[];window.qaCollect=false;let last;function tick(t){if(window.qaCollect&&last!==undefined&&!window.qaSkipNext)window.qaFrames.push({t,dt:t-last});window.qaSkipNext=false;last=t;requestAnimationFrame(tick);}requestAnimationFrame(tick);});
 await page.waitForFunction(()=>{const a=window.bounverse.getState().environment.production.atmosphere;if(a.scenery23?.error)throw Error(a.scenery23.error);return a.geographic&&(new URL(location.href).searchParams.has('legacyEnvironment23')||a.scenery23?.committed)},null,{timeout:240000});
 if(!process.env.LEGACY&&!process.env.PRE24)await page.waitForFunction(()=>{const e=window.bounverse.getState().environment.production.atmosphere.environment24;if(e?.errors.length)throw Error(JSON.stringify(e.errors));return e?.ready;},null,{timeout:480000});
 if(process.env.ATMOSPHERE)await page.evaluate(m=>window.bounverse.setVisualMode(m),process.env.ATMOSPHERE);
 report.ready=await page.evaluate(()=>performance.now());
 if(video){
  report.volume=[];
  for(const values of [[0,55],[45,0],[45,55]]){
    await page.evaluate(values=>['ambience','footsteps'].forEach((id,i)=>{const e=document.getElementById(id);e.value=values[i];e.dispatchEvent(new Event('input'))}),values);
    await page.waitForTimeout(480);
    report.volume.push(await inspect('return [campusAudio.ambience.gain.value,campusAudio.feet.gain.value]'));
  }
  await pose(headings[0],Math.atan2(headings[0].x-headings[1].x,headings[0].z-headings[1].z),false);
  await page.waitForTimeout(1300);
  await inspect(`const dst=campusAudio.ctx.createMediaStreamDestination();campusAudio.master.connect(dst);
   window.routeAudio=new MediaRecorder(dst.stream,{mimeType:'audio/webm;codecs=opus'});
   window.blobs=[];window.routeAudio.ondataavailable=e=>window.blobs.push(e.data);return true;`);
  await cdp.send('Page.startScreencast',{format:'jpeg',quality:78,maxWidth:2560,maxHeight:1440,everyNthFrame:2});
  report.audioStart=await page.evaluate(()=>{window.routeAudio.start(1000);return Date.now()/1000});
  recording=true;
 }
 await page.evaluate(()=>window.qaCollect=true);
 await walk(false,!video);
 await page.evaluate(()=>window.qaCollect=false);
 if(!approach)await courtVisit();
 const beforeSea=(await state()).camera.rotation[1];await rotate(Math.atan2(Math.sin(-1.6-beforeSea),Math.cos(-1.6-beforeSea)));await page.waitForTimeout(6000);await capture('bosphorus-pedestrian');await rotate(Math.PI/2);await rotate(Math.PI/2);
 await page.evaluate(()=>{window.qaFrames=[];window.qaCollect=true;});
 await walk(true,false);
 await page.evaluate(()=>window.qaCollect=false);
 report.audio=(await state()).audio;
 if(video){
   recording=false;
   const audio=await page.evaluate(()=>new Promise(resolve=>{
     window.routeAudio.onstop=()=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.readAsDataURL(new Blob(window.blobs))};
     window.routeAudio.stop();
   }));
   await fs.writeFile(path.join(output,'mix.webm'),Buffer.from(audio,'base64'));
 }
 report.finished=new Date().toISOString();report.recording=video;
 report.pass=report.walks.length===2&&report.walks.every(w=>w.pass&&w.samples.every(s=>s.inside))&&(approach||report.courtVisit?.pass)&&!report.errors.length&&!report.consoleErrors.length&&!report.failures.length;
 await save();if(!report.pass)throw Error('See route ledger');
}catch(e){report.fatal=e.stack;throw e;}
finally{
 recording=false;
 if(video){
  await cdp.send('Page.stopScreencast').catch(e=>captureErrors.push(String(e)));
  await Promise.allSettled([...writes]);report.media={frames:media.length,errors:captureErrors};
  await fs.writeFile(path.join(output,'media-frames.json'),JSON.stringify(media));
 }
 await save();await browser.close();clearTimeout(watchdog);
}


