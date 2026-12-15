from pathlib import Path
p=Path('frontend/src/environment-materials.ts');s=p.read_text(encoding='utf8').replace('vec3(.52,.70,.42)','vec3(.32,.50,.24)');p.write_text(s,encoding='utf8')
p=Path('frontend/src/nextgen-masonry.ts');s=p.read_text(encoding='utf8').replace('this.textures.set(id,t);','if(this.active)this.textures.set(id,t);else t.dispose();');p.write_text(s,encoding='utf8')
p=Path('frontend/src/nextgen-detail.ts');s=p.read_text(encoding='utf8').replace('if(!this.active)return;this.ready=true;','if(!this.active){this.dispose();return;}this.ready=true;');p.write_text(s,encoding='utf8')
p=Path('frontend/src/main.ts');s=p.read_text(encoding='utf8').replace('    world.setQuality(currentQuality);','    world.setQuality(currentQuality);\n    if($<HTMLSelectElement>(\'visual-mode\').value===\'nextgen\')setVisualMode(\'nextgen\');',1);p.write_text(s,encoding='utf8')
p=Path('qa_review/iteration_16b/prepare-scenery.py');s=p.read_text(encoding='utf8').replace("bounds[0,0]-20", "bounds[0,0]+80").replace("bounds[1,0]+20", "bounds[1,0]-80").replace("bounds[0,1]-20", "bounds[0,1]+80").replace("bounds[1,1]+20", "bounds[1,1]-80")
s=s.replace('faces=[];n=len(axis)',"inside=(positions[:,0]>bounds[0,0])&(positions[:,0]<bounds[1,0])&(positions[:,2]>bounds[0,1])&(positions[:,2]<bounds[1,1]);positions[inside,1]-=15\nfaces=[];n=len(axis)")
p.write_text(s,encoding='utf8')
