import {chromium} from '../../frontend/node_modules/@playwright/test/index.mjs';
import * as T from '../../frontend/node_modules/three/build/three.module.js';
import fs from 'node:fs';
const job=JSON.parse(fs.readFileSync('data/atlas_refined/render_jobs/job_base.json'));
const building=job.setup.extraMeshes.find(e=>e.url.includes('BSC-018_'));
const q=new T.Quaternion().setFromEuler(new T.Euler(.26633766,-1.58686378,0,'YXZ'));
const f=360/Math.tan(64.90671419*Math.PI/360);
const camera={position:[178.078,-12.407,64.591],quaternion:q.toArray(),fx:f,fy:f,cx:640,cy:360};
const browser=await chromium.launch({executablePath:process.cwd()+'/qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe',headless:true});
try{for(const version of ['v18','v20']){
 const p=await browser.newPage();p.on('pageerror',e=>console.log(String(e)));p.on('response',r=>{if(r.status()>=400)console.log(r.status(),r.url())});
 await p.goto('http://127.0.0.1:5173/campus/atlas_pilot/render.html');
 await p.waitForFunction(()=>window.ready);
 const b=structuredClone(building);b.lightmap.url=b.lightmap.url.replace('/v18/','/'+version+'/');
 await p.evaluate(b=>window.setup({lighting:'production',meshes:false,extraMeshes:[b]}),b);
 const url=await p.evaluate(c=>window.renderCam(c),camera);
 fs.writeFileSync(import.meta.dirname+'/atlas-'+version+'.png',Buffer.from(url.split(',')[1],'base64'));
 console.log(version,b.url,b.lightmap.url);await p.close();
}}finally{await browser.close()}
