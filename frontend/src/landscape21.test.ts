import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import {canopyRange,treeLodDistance} from './production-library';
import {foliageLighting,isVegetationCategory} from './environment-wind';
import {Evening} from './evening';
import {readLandscape} from './landscape21';

test('tree LOD scaling is bounded and low keeps shadows disabled',()=>{
 assert.equal(canopyRange('low'),0);
 assert.ok(canopyRange('medium')<canopyRange('ultra'));
 assert.ok(treeLodDistance(30,16)>treeLodDistance(30,5));
 assert.ok(treeLodDistance(30,200)<=35.4);
 assert.ok(isVegetationCategory('shrub_clipped'));
 assert.equal(isVegetationCategory('street'),false);
});
test('canopy profile shares shader across trees but excludes flat leaves',()=>{
 function compile(bounds?:number[]){
  const m=new T.MeshStandardMaterial();
  if(bounds)m.userData.canopyBounds=bounds;
  foliageLighting(m);
  const shader={uniforms:{},vertexShader:'#include <uv_vertex>',fragmentShader:'#include <alphatest_fragment>\n#include <lights_fragment_end>'};
  m.onBeforeCompile(shader as never,{} as T.WebGLRenderer);
  return {...shader,key:m.customProgramCacheKey()};
 }
 const a=compile([12,4]),b=compile([17,7]),grass=compile();
 assert.equal(a.key,b.key);assert.notEqual(a.key,grass.key);
 assert.match(a.vertexShader,/instanceMatrix\[3\]/);
 assert.match(a.fragmentShader,/indirectDiffuse\*=1.-.095/);
 assert.match(a.fragmentShader,/clamp\(\.78\*fwidth/);
 assert.doesNotMatch(grass.fragmentShader,/crownLight/);
});
test('evening allocates one local shadow and releases the group on daylight return',()=>{
 const s=new T.Scene();s.fog=new T.FogExp2(0xc3d1d8);
 const e=new Evening(s);e.set(true);e.set(true);
 let casters=0;s.traverse(o=>{if(o instanceof T.Light&&o.castShadow)casters++;});
 assert.equal(casters,1);e.set(false);assert.equal(s.children.length,0);e.dispose();
});
test('landscape rejects paths outside publication before fetching',async()=>{
 await assert.rejects(readLandscape({placements:{url:'production/../x.json',bytes:2,sha256:'0'.repeat(64)},library:{}},[]),/Invalid landscape plan/);
});
