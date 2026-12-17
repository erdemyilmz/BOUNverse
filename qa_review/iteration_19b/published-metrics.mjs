import fs from 'node:fs';
import path from 'node:path';
const dir=import.meta.dirname,read=file=>JSON.parse(fs.readFileSync(path.join(dir,file)));
const result={};
for(const name of ['interactive','recorded']){
 const file=name==='showcase'?'showcase/walking-recorded.json':'published/walking-'+name+'.json';if(!fs.existsSync(path.join(dir,file)))continue;
 const r=read(file);
 result[name]={pass:r.pass,audio:r.audio,rotations:r.rotations,walks:r.walks.map(w=>{
 const dt=w.frames.toSorted((a,b)=>a-b),q=f=>+dt[Math.floor(dt.length*f)].toFixed(2);
 return {pass:w.pass,reverse:w.reverse,ms:w.sampleEnd-w.sampleStart,frames:dt.length,meanFps:+(dt.length*1000/dt.reduce((a,b)=>a+b,0)).toFixed(1),p95:q(.95),p99:q(.99),max:+dt.at(-1).toFixed(2),over50:dt.filter(x=>x>50).length,over500:dt.filter(x=>x>500).length};
 })};
}
const after=read('shared-details.json'),old=read('../iteration_18b/after.json');
result.parity=after.captures.map(({state:s,name})=>{
 const prev=old.captures.find(c=>c.name===name)?.state;
 if(!prev)return;
 return [name,JSON.stringify(prev.camera)===JSON.stringify(s.camera),prev.environment.lighting.quality,s.environment.lighting.quality];
}).filter(Boolean);
const samples=after.stair.samples;
result.stair={probes:samples.length,terrainHits:samples.filter(p=>p.terrain!=null).length,above:samples.filter(p=>p.terrain>p.stair).length,aboveUnmasked:samples.filter(p=>p.terrain>p.stair&&p.mask!==255).length,max:Math.max(...samples.filter(p=>p.terrain!=null).map(p=>p.terrain-p.stair))};
if(fs.existsSync(path.join(dir,'shared/report.json')))result.startup=read('shared/report.json').runs.map(r=>({walk:r.walk,ready:r.ready,resources:r.timing.resources.length,transfer:['/campus/production/','/environment/lawn19/','/environment/audio/','/environment/production/trees19/',''].map(k=>[k,r.timing.resources.filter(a=>a[0].includes(k)).reduce((sum,a)=>sum+a[1],0)])}));
fs.writeFileSync(path.join(dir,'published-metrics.json'),JSON.stringify(result,null,2));console.log(result.interactive.walks,result.parity,result.recorded?.walks,result.startup);
