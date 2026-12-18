import fs from 'node:fs';
import assert from 'node:assert/strict';
process.chdir(import.meta.dirname);
const campus=JSON.parse(fs.readFileSync('private-dist/campus/campus.json'));
function points(a){
 const b=fs.readFileSync('private-dist/campus/'+a.colliderUrl);
 const g=JSON.parse(b.subarray(20,20+b.readUInt32LE(12)));
 assert(a.rotation.every(x=>!x)&&a.scale.every(x=>x===1));
 return g.nodes.map(n=>{
  assert(!n.matrix&&!n.translation&&!n.scale&&!n.rotation);
  const p=g.accessors[g.meshes[n.mesh].primitives[0].attributes.POSITION];
  assert(p.componentType===5126&&p.type==='VEC3');
  const v=g.bufferViews[p.bufferView];
  const start=28+b.readUInt32LE(12)+(p.byteOffset||0)+(v.byteOffset||0);
  return Array.from({length:p.count},(_,i)=>[0,1,2].map(d=>a.position[d]+b.readFloatLE(start+i*(v.byteStride||12)+4*d)));
 });
}
const old=points(campus.assets.find(a=>a.type==='reconstruction'));
const report=['arch-BSC-021','arch-BSC-018'].map((id,i)=>{
 const current=points(campus.assets.find(a=>a.id===id))[0];
 const vertical=arr=>[Math.min(...arr.map(p=>p[1])),Math.max(...arr.map(p=>p[1]))];
 const distance=(a,b)=>Math.max(...a.map(p=>Math.min(...b.map(q=>Math.hypot(p[0]-q[0],p[2]-q[2])))));
 return {id,publicExtentY:vertical(current),extraLocalExtentY:vertical(old[i]),maxPlanDistance:Math.max(distance(current,old[i]),distance(old[i],current))};
});
console.log(report);fs.writeFileSync('collision-audit.json',JSON.stringify(report,null,2));
