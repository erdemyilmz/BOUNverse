import * as T from 'three';
import {mergeGeometries,deinterleaveGeometry} from 'three/addons/utils/BufferGeometryUtils.js';

/** Static visual batching only. Separate published collider roots are never passed here. */
export function batchArchitecture(root:T.Object3D){
  root.updateWorldMatrix(true,true);const inverse=root.matrixWorld.clone().invert();
  const groups=new Map<string,T.Mesh[]>();let sourceMeshes=0;
  root.traverse(o=>{
    if(!(o instanceof T.Mesh)||o instanceof T.SkinnedMesh||o instanceof T.InstancedMesh||Array.isArray(o.material)||o.morphTargetInfluences||!o.visible)return;
    const names=Object.keys(o.geometry.attributes).sort(),signature=names.map(n=>n+':'+o.geometry.attributes[n].itemSize).join(',');
    const key=o.material.uuid+':'+signature+':'+o.castShadow+':'+o.receiveShadow+':'+o.renderOrder;
    if(!groups.has(key))groups.set(key,[]);groups.get(key)!.push(o);sourceMeshes++;
  });
  let batches=0,mergedMeshes=0;const released=new Set<T.BufferGeometry>();
  for(const meshes of groups.values()){
    if(meshes.length<2)continue;
    const parts=meshes.map(mesh=>{const transform=inverse.clone().multiply(mesh.matrixWorld);let g=mesh.geometry.clone().applyMatrix4(transform);deinterleaveGeometry(g);if(g.index){const flat=g.toNonIndexed();g.dispose();g=flat;}const indices:number[]=[];for(let i=0;i<g.attributes.position.count;i+=3)indices.push(i,transform.determinant()<0?i+2:i+1,transform.determinant()<0?i+1:i+2);g.setIndex(indices);return g;});
    const geometry=mergeGeometries(parts,false);parts.forEach(g=>g.dispose());if(!geometry)continue;
    geometry.computeBoundingBox();geometry.computeBoundingSphere();const first=meshes[0],batch=new T.Mesh(geometry,first.material);batch.name='architectural-batch-'+(first.material as T.Material).name;batch.castShadow=first.castShadow;batch.receiveShadow=first.receiveShadow;batch.renderOrder=first.renderOrder;batch.userData={...first.userData};
    for(const mesh of meshes){released.add(mesh.geometry);mesh.removeFromParent();}root.add(batch);batches++;mergedMeshes+=meshes.length;
  }
  // Every source visual in each group was copied before releasing GPU geometry.
  const retained=new Set([...groups.values()].flat().filter(m=>m.parent).map(m=>m.geometry));
  for(const g of released)if(!retained.has(g))g.dispose();
  root.userData.architecturalBatching={sourceMeshes,mergedMeshes,batches,sourceFilesUnchanged:true};
  return root.userData.architecturalBatching;
}
