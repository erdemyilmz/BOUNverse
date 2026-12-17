import fs from 'node:fs';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
const base='frontend/public/campus/', q='qa_review/iteration_19b/';
const json=file=>JSON.parse(fs.readFileSync(file));
const manifest=json(base+'production/manifest.json'), parsed=new Map(), used=new Set();
const rows=json(base+manifest.lightmaps).entries.map(e=>{
 const asset=[...manifest.buildings,manifest.ground].find(x=>x.assetId===e.assetId);
 const file=asset.lods[e.lod];
 assert.equal(e.geometrySha256,file.sha256);
 if(!parsed.has(file.url)){
  const bytes=fs.readFileSync(base+file.url);
  assert.equal(createHash('sha256').update(bytes).digest('hex'),file.sha256);
  parsed.set(file.url,JSON.parse(bytes.subarray(20,20+bytes.readUInt32LE(12))));
 }
 const doc=parsed.get(file.url);
 const key=[e.assetId,e.lod,e.material].join('/');
 assert.ok(!used.has(key));used.add(key);
 const primitives=doc.meshes.flatMap(m=>m.primitives).filter(p=>doc.materials[p.material]?.name===e.material);
 assert.ok(primitives.length,key);
 for(const {attributes:a} of primitives){
  const uv=doc.accessors[a['TEXCOORD_'+e.uvChannel]];
  assert.ok(uv,key);assert.equal(uv.count,doc.accessors[a.POSITION].count);
 }
 return {key,primitives:primitives.length,uv:e.uvChannel};
});
const shots=json(q+'shared/report.json').shots;
assert.equal(shots.length,20);
for(const s of shots){
 assert.ok(s.ok&&!s.lightmaps.error&&!s.lightmaps.pending);
 assert.equal(s.lightmaps.applied,s.mode==='production-baked'?63:0);
}
console.log(rows.length,parsed.size,shots.length);
fs.writeFileSync(q+'binding-proof.json',JSON.stringify(rows,null,1));

