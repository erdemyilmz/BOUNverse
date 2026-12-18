import {chromium} from '../../frontend/node_modules/@playwright/test/index.mjs';
import {serve} from '../../frontend/deploy/static.mjs';
import fs from 'node:fs';
import assert from 'node:assert/strict';
const host=await serve('frontend/site-root');
const browser=await chromium.launch({executablePath:process.env.BOUNVERSE_CHROMIUM,args:['--enable-unsafe-swiftshader']});
const page=await browser.newPage({viewport:{width:1280,height:800}});
const failures=[],times=[];
page.on('requestfailed',r=>failures.push(r.url()));
page.on('response',r=>{if(r.status()>=400)failures.push(r.url())});
await page.route('**/chainlink_color.png',async route=>{
 times.push(Date.now());
 await new Promise(r=>setTimeout(r,40000));
 await route.continue();
 times.push(Date.now());
});
try{
 await page.goto(host.url,{waitUntil:'domcontentloaded'});
 await page.waitForFunction(()=>window.bounverse&&!window.bounverse.getState().transition.busy,null,{timeout:170000});
 await page.click('#explore');
 await page.waitForFunction(()=>window.bounverse.getState().environment.production.batching.court==='ready',null,{timeout:130000});
 const s=await page.evaluate(()=>window.bounverse.getState());
 const report={mode:s.transition.committed.mode,court:s.environment.production.batching.court,delay:times[1]-times[0],failures};
 fs.writeFileSync(import.meta.dirname+'/congestion.json',JSON.stringify(report,null,2));
 console.log(report);assert.equal(report.mode,'production');assert(report.delay>=39000);assert.deepEqual(failures,[]);
}finally{await browser.close();host.server.close()}
