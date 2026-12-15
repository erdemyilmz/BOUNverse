import * as T from 'three';
import type {PedestrianConnection,Vec2,Vec3} from './types';
export function insideRing(x:number,z:number,ring:Vec2[]){let inside=false;for(let i=0,j=ring.length-1;i<ring.length;j=i++){const a=ring[i],b=ring[j];if((a[1]>z)!==(b[1]>z)&&x<(b[0]-a[0])*(z-a[1])/(b[1]-a[1])+a[0])inside=!inside;}return inside;}
export function insidePolygon(x:number,z:number,ring:Vec2[],holes:Vec2[][]=[]){return insideRing(x,z,ring)&&!holes.some(h=>insideRing(x,z,h));}
export function ringArea(ring:Vec2[]){return Math.abs(ring.reduce((s,p,i)=>{const q=ring[(i+1)%ring.length];return s+p[0]*q[1]-q[0]*p[1];},0)/2);}
export function nearestPolyline(x:number,z:number,points:Vec3[]){
  let distance=Infinity,y=0,along=0,total=0,segment=0;
  for(let i=1;i<points.length;i++){const a=points[i-1],b=points[i],dx=b[0]-a[0],dz=b[2]-a[2],length=Math.hypot(dx,dz),t=T.MathUtils.clamp(((x-a[0])*dx+(z-a[2])*dz)/Math.max(length*length,1e-10),0,1),d=Math.hypot(x-a[0]-t*dx,z-a[2]-t*dz);if(d<distance){distance=d;y=T.MathUtils.lerp(a[1],b[1],t);along=total+t*length;segment=i-1;}total+=length;}
  return {distance,y,along,total,segment};
}
export function samplePolyline(points:Vec3[],distance:number):Vec3 {
  let remaining=distance;for(let i=1;i<points.length;i++){const a=points[i-1],b=points[i],length=Math.hypot(b[0]-a[0],b[2]-a[2]);if(remaining<=length||i===points.length-1){const t=T.MathUtils.clamp(remaining/Math.max(length,1e-9),0,1);return a.map((v,k)=>T.MathUtils.lerp(v,b[k],t)) as Vec3;}remaining-=length;}return [...points[0]];
}
export function connectionProfile(c:PedestrianConnection):Vec3[]{
  const points=c.points.map(p=>[...p] as Vec3),length=nearestPolyline(points[0][0],points[0][2],points).total;
  if(c.kind==='staircase'&&c.assetId){let along=0;for(let i=0;i<points.length;i++){if(i)along+=Math.hypot(points[i][0]-points[i-1][0],points[i][2]-points[i-1][2]);points[i][1]=T.MathUtils.lerp(c.points[0][1],c.points.at(-1)![1],along/Math.max(length,1e-9));}}
  if(!c.landings?.length)return points;
  const stations=[{s:0,p:points[0]}];let s=0;for(let i=1;i<points.length;i++){s+=Math.hypot(points[i][0]-points[i-1][0],points[i][2]-points[i-1][2]);if(!c.landings.some(([a,b])=>s>a&&s<b))stations.push({s,p:points[i]});}
  for(const [a,b]of c.landings){const y=samplePolyline(points,(a+b)/2)[1];for(const distance of [a,b]){const p=samplePolyline(points,distance);p[1]=y;stations.push({s:distance,p});}}
  stations.sort((a,b)=>a.s-b.s);return stations.map(v=>v.p);
}
export function isWaterMesh(o:T.Object3D){return o.name.toLowerCase()==='sea'||o.name.toLowerCase()==='water';}
/** Spatial index over the unchanged source terrain; independent of visible clipping. */
export class TerrainSampler {
  private triangles:{a:Vec3;b:Vec3;c:Vec3;water:boolean}[]=[];private cells=new Map<string,number[]>();
  bounds=new T.Box3();
  constructor(root:T.Object3D){root.updateWorldMatrix(true,true);root.traverse(o=>{if(!(o instanceof T.Mesh))return;const g=o.geometry,p=g.attributes.position,index=g.index?.array??Uint32Array.from({length:p.count},(_,i)=>i),water=isWaterMesh(o),vertices:Vec3[]=[];
    for(let i=0;i<p.count;i++){const v=new T.Vector3().fromBufferAttribute(p,i).applyMatrix4(o.matrixWorld);vertices.push(v.toArray());if(!water)this.bounds.expandByPoint(v);}
    for(let i=0;i<index.length;i+=3){const a=vertices[index[i]],b=vertices[index[i+1]],c=vertices[index[i+2]],n=this.triangles.length;this.triangles.push({a,b,c,water});for(let x=Math.floor(Math.min(a[0],b[0],c[0])/8);x<=Math.floor(Math.max(a[0],b[0],c[0])/8);x++)for(let z=Math.floor(Math.min(a[2],b[2],c[2])/8);z<=Math.floor(Math.max(a[2],b[2],c[2])/8);z++){const key=x+','+z;if(!this.cells.has(key))this.cells.set(key,[]);this.cells.get(key)!.push(n);}}
  });}
  height(x:number,z:number,water=false){let result:number|undefined;for(const i of this.cells.get(Math.floor(x/8)+','+Math.floor(z/8))??[]){const t=this.triangles[i];if(t.water!==water)continue;const [a,b,c]=[t.a,t.b,t.c],den=(b[2]-c[2])*(a[0]-c[0])+(c[0]-b[0])*(a[2]-c[2]);if(Math.abs(den)<1e-10)continue;const u=((b[2]-c[2])*(x-c[0])+(c[0]-b[0])*(z-c[2]))/den,v=((c[2]-a[2])*(x-c[0])+(a[0]-c[0])*(z-c[2]))/den;if(u>=-.00001&&v>=-.00001&&u+v<=1.00001){const y=u*a[1]+v*b[1]+(1-u-v)*c[1];result=result===undefined?y:Math.max(result,y);}}return result;}
  water(x:number,z:number){const water=this.height(x,z,true),ground=this.height(x,z);return water!==undefined&&(ground===undefined||ground<water+.25);}
}
