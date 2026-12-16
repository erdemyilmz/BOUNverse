// Read-only: loads the running app in headless Chromium and evaluates the app's own support functions.
// usage: node support_query.mjs <in.json|-> <out.json>   in = {points:[x,z,...]} ; with '-' exports connections/floors meta only
import {chromium} from '../../../frontend/node_modules/@playwright/test/index.mjs';import fs from 'node:fs/promises';import path from 'node:path';
const ROOT=path.resolve('../../..'),[inp,out]=process.argv.slice(2);
const browser=await chromium.launch({executablePath:path.join(ROOT,'qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'),headless:true,args:['--enable-unsafe-swiftshader']});
const page=await browser.newPage({viewport:{width:800,height:500}}),cdp=await page.context().newCDPSession(page),scripts=[];
cdp.on('Debugger.scriptParsed',s=>scripts.push(s));await cdp.send('Debugger.enable');
async function inspect(body){const main=scripts.filter(s=>/\/src\/main\.ts(?:\?|$)/.test(s.url)).at(-1),{scriptSource}=await cdp.send('Debugger.getScriptSource',{scriptId:main.scriptId}),line=scriptSource.split('\n').findIndex(l=>l.includes('function frame(now)'))+1,pending=new Promise(r=>cdp.once('Debugger.paused',r)),bp=await cdp.send('Debugger.setBreakpoint',{location:{scriptId:main.scriptId,lineNumber:line}}),ev=await pending;try{const r=await cdp.send('Debugger.evaluateOnCallFrame',{callFrameId:ev.callFrames[0].callFrameId,expression:`(()=>{${body}})()`,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description);return r.result.value;}finally{await cdp.send('Debugger.removeBreakpoint',{breakpointId:bp.breakpointId});await cdp.send('Debugger.resume');}}
try{
 await page.goto('http://127.0.0.1:5173/?v=18support');
 await page.waitForFunction(()=>window.bounverse?.getState()?.grounded,null,{timeout:180000});await page.waitForTimeout(1500);
 const res={};
 res.meta=await inspect(`const inf=world.infrastructure;return {floors:inf.floors.map(f=>({id:f.id,priority:f.priority,kind:f.kind,visible:f.visible,collidable:f.collidable,material:f.material})),connections:inf.activeConnections.map(c=>({id:c.id,kind:c.kind,points:c.points,width:c.width,assetId:c.assetId??null,landings:c.landings??null,priority:c.priority??null,enabled:c.enabled,collisionMode:c.collisionMode??null,visible:c.visible,sourcePathId:c.sourcePathId??null,material:c.material??null}))};`);
 if(inp!=='-'){const pts=JSON.parse(await fs.readFile(inp,'utf8')).points;const N=pts.length/2,H=[],C=[],Tt=[];
  for(let o=0;o<N;o+=40000){const chunk=JSON.stringify(pts.slice(o*2,Math.min(N,o+40000)*2));
   const r=await inspect(`const p=${chunk},inf=world.infrastructure,h=[],c=[],t=[];for(let i=0;i<p.length;i+=2){const v=inf.supportHeight(p[i],p[i+1]);h.push(v===undefined?null:v);const w=inf.samplerHeight(p[i],p[i+1]);t.push(w===undefined?null:w);const f=inf.coverage(p[i],p[i+1]);c.push(f?f.id:null);}return {h,c,t};`);
   H.push(...r.h);C.push(...r.c);Tt.push(...r.t);console.log('queried',Math.min(N,o+40000),'/',N);}
  res.heights=H;res.coverage=C;res.terrain=Tt;}
 await fs.writeFile(out,JSON.stringify(res));console.log('ok');
}finally{await browser.close();}
