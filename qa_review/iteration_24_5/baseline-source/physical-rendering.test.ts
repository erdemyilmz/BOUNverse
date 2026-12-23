import {test} from 'node:test';import assert from 'node:assert/strict';
import * as T from 'three';
import {ArchitecturalMaterials,architecturalSurface,configureTexture} from './architectural-materials';
import {batchArchitecture} from './architecture-batching';
import {analyzeDaylight} from './daylight-analysis';
import {EnvironmentVegetation} from './environment-vegetation';
import {demo} from './fixtures/demo';

test('only explicitly identified glass receives dielectric reflections; recesses retain diffuse shading',()=>{
  const adapter=new ArchitecturalMaterials(8),root=new T.Group();
  for(const name of ['alh_glass','dark_recess','hw_frame']){const m=new T.MeshStandardMaterial({name,map:new T.Texture(),normalMap:new T.Texture(),roughnessMap:new T.Texture(),aoMap:new T.Texture()});const mesh=new T.Mesh(new T.BoxGeometry(),m);root.add(mesh);}
  const authored=(root.children[0] as T.Mesh).material as T.MeshStandardMaterial;
  adapter.apply(root);const glass=(root.children[0] as T.Mesh).material as T.MeshPhysicalMaterial,recess=(root.children[1] as T.Mesh).material as T.MeshStandardMaterial;
  assert.equal(glass.isMeshPhysicalMaterial,true);assert.ok('PHYSICAL' in (glass.defines??{}));assert.equal(glass.map,authored.map);assert.equal(glass.normalMap,authored.normalMap);assert.equal(glass.aoMap,authored.aoMap);assert.equal(glass.metalness,0);assert.equal(glass.ior,1.52);assert.equal(glass.transmission,0);
  assert.equal(recess.type,'MeshStandardMaterial');assert.equal(recess.roughness,1);assert.equal(architecturalSurface('window_opening'),'recess');assert.equal(architecturalSurface('black_wall'),'other');
  adapter.setQuality(16);assert.equal(glass.map!.anisotropy,16);assert.equal(glass.map!.colorSpace,T.SRGBColorSpace);assert.equal(glass.normalMap!.colorSpace,T.NoColorSpace);
  adapter.releaseRoot(root);assert.equal(adapter.snapshot().materials,0);
});
test('texture role changes never gamma-decode roughness/AO/normal data',()=>{
  const data=new T.Texture();configureTexture(data,false,4);assert.equal(data.colorSpace,T.NoColorSpace);assert.equal(data.minFilter,T.LinearMipmapLinearFilter);assert.equal(data.anisotropy,4);
});
test('static visual batching preserves bounds, triangle totals, materials and independent colliders',()=>{
  const root=new T.Group(),m=new T.MeshStandardMaterial({name:'stone'});root.position.set(19,3,-10);root.rotation.y=.4;
  for(let i=0;i<4;i++){const mesh=new T.Mesh(new T.BoxGeometry(1,2,3),m);mesh.position.set(i*3,i*.2,0);mesh.castShadow=mesh.receiveShadow=true;root.add(mesh);}
  const collider=new T.Mesh(new T.BoxGeometry(14,5,4));root.userData.collider=collider;const vertices=Array.from(collider.geometry.attributes.position.array),before=new T.Box3().setFromObject(root),triangles=root.children.reduce((n,o)=>n+(o as T.Mesh).geometry.index!.count/3,0);
  const result=batchArchitecture(root),after=new T.Box3().setFromObject(root);assert.equal(result.sourceMeshes,4);assert.equal(result.batches,1);assert.equal(root.children.length,1);assert.ok(before.min.distanceTo(after.min)<1e-5);assert.ok(before.max.distanceTo(after.max)<1e-5);const mesh=root.children[0] as T.Mesh;assert.equal(mesh.geometry.attributes.position.count/3,triangles);assert.equal(mesh.material,m);assert.deepEqual(Array.from(collider.geometry.attributes.position.array),vertices);
});
test('HDR analysis follows the actual bright upper-hemisphere source and finite horizon chromaticity',()=>{
  const width=64,height=32,data=new Float32Array(width*height*4).fill(1),i=(10*width+10)*4;data[i]=data[i+1]=data[i+2]=100;
  const a=analyzeDaylight(data,width,height,0),b=analyzeDaylight(data,width,height,.35);assert.ok(a.direction.y>.1);assert.ok(a.direction.clone().applyAxisAngle(T.Object3D.DEFAULT_UP,.35).distanceTo(b.direction)<1e-6);assert.equal(a.peakRadiance,100);assert.ok(Number.isFinite(a.horizon.r));
});
test('static batching preserves mirrored facade winding rather than making walls disappear',()=>{
  const root=new T.Group(),m=new T.MeshStandardMaterial();for(let i=0;i<2;i++){const mesh=new T.Mesh(new T.PlaneGeometry(2,2),m);mesh.scale.x=-1;mesh.position.x=i*3;root.add(mesh);}batchArchitecture(root);assert.equal(root.children.length,1);const mesh=root.children[0] as T.Mesh,g=mesh.geometry,p=g.attributes.position,n=g.attributes.normal,index=g.index!;
  const a=new T.Vector3().fromBufferAttribute(p,index.getX(0)),b=new T.Vector3().fromBufferAttribute(p,index.getX(1)),c=new T.Vector3().fromBufferAttribute(p,index.getX(2)),normal=new T.Vector3().fromBufferAttribute(n,index.getX(0));assert.ok(b.sub(a).cross(c.sub(a)).dot(normal)>0);
});
test('wind time continues while stationary and wind is independently configurable',()=>{
  const v=new EnvironmentVegetation({...demo,vegetation:[]});v.update(new T.Vector3(),.016);const t=v.snapshot().windClock;v.update(new T.Vector3(),.016);assert.ok(v.snapshot().windClock>t);v.setWind(false);assert.equal(v.snapshot().windAmplitude,0);v.dispose();
});
