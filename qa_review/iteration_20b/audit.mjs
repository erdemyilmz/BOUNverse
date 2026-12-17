import {readFileSync,writeFileSync,existsSync} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import path from 'node:path';
const q=import.meta.dirname,read=name=>JSON.parse(readFileSync(path.join(q,name)));
const hash=v=>createHash('sha256').update(v).digest('hex');
const audit={},p=process.argv[2]||'review';
const a=read('before/floors.json'),b=read(p+'/floors.json');
assert.equal(a.length,b.length);
const ledger=b.map(f=>{
 const src=a.find(x=>x.id===f.id);
 assert.ok(src);assert.deepEqual(src.i,f.i);assert.equal(src.v.length,f.v.length);
 const deltas=[];
 for(let i=0;i<f.v.length;i++)if(f.v[i]!==src.v[i]){
  assert.equal(i%3,1);assert.ok(!f.id.startsWith('stair-'));
  const [x,y,z]=f.v.slice(i-1,i+2);
  assert.ok((x>159&&x<186.5&&z>54&&z<79)||Math.hypot(x-200.365,z-80.263)<(p==='trial2'?5:4.2));
  deltas.push([Math.floor(i/3),x,z,src.v[i],y]);
 }
 const dy=deltas.map(d=>Math.abs(d[3]-d[4]));
 return {id:f.id,before:hash(JSON.stringify(src)),after:hash(JSON.stringify(f)),vertices:f.v.length/3,triangles:f.i.length/3,changed:dy.length,maxY:Math.max(0,...dy),deltas};
});
writeFileSync(path.join(q,p+'-colliders.json'),JSON.stringify(ledger));
audit.changed=ledger.filter(r=>r.changed).map(({deltas,...row})=>row);
audit.total=ledger.length;
for(const key of ['before',p]){
 const grid=read(key+'/grid.json');
 const stats={};
 for(const [name,select] of Object.entries({square:(x,z)=>x>=162&&x<=181&&z>=57&&z<=75,west:(x,z)=>x>181&&x<=186&&z>=61&&z<69,foot:(x,z)=>Math.hypot(x-200.365,z-80.263)<2.4})){
  const support=[],rays=[];let missing=0;
  for(const [x,z,y,h,r,id] of grid){
   if(!select(x,z)||id?.startsWith('stair'))continue;
   if(r==null)missing++;
   support.push(Math.abs(h-y));if(r!=null)rays.push(Math.abs(r-y));
  }
  const summary=v=>({n:v.length,mean:v.reduce((a,b)=>a+b,0)/v.length,max:Math.max(...v),over5:v.filter(n=>n>.05).length});
  stats[name]={support:summary(support),rapier:summary(rays),missing};
 }
 audit[key]=stats;
}
const result=read(p+'.json');
audit.errors=[...result.errors,...result.consoleErrors,...result.failures];
audit.support=result.captures[0].state.environment.production.ground.supportValidation;
audit.baked=result.captures.at(-1).state.environment.production.lightmaps;
for(const name of ['hall20','square20','south']){
 const file=name+'/walking-interactive.json';if(!existsSync(path.join(q,file)))continue;
 const r=read(file);
 audit[name]={pass:r.pass,ready:r.ready,rotations:r.rotations,walks:r.walks.map(w=>{
  const dt=w.frames.toSorted((a,b)=>a-b),q=n=>dt[Math.floor(dt.length*n)];
  const y=w.samples.map(s=>s.position.y);
  return {seconds:dt.reduce((a,b)=>a+b,0)/1000,frames:dt.length,fps:dt.length*1000/dt.reduce((a,b)=>a+b,0),p95:q(.95),p99:q(.99),max:dt.at(-1),over50:dt.filter(d=>d>50).length,startY:y[0],endY:y.at(-1),pass:w.pass,ungrounded:w.samples.filter(s=>!s.grounded).length,positions:w.samples.length,distance:w.distance,inside:w.samples.every(s=>s.inside)};
 })};
}
writeFileSync(path.join(q,p+'-audit.json'),JSON.stringify(audit,null,2));
console.log(audit.changed.map(x=>[x.id,x.changed,x.maxY]),audit.errors.length,audit.support.perMesh,audit.baked.applied);

