import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import config from './reconstructions/hamlin-washburn-region.json';
import {ReconstructionRegion,gaussianOutlierWeight,regionGlsl,type ReconstructionRegionConfig} from './reconstruction-region';
function fixture(c:ReconstructionRegionConfig=structuredClone(config)){const anchor=new T.Object3D();anchor.position.fromArray(c.referenceTransform.position);return {anchor,region:new ReconstructionRegion(c,anchor)};}
test('captured passage is valid; spawn, quad, old range boundary and aerial views are not',()=>{
 const {region}=fixture();
 assert.equal(region.viewWeight(new T.Vector3(197.88,-13.4,79.93)),1);
 for(const p of [[142.69,-12.4,111.6],[114,-10,79],[0,0,0],[200,90,80]])assert.equal(region.viewWeight(new T.Vector3(...p)),0);
});
test('view transition remains continuous and loading never hides clean fallback abruptly',()=>{
 const {region}=fixture(),p=new T.Vector3(197.88,-13.4,79.93);let last=0;
 for(let i=0;i<240;i++){const value=region.update(p,1/60,true);assert.ok(value>=last&&value-last<.05);last=value;}
 assert.equal(last,1);assert.ok(region.update(p,1/60,false)>.95);
 for(let i=0;i<240;i++)region.update(p,1/60,false);assert.equal(region.opacity,0);
});
test('region follows manifest translation, rotation and scale without changing reference registration',()=>{
 const {region,anchor}=fixture();const p=new T.Vector3(197.88,-13.4,79.93),original=region.viewWeight(p);
 anchor.position.add(new T.Vector3(20,3,-10));anchor.rotation.y=.6;anchor.scale.setScalar(2);region.updateAnchor(anchor);
 const moved=p.clone().applyMatrix4(region.referenceToWorld);assert.ok(region.referencePoint(moved).distanceTo(p)<1e-10);assert.equal(region.viewWeight(moved),original);
});
test('spatial bounds and optional include/exclude volumes reject unwanted fragments',()=>{
 const c:ReconstructionRegionConfig=structuredClone(config);c.bounds={min:[-10,-10,-10],max:[10,10,10],feather:0};
 c.clippingVolumes=[{shape:'ellipsoid',operation:'include',min:[-4,-4,-4],max:[4,4,4],feather:0},{shape:'box',operation:'exclude',min:[-1,-1,-1],max:[1,1,1],feather:0}];
 const {region}=fixture(c);assert.equal(region.clipWeight(new T.Vector3()),0);assert.equal(region.clipWeight(new T.Vector3(3,0,0)),1);assert.equal(region.clipWeight(new T.Vector3(5,0,0)),0);assert.equal(region.clipWeight(new T.Vector3(20,0,0)),0);
 assert.ok(!regionGlsl(c).includes('--'));assert.ok(regionGlsl(c).includes('step('));
});
test('outlier filter preserves thin planar facade surfels while rejecting large needles',()=>{
 assert.equal(gaussianOutlierWeight(new T.Vector3(.5,.3,.0001),config.filter),1);
 assert.equal(gaussianOutlierWeight(new T.Vector3(3,.5,.3),config.filter),0);
 assert.equal(gaussianOutlierWeight(new T.Vector3(.9,.01,.001),config.filter),0);
 assert.ok(gaussianOutlierWeight(new T.Vector3(1.2,.7,.01),config.filter)>.4);
});
