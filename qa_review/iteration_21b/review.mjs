import fs from 'node:fs';
import assert from 'node:assert/strict';
process.chdir(import.meta.dirname);
const read=n=>JSON.parse(fs.readFileSync(n+'.json'));
const before=read('before'),after=read('landscape');
assert.ok(after.pass);assert.equal(after.captures.length,14);
const pairs=after.captures.map(({name,state},i)=>{
 assert.equal(before.captures[i].name,name);
 assert.deepEqual(state.camera,before.captures[i].state.camera);
 const p=state.environment.production;
 assert.equal(p.publication.step,'21A');assert.equal(p.landscape.error,'');
 assert.ok(p.landscape.meshes.every(m=>m.lod&&!m.error));
 assert.ok(!p.library.assets.some(a=>a.error));assert.ok(p.ground.ready);
 return {name,camera:state.camera,pending:p.loading.preparation.pending,landscape:p.landscape.meshes};
});
fs.writeFileSync('camera-pairs.json',JSON.stringify(pairs,null,2));
const gallery=`<!doctype html><html lang="en"><meta charset="utf-8"><title>BOUNverse • Step 21B</title>
<style>body{margin:4vw;background:#101a1f;color:#f3eee4;font:16px/1.5 system-ui}h1{font:normal 40px Georgia}h2{margin:2em 0 .5em}div{display:grid;grid-template-columns:1fr 1fr;gap:1vw}img,video{width:100%;display:block}img{max-height:85vh;object-fit:contain}a{color:#b2e6ce}header{display:grid;grid-template-columns:1fr 1fr;position:sticky;top:0;background:#101a1f;padding:12px 0;border-bottom:1px solid #637e75}nav{display:flex;gap:1em;flex-wrap:wrap}h2{scroll-margin-top:70px}</style>
<h1>BOUNverse · Landscape review</h1><p>Production daylight, Balanced · 1600 × 900. The last pair uses the existing portrait photo control. Select an image to inspect the original capture.</p>
<nav>${pairs.map(({name})=>'<a href="#'+name+'">'+name+'</a>').join('')}<a href="#walking">Walks</a></nav>
<header><strong>20B · 20A publication</strong><strong>21B · 21A publication</strong></header>
${pairs.map(({name,camera})=>'<h2 id="'+name+'">'+name+' · '+camera.fov.toFixed(1)+'°</h2><div>'+['before','landscape'].map(p=>'<a href="'+p+'/'+name+'.png"><img loading="lazy" alt="'+name+' '+p+'" src="'+p+'/'+name+'.png"></a>').join('')+'</div>').join('')}
<h2 id="walking">Two-way walks · Ultra · 2560 × 1440</h2><div>${['hall21','square21'].map((p,i)=>'<section><h3>'+['Anderson Hall','Güney Meydan to the café'][i]+'</h3><video preload="none" controls src="'+p+'/walk.mp4"></video><a href="'+p+'/rotation-1.mp4">First turn</a> · <a href="'+p+'/rotation-2.mp4">Second turn</a></section>').join('')}</div></html>`;
fs.writeFileSync('index.html',gallery);
