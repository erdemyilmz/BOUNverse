import {NodeIO} from './tools/npm/node_modules/@gltf-transform/core/dist/index.js';
import {ALL_EXTENSIONS} from './tools/npm/node_modules/@gltf-transform/extensions/dist/index.js';
import {dedup,prune,weld,simplify,meshopt,textureCompress} from './tools/npm/node_modules/@gltf-transform/functions/dist/index.js';
import {MeshoptDecoder,MeshoptEncoder,MeshoptSimplifier} from './tools/npm/node_modules/meshoptimizer/index.js';
import sharp from './tools/npm/node_modules/sharp/dist/index.cjs';
import fs from 'node:fs/promises';import path from 'node:path';import {createHash} from 'node:crypto';
await Promise.all([MeshoptDecoder.ready,MeshoptEncoder.ready,MeshoptSimplifier.ready]);
const io=new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'meshopt.decoder':MeshoptDecoder,'meshopt.encoder':MeshoptEncoder});
const output=path.resolve('frontend/public/environment/nextgen/vegetation');await fs.mkdir(output,{recursive:true});
const ledger=[];
for(const name of ['tree_small_02','shrub_02','grass_bermuda_01','pine_sapling_small','searsia_lucida'])for(const tier of [0,1]){
 const doc=await io.read(path.resolve(`qa_review/iteration_16b/source-assets/${name}/${name}.gltf`));
 const ratio=name==='tree_small_02'?(tier===0?.12:.016):name==='pine_sapling_small'?(tier===0?.15:.04):name==='searsia_lucida'?(tier===0?1:.5):name==='shrub_02'?(tier===0?.65:.22):1;
 await doc.transform(dedup(),weld(),...(ratio<1?[simplify({simplifier:MeshoptSimplifier,ratio,error:1,lockBorder:false})]:[]),prune(),textureCompress({encoder:sharp,targetFormat:'webp',resize:tier===0?[1024,1024]:[512,512],quality:90}),meshopt({encoder:MeshoptEncoder,level:'medium'}));
 const target=path.join(output,`${name}-lod${tier}.glb`);await io.write(target,doc);
 const bytes=await fs.readFile(target),triangles=doc.getRoot().listMeshes().reduce((sum,m)=>sum+m.listPrimitives().reduce((n,p)=>n+(p.getIndices()?.getCount()??p.getAttribute('POSITION').getCount())/3,0),0);
 const row={id:name,tier,url:`/environment/nextgen/vegetation/${path.basename(target)}`,bytes:bytes.length,triangles,sha256:createHash('sha256').update(bytes).digest('hex'),source:`https://polyhaven.com/a/${name}`,license:'CC0-1.0'};ledger.push(row);console.log(row);
}
await fs.writeFile(path.join(output,'manifest.json'),JSON.stringify(ledger,null,2));
