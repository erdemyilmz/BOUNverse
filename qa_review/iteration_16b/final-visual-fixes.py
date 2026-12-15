from pathlib import Path
p=Path('frontend/src/nextgen-vegetation.ts');s=p.read_text(encoding='utf8').replace("this.models.get('searsia_lucida-1')!","this.models.get('hedge-canopy')??[]").replace('c.color.set(0x304421)','c.color.set(0x4a5b2b)');p.write_text(s,encoding='utf8')
p=Path('frontend/src/environment-materials.ts');s=p.read_text(encoding='utf8').replace('grassNoTile(map,vMapUv).rgb,.85)','grassNoTile(map,vMapUv).rgb*diffuse,.85)');p.write_text(s,encoding='utf8')
p=Path('frontend/src/nextgen-masonry.ts');s=p.read_text(encoding='utf8').replace("m.normalMap=this.textures.get('normal')!;", "m.normalMap=this.textures.get('normal')!.clone();m.normalMap.needsUpdate=true;").replace("m.roughnessMap=m.aoMap=this.textures.get('arm')!;", "m.roughnessMap=m.aoMap=this.textures.get('arm')!.clone();m.roughnessMap.needsUpdate=true;");p.write_text(s,encoding='utf8')
p=Path('qa_review/iteration_16b/export-delit.py');s=p.read_text(encoding='utf8');s=s.replace(",normalTexture=image(folder/'normal.png',size),occlusionTexture=image(folder/'orm.png',size),metallicRoughnessTexture=image(folder/'orm.png',size)",'');p.write_text(s,encoding='utf8')
# Archive our prototype evidence only, with both absolute paths confined to this QA directory.
root=Path('qa_review/iteration_16b').resolve();target=root/'attempts'/'prototype-hedges-and-court';target.mkdir(parents=True,exist_ok=True)
for name in ['walking-recorded','walking-recorded.json','walking-recorded.log','after','after.json','after.log']:
    source=(root/name).resolve();destination=(target/name).resolve()
    assert source.is_relative_to(root) and destination.is_relative_to(root)
    if source.exists() and not destination.exists():source.rename(destination)
