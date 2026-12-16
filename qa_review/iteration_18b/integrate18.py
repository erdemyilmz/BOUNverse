from pathlib import Path
p=Path('frontend/src/production-lightmaps.ts')
s=p.read_text();s=s.replace("const response=await fetch('/campus/'+e.url),bytes=", "const compressed=this.compression?.lightmap(e.url,e.sha256),file=compressed??e;const response=await fetch('/campus/'+file.url),bytes=").replace("hash!==e.sha256","hash!==file.sha256").replace("const loader=e.encoding==='rgbe'?", "const loader=compressed?this.compression!.loader:e.encoding==='rgbe'?")
p.write_text(s)
p=Path('frontend/src/production-library.ts');s=p.read_text();s="import {restoreWindAttributes,transformNativeBranch} from './production-compression';\n"+s
s=s.replace("if(this.accentsBuilt)return;", "if(this.accentsBuilt||this.entries.has('veg_lawn_short'))return;")
s=s.replace("if(geometry){box.union", "if(geometry){transformNativeBranch(geometry,o.matrixWorld);restoreWindAttributes(geometry,o.userData.windPivots);box.union")
s=s.replace("geometry.translate(-centre.x,-box.min.y,-centre.z);", "if(e.asset.wind?.layout!=='v1-final'){const shift=new T.Matrix4().makeTranslation(-centre.x,-box.min.y,-centre.z);geometry.applyMatrix4(shift);transformNativeBranch(geometry,shift);}")
s=s.replace("/leaf|leav|foliage|grass|needle/i", "/leaf|leav|foliage|grass|needle|veg18_atlas/i")
s=s.replace("authored:geometry.hasAttribute('_wind')", "authored:geometry.hasAttribute('_wind'),branchRig:geometry.hasAttribute('_branch'),profile:e.asset.wind")
s=s.replace("add(p.id,'shrub_02'", "add(p.id,this.entries.has('veg_shrub_low')?'veg_shrub_low':'shrub_02'")
s=s.replace("add(p.id,'cypress_procedural'", "add(p.id,['cypress_procedural','cypress_b','cypress_c'].filter(id=>this.entries.has(id))[seed%(['cypress_procedural','cypress_b','cypress_c'].filter(id=>this.entries.has(id)).length)]")
s=s.replace("['stonepine_a','stonepine_b','stonepine_c'][seed%3]", "['stonepine_a','stonepine_b','stonepine_c','stonepine_young'].filter(id=>this.entries.has(id))[seed%(['stonepine_a','stonepine_b','stonepine_c','stonepine_young'].filter(id=>this.entries.has(id)).length)]")
old="small?'tree_small_02':this.entries.has('plane_a')&&seed%3===0?seed%2?'plane_a':'plane_b':seed%2?'island_tree_02_mature':'tree_small_02_mature'"
new="this.entries.has('broadleaf_a')?(small?'broadleaf_young':['plane_a','plane_b','plane_old','broadleaf_a','broadleaf_b'][seed%5]):("+old+")"
s=s.replace(old,new);p.write_text(s)
p=Path('frontend/src/environment-lighting.ts');s=p.read_text().replace("this.hemisphere.intensity=reference?.12:.8", "this.hemisphere.intensity=reference?.12:this.ready?0:.35").replace("environmentIntensity:this.scene.environmentIntensity,", "environmentIntensity:this.scene.environmentIntensity,hemisphereIntensity:this.hemisphere.intensity,");p.write_text(s)
