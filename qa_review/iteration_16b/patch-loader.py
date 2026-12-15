from pathlib import Path
p=Path('frontend/src/aligned-meshes.ts');s=p.read_text(encoding='utf8')
replacements={
 "this.entries.filter(e=>e.root&&e.zone.replaceAssetIds": "this.entries.filter(e=>this.enabled&&e.root&&e.zone.replaceAssetIds",
 "url='/reconstruction-assets/'+l.url": "url=(this.options.assetBase??'/reconstruction-assets/')+l.url",
 "root.scale.fromArray(e.zone.scale);root.traverse": "root.scale.fromArray(e.zone.scale);root.visible=this.enabled;root.traverse",
 "if(m instanceof T.MeshStandardMaterial)for(const key": "if(m instanceof T.MeshStandardMaterial){this.options.material?.(m);for(const key",
 "t.anisotropy=8;}}}});": "t.anisotropy=8;}}}}});",
 "typeof z.validated!=='boolean'||z.coexistenceValidated": "typeof z.validated!=='boolean'||z.experimental!==undefined&&typeof z.experimental!=='boolean'||z.coexistenceValidated"
}
for old,new in replacements.items():
    assert s.count(old)==1,old
    s=s.replace(old,new)
p.write_text(s,encoding='utf8')
