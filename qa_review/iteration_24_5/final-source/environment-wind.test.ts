import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import {EnvironmentWind,patchWind,animatedShadows,foliageLighting,isTreeCategory,isVegetationCategory,isFoliageMaterial} from './environment-wind';
import {grassGeometry,meadowRandom,meadowConfig} from './living-meadow';
import {ProductionLibrary} from './production-library';
import type {ProductionStore} from './production-assets';
import type {Campus} from './types';

test('street lamps and furniture cannot be classified as animated trees',()=>{
 for(const category of ['street','bench','cafe','planter','rock',undefined]){assert.equal(isTreeCategory(category),false);assert.equal(isVegetationCategory(category),false);}
 for(const category of ['tree','tree_plane','tree_stonepine','tree_cypress']){assert.equal(isTreeCategory(category),true);assert.equal(isVegetationCategory(category),true);}
 for(const category of ['grass','shrub','hedge'])assert.equal(isVegetationCategory(category),true);
});

test('wind controls reject nonfinite input and preserve an explicit zero-wind state',()=>{
 const wind=new EnvironmentWind();wind.configure({enabled:false,strength:Infinity,direction:NaN,gusts:-5});
 assert.equal(wind.enabled.value,0);assert.equal(wind.strength.value,.65);assert.equal(wind.gusts.value,0);assert.ok(Math.abs(wind.direction.value.length()-1)<1e-8);
 wind.configure({direction:90,strength:5,enabled:true});assert.equal(wind.strength.value,2);assert.ok(Math.abs(wind.direction.value.y-1)<1e-8);
 wind.update(-1);assert.equal(wind.time.value,0);wind.update(1);assert.equal(wind.time.value,.1);
});

test('authored branch weights, shared field and anchoring compile identically in colour and both shadow passes',()=>{
 const wind=new EnvironmentWind(),material=new T.MeshStandardMaterial({alphaTest:.42}),mesh=new T.InstancedMesh(new T.BoxGeometry(),material,1),options={height:8,foliage:true,authored:true};
 patchWind(material,wind,options);animatedShadows(mesh,wind,options);
 const shaders=[material,mesh.customDepthMaterial!,mesh.customDistanceMaterial!].map(m=>{const s={uniforms:{},vertexShader:'#include <begin_vertex>',fragmentShader:''};m.onBeforeCompile(s as never,{} as T.WebGLRenderer);return s;});
 assert.equal(shaders[0].vertexShader,shaders[1].vertexShader);assert.equal(shaders[1].vertexShader,shaders[2].vertexShader);
 for(const s of shaders){assert.equal((s.uniforms as any).livingTime,wind.time);assert.match(s.vertexShader,/attribute vec2 _wind/);assert.match(s.vertexShader,/livingAnchor/);assert.match(s.vertexShader,/livingMatrix=modelMatrix\*instanceMatrix/);}
 assert.equal((mesh.customDepthMaterial as T.MeshDepthMaterial).alphaTest,.42);
});

test('thin-leaf transmission uses shadowed incident lights and preserves the standard BRDF',()=>{
 const m=new T.MeshStandardMaterial({metalness:.5,roughness:.2,alphaTest:.4});foliageLighting(m);
 const s={uniforms:{},vertexShader:'',fragmentShader:'#include <lights_physical_pars_fragment>'};m.onBeforeCompile(s as never,{} as T.WebGLRenderer);
 assert.match(s.fragmentShader,/RE_Direct_Physical\(directLight/);assert.match(s.fragmentShader,/directLight.color\*material.diffuseColor/);assert.doesNotMatch(s.fragmentShader,/emissive/);assert.equal(m.metalness,0);assert.equal(m.alphaToCoverage,true);
});

test('meadow has curved tapered geometry, stable distributions and bounded preset costs',()=>{
 const g=grassGeometry(12),p=g.attributes.position;assert.equal(p.count,120);assert.equal(g.index!.count,288);
 for(let i=0;i<p.array.length;i++)assert.ok(Number.isFinite(p.array[i]));
 assert.equal(meadowRandom(42,73),meadowRandom(42,73));assert.notEqual(meadowRandom(42,73),meadowRandom(43,73));
 assert.ok(meadowConfig('low').density<meadowConfig('medium').density);assert.ok(meadowConfig('high').far<meadowConfig('ultra').far);
 const n=g.attributes.normal;for(let i=0;i<n.count;i++)assert.ok(n.getY(i)>0);g.dispose();
});

test('interrupted or failed GPU preparation disposes every partially prepared library part',async()=>{
 for(const failed of [false,true]){
  const source=new T.Group();for(let i=0;i<2;i++){const m=new T.MeshStandardMaterial();m.name='bark';const mesh=new T.Mesh(new T.BoxGeometry(),m);mesh.position.x=i;source.add(mesh);}
  let begun!:()=>void,release!:()=>void,reject!:(e:Error)=>void;
  const started=new Promise<void>(r=>begun=r),barrier=new Promise<void>((r,j)=>{release=r;reject=j;}),disposed:number[]=[];
  const store={load:async()=>source,prepare:async(mesh:T.InstancedMesh)=>{const i=disposed.length;disposed.push(0);mesh.addEventListener('dispose',()=>disposed[i]++);if(i===1){begun();await barrier;}}} as unknown as ProductionStore;
  const library=new ProductionLibrary(store,()=>0,()=>{},new EnvironmentWind(),{} as T.WebGLRenderer,new T.Scene());library.setCamera(new T.PerspectiveCamera());
  library.initialize([{id:'tree',category:'tree_broadleaf',lods:{lod0:{url:'production/tree0.glb',bytes:1,sha256:'0'.repeat(64)},lod1:{url:'production/tree1.glb',bytes:1,sha256:'0'.repeat(64)}}}],{vegetation:[]} as unknown as Campus,[]);
  const internal=library as unknown as {entries:Map<string,unknown>;load:(entry:unknown,lod:'lod0')=>Promise<void>},loading=internal.load(internal.entries.get('tree'),'lod0');
  await started;if(failed)reject(new Error('GPU preparation failed'));else{library.dispose();release();}await loading;
  assert.deepEqual(disposed,[1,1]);assert.equal(library.group.children.length,0);if(failed)library.dispose();
 }
});

test('broadleaf bark is opaque wood, while explicitly identified foliage receives transmission',()=>{for(const name of ['broadleaf_bark','broadleaf_wood','plane_bark']){const m=new T.MeshStandardMaterial();m.name=name;assert.equal(isFoliageMaterial(m),false);}for(const name of ['plane_foliage','stonepine_needles','veg18_atlas']){const m=new T.MeshStandardMaterial();m.name=name;assert.equal(isFoliageMaterial(m),true);}});
