import fs from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const read=p=>fs.readFileSync(p),json=p=>JSON.parse(read(p)),hash=b=>createHash('sha256').update(b).digest('hex');
const base='frontend/public/campus/',prod=base+'production/',shared='frontend/public/environment/production/trees19/';
const m=json(prod+'manifest.json'),campus=json(base+'campus.json');
const report={manifest:hash(read(prod+'manifest.json')),step:m.step,buildings:[],treeCopies:0,images:0,wind:[],lawn:[],bakes:0};
function checked(f){const bytes=read(base+f.url);assert.equal(hash(bytes),f.sha256);if(f.bytes)assert.equal(bytes.length,f.bytes);return bytes;}
function glb(b){const len=b.readUInt32LE(12);return {doc:JSON.parse(b.subarray(20,20+len)),bin:b.subarray(28+len)};}
assert.equal(m.step,'19A');
for(const asset of m.buildings){
 const a=campus.assets.find(x=>x.id===asset.assetId);
 for(const key of ['position','rotation','scale'])assert.deepEqual(a[key],asset[key]);
 report.buildings.push([a.id,asset.registryId]);
}
const assets=[...m.buildings,m.ground,m.decals,...m.library,m.details['guney-setts']];
for(const asset of assets)for(const f of Object.values(asset.lods))checked(f);
for(const f of Object.values(m.details['chainlink-material'].files))checked(f);
for(const e of json(base+m.lightmaps).entries){
 const a=assets.find(a=>a.assetId===e.assetId);assert.equal(a.lods[e.lod].sha256,e.geometrySha256);checked(e);
 assert.equal(e.uvChannel,2);report.bakes++;
}
const hashes=json('qa_review/iteration_19b/final-provenance.json');
for(const [file,f]of Object.entries(json(base+m.lawn.url).files)){
 if(file.endsWith('.js'))continue;
 const k=Object.keys(hashes).find(k=>k.replaceAll('\\','/').endsWith('v19/lawn/'+file));
 assert.equal(hash(checked(f)),hashes[k]);report.lawn.push(file);
}
const map=json('frontend/src/shared-trees.json');
const index=json(base+m.compression.step19.index);
const images=new Set();
for(const [id,levels] of Object.entries(index.assets))for(const [lod,v] of Object.entries(levels)){
 if(!v.url.includes('/v19/library/tree_'))continue;
 const a=m.library.find(a=>a.id===id);
 assert.equal(a.lods[lod].sha256,v.masterSha256);
 const original=glb(checked(v)),entry=map[v.sha256],copy=read('frontend/public/'+entry.url);
 assert.equal(hash(copy),entry.sha256);
 const reduced=glb(copy);
 // JSON serialization canonicalizes -0 to 0. Compare JSON numbers, not IEEE zero sign.
 assert.equal(JSON.stringify(reduced.doc.nodes),JSON.stringify(original.doc.nodes));
 assert.deepEqual(reduced.doc.materials,original.doc.materials);
 assert.deepEqual(reduced.doc.meshes,original.doc.meshes);
 for(const [idx,im] of reduced.doc.images.entries()){
  const view=original.doc.bufferViews[original.doc.images[idx].bufferView];
  const bytes=original.bin.subarray(view.byteOffset,view.byteOffset+view.byteLength);
  assert.equal(hash(bytes)+'.ktx2',im.uri);assert.ok(bytes.equals(read(shared+im.uri)));images.add(im.uri);
 }
 for(const [idx,acc]of reduced.doc.accessors.entries()){
  const view=reduced.doc.bufferViews[acc.bufferView],prior=original.doc.bufferViews[original.doc.accessors[idx].bufferView];
  const extract=(v,b)=>{const e=v.extensions.EXT_meshopt_compression;return b.subarray(e.byteOffset,e.byteOffset+e.byteLength)};
  assert.ok(extract(view,reduced.bin).equals(extract(prior,original.bin)));
 }
 if(/^(cedar|weeping)_/.test(id)){
  assert.ok(reduced.doc.nodes.some(n=>n.extras?.windLayout==='v1-final'));
  report.wind.push([id,lod]);
 }
 report.treeCopies++;
}
report.images=images.size;
assert.equal(report.treeCopies,40);
fs.writeFileSync('qa_review/iteration_19b/publication-proof.json',JSON.stringify(report,null,2));
console.log(report.step,report.treeCopies,report.images,report.bakes,report.lawn.length);
