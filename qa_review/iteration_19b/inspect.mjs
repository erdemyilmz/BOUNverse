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
 for(const [name,p,look,heading] of [['stair-entry',{x:190,z:71},-.46,-2.31],['stair-return',{x:201,z:81},-.22,.86],...old.poses.filter(x=>['grass','tree-backlit','tree-sun-front','quad-5','stairs','cafe','passage-0'].includes(x[0]))]){
 await pose(p,heading);await inspect('pitch='+look+';return true;');
 if(name==='stair-entry'){
 report.stair=await inspect(`const P=world.production,root=P.groundEntry.root,mask=P.coverage.image,base=[],stair=[];
 world.group.traverse(o=>{if(o.isMesh&&o.material.name==='environment-grass')base.push(o)});
 root.traverse(o=>{if(o.isMesh&&o.name.includes('162852684'))stair.push(o)});
 const ray=new T.Raycaster(),samples=[];
 for(let i=0;i<=60;i++)for(const offset of [-.8,0,.8]){
 const x=186.727+13.638*i/60-.65*offset,z=68.592+11.671*i/60+.76*offset;
 ray.set(new T.Vector3(x,100,z),new T.Vector3(0,-1,0));
 const hit=list=>ray.intersectObjects(list,false)[0]?.point.y;
 samples.push({x,z,terrain:hit(base),stair:hit(stair),ground:hit([ ...root.children.flatMap(o=>o.isMesh?[o]:o.children) ]),support:world.sampleWalkableHeight(x,z),mask:mask.data[Math.floor(z/180*mask.height)*mask.width+Math.floor((x-20)/240*mask.width)]});
 }
 return {samples,stairs:stair.map(o=>o.name),terrain:base.map(o=>[o.name,P.masks.has(o)]),validation:P.supportValidation};`);
 console.log('stair',report.stair.stairs,report.stair.terrain);
 }
 await capture(name);
 }
 report.pass=!report.errors.length&&!report.consoleErrors.length&&!report.failures.length;await save();
}finally{await browser.close()}
