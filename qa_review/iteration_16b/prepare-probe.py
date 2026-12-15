from pathlib import Path
root=Path(__file__).parent
s=Path('qa_review/iteration_15b/mesh-pipeline.mjs').read_text(encoding='utf8').split('const campus=JSON.parse')[0]
s=s.replace("path.resolve('qa_review/iteration_15b')","path.resolve('qa_review/iteration_16b')").replace("'mesh-pipeline'","'initial-probe'")
s+=r'''
try{
 await page.goto('http://127.0.0.1:5173/?nextgen=1&dev=1');await page.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:120000});await page.click('#explore');
 await page.waitForFunction(()=>{const s=window.bounverse.getState().environment.nextgen;return s.vegetation.error||s.vegetation.ready&&s.meshes.every(m=>m.loaded||m.error);},null,{timeout:120000});await page.waitForTimeout(8000);
 for(const [name,p]of [['quad',headings[25]],['approach',headings[75]],['passage',headings[95]],['closeup',headings[108]],['court',{x:226.8,z:77.5,yaw_deg:-90}]]){await pose(p);await capture(name);}
 report.lightAudit=await inspect(`return {hemisphere:lighting.hemisphere.intensity,sun:lighting.sun.intensity,environment:scene.environmentIntensity,materials:world.nextgen.meshes.entries.flatMap(e=>{const a=[];e.root?.traverse(o=>{if(o instanceof T.Mesh)a.push({color:o.material.color?.toArray(),map:o.material.map?.colorSpace,normal:o.material.normalScale?.toArray(),ao:o.material.aoMapIntensity});});return a;}),foliage:[...world.nextgen.vegetation.hedges.values()].flat().map(h=>({name:h.source.name,material:h.source.material.name,box:new T.Box3().setFromObject(h.source).getSize(new T.Vector3()).toArray()}))};`);
 await pose(headings[95]);await inspect('lighting.hemisphere.intensity=2.4;return true;');await capture('sky-fill-diagnostic');
 report.finished=new Date().toISOString();await save();
}catch(e){report.fatal=e.stack;await save();throw e;}finally{await context.close();await browser.close();}
'''
(root/'initial-probe.mjs').write_text(s,encoding='utf8')
