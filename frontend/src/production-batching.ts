import {courtMaterial,fenceGeometry,type Panel} from './court-mesh';
import type {ProductionFile} from './production-assets';
import * as T from 'three';
import {batchArchitecture} from './architecture-batching';
/** Reversible static visual copies, spatially batched after collider creation. */
export class ProductionStaticBatcher {
 readonly group=new T.Group();private pending=new Set<T.Object3D>();private copies=new Map<T.Object3D,T.Group>();private hidden=new Map<T.Object3D,T.Object3D[]>();private materials=new Map<T.Object3D,Set<T.Material>>();enabled=false;
 private court?:T.MeshStandardMaterial;
 private active=true;
 private panels?:Panel[];
 private courtState='unpublished';
 async publishCourt(files:Record<string,ProductionFile>){
  this.courtState='loading';
  try{
   this.court=await courtMaterial(files);
   if(!this.active){this.disposeCourt();return;}
   this.courtState='ready';
   for(const copy of this.copies.values())this.installPanels(copy);
  }catch(e){this.courtState=String(e);}
 }
 private installPanels(copy:T.Group){
  if(!this.court||!this.panels?.length)return;
  const fallback=copy.children.find(o=>o.name==='production-static-cell-court-infill');
  if(!fallback)return;
  const surface=new T.Mesh(fenceGeometry(this.panels),this.court);
  surface.name='court-chainlink';surface.receiveShadow=true;
  copy.add(surface);fallback.visible=false;
 }
 private disposeCourt(){
  this.court?.map?.dispose();this.court?.normalMap?.dispose();this.court?.roughnessMap?.dispose();this.court?.dispose();
 }
 constructor(){this.group.name='production-static-visual-batches';this.group.visible=false;}
 register(root:T.Object3D){if(this.copies.has(root)||this.pending.has(root))return;if(root.name==='pedestrian-infrastructure'){if(root.children.length)this.pending.add(root);return;}if(root.userData.assetType==='building'&&!String(root.userData.assetId).startsWith('arch-')){let count=0;root.traverse(o=>{if(o instanceof T.Mesh)count++;});if(count>4)this.pending.add(root);}}
 setEnabled(value:boolean){this.enabled=value;this.group.visible=value;}
 update(){if(!this.enabled)return false;const root=this.pending.values().next().value as T.Object3D|undefined;if(!root)return false;this.pending.delete(root);root.updateWorldMatrix(true,true);const infrastructure=root.name==='pedestrian-infrastructure',inverse=root.matrixWorld.clone().invert(),copy=new T.Group(),materials=new Map<T.Material,T.Material>(),canonical=new Map<string,T.Material>(),chunks=new Map<string,T.Group>(),hidden:T.Object3D[]=[];if(infrastructure)this.panels=[];root.matrixWorld.decompose(copy.position,copy.quaternion,copy.scale);
  root.traverse(o=>{if(!(o instanceof T.Mesh)||o instanceof T.InstancedMesh||infrastructure&&o.userData.reconstructionGround)return;const geometry=o.geometry.clone(),transform=inverse.clone().multiply(o.matrixWorld);geometry.applyMatrix4(transform);if(transform.determinant()<0){const index=geometry.index?Array.from(geometry.index.array):Array.from({length:geometry.attributes.position.count},(_,i)=>i);for(let i=0;i<index.length;i+=3){const b=index[i+1];index[i+1]=index[i+2];index[i+2]=b;}geometry.setIndex(index);}geometry.computeBoundingBox();
   const result=(Array.isArray(o.material)?o.material:[o.material]).map((m:T.Material)=>{if(!materials.has(m)){const typed=m as T.MeshStandardMaterial,key=infrastructure?JSON.stringify([m.type,typed.color?.getHex(),typed.emissive?.getHex(),typed.roughness,typed.metalness,m.transparent,m.opacity,m.side,typed.wireframe,m.alphaTest,m.depthTest,m.depthWrite,typed.map?.uuid,typed.normalMap?.uuid,typed.aoMap?.uuid,typed.envMapIntensity,m.customProgramCacheKey()]):m.uuid;let clone=canonical.get(key);if(!clone){clone=m.clone();clone.onBeforeCompile=m.onBeforeCompile;clone.customProgramCacheKey=m.customProgramCacheKey.bind(m);canonical.set(key,clone);}materials.set(m,clone);}return materials.get(m)!;});
   if(infrastructure&&o.userData.courtPanel)this.panels!.push(o.userData.courtPanel);
   const mesh=new T.Mesh(geometry,Array.isArray(o.material)?result:result[0]);mesh.castShadow=o.castShadow;mesh.receiveShadow=o.receiveShadow;mesh.name=o.name;hidden.push(o);const centre=geometry.boundingBox!.getCenter(new T.Vector3()),cell=infrastructure&&String(o.userData.featureId??'').startsWith('gm-rail-')?'feature:'+o.userData.featureId:infrastructure&&o.userData.courtInfill?'court-infill':infrastructure?Math.floor(centre.x/32)+','+Math.floor(centre.z/32):'building';if(!chunks.has(cell)){const chunk=new T.Group();chunk.name='production-static-cell-'+cell;if(cell.startsWith('feature:'))chunk.userData.featureId=o.userData.featureId;chunks.set(cell,chunk);copy.add(chunk);}chunks.get(cell)!.add(mesh);
  });if(!copy.children.length)return false;let sourceMeshes=0,mergedMeshes=0,batches=0;for(const chunk of chunks.values()){const result=batchArchitecture(chunk);sourceMeshes+=result.sourceMeshes;mergedMeshes+=result.mergedMeshes;batches+=result.batches;}if(infrastructure)this.installPanels(copy);copy.userData.architecturalBatching={sourceMeshes,mergedMeshes,batches,chunks:chunks.size,sourceFilesUnchanged:true};copy.name='production-batched-'+(root.userData.assetId??root.name);this.group.add(copy);this.copies.set(root,copy);this.hidden.set(root,infrastructure?hidden:[root]);this.materials.set(root,new Set(materials.values()));return true;
 }
 get originals(){return this.enabled?[...this.hidden.values()].flat():[];}
 release(root:T.Object3D){this.pending.delete(root);const copy=this.copies.get(root);if(copy){copy.traverse(o=>{if(o instanceof T.Mesh)o.geometry.dispose();});this.materials.get(root)?.forEach(m=>m.dispose());copy.removeFromParent();this.materials.delete(root);this.copies.delete(root);this.hidden.delete(root);}}
 snapshot(){return {court:this.courtState,courtPanels:this.panels?.length,copiedRoots:this.copies.size,batches:[...this.copies.values()].map(c=>({id:c.name,...c.userData.architecturalBatching})),originalGeometryRetained:true};}
 dispose(){this.active=false;this.disposeCourt();for(const root of this.copies.keys())this.release(root);this.pending.clear();this.group.removeFromParent();}
}

