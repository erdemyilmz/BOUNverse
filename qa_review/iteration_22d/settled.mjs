import {chromium} from '../../frontend/node_modules/@playwright/test/index.mjs';
import {serve} from '../../frontend/deploy/static.mjs';
import fs from 'node:fs';
import assert from 'node:assert/strict';
const phase=process.argv[2],dir=import.meta.dirname+'/'+phase;
fs.mkdirSync(dir,{recursive:true});
const local=phase.startsWith('local'),remote=/^(live|before)/.test(phase);
const host=remote?null:await serve(local?'qa_review/iteration_22d/private-dist':'frontend/site-root');
const browser=await chromium.launch({executablePath:process.env.BOUNVERSE_CHROMIUM,args:['--enable-unsafe-swiftshader']});
const page=await browser.newPage({viewport:{width:1280,height:800}});
const cdp=await page.context().newCDPSession(page);
const bad=[],requests=[];
page.on('pageerror',e=>console.log('error',e.message));
page.on('response',r=>{requests.push([r.status(),r.url()]);if(r.status()>=400){bad.push(r.url());console.log(r.status(),r.url())}});
page.on('requestfailed',r=>{bad.push(r.url());console.log('failed',r.url(),r.failure())});
page.on('console',m=>{if(m.type()==='error')console.log(m.text().slice(0,140))});
const state=()=>page.evaluate(()=>window.bounverse?.getState());
const save=(name,obj)=>fs.writeFileSync(dir+'/'+name+'.json',JSON.stringify(obj,null,2));
async function wait(){
 for(let i=0;i<180;i++){
  await page.waitForTimeout(2500);
  const s=await state();if(!s)continue;
  save('current',s);save('requests',requests);
  console.log(s.transition.stage,s.transition.detail,s.transition.error);
  if(!s.transition.busy)return s;
 }
 throw Error('timeout')
}
async function pose(x,y,z,pitch,yaw){
 const src=await page.evaluate(()=>window.bounverse.getState.toString());
 const [,body]=src.match(/position:\{\.\.\.(\w+)\.translation/);
 const [,world,cur]=src.match(/inside:(\w+)\.infrastructure\.allows\((\w+)\.x/);
 const [,cam,p,h]=src.match(/camera:\{position:(\w+)\.position\.toArray\(\),rotation:\[(\w+),(\w+),/);
 const {result}=await cdp.send('Runtime.evaluate',{expression:'window.bounverse.holdComparison'});
 const {breakpointId}=await cdp.send('Debugger.setBreakpointOnFunctionCall',{objectId:result.objectId});
 const pending=new Promise(resolve=>cdp.once('Debugger.paused',resolve));
 const trigger=page.evaluate(()=>window.bounverse.holdComparison(true));
 const event=await pending;
 try{
 const expr=cur+'.set('+x+','+(y??world+'.sampleWalkableHeight('+x+','+z+')+.9')+','+z+');'+body+'.setTranslation('+cur+',true);'+body+'.setNextKinematicTranslation('+cur+');'+p+'='+pitch+';'+h+'='+yaw+';'+cam+'.fov=62;'+cam+'.updateProjectionMatrix()';
 const r=await cdp.send('Debugger.evaluateOnCallFrame',{callFrameId:event.callFrames[0].callFrameId,expression:expr});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception.description);
 }finally{await cdp.send('Debugger.removeBreakpoint',{breakpointId});await cdp.send('Debugger.resume');}
 await trigger;
}
try{
 await page.goto(host?.url??'https://bounverse.github.io/',{waitUntil:'domcontentloaded',timeout:90000});
 let s=await wait();save('boot',s);
 assert.equal(s.transition.committed.mode,phase==='before'?'architectural':'production');
 if(s.transition.committed.quality!=='medium'){
 await page.selectOption('#quality','medium',{force:true,timeout:3000}).catch(()=>page.evaluate(()=>{let q=document.querySelector('#quality');q.value='medium';q.dispatchEvent(new Event('change'))}));
 await wait();
 }
 await page.click('#explore',{timeout:90000});
 await cdp.send('Debugger.enable');
 const more=true;
 for(const [name,...xyz] of [['anderson',115,null,57,.10,1.45],['garden',88,null,54,.16,1.45],['hamlin',153,null,76,.19,-2.12],['washburn',176,null,76,.19,-1.12],['passage',163.75,null,66.06,.22,-2.26],['strait',360,-18,87,-.155,-1.57],['bake',163.75,null,66.06,.22,-2.26]]){
 await pose(...xyz);
 if(name==='bake'){
 await page.waitForTimeout(7000);
 await page.waitForFunction(()=>!window.bounverse.getState().environment.production.buildings.some(b=>b.loading),null,{timeout:180000});
 await page.evaluate(()=>window.bounverse.setVisualMode('production-baked'));
 await wait();
 }
 await page.waitForTimeout(7000);
 for(let i=0;i<130;i++){
 s=await state();const p=s.environment.production;
 if(i%10===0)console.log(name,i,p?.batching.court,p?.loading.inFlight,p?.loading.queued);
 if(!p||p.batching.court==='ready'&&p.atmosphere.geographic&&!p.buildings.some(b=>b.loading)&&!p.landscape.meshes.some(m=>m.pending)&&!p.loading.inFlight&&!p.loading.queued)break;
 await page.waitForTimeout(2000);
 }
 await page.waitForTimeout(1500);
 s=await state();assert.equal(s.environment.production.batching.court,'ready');assert(!s.environment.production.buildings.some(b=>b.loading||b.error));save(name,s);save('requests',requests);
 console.log(name,s.camera,s.transition.committed,s.environment.production?.loading?.compressionFallbacks);
 await page.screenshot({path:dir+'/'+name+'.png',timeout:60000});
 }
 if(more){
 const b=(await state()).environment.production.lightmaps;
 console.log(b);assert(b.enabled&&b.applied>0&&!b.error);
 }
 assert.deepEqual(bad,[]);
}finally{save('requests',requests);await browser.close();host?.server.close()}
