import * as T from '../../frontend/node_modules/three/build/three.module.js';
import fs from 'node:fs';
import path from 'node:path';
const q=import.meta.dirname,load=file=>JSON.parse(fs.readFileSync(file));
const run=load(path.join(q,'walls.json')),assets=load('frontend/public/campus/production/manifest.json').buildings;
const hits=[];
for(const c of run.captures){
 const asset=assets.find(a=>a.assetId===(c.name==='washburn'?'arch-BSC-018':'arch-BSC-050'));
 const raw=fs.readFileSync('frontend/public/campus/'+asset.lods.lod0.url),n=raw.readUInt32LE(12),doc=JSON.parse(raw.subarray(20,20+n));
 const attr=i=>{
  const a=doc.accessors[i],v=doc.bufferViews[a.bufferView],count=a.type==='VEC3'?3:1;
  if(v.byteStride)throw Error('interleaved data');
  const Type=({5126:Float32Array,5123:Uint16Array,5125:Uint32Array})[a.componentType];
  return new T.BufferAttribute(new Type(raw.buffer,raw.byteOffset+28+n+(v.byteOffset||0)+(a.byteOffset||0),a.count*count),count);
 };
 const meshes=[];
 for(const node of doc.nodes){
  if(node.mesh==null)continue;
  if(node.rotation||node.translation||node.matrix||node.scale)throw Error('transformed node');
  for(const p of doc.meshes[node.mesh].primitives){
   const g=new T.BufferGeometry();g.setAttribute('position',attr(p.attributes.POSITION));g.setIndex(attr(p.indices));
   const m=new T.Mesh(g,new T.MeshBasicMaterial({side:T.DoubleSide}));m.name=doc.materials[p.material].name;
   m.position.fromArray(asset.position);m.rotation.set(...asset.rotation);m.scale.fromArray(asset.scale);m.updateMatrixWorld();meshes.push(m);
  }
 }
 const camera=c.state.camera,eye=new T.Vector3().fromArray(camera.position),dir=new T.Vector3(0,0,-1).applyEuler(new T.Euler(...camera.rotation,'YXZ'));dir.y=0;dir.normalize();
 const probes=[];
 for(const offset of [-1.1,-.6,0]){
  const start=eye.clone().addScaledVector(dir,-2);start.y+=offset;
  const ray=new T.Raycaster(start,dir,0,6),hit=ray.intersectObjects(meshes)[0];
  probes.push({offset,front:hit?.object.name,distanceFromEyePlane:hit?hit.distance-2:null});
 }
 hits.push({name:c.name,eye:eye.toArray(),probes});
}
fs.writeFileSync(path.join(q,'relief.json'),JSON.stringify(hits,null,2));console.log(JSON.stringify(hits));
