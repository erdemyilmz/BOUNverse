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
 await page.goto('http://127.0.0.1:5173/?production=1&dev=1');
 await page.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:120000});await page.click('#explore');
 await page.waitForFunction(()=>{const p=window.bounverse.getState().environment.production;if(p.error||p.ground.error)throw Error(JSON.stringify([p.error,p.ground.error,p.ground.supportValidation?.perMesh,p.ground.supportValidation?.outliers.slice(0,3)]));return p.ground.ready&&p.base.vegetation.meadow.native.state==='ready'&&!p.loading.preparation.pending},null,{timeout:180000});
 report.ready=await page.evaluate(()=>performance.now());
 await page.addStyleTag({content:'#app>*:not(#world){visibility:hidden!important}'});
 await page.waitForTimeout(2500);
 const floors=await inspect(`const I=world.infrastructure;return I.records.filter(r=>r.kind==='walkable'||r.kind==='staircase').map(r=>({id:r.id,v:Array.from(r.collider.vertices()),i:Array.from(r.collider.indices())}))`);
 await fs.writeFile(path.join(output,'floors.json'),JSON.stringify(floors));
 const grid=await inspect(`const I=world.infrastructure,out=[];for(let x=160;x<=205;x+=.5)for(let z=55;z<=84;z+=.5)out.push([x,z,I.sampler.height(x,z),I.supportHeight(x,z),world.sampleWalkableHeight(x,z),I.coverage(x,z)?.id]);return out`);
 await fs.writeFile(path.join(output,'grid.json'),JSON.stringify(grid));
 for(const [name,x,z,yaw,pitch,fov=62] of [['hall',96,55,1.404,.18],['portrait',96,55,1.404,.18,62],['owner',96,55,1.386,.165,68],['day',95,55,1.386,.30,56],['night',96,55,1.386,.165,68],['path',99,53.6,1.41,.155],['lit',82,42,1.68,.26],['north',82,42,1.68,.26],['south',75,63,1.24,.24],['stone',64,40,1.65,.55],['square',163.75,66.06,-1.416,.04],['west',178,64.6,-1.59,.02],['edge',190,71,-2.31,-.46],['foot',201,81,.86,-.22],['terrace',210,93,-1.9,.05],['cafe',204.5,86.335,-2.258,.24],['bench',166,60,-.6,-.23],['baked',178,64.6,-1.59,.02]]){
 if(name==='baked'){await page.evaluate(()=>window.bounverse.setVisualMode('production-baked'));await page.waitForTimeout(5000);}
 await page.setViewportSize(['portrait','night','owner'].includes(name)?{width:1080,height:1438}:name==='day'?{width:1080,height:1094}:{width:1600,height:900});
 if(name==='night'||name==='north')await page.evaluate(m=>window.bounverse.setVisualMode(m),name==='night'?'production-night':'production');
 await pose({x,z},yaw);await inspect('pitch='+pitch+';camera.fov='+fov+';camera.updateProjectionMatrix();return true;');
 await page.waitForTimeout(900);await capture(name);
 }
} finally {await save();await browser.close()}
