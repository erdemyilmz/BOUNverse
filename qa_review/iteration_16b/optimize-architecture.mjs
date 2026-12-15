import {NodeIO} from './tools/npm/node_modules/@gltf-transform/core/dist/index.js';
import {ALL_EXTENSIONS} from './tools/npm/node_modules/@gltf-transform/extensions/dist/index.js';
import {dedup,prune,meshopt,textureCompress} from './tools/npm/node_modules/@gltf-transform/functions/dist/index.js';
import {MeshoptDecoder,MeshoptEncoder} from './tools/npm/node_modules/meshoptimizer/index.js';
import sharp from './tools/npm/node_modules/sharp/dist/index.cjs';
import fs from 'node:fs/promises';import {createHash} from 'node:crypto';
await Promise.all([MeshoptDecoder.ready,MeshoptEncoder.ready]);const io=new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'meshopt.decoder':MeshoptDecoder,'meshopt.encoder':MeshoptEncoder});
const path='frontend/public/environment/nextgen/mesh-zones.json',registry=JSON.parse(await fs.readFile(path));
for(const zone of registry.zones)for(const level of zone.levels){
 const file='frontend/public/'+level.url,doc=await io.read(file);
 await doc.transform(dedup(),prune(),textureCompress({encoder:sharp,targetFormat:'webp',quality:90}),meshopt({encoder:MeshoptEncoder,level:'medium'}));
 await io.write(file,doc);const bytes=await fs.readFile(file);level.sha256=createHash('sha256').update(bytes).digest('hex');console.log(file,bytes.length);
}
await fs.writeFile(path,JSON.stringify(registry,null,2));
