import {chromium} from '../../frontend/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises';import path from 'node:path';
const root=path.resolve('qa_review/iteration_21b'),phase=process.argv[2],output=path.join(root,phase);await fs.mkdir(output,{recursive:true});
const headings=JSON.parse(await fs.readFile(path.resolve('qa_review/iteration_10/inputs/final_publication/viewing_regions.json'))).observed_headings;
const report={started:new Date().toISOString(),dataset:'Actual current local campus publication; source hashes saved separately. QHD playable application.',captures:[],walks:[],errors:[],failures:[]};
const browser=await chromium.launch({executablePath:path.resolve('qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'),headless:true,args:['--enable-unsafe-swiftshader','--enable-precise-memory-info']});
const context=await browser.newContext({viewport:{width:1600,height:900},}),page=await context.newPage(),cdp=await context.newCDPSession(page),scripts=[];cdp.on('Debugger.scriptParsed',s=>scripts.push(s));await cdp.send('Debugger.enable');
report.consoleErrors=[];page.on('console',m=>{if(m.type()==='error')report.consoleErrors.push(m.text());});page.on('pageerror',e=>report.errors.push(e.message));page.on('response',r=>{if(r.status()>=400)report.failures.push({url:r.url(),status:r.status()});});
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
report.hardscape=await inspect(`const list=[]; for(const root of world.production.roots)if(root.userData.assetId==='guney-hardscape')root.traverse(o=>{if(o.isMesh)list.push([o.name,o.material.name,o.visible])});return list`);
 for(const level of ['lod0','lod1']){
 const {url}=JSON.parse(await fs.readFile('frontend/public/campus/production/manifest.json')).ground.step21_candidate.candidate_lods[level];
 const raw=await fs.readFile('frontend/public/campus/'+url);
 const descriptor={url,bytes:raw.length,sha256:(await import('node:crypto')).createHash('sha256').update(raw).digest('hex')};
 await inspect(`window.probe21=null;const p=world.production, file=${JSON.stringify(descriptor)};
 p.store.load(file).then(root=>{
 const result={file,checked:0,over:0,rows:[]},v=[];
 root.traverse(o=>{
 if(!o.isMesh||!/^ground_/.test(o.name)||o.name.includes('curb')||o.name.endsWith('_detail'))return;
 const g=o.geometry,a=g.attributes.position;
 for(let i=0;i<(g.index?.count??a.count);i+=3){
 const tri=[0,1,2].map(k=>{const j=g.index?g.index.getX(i+k):i+k;return o.position.clone().fromBufferAttribute(a,j)});
 const [x,y,z]=tri,normal=y.clone().sub(x).cross(z.clone().sub(x)).normalize();
 if(normal.y<=.35)continue;
 const mid=x.clone().add(y).add(z).divideScalar(3);
 for(const a of tri){
 const b=a.clone().lerp(mid,.001),h=p.ground(b.x,b.z),delta=a.y-h-.015;
 result.checked++;v.push(Math.abs(delta));
 if(Math.abs(delta)>.02){
 result.over++;result.rows.push([o.name,a.x,a.y,a.z,b.x,b.z,h,delta,world.infrastructure.coverage(b.x,b.z)?.id??null,p.ground(a.x,a.z),world.sampleWalkableHeight(b.x,b.z)]);
 }
 }
 }
 });
 v.sort((a,b)=>a-b);result.max=v.at(-1);result.p99=v[Math.floor(.99*v.length)];window.probe21=result;
 }).catch(e=>window.probe21={error:String(e)});return true`);
 await page.waitForFunction(()=>window.probe21,null,{timeout:90000});
 report[level]=await page.evaluate(()=>window.probe21);
 }
 report.pass=!!report.lod0.checked&&!!report.lod1.checked;
}finally{await save();await browser.close()}
