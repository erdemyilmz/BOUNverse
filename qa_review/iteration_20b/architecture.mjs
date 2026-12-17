import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const base='frontend/public/campus/', q=import.meta.dirname;
const json=p=>JSON.parse(fs.readFileSync(p));
const campus=json(base+'campus.json'), m=json(base+'production/manifest.json');
const digest=b=>createHash('sha256').update(b).digest('hex');
const checked=file=>{
 const b=fs.readFileSync(base+file.url);
 assert.equal(digest(b),file.sha256);
 if(file.bytes)assert.equal(b.length,file.bytes);
 return b;
};
const out={step:m.step,manifest:digest(fs.readFileSync(base+'production/manifest.json')),assets:[]};
const bakes=json(base+m.lightmaps).entries;
for(const a of [...m.buildings,m.ground]){
 const owner=campus.assets.find(o=>o.id===a.assetId);
 if(a!==m.ground)for(const k of ['position','rotation','scale'])assert.deepEqual(a[k],owner[k]);
 for(const [lod,f]of Object.entries(a.lods)){
  const b=checked(f),d=JSON.parse(b.subarray(20,20+b.readUInt32LE(12)));
  const primitives=d.meshes.flatMap(mesh=>mesh.primitives);
  const materials=[...new Set(primitives.map(p=>d.materials[p.material].name))];
  const entries=bakes.filter(e=>e.assetId===a.assetId&&e.lod===lod);
  for(const e of entries){
   checked(e);assert.equal(e.geometrySha256,f.sha256);
   assert.ok(materials.includes(e.material));
   for(const p of primitives.filter(p=>d.materials[p.material].name===e.material)){
    assert.equal(d.accessors[p.attributes['TEXCOORD_'+e.uvChannel]].count,d.accessors[p.attributes.POSITION].count);
   }
  }
  const triangles=primitives.reduce((n,p)=>n+d.accessors[p.indices??p.attributes.POSITION].count/3,0);
  out.assets.push({id:a.assetId,position:a.position,rotation:a.rotation,scale:a.scale,lod,...f,triangles,materials,baked:entries.map(e=>e.material)});
 }
}
const hall=out.assets.filter(a=>a.id==='arch-BSC-050');
assert.equal(hall.length,2);assert.ok(hall.every(h=>h.baked.length));
const pose=json('experiments/nextgen/work/v20/night_pose.json').camera;
out.optics={pose,vFov:2*Math.atan(4025/2/pose.f_px)*180/Math.PI,hFov:2*Math.atan(3024/2/pose.f_px)*180/Math.PI,defaultHorizontal:2*Math.atan(Math.tan(31*Math.PI/180)*16/9)*180/Math.PI};
fs.writeFileSync(path.join(q,'architecture-'+m.step+'.json'),JSON.stringify(out,null,2));
console.log(m.step,hall.map(h=>[h.url,h.triangles,h.baked]),out.optics);

