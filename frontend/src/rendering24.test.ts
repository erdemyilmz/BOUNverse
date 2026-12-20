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
import {distantAir} from './production-atmosphere';
import {Night24} from './night24';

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
