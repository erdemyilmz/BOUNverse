import {test} from 'node:test';import assert from 'node:assert/strict';import * as T from 'three';import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import {hedgeRegions} from './hedge-regions';import {validateMeshRegistry} from './aligned-meshes';
import {hardSurfaceAt} from './ground-cover';import fs from 'node:fs';
test('disconnected batched hedges retain their pedestrian gap and transformed elevations',()=>{
 const a=new T.BoxGeometry(2,1,2).translate(-5,.5,0),b=new T.BoxGeometry(2,1,2).translate(5,2.5,0),g=mergeGeometries([a,b],false)!,mesh=new T.Mesh(g);mesh.position.set(100,-10,50);const regions=hedgeRegions(mesh);
 assert.equal(regions.length,2);assert.ok(regions.every(r=>!r.containsPoint(new T.Vector3(100,-9,50))));assert.deepEqual(regions.map(b=>b.min.y).sort((a,b)=>a-b),[-10,-8]);assert.ok(regions.every(b=>b.max.x-b.min.x===2));g.dispose();a.dispose();b.dispose();
});
test('green sports courts and terraces exclude lawn blades while declared grass and holes remain available',()=>{
 const court={id:'court',kind:'court' as const,material:'court' as const,polygon:[[0,0],[10,0],[10,10],[0,10]] as [number,number][],holes:[[[4,4],[6,4],[6,6],[4,6]] as [number,number][]]};
 assert.equal(hardSurfaceAt([court],2,2),true);assert.equal(hardSurfaceAt([court],5,5),false);assert.equal(hardSurfaceAt([court],-.2,3),true);assert.equal(hardSurfaceAt([court],-1,3),false);assert.equal(hardSurfaceAt([{...court,material:'grass'}],2,2),false);
 const campus=JSON.parse(fs.readFileSync(new URL('../public/campus/campus.json',import.meta.url),'utf8'));assert.equal(hardSurfaceAt(campus.areas,226.8,77.5),true,'verified basketball court must never receive lawn blades');
});
test('mesh publication keeps experimental status separate from production validation',()=>{
 const r={version:1,origin:{lat:41,lon:29,elevation:100},zones:[{id:'experimental',validated:false,experimental:true,materialNames:['stone'],position:[0,0,0],rotation:[0,0,0],scale:[1,1,1],bounds:{min:[0,0,0],max:[1,1,1]},replaceAssetIds:['existing'],levels:[{distance:0,url:'example.glb',sha256:'a'.repeat(64)}],releaseDistance:100}]};
 assert.equal(validateMeshRegistry(r).zones[0].validated,false);for(const mutate of [(v:any)=>v.zones[0].experimental='yes',(v:any)=>v.zones[0].materialNames=[''],(v:any)=>v.zones[0].levels[0].url='../owner.glb']){const copy=structuredClone(r);mutate(copy);assert.throws(()=>validateMeshRegistry(copy));}
});
