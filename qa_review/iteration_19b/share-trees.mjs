// Local renderer derivative. Preserve every meshopt byte and every KTX2 byte.
// Externalize exactly the initial image views. Leave the indices of accessor views alone.
import {createHash} from 'node:crypto';
import fs from 'node:fs';
const sha=b=>createHash('sha256').update(b).digest('hex');
const base='frontend/public/campus/',dir='frontend/public/environment/production/trees19/';
const inputs=JSON.parse(fs.readFileSync(base+'production/compressed/v19/compressed.json'));
fs.mkdirSync(dir,{recursive:true});
const map={},provenance={},tiles=new Set();
for(const variants of Object.values(inputs.assets))for(const v of Object.values(variants)){
 if(!v.url.includes('/v19/library/tree_'))continue;
 const src=fs.readFileSync(base+v.url);
 if(sha(src)!==v.sha256||sha(fs.readFileSync(base+v.master))!==v.masterSha256)throw Error(v.url);
 const n=src.readUInt32LE(12),doc=JSON.parse(src.subarray(20,20+n)),bin=src.subarray(28+n);
 const images=[];
 let cut=0;
 for(const [i,im] of doc.images.entries()){
  const view=doc.bufferViews[i];
  if(im.bufferView!==i||view.buffer!==0||im.mimeType!=='image/ktx2'||view.byteOffset!==cut)throw Error('Unexpected image packing');
  const bytes=bin.subarray(view.byteOffset,view.byteOffset+view.byteLength);
  const key=sha(bytes)+'.ktx2';
  if(!tiles.has(key))fs.writeFileSync(dir+key,bytes);
  tiles.add(key);images.push(key);im.uri=key;delete im.bufferView;
  cut=(view.byteOffset+view.byteLength+3)&~3;
 }
 // gltfpack writes accessor views only after images. Update indices and byte offsets.
 for(const a of doc.accessors){
  if(a.bufferView===undefined||a.sparse||a.bufferView<images.length)throw Error('Unsupported accessor');
  a.bufferView-=images.length;
 }
 doc.bufferViews.splice(0,images.length);
 for(const view of doc.bufferViews){
  const ext=view.extensions?.EXT_meshopt_compression;
  for(const b of [view,ext])if(b?.buffer===0){
   if(b.byteOffset<cut)throw Error('Overlap');
   b.byteOffset-=cut;
  }
 }
 doc.buffers[0].byteLength-=cut;
 const json=Buffer.from(JSON.stringify(doc)),padded=(json.length+3)&~3;
 const part=bin.subarray(cut),header=Buffer.alloc(28+padded,32);
 header.write('glTF');header.writeUInt32LE(2,4);header.writeUInt32LE(header.length+part.length,8);
 header.writeUInt32LE(padded,12);header.write('JSON',16);json.copy(header,20);
 header.writeUInt32LE(part.length,20+padded);header.writeUInt32LE(0x004e4942,24+padded);
 const result=Buffer.concat([header,part]),file=sha(result)+'.glb';
 fs.writeFileSync(dir+file,result);
 map[v.sha256]={url:'environment/production/trees19/'+file,sha256:sha(result),bytes:result.length};
 provenance[file]={source:v.url,sourceSHA:v.sha256,master:v.master,masterSHA:v.masterSha256,images,meshBytesSHA:sha(part)};
}
console.log(Object.keys(map).length,tiles.size);
fs.writeFileSync('frontend/src/shared-trees.json',JSON.stringify(map,null,1));
fs.writeFileSync('qa_review/iteration_19b/tree-derivatives.json',JSON.stringify(provenance,null,1));
