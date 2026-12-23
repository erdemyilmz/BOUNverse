import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import {recomputeShadingNormals} from './shading-normals';
import {columnDensity} from './aerial24';
import {packAoRoughness} from './surface-pack24';
import {transitionLod} from './vegetation-lod24';
import {estimateResources24} from './render-diagnostics24';
import {validateImpostor24,validatePublicationFile24} from './publication24';
import {createImpostor24} from './impostor24';
import {Wake24} from './wake24';
import {distantAir,ProductionAtmosphere} from './production-atmosphere';
import {Night24} from './night24';
import {parts24} from './environment24-assets';
import {Buildings24} from './environment24-buildings';
import {patchAerial24} from './aerial24';

test('runtime ground normals avoid signed-byte accumulation overflow without moving a vertex',()=>{
 for(const depth of [2,4,10]){
 const g=new T.BufferGeometry().setAttribute('position',new T.Float32BufferAttribute([0,0,0,0,0,depth,1,0,0],3)).setAttribute('normal',new T.Int8BufferAttribute([0,127,0,0,127,0,0,127,0],3,true));const before=Array.from(g.attributes.position.array);g.computeVertexNormals();assert.equal(g.attributes.normal.getY(0),-1);recomputeShadingNormals(g);assert.equal(g.attributes.normal.getY(0),1);assert.ok(g.attributes.normal.array instanceof Float32Array);assert.deepEqual(Array.from(g.attributes.position.array),before);g.dispose();}
});
test('atmosphere column is symmetric along a path and attenuates with elevation',()=>{
 assert.equal(columnDensity(0,0,100,650),0);assert.equal(columnDensity(1000,0,0,650),1000);assert.ok(Math.abs(columnDensity(1000,20,800,650)-columnDensity(1000,800,20,650))<1e-7);assert.ok(columnDensity(1000,1000,1000,650)<columnDensity(1000,100,100,650));
});
test('AO/Roughness packing preserves original red/green data and source arrays',()=>{
 const a=new Uint8ClampedArray([20,60,70,255,180,0,0,255]),r=new Uint8ClampedArray([0,35,0,255,0,220,0,255]);assert.deepEqual(Array.from(packAoRoughness(a,r)),[20,35,0,255,180,220,0,255]);assert.equal(a[0],20);assert.equal(r[1],35);assert.throws(()=>packAoRoughness(a,r.slice(0,4)));
});
test('vegetation retains resident LOD until a replacement is ready and fades before retiring it',()=>{
 const a=transitionLod('lod0','lod1',{lod0:{}},0);assert.equal(a.current,'lod0');assert.equal(a.transition,undefined);const b=transitionLod(a.current,'lod1',{lod0:{},lod1:{}},1);assert.equal(b.transition?.start,1);const c=transitionLod(b.current,'lod1',{lod0:{},lod1:{}},1.4,b.transition);assert.equal(c.current,'lod0');const d=transitionLod(c.current,'lod1',{lod0:{},lod1:{}},2,c.transition);assert.equal(d.current,'lod1');assert.equal(d.transition,undefined);
});
const file={url:'/campus/production/distant/v24/trees.png',sha256:'a'.repeat(64),bytes:100};
const contract={file,azimuthViews:8,elevationViews:1,sizeM:[12,18] as [number,number],pivot:[.5,0]as[number,number],alpha:'straight' as const,colorSpace:'srgb' as const};
test('unpublished impostors require explicit size, frame, alpha and verified-file metadata',()=>{
 validateImpostor24(contract);assert.throws(()=>validateImpostor24({...contract,pivot:[NaN,0]}));assert.throws(()=>validateImpostor24({...contract,file:{...file,url:'/campus/production/distant/v24/../v23/test.png'}}));assert.throws(()=>validatePublicationFile24({...file,url:'/campus/production/distant/v24/meta.json',sha256:'bad'}));
});
test('impostor colour/depth/distance share billboard root/view and wind transforms',()=>{
 const t=new T.Texture(),a=createImpostor24(t,contract,{value:new T.Vector3()},{value:0});const sources=[];for(const m of [a.colour,a.depth,a.distance]){const s:any={uniforms:{},vertexShader:'#include <beginnormal_vertex>\n#include <begin_vertex>',fragmentShader:'#include <map_fragment>'};m.onBeforeCompile(s,{}as T.WebGLRenderer);sources.push(s.vertexShader);m.dispose();}assert.equal(sources[0],sources[1]);assert.equal(sources[1],sources[2]);t.dispose();
});
test('memory estimate includes array layers and counts shared scene storage once',()=>{
 const scene=new T.Scene(),texture=new T.DataArrayTexture(new Uint8Array(4*4*3*4),4,4,3),mat=new T.MeshStandardMaterial({map:texture}),geo=new T.BoxGeometry();scene.add(new T.Mesh(geo,mat),new T.Mesh(geo,mat));const e=estimateResources24(scene);assert.equal(e.textureBytes,4*4*3*4);assert.equal(e.textureStorageVariants,1);assert.ok(e.bufferBytes>0);geo.dispose();mat.dispose();texture.dispose();
});
test('wake parcels preserve turns in world coordinates, expire, and obey Low budget',()=>{
 const w=new Wake24();w.setQuality('low');for(let i=0;i<100;i++){w.advance(.1);w.emit(0,new T.Vector3(i,0,0),new T.Vector3(1,0,0),6,20,5);}for(let i=0;i<100;i++){w.advance(.1);w.emit(0,new T.Vector3(100,0,i),new T.Vector3(0,0,1),6,20,5);}w.update(true);assert.ok(w.snapshot().parcels>1);assert.ok(w.snapshot().parcels<=48);for(let i=0;i<500;i++)w.advance(.1);w.update(true);assert.equal(w.snapshot().parcels,0);w.dispose();
});

