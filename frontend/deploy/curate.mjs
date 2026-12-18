// Local, explicit review step. Never run this in the Pages workflow.
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
process.chdir(path.resolve(import.meta.dirname,'..'));
const read=name=>fs.readFileSync('public/'+name);
const site='pages-input/';
const inventory={};
function save(name,bytes,rights){
 assert(/^[\w./-]+$/.test(name)&&!name.includes('..')&&!inventory[name]);
 fs.mkdirSync(path.dirname(site+name),{recursive:true});
 fs.writeFileSync(site+name,bytes);
 inventory[name]={sha256:createHash('sha256').update(bytes).digest('hex'),rights};
}
const map='ODbL + GEDTM30 CC BY 4.0';
const authored='BOUNverse procedural geometry, ODbL + GEDTM30';
const campus=JSON.parse(read('campus/campus.json'));
delete campus.representations;
delete campus.topographyDeferred;
for(const [i,item] of campus.structures.entries())if(item.id.startsWith('rail-video-'))item.id='rail-estimated-'+i;
campus.assets=campus.assets.filter(a=>a.type!=='reconstruction');
save('campus/campus.json',JSON.stringify(campus,(key,value)=>['source','evidence'].includes(key)?undefined:value),map);
save('campus/models/terrain/terrain.glb',read('campus/models/terrain/terrain.glb'),map);

for(const a of campus.assets){
 for(const url of [a.url,a.colliderUrl].filter(Boolean)){
  assert(/^models\/(buildings|stairs|guney|architecture)\/[\w-]+\.glb$/.test(url));
  const name='campus/'+url,b=read(name);
  if(url.includes('/architecture/')){
   assert(/^models\/architecture\/BSC-(018|021|023|050|057)(_collider)?\.glb$/.test(url));
   save(name,b,authored+' + Jwslubbock masonry derivatives CC BY-SA 3.0');
  }
  else {
   const g=JSON.parse(b.subarray(20,20+b.readUInt32LE(12)));
   assert(url.includes('/guney/')||!g.images?.length);
   save(name,b,url.includes('/guney/')?authored:map);
  }
 }
}
for(const file of fs.readdirSync('public/environment',{recursive:true})){
 const f=file.replaceAll('\\','/'),name='environment/'+f;
 if(/^(sky\/daylight.hdr|materials\/(grass-macro|concrete|stone|asphalt|cobblestone)\/(color|arm|normal).jpg|materials\/lawn\/Grass004_1K-JPG_(Color|NormalGL|AmbientOcclusion|Roughness).jpg|audio\/[\w-]+.ogg)$/.test(f))save(name,read(name),'CC0');
 if(/^vegetation\/[\w-]+\.(jpg|png|glb|json)$/.test(f))save(name,read(name),'EZ-Tree MIT + CC0 bark');
}
const notice=fs.readFileSync('deploy/credits.txt','utf8')+'\n'+read('environment/licenses/ez-tree-MIT.txt')+'\n'+read('environment/audio/SOURCES.md').toString().split('##')[0];
save('campus/ATTRIBUTION.txt',notice,'Credits');
fs.writeFileSync('deploy/review.json',JSON.stringify(inventory,null,2)+'\n');
console.log(Object.keys(inventory).length,'candidate files. Review before authorizing release.');
