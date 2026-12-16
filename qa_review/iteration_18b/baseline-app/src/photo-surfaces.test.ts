import {test} from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import {createHash} from 'node:crypto';import {gunzipSync} from 'node:zlib';import * as T from 'three';import {validateMeshRegistry} from './aligned-meshes';import {validatePhotographicRegistry} from './photographic-contract';import {ReconstructionRegion} from './reconstruction-region';
const registry=()=>validatePhotographicRegistry(JSON.parse(fs.readFileSync(new URL('../public/reconstruction-zones.json',import.meta.url),'utf8')));
test('multi-view and owned surface partitions are hash-pinned and never promoted to geographical validation',()=>{const r=registry(),mv=r.zones.flatMap(z=>z.candidates).find(c=>c.id==='brush-local-multiview')!;assert.ok(mv);for(const c of r.zones.flatMap(z=>z.candidates).filter(c=>c.surfacePatches||c.id===mv.id)){const bytes=fs.readFileSync(new URL('../public/reconstruction-assets/'+c.splatUrl,import.meta.url));assert.equal(createHash('sha256').update(bytes).digest('hex'),c.experimentalPreview!.sha256);const raw=gunzipSync(bytes);assert.equal(raw.readUInt32LE(4),2);assert.deepEqual(c.anchor.position,[168,-13,75]);assert.deepEqual(c.rawToAsset.position,[0,0,0]);assert.equal(c.validated,false);if(c.id==='surface-pilot'){const n=raw.readUInt32LE(8);for(let i=0;i<n;i+=101){const off=16+i*9;let x=raw[off]|raw[off+1]<<8|raw[off+2]<<16;if(x&0x800000)x-=0x1000000;assert.ok(x/4096+168<178,'ground ownership seam must not overlap the multi-view tile');}}}});
test('multiple observed headings at the same physical location retain all supported directions',()=>{const c=registry().zones[0].candidates.find(c=>c.id==='brush-local-compact')!,config=structuredClone(c.region);config.validViews.direction={headings:[{position:[0,0,0],yaw:0},{position:[0,0,0],yaw:Math.PI}],enterDegrees:30,exitDegrees:50,settleSeconds:.5};config.referenceTransform={position:[0,0,0],rotation:[0,0,0],scale:[1,1,1]};const region=new ReconstructionRegion(config,new T.Group());assert.ok(region.directionDifference(new T.Vector3(),0)<.001);assert.ok(region.directionDifference(new T.Vector3(),Math.PI)<.001);assert.ok(region.directionDifference(new T.Vector3(),Math.PI/2)>89);});
test('aligned mesh handoff rejects escaping resources, inconsistent LOD ordering and incomplete origins',()=>{const base={version:1,origin:{lat:41,lon:29,elevation:100},zones:[{id:'mesh',validated:false,position:[0,0,0],rotation:[0,0,0],scale:[1,1,1],bounds:{min:[0,0,0],max:[1,1,1]},replaceAssetIds:[],levels:[{distance:0,url:'meshes/test.glb',sha256:'a'.repeat(64)}],releaseDistance:100}]};assert.equal(validateMeshRegistry(base).zones[0].validated,false);const escaping=structuredClone(base);escaping.zones[0].levels[0].url='../campus/terrain.glb';assert.throws(()=>validateMeshRegistry(escaping));const badLod=structuredClone(base);badLod.zones[0].levels.push({...badLod.zones[0].levels[0]});assert.throws(()=>validateMeshRegistry(badLod));assert.throws(()=>validateMeshRegistry({...base,origin:{}}));assert.throws(()=>validateMeshRegistry({...base,zones:[{...base.zones[0],coexistenceValidated:'false'}]}));});
import {updateSurfaceRays,PhotoSurfacePalette} from './photo-surfaces';

test('local surface rays retain independent observed directions and expire away from capture positions',()=>{
 const rays=Array.from({length:12},()=>new T.Vector4()),headings=[{position:[0,0,0],yaw:0},{position:[0,0,0],yaw:-Math.PI/2}];
 updateSurfaceRays(rays,headings,new T.Vector3(1,0,0));
 assert.ok(rays.some(v=>v.y<-.99&&v.z===1),'north ray');
 assert.ok(rays.some(v=>v.x>.99&&v.z===1),'east ray');
 updateSurfaceRays(rays,headings,new T.Vector3(20,0,0));
 assert.ok(rays.every(v=>v.z===0),'unsupported position must not inherit photographic rays');
});

test('photo colour survives a terrain hook that already expanded the normal-map chunk',()=>{
 const previous=T.TextureLoader.prototype.load;
 T.TextureLoader.prototype.load=function(_url,onLoad){const texture=new T.Texture<HTMLImageElement>();onLoad?.(texture);return texture;};
 let palette:PhotoSurfacePalette|undefined;
 const geometry=new T.PlaneGeometry(),material=new T.MeshStandardMaterial();
 try{
  const patch={id:'ground-test',kind:'ground' as const,a:[0,0],b:[5,0],normal:[0,1],minY:0,maxY:0,width:1,atlasRect:[0,0,1,1],source:'test',colourSupportFraction:1,photographs:[]};
  palette=new PhotoSurfacePalette([patch],'/test.png',1);
  material.onBeforeCompile=shader=>{shader.fragmentShader=shader.fragmentShader.replace('#include <normal_fragment_maps>',T.ShaderChunk.normal_fragment_maps);};
  const mesh=new T.Mesh(geometry,material);mesh.userData.reconstructionGround=true;palette.register(mesh);
  const shader={uniforms:{},vertexShader:T.ShaderLib.standard.vertexShader,fragmentShader:T.ShaderLib.standard.fragmentShader} as Parameters<T.Material['onBeforeCompile']>[0];
  (mesh.material as T.MeshStandardMaterial).onBeforeCompile(shader,{} as T.WebGLRenderer);
  assert.ok(!shader.fragmentShader.includes('#include <normal_fragment_maps>'));
  assert.ok(shader.fragmentShader.includes('diffuseColor.rgb=mix(diffuseColor.rgb,best.rgb'));
  assert.ok(shader.fragmentShader.indexOf('diffuseColor.rgb=mix')<shader.fragmentShader.indexOf('#include <lights_physical_fragment>'));
 }finally{palette?.dispose();geometry.dispose();material.dispose();T.TextureLoader.prototype.load=previous;}
});
