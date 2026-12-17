import fs from 'node:fs';
import path from 'node:path';
const results={};
for(const phase of ['before','review',process.argv[2]||'final']){
 const grid=JSON.parse(fs.readFileSync(path.join(import.meta.dirname,phase,'grid.json')));
 const entry=results[phase]={};
 for(const [name,select] of Object.entries({
  square:(x,z)=>x>=162&&x<=181&&z>=57&&z<=75,
  west:(x,z)=>x>181&&x<=186&&z>=61&&z<69,
  foot:(x,z)=>Math.hypot(x-200.365,z-80.263)<2.4
 })){
  const values=[];
  grid.forEach(([x,z,y,h,r,id],i)=>{
   for(const b of [grid[i+1],grid[i+59]]){
    if(!b||!select(x,z)||!select(b[0],b[1])||id===b[5]||r==null||b[4]==null||[id,b[5]].some(n=>n?.startsWith('stair')))continue;
    const dy=(r-y)-(b[4]-b[2]);
    values.push(Math.abs(dy));
   }
  });
  entry[name]={pairs:values.length,mean:values.reduce((a,b)=>a+b)/values.length,over5cm:values.filter(d=>d>.05).length,max:Math.max(...values)};
 }
}
console.log(results);
fs.writeFileSync(path.join(import.meta.dirname,'seams-'+(process.argv[2]||'final')+'.json'),JSON.stringify(results,null,2));

