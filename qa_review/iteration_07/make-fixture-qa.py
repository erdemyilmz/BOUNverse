from pathlib import Path
s=Path('qa_review/iteration_07/walk-routes.mjs').read_text()
prefix=s[:s.index('const c=JSON.parse')]
helpers=s[s.index('report.routes=[]'):s.index('try{await page.goto')]
fixture='''
const fixture={schemaVersion:1,origin:{lat:0,lon:0,elevation:0},spawn:{x:0,y:.1,z:0},terrain:{},buildings:[{id:'building',name:'fixture',footprint:[[14,0],[18,0],[18,6],[14,6]],height:8,baseY:0}],paths:[],vegetation:[],landmarks:[],assets:[],
areas:[{id:'terrace',kind:'terrace',polygon:[[-3,10],[11,10],[11,18],[-3,18]],levelY:2,material:'stone'}],
connections:[{id:'test-steps',kind:'staircase',points:[[0,0,0],[0,1,4],[0,1,6],[0,2,10]],width:2.4,stepCount:12,landings:[[4,6]],collisionMode:'ramp'},{id:'test-ramp',kind:'ramp',points:[[8,0,0],[8,2,10]],width:2.4}],
structures:[{id:'retaining',kind:'retaining_wall',line:[[-5,0,0],[-5,0,10]],height:3,thickness:.5,openings:[[4,6]]},{id:'fence',kind:'fence',line:[[12,0,8],[18,0,8]],height:2,openings:[[2,4]]},{id:'rail',kind:'railing',line:[[-3,2,18],[11,2,18]],height:1.1}],
playableBoundary:{polygon:[[-20,-20],[20,-20],[20,20],[-20,20]]}};
await page.route('**/campus/campus.json',r=>r.fulfill({json:fixture}));
const routes=fixture.connections.map(c=>({id:c.id,points:c.points}));
'''
run='''
try{
await page.goto('http://127.0.0.1:5173/?dev=1');await page.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:120000});await page.click('#explore');await page.waitForFunction(()=>!!document.pointerLockElement);await page.mouse.move(mouseX,720);
for(const route of routes)for(let i=1;i<=3;i++)for(const reverse of [false,true])await walk(route,reverse,i);
async function straight(id,points,ms,check){await pose(points);await page.keyboard.down('KeyW');await page.waitForTimeout(ms);await page.keyboard.up('KeyW');const end=await state();const pass=check(end.position);report.routes.push({id,pass,end});console.log(id,pass,end.position);await save();return end;}
await straight('wall-blocked',[[-8,0,2],[-2,0,2]],3500,p=>p.x<-5.45);
await straight('wall-opening',[[-8,0,5],[-2,0,5]],1900,p=>p.x>-4.5);
await straight('building-blocked',[[12,0,3],[19,0,3]],3500,p=>p.x<13.7);
await straight('world-boundary',[[0,0,-17],[0,0,-25]],3500,p=>p.z>-19.8&&p.z<-19);
await straight('fence-blocked',[[13,0,6],[13,0,10]],3500,p=>p.z<7.7);
await straight('fence-opening',[[15,0,7.1],[15,0,10]],700,p=>p.z>8.4);
await pose([[0,1,5],[0,2,10]]);await page.evaluate(()=>window.bounverse.setCollisionDebug(true));await page.waitForTimeout(1500);report.diagnostics=await state();await page.screenshot({path:path.join(root,phase,'collision-overlay.png')});
await inspect(`for(const r of world.infrastructure.records)if(r.id==='test-steps')physics.removeCollider(r.collider,true);return true;`);await page.waitForTimeout(1500);report.missingGroundDiagnostic=await state();await page.screenshot({path:path.join(root,phase,'missing-ground-diagnostic.png')});
report.minimap=[];for(const viewport of [{width:1440,height:1000},{width:800,height:700},{width:390,height:844}]){await page.setViewportSize(viewport);await page.waitForTimeout(400);report.minimap.push(await page.evaluate(()=>{const c=document.querySelector('#minimap'),r=c.getBoundingClientRect();return {viewport:[innerWidth,innerHeight],backing:[c.width,c.height],css:[r.width,r.height],scaleX:c.width/r.width,scaleY:c.height/r.height};}));}
await cdp.send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:2,mobile:false});await page.waitForTimeout(500);report.minimap.push(await page.evaluate(()=>{const c=document.querySelector('#minimap'),r=c.getBoundingClientRect();return {viewport:[innerWidth,innerHeight],dpr:devicePixelRatio,backing:[c.width,c.height],css:[r.width,r.height],scaleX:c.width/r.width,scaleY:c.height/r.height};}));
report.finished=new Date().toISOString();await save();if(report.routes.some(r=>!r.pass))throw Error('Fixture traversal failure');
}catch(e){report.fatal=e.stack;await save();throw e;}finally{await browser.close();}
'''
Path('qa_review/iteration_07/fixture-qa.mjs').write_text(prefix+fixture+helpers+run)
