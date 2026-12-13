// In-game floor heights for prop placement: casts physics rays straight down at the points in a JSON list
// ([[x,z],...]) and writes [[x,z,y|null],...]. Usage: node pipeline/guney/qa/probe.mjs in.json out.json
import {chromium} from '../../../frontend/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises'; import path from 'node:path';
const [inp,outp]=process.argv.slice(2);const pts=JSON.parse(await fs.readFile(inp,'utf8'));
const browser=await chromium.launch({executablePath:path.resolve('qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'),headless:true,args:['--enable-unsafe-swiftshader','--use-angle=d3d11']});
const page=await browser.newPage({viewport:{width:800,height:450}});const cdp=await page.context().newCDPSession(page),scripts=[];
cdp.on('Debugger.scriptParsed',s=>scripts.push(s));await cdp.send('Debugger.enable');
async function inspect(body){const main=scripts.filter(s=>/\/src\/main\.ts(?:\?|$)/.test(s.url)).at(-1);const {scriptSource}=await cdp.send('Debugger.getScriptSource',{scriptId:main.scriptId});const line=scriptSource.split('\n').findIndex(l=>l.includes('function frame(now)'))+1;const pending=new Promise(r=>cdp.once('Debugger.paused',r));const bp=await cdp.send('Debugger.setBreakpoint',{location:{scriptId:main.scriptId,lineNumber:line}});const ev=await pending;try{const r=await cdp.send('Debugger.evaluateOnCallFrame',{callFrameId:ev.callFrames[0].callFrameId,expression:`(()=>{${body}})()`,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description);return r.result.value;}finally{await cdp.send('Debugger.removeBreakpoint',{breakpointId:bp.breakpointId});await cdp.send('Debugger.resume');}}
await page.goto('http://127.0.0.1:5173/',{waitUntil:'domcontentloaded'});
await page.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:180000});
await page.click('#explore').catch(()=>{});
await inspect(`keys.clear();horizontal.set(0,0,0);velocityY=0;comparisonHeld=true;current.set(140,-17,65);previous.copy(current);body.setTranslation({x:140,y:-17,z:65},true);for(const item of world.streamed)item.persistent=true;return true;`);
await page.waitForTimeout(15000);
const res=await inspect(`const P=${JSON.stringify(pts)};return P.map(([x,z])=>{const h=physics.castRay(new R.Ray({x,y:20,z},{x:0,y:-1,z:0}),80,true,undefined,undefined,undefined,body);return [x,z,h?20-h.timeOfImpact:null];});`);
await fs.writeFile(outp,JSON.stringify(res));console.log('probed',res.length,'nulls',res.filter(r=>r[2]===null).length);
await browser.close();
