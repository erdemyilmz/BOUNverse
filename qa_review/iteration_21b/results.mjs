import fs from 'node:fs';
process.chdir(import.meta.dirname);
const read=f=>fs.existsSync(f+'.json')?JSON.parse(fs.readFileSync(f+'.json','utf8')):null;
const round=x=>Math.round(x*10)/10;
const out={};
for(const name of ['initial','final','disk','current']){
 out[name]=read(name)?.runs.map(r=>{
  const {resources,memory}=read(name+'/'+r.kind);
  const campus=resources.filter(a=>a[0].startsWith('/campus/'));
  return [r.kind,round(r.walk/1000),round(r.ready/1000),round(r.bytes/1e6),round(campus.reduce((n,a)=>n+a[1],0)/1e6),round(memory.heap/1e6),...Object.values(memory.renderer),memory.programs];
 });
}
for(const key of ['hall','south','square','hall21','south21','square21']){
 const r=read(key+'/walking-interactive');
 if(!r)continue;
 out[key]=[r.pass,r.rotations?.map(a=>round(a.final-a.initial)),...r.walks.map(w=>{
  const dt=w.frames.toSorted((a,b)=>a-b),q=n=>round(dt[Math.floor(n*dt.length)]);
  return [dt.length,round(dt.length*1000/dt.reduce((a,b)=>a+b)),q(.5),q(.95),q(.99),round(dt.at(-1)),dt.filter(d=>d>50).length,w.samples.filter(s=>!s.grounded).length,w.samples.length,round(Math.max(...w.samples.map(s=>s.heap))/1e6),w.memory,w.pass,w.samples.every(s=>s.inside)];
 })];
}
const scan=read('scan');
if(scan?.probes){
 const jumps=scan.probes.flatMap(row=>row.slice(1).map((b,i)=>[Math.abs(row[i][4]-b[4]),row[i],b])).sort((a,b)=>b[0]-a[0]);
 for(const [name,x,z] of [['west',183,65],['foot',200.365,80.263],['square',171,66]]){
  const local=jumps.filter(([,a])=>Math.hypot(a[0]-x,a[1]-z)<(name==='square'?9.9:3));
  out['scan-'+name]=[local.length,local.filter(a=>a[0]>.05).length,local[0]];
 }
}
console.log(JSON.stringify(out));fs.writeFileSync('results.json',JSON.stringify(out,null,2));
