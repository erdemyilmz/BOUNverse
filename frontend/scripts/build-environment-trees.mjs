// Offline asset authoring, MIT EZ-Tree. No runtime generation or network calls.
import fs from 'node:fs/promises';import * as T from 'three';import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js';
globalThis.document={createElementNS:()=>({addEventListener(){},removeEventListener(){},set src(v){}})};
globalThis.FileReader=class{readAsArrayBuffer(blob){blob.arrayBuffer().then(b=>{this.result=b;this.onloadend?.();});}};
const {Tree}=await import('@dgreenheck/ez-tree');const records=[];const root='public/environment/vegetation';await fs.mkdir(root,{recursive:true});
for(const style of ['broadleaf','umbrella','conifer'])for(let variant=0;variant<2;variant++){
 const preset=style==='conifer'?'pine_medium':'oak_medium',options=JSON.parse(await fs.readFile(`node_modules/@dgreenheck/ez-tree/src/lib/presets/${preset}.json`,'utf8'));options.seed+=variant*113;options.bark.textured=false;
 if(style==='conifer'){options.branch.children[0]=46;options.leaves.count=22;}else{options.leaves.count=14;options.branch.children[0]=7;options.branch.children[1]=5;}
 const tree=new Tree();tree.loadFromJson(options);tree.updateMatrixWorld(true);const scale=10/new T.Box3().setFromObject(tree).max.y;let triangles=0;
 for(const [i,mesh] of [tree.branchesMesh,tree.leavesMesh].entries()){mesh.geometry.scale(scale,scale,scale);if(style==='umbrella'){const p=mesh.geometry.attributes.position;for(let i=0;i<p.count;i++){const y=p.getY(i);p.setXYZ(i,p.getX(i)*1.28,y>4.7?4.7+(y-4.7)*.43:y,p.getZ(i)*1.28);}mesh.geometry.computeVertexNormals();}mesh.material=new T.MeshStandardMaterial({name:i?'foliage':'bark',color:0xffffff,roughness:.9,side:i?T.DoubleSide:T.FrontSide});mesh.name=i?'foliage':'branches';triangles+=mesh.geometry.index.count/3;}
 const bbox=new T.Box3().setFromObject(tree),id=`${style}-${variant}`;const bytes=await new GLTFExporter().parseAsync(tree,{binary:true});await fs.writeFile(`${root}/${id}.glb`,Buffer.from(bytes));records.push({id,style,variant,source:'EZ-Tree 1.1.0 '+preset,license:'MIT',height:bbox.max.y,width:Math.max(bbox.max.x-bbox.min.x,bbox.max.z-bbox.min.z),triangles,leaf:style==='broadleaf'?(variant?'ash':'oak'):'pine',url:`vegetation/${id}.glb`});console.log(id,triangles,'triangles');
}
await fs.writeFile(root+'/models.json',JSON.stringify(records,null,2));

