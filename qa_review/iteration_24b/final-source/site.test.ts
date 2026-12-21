import {test} from 'node:test';
import assert from 'node:assert/strict';
import {recommend,resolveAsset} from './site';
test('static assets stay inside the configured immutable prefix',()=>{
 const root='https://example.test/BOUNverse/content/v1/';
 for(const suffix of ['campus/terrain.glb','environment/leaf.ktx2','environment/basis.wasm','reconstruction-assets/model.spz?x=1']){
  assert.equal(resolveAsset('/'+suffix,root),root+suffix);
 }
 for(const url of ['blob:uuid','data:image/png,abc','https://other.test/asset'])assert.equal(resolveAsset(url,root),url);
 assert.throws(()=>resolveAsset('/campus/../../outside',root));
});
test('a weak device signal takes priority over core count',()=>{
 assert.equal(recommend(4,16,16384),'low');
 assert.equal(recommend(8,8,8192),'medium');
 assert.equal(recommend(8,12,16384),'high');
});