test('shared distant materials attach window and atmospheric code once',()=>{
 const m=new T.MeshStandardMaterial();m.userData.contextKind='structure';const air={colour:{value:new T.Color()},night:{value:1},sun:{value:new T.Vector3(0,1,0)}};
 distantAir(m,air);const key=m.customProgramCacheKey();for(let i=0;i<12;i++)distantAir(m,air);assert.equal(m.customProgramCacheKey(),key);
 const shader:any={uniforms:{},vertexShader:'#include <worldpos_vertex>',fragmentShader:'#include <opaque_fragment>\n#include <fog_fragment>'};m.onBeforeCompile(shader,{}as T.WebGLRenderer);assert.equal((shader.fragmentShader.match(/vec2 cell24=/g)||[]).length,1);assert.equal((shader.fragmentShader.match(/vec3 air24Apply\(/g)||[]).length,1);m.dispose();
});

test('mapped bollards emit near the path without inventing a tall fixture or changing physics',()=>{
 const n=new Night24(()=>10);n.configure([{id:'verified-path-light',kind:'bollard_light',xz:[140,69],status:'observed',source:'existing photographic evidence'}],{buildings:[]}as any);n.setEnabled(true);n.update(.1,new T.PerspectiveCamera(),1);const s=n.snapshot();assert.equal(s.fixtures.length,1);assert.deepEqual(s.fixtures[0].position,[140,10.8,69]);assert.equal(s.physics,false);assert.equal(n.group.children.length,1);n.dispose();
});

test('graphics presets reach both water and maritime budgets',()=>{
 const calls:string[]=[];const fixture:any={optics:{setQuality:(q:string)=>calls.push('water:'+q)},traffic:{setQuality:(q:string)=>calls.push('traffic:'+q)},micro:{value:0}};
 for(const q of ['low','medium','high','ultra']as const)ProductionAtmosphere.prototype.setQuality.call(fixture,q);
 assert.deepEqual(calls,['water:low','traffic:low','water:medium','traffic:medium','water:high','traffic:high','water:ultra','traffic:ultra']);assert.equal(fixture.micro.value,1.5);
});

test('24A packed pivots are restored in model metres after quantized node deprojection',()=>{
 const geometry=new T.BufferGeometry().setAttribute('position',new T.Int16BufferAttribute([32767,0,0],3,true)).setAttribute('normal',new T.Float32BufferAttribute([0,1,0],3)).setAttribute('color_1',new T.Uint8BufferAttribute([255,0,0,255],4,true)).setAttribute('uv1',new T.Float32BufferAttribute([0,1],2));const root=new T.Group();root.userData.windPivots=[[0,0,0]];const source=new T.Mesh(geometry,new T.MeshStandardMaterial());source.scale.setScalar(10);source.position.set(-5,0,-6);root.add(source);const [part]=parts24(root);assert.equal(part.geometry.attributes.position.getX(0),5);assert.equal(part.geometry.attributes._branch.getX(0),0);assert.equal(part.geometry.attributes._branch.getZ(0),0);part.geometry.dispose();part.material.dispose();
});

test('24A material batching restores the atmosphere callback lost by Material.clone',()=>{
 const source=new T.MeshStandardMaterial();patchAerial24(source);const owner=new Buildings24({}as any,{}as any,new T.Scene(),new T.PerspectiveCamera(),'high');const material=(owner as any).material(source,false,true)as T.MeshStandardMaterial;const shader:any={uniforms:{},vertexShader:'#include <worldpos_vertex>',fragmentShader:'#include <opaque_fragment>\n#include <fog_fragment>'};material.onBeforeCompile(shader,{}as T.WebGLRenderer);assert.ok(shader.fragmentShader.includes('outgoingLight=air24Apply'));assert.ok(!shader.fragmentShader.includes('#include <fog_fragment>'));assert.equal(material.vertexColors,false);owner.dispose();source.dispose();
});
