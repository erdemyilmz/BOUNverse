from pathlib import Path
p=Path('frontend/src/nextgen-vegetation.ts');s=p.read_text(encoding='utf8')
start=s.index('  for(const source of sources){const box=')
end=s.index('\n  }this.hedges.set(root,result);',start)
s=s[:start]+'''  for(const source of sources){const boxes=hedgeRegions(source),parts=this.models.get('searsia_lucida-1')!,meshes:T.InstancedMesh[]=[];
   const transforms:T.Matrix4[]=[];
   for(const box of boxes){const size=box.getSize(new T.Vector3()),nx=Math.max(1,Math.ceil(size.x/.9)),nz=Math.max(1,Math.ceil(size.z/.9));
    for(let z=0;z<nz;z++)for(let x=0;x<nx;x++){const seed=x+z*nx,height=size.y*(.91+hash(seed,nx)*.15),width=Math.min(size.x/nx,size.z/nz)*.62;
     transforms.push(new T.Matrix4().compose(new T.Vector3(box.min.x+(x+.5)*size.x/nx,box.min.y,box.min.z+(z+.5)*size.z/nz),new T.Quaternion().setFromAxisAngle(up,hash(seed,15)*6.283),new T.Vector3(width,height,width)));}
   }
   if(!transforms.length)continue;
   for(const part of parts){const mesh=new T.InstancedMesh(part.geometry,part.material,transforms.length);transforms.forEach((m,i)=>mesh.setMatrixAt(i,m));mesh.castShadow=true;mesh.receiveShadow=true;mesh.name='nextgen-dense-hedge';mesh.computeBoundingSphere();this.group.add(mesh);meshes.push(mesh);}
   result.push({source,parts:meshes,visible:source.visible});''' +s[end:]
p.write_text(s,encoding='utf8')
