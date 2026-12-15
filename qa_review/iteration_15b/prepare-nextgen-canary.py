from pathlib import Path
root = Path(__file__).parent
prefix = (root/'mesh-pipeline.mjs').read_text(encoding='utf8').split('const campus=JSON.parse')[0].replace("'mesh-pipeline'", "'nextgen-publication'")
tail = r'''
const proposed=JSON.parse(await fs.readFile(path.join(root,'nextgen-proposed-registry.json')));
await page.route('**/reconstruction-assets/*_photo*.glb',async r=>r.fulfill({body:await fs.readFile(path.join('frontend/public/campus/nextgen',path.basename(new URL(r.request().url()).pathname))),contentType:'model/gltf-binary'}));
try{
 await page.goto('http://127.0.0.1:5173/?dev=1');await page.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:120000});
 await page.click('#explore');await pose(headings[95]);await capture('architecture-passage');
 report.beforeColliders=(await state()).colliders;
 // Explicit browser-only experimental fixture. The publication is not marked validated.
 await inspect(`world.alignedMeshes.entries=${JSON.stringify(proposed.zones)}.map(zone=>({zone,level:-1,loading:false,error:'',request:0}));return true;`);
 await page.waitForFunction(()=>window.bounverse.getState().environment.photogrammetry.filter(e=>e.loaded).length===2,null,{timeout:90000});
 await capture('nextgen-lit-passage');
 await pose(headings[108]);await capture('nextgen-lit-closeup');
 await rotate(Math.PI);await capture('nextgen-lit-reverse');
 report.loaded=await state();report.afterColliders=report.loaded.colliders;
 report.meshMasks=await inspect('return world.alignedMeshes.masks.size;');
 report.pass=report.beforeColliders===report.afterColliders&&report.meshMasks>0&&report.loaded.environment.photogrammetry.every(e=>e.loaded&&!e.error);
 report.fixture='Browser-only loading of experimental nextgen building GLBs through the implemented mesh lifecycle. Both entries remain validated:false. No registry/source/physics edits. Ground-detail overlay not enabled without a ground intersection review.';
 await inspect(`for(const e of world.alignedMeshes.entries)if(e.root)e.root.traverse(o=>{if(o instanceof T.Mesh){const list=Array.isArray(o.material)?o.material:[o.material];const next=list.map(m=>new T.MeshBasicMaterial({map:m.map,color:m.color,side:m.side}));o.material=Array.isArray(o.material)?next:next[0];}});return true;`);
 await pose(headings[95]);await capture('nextgen-as-filmed-unlit-diagnostic');
 report.materialDiagnostic='Unlit override is browser-only, as suggested by the publisher for baked photographed lighting. It is not a production material change.';
 await inspect(`const ids=new Set(world.alignedMeshes.entries.flatMap(e=>e.zone.replaceAssetIds));for(const root of world.alignedMeshes.roots)if(ids.has(root.userData.assetId))root.traverse(o=>{if(o instanceof T.Mesh)o.visible=false;});return true;`);
 await capture('nextgen-unlit-original-meshes-hidden-diagnostic');
 report.instancedMask=await inspect(`const root=new T.Group();root.userData.assetId='arch-BSC-021';const geometry=new T.PlaneGeometry(5,5),material=new T.MeshBasicMaterial({color:0xff0000}),mesh=new T.InstancedMesh(geometry,material,2);mesh.setMatrixAt(0,new T.Matrix4().makeTranslation(191,-10,100));mesh.setMatrixAt(1,new T.Matrix4().makeTranslation(291,-10,100));root.add(mesh);world.alignedMeshes.register(root);const scene=new T.Scene();scene.add(root);const cam=new T.OrthographicCamera(-70,70,10,-10,.1,100);cam.position.set(241,-10,120);cam.lookAt(241,-10,100);const target=new T.WebGLRenderTarget(128,32),oldTarget=renderer.getRenderTarget(),clear=renderer.getClearColor(new T.Color()),alpha=renderer.getClearAlpha(),pixels=new Uint8Array(128*32*4);try{renderer.setRenderTarget(target);renderer.setClearColor(0x000000,1);renderer.clear();renderer.render(scene,cam);renderer.readRenderTargetPixels(target,0,0,128,32,pixels);const left=pixels[(16*128+18)*4],right=pixels[(16*128+110)*4];return {insideRed:left,outsideRed:right,pass:left<5&&right>200};}finally{renderer.setRenderTarget(oldTarget);renderer.setClearColor(clear,alpha);world.alignedMeshes.release(root);mesh.dispose();geometry.dispose();material.dispose();target.dispose();}`);
 if(!report.instancedMask.pass)throw Error('Instanced replacement mask failed actual GPU pixel test');
 report.finished=new Date().toISOString();await save();
 if(!report.pass)throw Error('Nextgen canary failed');
}catch(e){report.fatal=e.stack;await save();throw e;}finally{await context.close();await browser.close();}
'''
(root/'nextgen-publication.mjs').write_text(prefix+tail,encoding='utf8')
