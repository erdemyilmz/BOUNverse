import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import {Residency,renderBytes} from './residency';
import {SceneTransition} from './scene-transition';

test('dormant LODs evict oldest, transfer ownership once, and respect lower presets',()=>{
 const released:string[]=[];
 const r=new Residency<string>(10,s=>released.push(s));
 r.put('a','alpha',6);r.put('b','beta',5);
 assert.deepEqual(released,['alpha']);assert.equal(r.bytes,5);
 assert.equal(r.take('b'),'beta');assert.equal(r.take('b'),undefined);
 r.put('c','oversize',11);r.put('b','beta',5);r.trim(0);
 assert.deepEqual(released,['alpha','oversize','beta']);assert.equal(r.bytes,0);
});
test('render estimate counts buffers once and includes mip data',()=>{
 const tex=new T.DataTexture(new Uint8Array(256),8,8);
 const mesh=new T.Mesh(new T.BoxGeometry(),new T.MeshStandardMaterial({map:tex}));
 const group=new T.Group().add(mesh,mesh.clone());
 assert.equal(renderBytes(group),renderBytes(mesh));
 const size=renderBytes(mesh);mesh.material.map=null;
 assert.ok(size-renderBytes(mesh)>=256);
});
test('only the latest request reveals and a failed request restores the prior mode',async()=>{
 const button={hidden:true,onclick:()=>{}},label={textContent:''};
 const panel={querySelector:(name:string)=>name==='button'?button:label,
  getBoundingClientRect:()=>{},classList:{add:()=>{},remove:()=>{}},
  matches:()=>false,showPopover:()=>{},hidePopover:()=>{},hidden:false};
 const applied:string[]=[];
 const original=Object.getOwnPropertyDescriptor(globalThis,'window');
 Object.defineProperty(globalThis,'window',{value:globalThis,configurable:true});
 try{
  const s=new SceneTransition({mode:'base'},panel as unknown as HTMLElement,
   x=>applied.push(x.mode),x=>({ready:true,stage:'checking',detail:'',error:x.mode==='broken'?'broken':''}),
   async()=>{},()=>{},()=>{});
  await s.request({mode:'day'});
  const first=s.request({mode:'night'});
  const last=s.request({mode:'high'});
  assert.equal(await first,false);assert.equal(await last,true);
  assert.equal(await s.request({mode:'broken'}),false);
  assert.deepEqual(applied,['high','broken','high']);
  assert.equal(s.snapshot().committed.mode,'high');assert.equal(panel.hidden,true);
 }finally{if(original)Object.defineProperty(globalThis,'window',original);else Reflect.deleteProperty(globalThis,'window');}
});
