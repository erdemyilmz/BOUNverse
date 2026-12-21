import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import {readFileSync} from 'node:fs';
import {contextCells} from './strait22';
import {waterQuery,safeRoute,sourceContract,publicationFile,developmentVessel} from './maritime23';
import {reflectionBudget} from './bosphorus-water';
import {sunDirection} from './atmosphere23';

test('geographic cells preserve each source offset across negative cell boundaries',()=>{
 const a=new Float32Array(40);a.set([-1,0,-1],0);a.set([0,0,0],10);a.set([1024,0,0],20);a.set([1023,0,1023],30);
 const cells=contextCells(a);assert.deepEqual([...cells.values()].flat().sort((a,b)=>a-b),[0,10,20,30]);assert.deepEqual(cells.get('0,0'),[10,30]);assert.deepEqual(cells.get('-1,-1'),[0]);assert.throws(()=>contextCells(new Float32Array(9)));
});
test('visual sea containment respects transforms and rejects degenerate triangles',()=>{
 const g=new T.BufferGeometry().setAttribute('position',new T.Float32BufferAttribute([0,0,0,10,0,0,0,0,10,100,0,100,100,0,100,100,0,100],3));
 const mesh=new T.Mesh(g);mesh.position.set(20,-101,30);const contains=waterQuery(mesh);assert.equal(contains(22,32),true);assert.equal(contains(28,38),false);assert.equal(contains(120,130),false);g.dispose();
});
test('unsafe source polyline sections are removed without bridging land',()=>{
 const p:[number,number][]=[[0,0],[1,0],[2,0],[3,0],[4,0],[5,0]];
 assert.deepEqual(safeRoute(p,x=>x<2.5||x>3.5,0),p.slice(0,3));assert.deepEqual(safeRoute(p,()=>false,0),[]);
});
test('reflection budgets disable Low and remain bounded and monotonic',()=>{
 assert.equal(reflectionBudget('low').hz,0);const a=['medium','high','ultra'].map(q=>reflectionBudget(q as 'high'));assert.ok(a[0].width<a[1].width&&a[1].width<a[2].width);assert.ok(a.every(b=>b.width<=960&&b.hz<=8));
});
test('sun compass uses southeast mornings, southwest sunsets and below-horizon twilight',()=>{
 const morning=sunDirection(124,18),sunset=sunDirection(236,4),night=sunDirection(245,-4);
 assert.ok(morning.x>0&&morning.z>0&&morning.y>0);assert.ok(sunset.x<0&&sunset.z>0&&sunset.y>0);assert.ok(night.y<0);assert.ok(Math.abs(morning.length()-1)<1e-6);
});
test('actual publisher maritime contract retains its +X bow and sea datum',()=>{
 const dir='public/campus/production/maritime/v23/';const m=JSON.parse(readFileSync(dir+'manifest.json','utf8')),r=JSON.parse(readFileSync(dir+'routes.json','utf8'));
 sourceContract(m,r,-101.118);assert.equal(m.vessels.length,11);assert.throws(()=>sourceContract(m,{...r,sea_y:NaN},-101.118));assert.throws(()=>sourceContract({...m,frame:{vessel:'+Z bow'}},r,-101.118));assert.throws(()=>publicationFile({...m.routes,url:'maritime/v23/../../campus.json'}));assert.throws(()=>publicationFile({...m.routes,sha256:'bad'}));
});
test('temporary development hulls are finite, distinct and explicitly tagged',()=>{
 for(const kind of ['passenger-ferry','small-boat','cargo'] as const){const d=developmentVessel(kind),b=new T.Box3().setFromObject(d.root);assert.equal(d.root.userData.development,true);assert.ok(Number.isFinite(b.min.y)&&b.max.z-b.min.z>d.length*.7);}
});

import {worldGeometry,bakeTextureTransform,geographicLod} from './distant23';
test('quantized positions and UVs expand before transform application',()=>{
 const source=new T.BufferGeometry().setAttribute('position',new T.Uint16BufferAttribute([0,0,0,65535,0,0,0,65535,0],3,true)).setAttribute('uv',new T.Uint16BufferAttribute([0,0,65535,0,0,65535],2,true));source.setIndex([0,1,2]);
 const mesh=new T.Mesh(source);mesh.position.set(10,20,30);mesh.scale.setScalar(2);mesh.updateMatrixWorld(true);const g=worldGeometry(mesh);assert.equal(g.attributes.position.getX(1),12);assert.equal(g.attributes.position.getY(2),22);assert.equal(g.attributes.uv.getX(1),1);assert.equal(source.attributes.position.getX(1),1);
 const texture=new T.Texture();texture.repeat.set(2,3);texture.offset.set(.2,.4);const material=new T.MeshStandardMaterial({map:texture});assert.equal(bakeTextureTransform(g,material),true);assert.ok(Math.abs(g.attributes.uv.getY(2)-3.4)<1e-6);assert.equal(texture.repeat.y,3);g.dispose();source.dispose();texture.dispose();material.dispose();
});
test('incompatible texture transforms remain separate rather than corrupting a map',()=>{
 const g=new T.PlaneGeometry(),a=new T.Texture(),b=new T.Texture();b.repeat.set(2,1);const m=new T.MeshStandardMaterial({map:a,emissiveMap:b}),before=Array.from(g.attributes.uv.array);assert.equal(bakeTextureTransform(g,m),false);assert.deepEqual(Array.from(g.attributes.uv.array),before);g.dispose();m.dispose();a.dispose();b.dispose();
});
test('geographic selection uses the next published coarser LOD',()=>{
 const c={bounds_xz:[0,0,300,160],lods:{lod0:{file:'a'},lod2:{file:'c'}}};assert.equal(geographicLod(c,[2500,5000,9000],'high'),'lod0');assert.equal(geographicLod(c,[2500,5000,9000],'low'),'lod2');
});
