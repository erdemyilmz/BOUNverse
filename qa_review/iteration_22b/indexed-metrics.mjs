import fs from 'node:fs';
import assert from 'node:assert/strict';
process.chdir(import.meta.dirname);
const results={};
for(const name of ['hall','south','square']){
 for(const before of [true,false]){
 const path=(before?'../iteration_21b/'+name+'21':name+'-indexed')+'/walking-interactive.json';
 if(!fs.existsSync(path))continue;
 const r=JSON.parse(fs.readFileSync(path));
 if(!r.pass)continue;
 const p=r.captures.at(-1).state.environment.production;
 const seen=new Set(),duplicates=[];
 for(const v of p.loading.requests){if(seen.has(v.sha256))duplicates.push(v);seen.add(v.sha256);}
 const row=results[name+(before?'21':'22')]={
  records:p.loading.requests.length,duplicateCount:duplicates.length,
  duplicateMB:Math.round(duplicates.reduce((n,v)=>n+v.bytes,0)/1e6),
  building:p.residency,library:p.library.residency,preparation:p.loading.preparation,
  turns:r.rotations?.map(a=>a.final-a.initial),court:r.courtVisit?.pass,errors:r.errors,console:r.consoleErrors,failures:r.failures
 };
 row.walks=r.walks.map(w=>{
 const dt=w.frames.toSorted((a,b)=>a-b),q=n=>+dt[Math.floor(n*dt.length)].toFixed(1);
 assert.ok(w.pass&&w.samples.every(s=>s.inside));
 return [dt.length,+(dt.length*1000/dt.reduce((a,b)=>a+b)).toFixed(1),q(.5),q(.95),q(.99),q(.99999999),dt.filter(d=>d>50).length,w.samples.length,w.samples.filter(s=>!s.grounded).length,Math.round(Math.max(...w.samples.map(s=>s.heap))/1e6)];
 });
 console.log(name,before?'21':'22',row.duplicateCount,row.duplicateMB,row.building?.hits,row.library?.hits,JSON.stringify(row.walks));
 }
}
fs.writeFileSync('indexed-metrics.json',JSON.stringify(results,null,2));
