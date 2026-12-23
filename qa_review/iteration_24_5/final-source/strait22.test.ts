import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import {distantGeometry} from './strait22';

test('distant instancing preserves every triangle corner and winding after welding',()=>{
 const originals={
  box:new T.BoxGeometry().translate(0,.5,0),
  hip:new T.ConeGeometry(Math.SQRT1_2,1,4).rotateY(Math.PI/4).translate(0,.5,0),
  crown:new T.IcosahedronGeometry(1,0),
 };
 for(const kind of ['box','hip','crown'] as const){
  const original=originals[kind], packed=distantGeometry(kind);
  assert.equal(packed.attributes.position.count,{box:8,hip:6,crown:12}[kind]);
  const expected=(original.index?original.toNonIndexed():original).attributes.position.array;
  const actual=packed.toNonIndexed().attributes.position.array;
  assert.equal(actual.length,expected.length);
  for(let i=0;i<actual.length;i++)assert.ok(Math.abs(actual[i]-expected[i])<1e-6);
 }
});
