import {gzipSync,gunzipSync} from 'node:zlib';
// Run after curate.mjs in the development checkout only.
import fs from 'node:fs';
import assert from 'node:assert/strict';
import path from 'node:path';
import {createHash} from 'node:crypto';
process.chdir(path.resolve(import.meta.dirname,'..'));
const json=p=>JSON.parse(fs.readFileSync(p));
const list=json('deploy/review.json'),shared=json('src/shared-trees.json');
const sha=b=>createHash('sha256').update(b).digest('hex');
const read=p=>fs.readFileSync('public/'+p);
const art='BOUNverse authored models and materials, CC0 scans, Jwslubbock masonry derivatives CC BY-SA 3.0 and owner-cleared processed facade textures';
const landscape='BOUNverse procedural, Poly Haven and ambientCG CC0';
const geo='OSM and Overture ODbL, Copernicus GLO-30, see attribution';
function add(p,rights=landscape,hash,bytes=read(p)){
 assert(/^[\w./-]+$/.test(p)&&!p.includes('..'));
 if(hash)assert.equal(sha(bytes),hash,p);
 if(p.includes('/lightmaps/')&&p.endsWith('.hdr')){
  const packed=gzipSync(bytes,{level:2});
  assert(gunzipSync(packed).equals(bytes));bytes=packed;p+='.gz';
 }
 const file='pages-input/'+p;
 fs.mkdirSync(path.dirname(file),{recursive:true});
 fs.writeFileSync(file,bytes);
 list[p]={sha256:sha(bytes),rights};
}
function file(f,rights){add((f.url.startsWith('environment/')?'':'campus/')+f.url,rights,f.sha256)}
function index(url,rights=art){add('campus/'+url,rights);return json('public/campus/'+url)}
const m=index('production/manifest.json'),c=index(m.compression.step22.index),lm=index(m.lightmaps);
assert.equal(m.step,'22A');
for(const a of m.buildings)for(const f of Object.values(a.lods))file(f,art);
for(const a of [m.ground,m.decals,...m.library,...Object.values(m.details)]){
 for(const [lod,f] of Object.entries(a.lods||{})){
  file(f);
  const v=c.assets[a.id??a.assetId]?.[lod];
  if(v&&(!v.masterSha256||v.masterSha256===f.sha256)&&(!v.master||v.master===f.url)&&(!f.url.includes('/v19/')||v.masterSha256))file(shared[v.sha256]??v);
 }
}
for(const e of new Map(lm.entries.map(e=>[e.url,e])).values()){
 file(e,art);
 const v=Object.values(c.lightmaps).find(v=>v.master===e.url&&v.masterSha256===e.sha256);
 if(v)file(v,art);
}
for(const f of Object.values(m.details['chainlink-material'].files))file(f);
add('campus/textures/landcover.png','Project landcover derived from campus ODbL data');
for(const n of ['wood_table_001','brown_mud_03'])for(const k of ['arm','normal','color'])add('environment/nextgen/materials/'+n+'/'+k+'.jpg','Poly Haven CC0');
for(const n of ['bosphorus-context.glb','distant-urban-context.json'])add('environment/nextgen/'+n,geo);
const plan=index(m.landscape21.placements.url,landscape);
for(const a of [...Object.values(m.landscape21.library),...plan.meshes])for(const f of Object.values(a.lods)){
 file(f);if(f.compressed?.url&&f.compressed.bytes<f.bytes)file(f.compressed);
}
for(const f of fs.readdirSync('public/environment',{recursive:true})){
 const k=f.replaceAll('\\','/');
 if(/^production\/(daylight-4k.hdr|ground-coverage.png|placements.json|opposite-shore.glb|distant-woodland.json|trees19\/[a-f0-9]{64}.ktx2|basis\/[\w.-]+\.(js|wasm|txt))$|^lawn19\/([a-z_]+.jpg|controls.gz)$|^strait22\/(index.json|[a-f0-9]{64}.bin)$/.test(k))
 add('environment/'+k,/basis/.test(k)?'Basis Universal Apache-2.0 + Three MIT':/strait|opposite|woodland/.test(k)?geo:landscape);
}
for(const p in list)if(p.endsWith('.glb')){
 const b=read(p),g=JSON.parse(b.subarray(20,20+b.readUInt32LE(12)));
 for(const i of g.images||[])if(i.uri){
  assert(/^[\w./-]+$/.test(i.uri)&&!i.uri.includes('..'));
  add(path.posix.join(path.posix.dirname(p),i.uri));
 }
}
add('campus/ATTRIBUTION.txt','Credits',null,Buffer.concat([fs.readFileSync('pages-input/campus/ATTRIBUTION.txt'),Buffer.from('\n\n'),read('campus/production/LICENSES.md'),Buffer.from('\nProcessed facade textures cleared by the owner. No source video included.\nBasis Universal Apache 2.0 (environment/production/basis/NOTICE.txt)\n')]));
fs.writeFileSync('deploy/review.json',JSON.stringify(list,null,2)+'\n');
console.log(Object.keys(list).length,Object.keys(list).reduce((s,p)=>s+fs.statSync('pages-input/'+p).size,0));
