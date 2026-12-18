import fs from 'node:fs';
import {createHash} from 'node:crypto';
process.chdir(import.meta.dirname);
const audit=JSON.parse(fs.readFileSync('../../frontend/site-root.audit.json'));
const previous=JSON.parse(fs.readFileSync('first-integrity.json')).results;
const queue=[],results={};
for(const [name,v] of Object.entries(audit.output)){
 if(name==='.nojekyll')continue;
 if(!name.startsWith('content/')||name.endsWith('/inventory.json')||!previous[name]?.ok||previous[name].sha256!==v.sha256)queue.push([name,v]);
 else results[name]={...previous[name],checkedOn:'5828c6e, identical immutable URL and digest'};
}
console.log('Previously verified immutable files',Object.keys(results).length,'refreshing',queue.length);
async function check(){
 while(queue.length){
  const [name,expected]=queue.shift();
  if(!/^[\w./-]+$/.test(name)||name.includes('..'))throw Error('Invalid name');
  for(let i=0;i<3;i++){
   try{
    const r=await fetch('https://bounverse.github.io/'+(name==='index.html'?'':name),{signal:AbortSignal.timeout(120000),redirect:'error'});
    const bytes=await r.arrayBuffer();
    const sha256=createHash('sha256').update(new Uint8Array(bytes)).digest('hex');
    results[name]={status:r.status,bytes:bytes.byteLength,sha256,mime:r.headers.get('content-type'),cache:r.headers.get('cache-control'),ok:r.ok&&sha256===expected.sha256};
   }catch(e){results[name]={ok:false,error:e.message}}
   if(results[name].ok)break;
   await new Promise(r=>setTimeout(r,2000));
  }
 }
}
await Promise.all(Array.from({length:5},check));
const failures=Object.keys(results).filter(k=>!results[k].ok);
fs.writeFileSync('live-integrity.json',JSON.stringify({digest:audit.digest,failures,results},null,2));
console.log(Object.keys(results).length,failures.slice(0,6),results['index.html']);
if(failures.length)process.exitCode=1;
