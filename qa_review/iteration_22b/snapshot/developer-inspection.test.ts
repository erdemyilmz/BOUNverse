import {test} from 'node:test';import assert from 'node:assert/strict';
import * as T from 'three';
import {buildingDestination,WireframeInspection} from './developer-inspection';
import {representationPolicy} from './representation-policy';
import {demo} from './fixtures/demo';
test('architecture requires a complete validated asset set; hybrid requires separate approval',()=>{
  const group={id:'passage',splatAssetId:'original',assetIds:['hamlin','washburn'],validated:true};
  assert.equal(representationPolicy('architecture',group,new Set(['hamlin'])).architectureReady,false);
  assert.equal(representationPolicy('architecture',group,new Set(group.assetIds)).splatRequested,false);
  assert.equal(representationPolicy('hybrid',group,new Set(group.assetIds)).splatRequested,false);
  assert.equal(representationPolicy('hybrid',{...group,hybridValidated:true},new Set(group.assetIds)).splatRequested,true);
  assert.equal(representationPolicy('splat',undefined,new Set()).splatRequested,true);
});
test('wireframe restores both existing materials and shader clones created while enabled',()=>{
  const root=new T.Group(),material=new T.MeshStandardMaterial(),mesh=new T.Mesh(new T.BoxGeometry(),material);root.add(mesh);const inspection=new WireframeInspection();inspection.set(true,root);assert.equal(material.wireframe,true);
  const clone=material.clone();mesh.material=clone;inspection.update(root);inspection.set(false,root);assert.equal(material.wireframe,false);assert.equal(clone.wireframe,false);
});
test('building destinations use exterior mapped paths and reject unplayable locations',()=>{
  const c=structuredClone(demo);c.buildings=[{id:'hall',name:'Hall',footprint:[[-2,-2],[2,-2],[2,2],[-2,2]],height:10}];c.paths=[{id:'path',type:'footway',points:[[-10,3,5],[10,3,5]],width:2}];
  const p=buildingDestination(c,'hall',()=>3,()=>true)!;assert.equal(p[1],3);assert.equal(p[2],5);assert.equal(buildingDestination(c,'hall',()=>3,()=>false),undefined);
});
