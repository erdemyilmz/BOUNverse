import * as T from 'three';
/** Coarse hierarchy ahead of Three's per-mesh frustum tests. Includes reflection visibility. */
export class Spatial24{
 private cells:{group:T.Group;sphere:T.Sphere}[]=[];private frustum=new T.Frustum();private reflected=new T.Frustum();private matrix=new T.Matrix4();private shown=0;private sourceDrawables=0;
 constructor(root:T.Group){
  this.sourceDrawables=root.children.length;root.updateMatrixWorld(true);const cells=new Map<string,{group:T.Group;box:T.Box3}>();
  for(const o of [...root.children]){if(!(o instanceof T.Mesh))continue;const sphere=(o instanceof T.InstancedMesh?o.boundingSphere:o.geometry.boundingSphere)?.clone();if(!sphere)continue;sphere.applyMatrix4(o.matrixWorld);
   const key=Math.floor(sphere.center.x/4000)+','+Math.floor(sphere.center.z/4000),cell=cells.get(key)??{group:new T.Group(),box:new T.Box3()};cell.group.name='24B geographic cell '+key;cell.group.add(o);cell.box.union(new T.Box3().setFromCenterAndSize(sphere.center,new T.Vector3(2*sphere.radius,2*sphere.radius,2*sphere.radius)));cells.set(key,cell);
  }
  for(const c of cells.values()){root.add(c.group);const sphere=c.box.getBoundingSphere(new T.Sphere());sphere.radius+=250;this.cells.push({group:c.group,sphere});}
 }
 update(camera:T.Camera,reflection?:T.Camera){
  camera.updateMatrixWorld();this.frustum.setFromProjectionMatrix(this.matrix.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse));
  if(reflection)this.reflected.setFromProjectionMatrix(this.matrix.multiplyMatrices(reflection.projectionMatrix,reflection.matrixWorldInverse));
  this.shown=0;for(const c of this.cells){c.group.visible=this.frustum.intersectsSphere(c.sphere)||!!reflection&&this.reflected.intersectsSphere(c.sphere);if(c.group.visible)this.shown++;}
 }
 snapshot(){return {sourceDrawables:this.sourceDrawables,cells:this.cells.length,visible:this.shown,culled:this.cells.length-this.shown,overscanMeters:250,secondaryViewIncluded:true};}
}
