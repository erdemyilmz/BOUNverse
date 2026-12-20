import {test} from 'node:test';
import assert from 'node:assert/strict';
import {Vector3,MeshStandardMaterial,WebGLRenderer} from 'three';
import {rasterFloor} from './production-ground-v18';
import {footSurface,strideProgress} from './campus-audio';
import {foliageLighting} from './environment-wind';
import type {CampusWorld} from './world';

test('coplanar paving shares a solid edge without expanding past its outline',()=>{
 const a=new Vector3(20,1,0),b=new Vector3(23,1,0),c=new Vector3(23,1,3),d=new Vector3(20,1,3);
 const pixels=new Uint8Array(240*180);
 rasterFloor(pixels,240,180,[a,b,c]);rasterFloor(pixels,240,180,[d,c,a]);
 assert.equal(pixels.filter(Boolean).length,9);
 for(let i=0;i<3;i++)assert.equal(pixels[241*i],255);
});
test('stairs take precedence at paths, clear lawn gets soft steps',()=>{
 const path={type:'road',points:[[0,0,0],[10,0,0]],width:2};
 const world={data:{paths:[path,{...path,type:'steps',points:[[2,0,0],[2,0,5]]}]},production:{base:{vegetation:{isLawn:(x:number)=>x>5}}}} as unknown as CampusWorld;
 assert.equal(footSurface(world,2,0),'stairs');
 assert.equal(footSurface(world,8,0),'concrete');
 assert.equal(footSurface(world,9,4),'grass');
 assert.equal(footSurface(world,0,4),'stone');
});
test('leaf cutout keeps non-MSAA discard and calibrated specular is opt-in',()=>{
 for(const calibrated of [true,false]){
  const material=new MeshStandardMaterial({alphaTest:.4});
  material.userData.calibratedLeaf=calibrated;
  foliageLighting(material);
  const shader={fragmentShader:'#include <alphatest_fragment>\n#include <lights_physical_fragment>',uniforms:{}};
  material.onBeforeCompile(shader as never,{} as WebGLRenderer);
  const halfWidth='max(.025,.65*fwidth(diffuseColor.a))';
  assert.ok(shader.fragmentShader.includes(`alphaTest - ${halfWidth}, alphaTest + ${halfWidth}`));
  assert.match(shader.fragmentShader,/if \( diffuseColor\.a < alphaTest \) discard/);
  assert.match(shader.fragmentShader,/discard/);
  assert.equal(shader.fragmentShader.includes('specularColor*=.30'),calibrated);
 }
});

test('stride cadence is independent of display rate, with no footfall on still or teleport frames',()=>{
 for(const speed of [2,4.5,9]){
   const count=(hz:number)=>Math.floor(hz*10*strideProgress(speed/hz,1/hz));
   assert.equal(count(60),count(144));
   assert.ok(count(60)>15&&count(60)<=36);
 }
 assert.equal(strideProgress(0,.02),0);
 assert.equal(strideProgress(10,.02),0);
});
