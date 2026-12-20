from pathlib import Path
p=Path('frontend/src/distant23.ts');s=p.read_text().replace('sources.forEach(g=>g.dispose());this.loaded++;', """sources.forEach(g=>g.dispose());
  // Only canonical texture clones and merged materials remain resident. Close
  // duplicate decoded ImageBitmaps; keep the image shared by a canonical Source.
  root.traverse(o=>{if(o instanceof T.Mesh)for(const m of Array.isArray(o.material)?o.material:[o.material]){m.dispose();this.sourceMaterials.delete(m);}});
  const canonical=new Set(this.maps.values()),images=new Set([...canonical].map(t=>t.image)),closed=new Set();
  for(const t of this.textures)if(!canonical.has(t)){t.dispose();this.textures.delete(t);const image=t.image as {close?:()=>void};if(image&&!images.has(image)&&!closed.has(image)){image.close?.();closed.add(image);}}
  this.loaded++;""");p.write_text(s)
p=Path('frontend/src/bosphorus-water.ts');s=p.read_text().replace('this.enabled=enabled;this.elapsed+=dt;', 'this.enabled=enabled;if(!enabled)this.strength.value=0;this.elapsed+=dt;');p.write_text(s)
