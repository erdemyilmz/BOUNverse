import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import R from '@dimforge/rapier3d-compat';
import {PedestrianInfrastructure} from './infrastructure';
import {TerrainSampler,connectionProfile,insidePolygon} from './pedestrian-geometry';
import {parseCampus} from './data';
import {demo} from './fixtures/demo';
import type {Campus,PedestrianConnection} from './types';
import type {EnvironmentMaterials} from './environment-materials';
const materials={surface:()=>new T.MeshStandardMaterial(),owns:()=>true} as unknown as EnvironmentMaterials;
function campus():Campus{return {...structuredClone(demo),terrain:{},buildings:[],paths:[],assets:[]};}

test('optional infrastructure preserves v1 and rejects impossible landing/wall exports',()=>{
  const c=campus();assert.equal(parseCampus(c),c);
  c.connections=[{id:'stairs',kind:'staircase',width:2,points:[[0,0,0],[0,2,8]],landings:[[4,3]]}];
  assert.throws(()=>parseCampus(c),/landing/);c.connections=[];
  c.structures=[{id:'unknown',kind:'retaining_wall',line:[[0,0,0],[1,0,0]]}];
  assert.throws(()=>parseCampus(c),/height/);
});
test('polygon holes and explicit stair landings remain inaccessible/level respectively',()=>{
  assert.equal(insidePolygon(0,0,[[-5,-5],[5,-5],[5,5],[-5,5]],[[[-1,-1],[1,-1],[1,1],[-1,1]]]),false);
  const c:PedestrianConnection={id:'steps',kind:'staircase',width:2,points:[[0,0,0],[0,4,10]],landings:[[4,6]]};
  const p=connectionProfile(c);assert.equal(p.find(p=>p[2]===4)![1],2);assert.equal(p.find(p=>p[2]===6)![1],2);
  assert.deepEqual(c.points,[[0,0,0],[0,4,10]]);
});
test('independent collision ramps face upward; areas retain holes; walls have thickness and openings',async()=>{
  await R.init();const physics=new R.World({x:0,y:-9.81,z:0}),c=campus();
  c.connections=[{id:'ramp',kind:'ramp',points:[[0,0,0],[0,2,8]],width:2}];
  c.areas=[{id:'terrace',kind:'terrace',polygon:[[10,0],[18,0],[18,8],[10,8]],holes:[[[13,3],[15,3],[15,5],[13,5]]],levelY:1}];
  c.structures=[{id:'wall',kind:'retaining_wall',line:[[-5,0,0],[-5,0,8]],height:3,thickness:.5,openings:[[3,5]]},{id:'decorative',kind:'wall',line:[[-8,0,0],[-8,0,8]],height:1,collision:false}];
  const infra=new PedestrianInfrastructure(c,physics,materials);infra.activate(undefined,undefined,()=>0);physics.step();
  for(const id of ['ramp','terrace']){const mesh=infra.group.getObjectByName(id) as T.Mesh;const normal=mesh.geometry.attributes.normal;assert.ok(Array.from({length:normal.count},(_,i)=>normal.getY(i)).every(y=>y>0),id+' normals');}
  const ray=(x:number,z:number)=>physics.castRay(new R.Ray({x,y:5,z},{x:0,y:-1,z:0}),10,true);
  assert.ok(ray(14,1));assert.equal(ray(14,4),null);assert.ok(ray(0,4));
  const cross=(z:number)=>physics.castRay(new R.Ray({x:-7,y:1,z},{x:1,y:0,z:0}),5,true);
  assert.ok(cross(1));assert.equal(cross(4),null);assert.equal(infra.records.some(r=>r.id==='decorative'),false);
  assert.equal(infra.supportHeight(0,4),1.025);infra.dispose();physics.free();
});
test('water guard and explicit boundary holes stop movement without moving the player',async()=>{
  await R.init();const c=campus(),root=new T.Group();
  const ground=new T.Mesh(new T.PlaneGeometry(20,20),new T.MeshBasicMaterial());ground.rotation.x=-Math.PI/2;ground.position.y=-2;root.add(ground);
  const sea=new T.Mesh(new T.PlaneGeometry(10,20),new T.MeshBasicMaterial());sea.name='sea';sea.rotation.x=-Math.PI/2;sea.position.x=5;root.add(sea);
  const sampler=new TerrainSampler(root);assert.equal(sampler.water(4,0),true);assert.equal(sampler.water(-4,0),false);
  c.playableBoundary={polygon:[[-9,-9],[9,-9],[9,9],[-9,9]],holes:[[[-6,-1],[-4,-1],[-4,1],[-6,1]]]};
  const physics=new R.World({x:0,y:-9.81,z:0}),infra=new PedestrianInfrastructure(c,physics,materials);infra.activate(root);
  assert.equal(infra.allows(4,0),false);assert.equal(infra.allows(-5,0),false);assert.equal(infra.allows(-8,0),true);assert.equal(infra.allows(-10,0),false);
  assert.equal(infra.guard({x:-8,y:0,z:0},{x:-3,y:-.1,z:0}).x,0);infra.dispose();physics.free();
});
test('diagonal boundary sliding never recombines two legal axes into an illegal move',async()=>{
  await R.init();const c=campus();c.playableBoundary={polygon:[[-10,0],[0,-10],[10,0],[0,10]]};const physics=new R.World({x:0,y:-9.81,z:0}),infra=new PedestrianInfrastructure(c,physics,materials);infra.activate();
  const move=infra.guard({x:4,y:0,z:4},{x:1.5,y:0,z:1.5});assert.equal(infra.allows(4+move.x,4+move.z),true);infra.dispose();physics.free();
});
test('stale terrain binding disables support meshes instead of using wrong elevations',async()=>{
  await R.init();const c=campus();c.topographyBinding={origin:c.origin,terrainUrl:'terrain.glb',terrainSha256:'abc'};
  c.connections=[{id:'old',kind:'ramp',points:[[0,0,0],[0,2,8]],width:2}];const physics=new R.World({x:0,y:-9.81,z:0});
  const infra=new PedestrianInfrastructure(c,physics,materials);infra.activate(undefined,'changed');assert.equal(infra.bindingStatus,'mismatch');assert.equal(infra.records.length,0);infra.dispose();physics.free();
});
test('terrain remains beneath narrow seams between overlapping priority supports',async()=>{
  await R.init();const c=campus();c.connections=[{id:'low',kind:'walkway',points:[[0,.1,-8],[0,.1,8]],width:2.2,priority:20},{id:'high',kind:'walkway',points:[[1.8,.2,-8],[1.8,.2,8]],width:1.8,priority:100}];
  const physics=new R.World({x:0,y:-9.81,z:0}),source=new T.PlaneGeometry(20,20,20,20).rotateX(-Math.PI/2).translate(.25,0,.25),root=new T.Mesh(source,new T.MeshBasicMaterial()),infra=new PedestrianInfrastructure(c,physics,materials);infra.activate(root);
  const cut=infra.cutTerrain(source,new T.Matrix4());physics.createCollider(R.ColliderDesc.trimesh(new Float32Array(cut.attributes.position.array),new Uint32Array(cut.index!.array)));physics.step();
  for(let x=.55;x<.9;x+=.05)for(let z=-6;z<6;z+=.25)assert.ok(physics.castRay(new R.Ray({x,y:2,z},{x:0,y:-1,z:0}),4,true),'unsupported priority seam '+x+','+z);
  infra.dispose();physics.free();cut.dispose();source.dispose();
});
