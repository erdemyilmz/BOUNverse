import fs from 'node:fs';
import assert from 'node:assert/strict';
import {chromium} from '../../frontend/node_modules/@playwright/test/index.mjs';
import {pathToFileURL} from 'node:url';
process.chdir(import.meta.dirname);
const target=process.argv[2]||'live';
const read=p=>JSON.parse(fs.readFileSync(p+'.json'));
const views={anderson:'Anderson Hall · lawn approach',garden:'Anderson garden and terraces',hamlin:'Hamlin Hall',washburn:'Washburn Hall',passage:'Hamlin–Washburn passage',strait:'Bosphorus · elevated inspection',bake:'Passage · baked indirect'};
const results=[];
const published=target.startsWith('live');
let html=`<!doctype html><meta charset=utf-8><title>BOUNverse · matched views</title><style>body{margin:0 auto;max-width:2560px;background:#0b1e23;color:#fff;font:16px system-ui}h1,p,h2{margin:18px 2%}h2{font-size:22px}p{color:#bfdbdb}section{padding-top:6px;border-top:1px solid #527576}article{display:grid;grid-template-columns:1fr 1fr;gap:2px}img{display:block;width:100%}b{display:block;padding:10px 4%;background:#174149}summary{padding:14px;cursor:pointer}</style><h1>BOUNverse · matched views</h1><p>Balanced · 1280 × 800 · 62° vertical field of view · identical world coordinates and rotations. Click an image to inspect the original. Wind, water and the HUD continue to animate.</p>`;
for(const [id,title] of Object.entries(views)){
 const extra=['anderson','passage','strait'].includes(id)?'':'extra';
 const paths=target==='liveFinal'?['localFinal',target].map(f=>f+'/'+id):['local'+extra,target+extra].map(f=>f+'/'+id);
 const states=paths.map(read),[a,b]=states;
 assert.deepEqual(a.camera,b.camera);assert.deepEqual(a.transition.committed,b.transition.committed);
 const item={id,camera:a.camera,settings:a.transition.committed,states:[]};
 for(const s of states){
 const p=s.environment.production,l=s.environment.lighting;
 assert.equal(s.transition.committed.mode,id==='bake'?'production-baked':'production');
 assert(!s.isDemo&&p.enabled&&!p.error&&p.ground.ready&&p.wind.enabled&&l.hdrReady&&l.shadows&&!p.loading.compressionFallbacks.length);
 assert(!p.landscape.error&&!p.atmosphere.contextError&&p.atmosphere.geographic);
 assert(!p.buildings.some(b=>b.error));
 if(id==='bake')assert(p.lightmaps.applied>0&&!p.lightmaps.error);
 const {loadMs,...lighting}=l;
 item.states.push({lighting,colliders:s.colliders,buildings:p.buildings.map(b=>[b.id,b.visible,b.level]),landscape:p.landscape,lightmaps:p.lightmaps.applied,publication:p.publication,wind:p.wind.enabled,structures:p.atmosphere.geographic.structures});
 }
 const [left,right]=item.states;
 for(const k of Object.keys(left))if(k!=='colliders'&&JSON.stringify(left[k])!==JSON.stringify(right[k]))console.log(id,'inspect',k);
 results.push(item);
 const pair=(name,label)=>'<div><b>'+label+'</b><a href="'+name+'.png"><img src="'+name+'.png"></a></div>';
 html+='<section id="'+id+'"><h2>'+title+'</h2><p>XYZ '+a.camera.position.map(n=>n.toFixed(3)).join(' / ')+' m · pitch and yaw '+a.camera.rotation.slice(0,2).join(' / ')+' rad</p><article>'+pair(paths[0],'Local Production')+pair(paths[1],published?'bounverse.github.io':'Static candidate')+'</article></section>';
 if(!extra)html+='<details><summary>Previous public version</summary>'+pair('before/'+id,'Architectural preview · a4c296c')+'</details>';
}
const file=published?'index.html':'review.html';
fs.writeFileSync(file,html);
const browser=await chromium.launch({executablePath:process.env.BOUNVERSE_CHROMIUM});
try{
 const page=await browser.newPage({viewport:{width:1920,height:1150}});
 await page.setContent(html.replace(/<img src="([^"]+.png)"/g,(_,p)=>'<img src="data:image/png;base64,'+fs.readFileSync(p).toString('base64')+'"'));
 for(const r of results){
 const row=page.locator('#'+r.id);
 r.meanAbsoluteRGB=await row.evaluate(async el=>{
 const images=[...el.querySelectorAll('img')];await Promise.all(images.map(i=>i.decode()));
 const c=document.createElement('canvas');c.width=1280;c.height=800;const ctx=c.getContext('2d',{willReadFrequently:true});
 const [a,b]=images.map(i=>{ctx.drawImage(i,0,0);return ctx.getImageData(0,0,1280,800).data});
 let sum=0;for(let j=0;j<a.length;j++)if(j%4!==3)sum+=Math.abs(a[j]-b[j]);
 return sum/(1280*800*3);
 });
 console.log(r.id,r.meanAbsoluteRGB);
 await row.screenshot({path:target+'-'+r.id+'.png'});
 }
 fs.writeFileSync(target+'-metrics.json',JSON.stringify(results,null,2));
}finally{await browser.close()}
