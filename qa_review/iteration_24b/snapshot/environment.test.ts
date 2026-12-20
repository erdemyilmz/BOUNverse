import {test} from 'node:test';import assert from 'node:assert/strict';
import {surfaceMeters,pathSurface} from './environment-materials';
import {treeAppearance,lodRanges,stableSeed} from './environment-vegetation';
import {qualitySettings} from './environment-lighting';
test('surface bindings preserve metre-based texture sizes and distinguish pavement from roads',()=>{
  assert.equal(surfaceMeters.grass,1.4);assert.equal(surfaceMeters.asphalt,3);assert.equal(surfaceMeters.cobblestone,1.5);
  assert.equal(pathSurface('road'),'asphalt');assert.equal(pathSurface('service'),'asphalt');assert.equal(pathSurface('footway'),'stone');assert.equal(pathSurface('path'),'cobblestone');assert.equal(pathSurface('pedestrian'),'concrete');
});
test('appearance selection is deterministic and respects explicit records without species inference',()=>{
  assert.equal(stableSeed('sample'),stableSeed('sample'));assert.equal(treeAppearance('pine','sample'),'conifer');assert.equal(treeAppearance('umbrella','sample'),'umbrella');assert.equal(treeAppearance('broadleaf','sample'),'broadleaf');
  const appearances=new Set(Array.from({length:50},(_,i)=>treeAppearance('tree','plant-'+i)));assert.equal(appearances.size,3);
});
test('LOD transitions partition coverage continuously; there is no cone or empty distant level',()=>{
  let previous=lodRanges(0,42,130);
  for(let d=0;d<600;d+=.2){const ranges=lodRanges(d,42,130);assert.ok(Math.abs(ranges.reduce((sum,[lo,hi])=>sum+hi-lo,0)-1)<1e-12);ranges.forEach(([lo,hi],i)=>{assert.ok(hi>=lo);assert.ok(Math.abs(hi-previous[i][1])<.05);});previous=ranges;}
  assert.deepEqual(lodRanges(300,42,130),[[0,0],[0,0],[0,1]]);
});
test('graphics presets have a single explicit Balanced shadow policy and ordered LOD budgets',()=>{
  assert.equal(qualitySettings.medium.shadowSize,2048);assert.equal(qualitySettings.low.shadows,false);assert.ok(qualitySettings.high.shadowSize>qualitySettings.medium.shadowSize);assert.ok(qualitySettings.low.nearTrees<qualitySettings.medium.nearTrees);assert.ok(qualitySettings.high.farTrees>qualitySettings.medium.farTrees);
});
