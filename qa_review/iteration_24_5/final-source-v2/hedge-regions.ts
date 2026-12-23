import * as T from 'three';
/** Find disconnected authored hedge envelopes instead of filling their combined campus-wide box. */
export function hedgeRegions(mesh:T.Mesh):T.Box3[]{
 mesh.updateWorldMatrix(true,false);const p=mesh.geometry.attributes.position,index=mesh.geometry.index;if(!p)return [];
 const parent=new Int32Array(p.count);for(let i=0;i<p.count;i++)parent[i]=i;
 const find=(i:number):number=>{while(parent[i]!==i){parent[i]=parent[parent[i]];i=parent[i];}return i;};
 const join=(a:number,b:number)=>{a=find(a);b=find(b);if(a!==b)parent[a]=b;};
 const matching=new Map<string,number>();const v=new T.Vector3();
 for(let i=0;i<p.count;i++){v.fromBufferAttribute(p,i);const key=`${Math.round(v.x*100)},${Math.round(v.y*100)},${Math.round(v.z*100)}`;const old=matching.get(key);if(old!==undefined)join(i,old);else matching.set(key,i);}
 for(let i=0;i<(index?.count??p.count);i+=3){const a=index?index.getX(i):i,b=index?index.getX(i+1):i+1,c=index?index.getX(i+2):i+2;join(a,b);join(a,c);}
 const boxes=new Map<number,T.Box3>();for(let i=0;i<p.count;i++){const id=find(i);if(!boxes.has(id))boxes.set(id,new T.Box3());boxes.get(id)!.expandByPoint(v.fromBufferAttribute(p,i).applyMatrix4(mesh.matrixWorld));}
 return [...boxes.values()].filter(box=>{const s=box.getSize(new T.Vector3());return s.y>.15&&s.y<4.5&&s.x<25&&s.z<25&&s.x>.15&&s.z>.15;});
}
