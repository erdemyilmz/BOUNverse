from pathlib import Path
root=Path(__file__).parent
s=(root/'initial-probe.mjs').read_text(encoding='utf8').split('try{\n await page.goto')[0].replace("'initial-probe'","'extra-views'")
s+=r'''
try{
 await page.goto('http://127.0.0.1:5173/?nextgen=1');await page.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:120000});await page.click('#explore');await page.waitForFunction(()=>window.bounverse.getState().environment.nextgen.vegetation.grassReady&&window.bounverse.getState().environment.nextgen.meshes.every(m=>m.loaded),null,{timeout:120000});
 const prototype=JSON.parse(await fs.readFile(path.join(root,'attempts/prototype-hedges-and-court/walking-recorded.json'))),lawn=prototype.captures.find(c=>c.name==='lawn-lateral').state;
 const poses=[['court',{x:226.8,z:77.5,yaw_deg:-90},-.055],['bosphorus',{x:226.8,z:77.5,yaw_deg:90},-.1],['masonry-close',headings[108],-.055],['sunlit-passage',headings[95],-.055],['grass-close',{...lawn.position,yaw_deg:-lawn.camera.rotation[1]*180/Math.PI},-.65],['cafe',headings[137],-.2]];
 for(const [name,p,look]of poses){await pose(p);await inspect(`pitch=${look};return true;`);for(const mode of ['architectural','nextgen']){await page.evaluate(m=>window.bounverse.setVisualMode(m),mode);await page.waitForTimeout(1800);await capture(name+'-'+mode);}}
 report.pass=!report.errors.length&&!report.consoleErrors.length&&!report.failures.length;report.finished=new Date().toISOString();await save();if(!report.pass)throw Error('Extra view console/network error');
}catch(e){report.fatal=e.stack;await save();throw e;}finally{await context.close();await browser.close();}
'''
(root/'extra-views.mjs').write_text(s,encoding='utf8')
