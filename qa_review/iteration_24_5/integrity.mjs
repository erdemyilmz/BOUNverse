import fs from 'node:fs/promises';import path from 'node:path';import {createHash}from'node:crypto';
const qa='qa_review/iteration_24_5',initial=JSON.parse(await fs.readFile(qa+'/source-before.json','utf8'));
const report={protected:[],distant:[],maritime:[],assets24:[],publication24:{}};
const sha=b=>createHash('sha256').update(b).digest('hex');
for(const [file,expected]of Object.entries(initial)){const b=await fs.readFile(file);report.protected.push({file,expected,actual:sha(b),pass:sha(b)===expected});}
const registry=JSON.parse(await fs.readFile('frontend/public/environment/distant23/index.json','utf8'));
for(const [url,pin]of Object.entries(registry.files)){const b=await fs.readFile(path.join('frontend/public',url));report.distant.push({url,bytes:b.length,pass:b.length===pin.bytes&&sha(b)===pin.sha256});}
const maritime=JSON.parse(await fs.readFile('qa_review/iteration_23b/maritime-final-integrity.json','utf8'));
for(const pin of maritime.files){const b=await fs.readFile(path.join('frontend/public/campus/production',pin.url));report.maritime.push({url:pin.url,bytes:b.length,pass:b.length===pin.bytes&&sha(b)===pin.sha256});}
const registry24=JSON.parse(await fs.readFile('frontend/public/environment/24/registry.json','utf8'));
for(const [url,pin]of Object.entries(registry24.files)){const b=await fs.readFile(path.join('frontend/public',url));report.assets24.push({url,bytes:b.length,pass:b.length===pin.bytes&&sha(b)===pin.sha256});}
for(const file of ['ENVIRONMENT_HANDOFF_24A.md','VEGETATION_HANDOFF_24A.md','PERFORMANCE_ASSETS_24A.md','GEOGRAPHIC_EVIDENCE_24A.md','frontend/public/campus/production/env/v24/env24.json'])report.publication24[file]=!!await fs.stat(file).catch(()=>null);
report.time=new Date().toISOString();report.pass=[...report.protected,...report.distant,...report.maritime,...report.assets24].every(x=>x.pass);await fs.writeFile(qa+'/integrity.json',JSON.stringify(report,null,2));console.log(JSON.stringify({pass:report.pass,protected:report.protected.length,distant:report.distant.length,maritime:report.maritime.length,assets24:report.assets24.length,publication24:report.publication24}));if(!report.pass)process.exitCode=1;
