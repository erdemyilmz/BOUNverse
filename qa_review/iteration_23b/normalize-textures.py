from pathlib import Path
p=Path('frontend/src/distant23.ts');s=p.read_text();s=s.replace("type File=", """/** Bake the shared gltfpack UV reparameterization before sharing texture objects. */
export function bakeTextureTransform(g:T.BufferGeometry,material:T.MeshStandardMaterial){
 const maps=[material.map,material.emissiveMap,material.normalMap,material.roughnessMap,material.metalnessMap,material.aoMap].filter((t):t is T.Texture=>!!t);
 maps.forEach(t=>t.updateMatrix());if(!maps.length)return true;
 if(maps.some(t=>t.channel!==0||!t.matrix.elements.every((v,i)=>Math.abs(v-maps[0].matrix.elements[i])<1e-6)))return false;
 const uv=g.attributes.uv,v=new T.Vector2();for(let i=0;i<uv.count;i++){v.fromBufferAttribute(uv,i).applyMatrix3(maps[0].matrix);uv.setXY(i,v.x,v.y);}return true;
}
type File=""");s=s.replace('private material(source:T.MeshStandardMaterial,canopy:boolean)', 'private material(source:T.MeshStandardMaterial,canopy:boolean,baked:boolean)')
s=s.replace("const key=[t.image?.src,t.colorSpace,t.channel,t.repeat.toArray(),t.offset.toArray(),t.rotation].join('|');", "const key=[t.name||(t.image as {src?:string})?.src||t.uuid,t.colorSpace,t.channel,t.wrapS,t.wrapT,baked?'baked':[t.repeat.toArray(),t.offset.toArray(),t.rotation].join(',')].join('|');")
s=s.replace('const shared=this.maps.get(key)??t;this.maps.set(key,shared);', "let shared=this.maps.get(key);if(!shared){shared=t.clone();if(baked){shared.repeat.set(1,1);shared.offset.set(0,0);shared.rotation=0;shared.updateMatrix();}this.maps.set(key,shared);this.textures.add(shared);}")
s=s.replace('source[name]=shared;', 'bindings[name]=shared;');s=s.replace('const signatures=[];', 'const bindings:Partial<Record<typeof maps[number],T.Texture>>={};const signatures=[];');s=s.replace('m=source.clone();m.vertexColors', 'm=source.clone();Object.assign(m,bindings);m.vertexColors');s=s.replace('const material=this.material(materials[0] as T.MeshStandardMaterial,canopy),g=worldGeometry(o),cell=', 'const g=worldGeometry(o),baked=bakeTextureTransform(g,materials[0] as T.MeshStandardMaterial),material=this.material(materials[0] as T.MeshStandardMaterial,canopy,baked),cell=')
s=s.replace('releaseStrait(this.group,new T.Material());', "this.group.traverse(o=>{if(o instanceof T.LineSegments)o.geometry.dispose();});const sentinel=new T.Material();releaseStrait(this.group,sentinel);sentinel.dispose();")
p.write_text(s)
p=Path('frontend/src/environment-lighting.ts');s=p.read_text().replace('this.direction.copy(this.dayDirection);this.production=profile;', 'this.direction.copy(this.dayDirection);this.scene.environmentRotation.set(0,.35,0);this.scene.backgroundRotation.set(0,.35,0);this.production=profile;');p.write_text(s)
