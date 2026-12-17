import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../../frontend/node_modules/three/build/three.module.js';
import {gradeAt,gradeWeight,gradeLegacyPaving} from '../../frontend/src/square-grade';
import {compressionIndex} from '../../frontend/src/production-assets';
import {reviewBuilding} from '../../frontend/src/facade-review';
import {Evening} from '../../frontend/src/evening';
import {slatBench} from '../../frontend/src/slat-bench';
import {readFileSync} from 'node:fs';
const manifest=JSON.parse(readFileSync('frontend/public/campus/production/manifest.json','utf8'));
test('bounded support changes retain the hill and stop before the mid-flight bank',()=>{
 for(const [x,z] of [[195.8,76.37],[160,80],[210,82],[80,42],[57,59],[159,60]])assert.equal(gradeAt(x,z,4,2),4);
 for(let x=163;x<180;x+=.25){
  assert.equal(gradeWeight(x,66),1);
  assert.equal(gradeAt(x,66,-13,-14),gradeAt(x,66,-13.8,-14));
  assert.ok(Math.abs(gradeAt(x,66,-13,-14)-gradeAt(x,66,-13,-14.1)-.1)<1e-7);
 }
 assert.ok(Math.abs(gradeAt(201.5,81.5,-17.6,-17.87)+17.855)<.001);
});
test('corrected visual paving never borrows a bake or rewrites a new publication',()=>{
 const g=new T.Group(),m=new T.Mesh(new T.PlaneGeometry(1,1).rotateX(-Math.PI/2).translate(170,-13,65));
 m.name='ground_concrete';g.add(m);
 gradeLegacyPaving(g,()=>-13.1);assert.equal(m.geometry.attributes.position.getY(0),-13);
 g.userData.productionSha256=manifest.ground.lods.lod0.sha256;
 gradeLegacyPaving(g,()=>-13.1);assert.equal(g.userData.productionBakeGeometryChanged,true);
});
test('current compression URL supersedes historical key order',()=>{
 assert.equal(compressionIndex(manifest),'production/compressed/v20/compressed.json');
 assert.equal(compressionIndex({compression:{step18:{index:'production/compressed/v8/index.json'},step19:{index:'production/compressed/v19/index.json'}}} as any),'production/compressed/v19/index.json');
});
test('per-LOD declared architecture dimensions and material gates',()=>{
 const g=new T.Group();g.add(new T.Mesh(new T.BoxGeometry(1,3,4),new T.MeshStandardMaterial({name:'ashlar'})));
 const a={...manifest.buildings[0],presentation:{lod0:{sizeM:[1,3,4],materials:['ashlar']}}};
 assert.deepEqual(reviewBuilding(g,a,'lod0').size,[1,3,4]);
 a.presentation.lod0.materials=['missing'];assert.throws(()=>reviewBuilding(g,a,'lod0'));
 a.presentation.lod0={sizeM:[1,3,5],materials:[]};assert.throws(()=>reviewBuilding(g,a,'lod0'));
});
test('bench is wider than tall and sits on its feet',()=>{
 const box=new T.Box3().setFromObject(slatBench()),d=box.getSize(new T.Vector3());
 assert.ok(d.x>1.8&&d.y<1&&d.z<.75&&Math.abs(box.min.y)<.001);
});
test('evening lights detach and restore the original background',()=>{
 const s=new T.Scene();s.fog=new T.FogExp2();const bg=s.background=new T.Color(0xeeeeee),e=new Evening(s);
 e.set(true);e.set(true);e.update(new T.DirectionalLight(),new T.HemisphereLight(),new T.Group());
 assert.equal(s.children.length,1);assert.notEqual(s.background,bg);e.set(false);assert.equal(s.background,bg);assert.equal(s.children.length,0);e.dispose();
});
