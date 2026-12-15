from pathlib import Path
root=Path(__file__).parent
p=root/'inspection.mjs';s=p.read_text(encoding='utf8');a=s.index('try{\n await page.goto')
s=s[:a]+r'''
try{
 await page.goto('http://127.0.0.1:5173/?nextgen=1');await page.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:120000});await page.click('#explore');await page.waitForFunction(()=>window.bounverse.getState().environment.nextgen.vegetation.grassReady&&window.bounverse.getState().environment.nextgen.meshes.every(m=>m.loaded),null,{timeout:120000});await page.mouse.move(mouseX,720);await page.waitForTimeout(6000);
 const campus=JSON.parse(await fs.readFile(path.resolve('qa_review/iteration_10/inputs/current-campus/campus.json')));
 for(const id of ['stair-osm-way-162852654','stair-osm-way-162852684','stair-osm-way-167449858']){const route=campus.connections.find(r=>r.id===id);for(const reverse of [false,true])await walkStair(route,reverse);}
 await pose({x:195.5,z:76.5},Math.atan2(-5.5,5.5),false);await page.waitForTimeout(1000);report.wall={start:await state(),contacts:[]};await page.keyboard.down('KeyW');for(let i=0;i<12;i++){await page.waitForTimeout(250);report.wall.contacts.push(await inspect(`const a=[];for(let i=0;i<controller.numComputedCollisions();i++){const h=controller.computedCollision(i);a.push({normal:h.normal1,point:h.witness1});}return a;`));}await page.keyboard.up('KeyW');report.wall.end=await state();await capture('washburn-wall-closeup');
 report.pass=report.walks.every(w=>w.pass);if(!report.pass)throw Error('Stair traversal failed');
 report.finished=new Date().toISOString();await save();
}catch(e){report.fatal=e.stack;await save();throw e;}finally{await context.close();await browser.close();}
'''
p.write_text(s,encoding='utf8')
# This diagnostic changed the sky fill only inside an isolated browser. Final QA
# uses the selected runtime lighting without that additional override.
p=root/'initial-probe.mjs';s=p.read_text(encoding='utf8');s=s.replace(" await pose(headings[95]);await inspect('lighting.hemisphere.intensity=2.4;return true;');await capture('sky-fill-diagnostic');",'');p.write_text(s,encoding='utf8')
print('Focused NextGen stair and wall drivers finalized')
