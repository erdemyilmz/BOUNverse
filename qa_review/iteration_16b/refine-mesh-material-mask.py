from pathlib import Path
p=Path('frontend/src/aligned-meshes.ts');s=p.read_text(encoding='utf8')
s=s.replace('replaceAssetIds:string[];coexistenceValidated?', 'replaceAssetIds:string[];materialNames?:string[];coexistenceValidated?')
s=s.replace("typeof z.validated!=='boolean'||", "z.materialNames!==undefined&&(!Array.isArray(z.materialNames)||!z.materialNames.every(v=>typeof v==='string'&&v.length>0))||typeof z.validated!=='boolean'||")
old="if(!(o instanceof T.Mesh))return;const original=o.material,materials=Array.isArray(original)?original:[original],clones=materials.map"
new="if(!(o instanceof T.Mesh))return;const original=o.material,materials=Array.isArray(original)?original:[original];if(!materials.every(m=>entries.some(e=>!e.zone.materialNames||e.zone.materialNames.some(name=>m.name.toLowerCase().includes(name.toLowerCase())))))return;const clones=materials.map"
assert s.count(old)==1;s=s.replace(old,new);p.write_text(s,encoding='utf8')
p=Path('frontend/src/world.ts');s=p.read_text(encoding='utf8').replace('setNextGen(enabled:boolean){this.nextgen?.setEnabled(enabled);','setNextGen(enabled:boolean){this.native?.setSurfacePaletteEnabled(!enabled);this.nextgen?.setEnabled(enabled);');p.write_text(s,encoding='utf8')
