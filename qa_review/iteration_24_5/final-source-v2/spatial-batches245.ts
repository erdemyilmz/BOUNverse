import * as T from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
/** Conservative removal only when an entire triangle lies in an already-discarded disk.
 * A disk is convex: three interior vertices imply the entire triangle is interior.
 * Boundary triangles remain for the existing exact fragment mask. Positions never change.
 */
export function outsideDiskIndex(geometry:T.BufferGeometry,x:number,z:number,radius:number){
 const index=geometry.index,p=geometry.getAttribute('position');if(!index)throw Error('Indexed static geometry required');
 const out:number[]=[],r2=radius*radius;
 const inside=(i:number)=>(p.getX(i)-x)**2+(p.getZ(i)-z)**2<r2;
 for(let k=0;k<index.count;k+=3){const a=index.getX(k),b=index.getX(k+1),c=index.getX(k+2);if(!(inside(a)&&inside(b)&&inside(c)))out.push(a,b,c);}
 return new T.BufferAttribute(new Uint32Array(out),1);
}
/** Runtime-only spatial consolidation. Original cell geometry stays on the CPU for LOD swaps.
 * Materials, vertex values and indices are preserved. No Rapier objects or publisher writes.
 */
export class SpatialMaterialBatches245 {
 readonly group=new T.Group();private cells=new Map<string,{root:T.Group;key:string}>();private batches=new Map<string,T.Group>();
 constructor(private cellSize=1000){this.group.name='24.5 bounded material batches';}
 initialize(items:{id:string;root:T.Group;x:number;z:number}[]){for(const it of items)this.cells.set(it.id,{root:it.root,key:Math.floor(it.x/this.cellSize)+','+Math.floor(it.z/this.cellSize)});for(const key of new Set([...this.cells.values()].map(c=>c.key)))this.rebuild(key);}
 set(id:string,root:T.Group,x:number,z:number){const key=Math.floor(x/this.cellSize)+','+Math.floor(z/this.cellSize),prior=this.cells.get(id);this.cells.set(id,{root,key});if(prior&&prior.key!==key)this.rebuild(prior.key);this.rebuild(key);}
 private rebuild(key:string){const members=[...this.cells.values()].filter(c=>c.key===key),buckets=new Map<T.Material,T.BufferGeometry[]>(),next=new T.Group();next.name='24.5 building 1km cell '+key;
  for(const {root} of members)for(const o of root.children){if(!(o instanceof T.Mesh)||Array.isArray(o.material))throw Error('Expected baked single-material geometry');const list=buckets.get(o.material)??[];list.push(o.geometry);buckets.set(o.material,list);}
  try{for(const [material,geos]of buckets){const g=mergeGeometries(geos);if(!g)throw Error('Incompatible static batch attributes');g.computeBoundingSphere();const mesh=new T.Mesh(g,material);mesh.receiveShadow=true;mesh.layers.enable(2);mesh.updateMatrix();mesh.matrixAutoUpdate=false;next.add(mesh);}}
  catch(e){next.traverse(o=>{if(o instanceof T.Mesh)o.geometry.dispose();});throw e;}
  const old=this.batches.get(key);this.group.add(next);this.batches.set(key,next);members.forEach(c=>c.root.visible=false);if(old){old.traverse(o=>{if(o instanceof T.Mesh)o.geometry.dispose();});old.removeFromParent();}
 }
 snapshot(){let draws=0;this.group.traverse(o=>{if(o instanceof T.Mesh)draws++;});return {cells:this.batches.size,draws,sourceCells:this.cells.size,cellMetres:this.cellSize,policy:'same vertices/materials; per-cell source retained for atomic LOD replacement'};}
 dispose(){this.group.traverse(o=>{if(o instanceof T.Mesh)o.geometry.dispose();});this.group.removeFromParent();this.cells.clear();this.batches.clear();}
}
