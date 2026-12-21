import type {Campus,SurfaceArea} from './types';
import {hardSurfaceAt} from './ground-cover';
type Cell={buildings:Campus['buildings'];areas:SurfaceArea[];segments:number[][]};
/** Exact local tests with a broad phase. No navigation or dataset edits. */
export class GrassExclusionIndex {
 private cells=new Map<string,Cell>();
 constructor(data:Campus){const add=(bounds:number[],put:(c:Cell)=>void)=>{for(let x=Math.max(4,Math.floor(bounds[0]/8));x<=Math.min(34,Math.floor(bounds[2]/8));x++)for(let z=Math.max(-4,Math.floor(bounds[1]/8));z<=Math.min(22,Math.floor(bounds[3]/8));z++){const key=x+','+z;if(!this.cells.has(key))this.cells.set(key,{buildings:[],areas:[],segments:[]});put(this.cells.get(key)!);}};
  for(const b of data.buildings)if(b.footprint.length){const x=b.footprint.map(p=>p[0]),z=b.footprint.map(p=>p[1]);add([Math.min(...x),Math.min(...z),Math.max(...x),Math.max(...z)],c=>c.buildings.push(b));}
  for(const a of data.areas??[]){if(a.material==='grass'||a.enabled===false)continue;const x=a.polygon.map(p=>p[0]),z=a.polygon.map(p=>p[1]);add([Math.min(...x)-.5,Math.min(...z)-.5,Math.max(...x)+.5,Math.max(...z)+.5],c=>c.areas.push(a));}
  for(const p of data.paths)for(let i=1;i<p.points.length;i++){const a=p.points[i-1],b=p.points[i],r=p.width/2+.3,s=[a[0],a[2],b[0],b[2],r];add([Math.min(a[0],b[0])-r,Math.min(a[2],b[2])-r,Math.max(a[0],b[0])+r,Math.max(a[2],b[2])+r],c=>c.segments.push(s));}
 }
 blocked(x:number,z:number){const c=this.cells.get(Math.floor(x/8)+','+Math.floor(z/8));if(!c)return false;if(hardSurfaceAt(c.areas,x,z))return true;for(const b of c.buildings){let inside=false;for(let i=0,j=b.footprint.length-1;i<b.footprint.length;j=i++){const a=b.footprint[i],q=b.footprint[j];if((a[1]>z)!==(q[1]>z)&&x<(q[0]-a[0])*(z-a[1])/(q[1]-a[1])+a[0])inside=!inside;}if(inside)return true;}for(const [ax,az,bx,bz,r]of c.segments){const dx=bx-ax,dz=bz-az,t=Math.max(0,Math.min(1,((x-ax)*dx+(z-az)*dz)/(dx*dx+dz*dz||1)));if(Math.hypot(x-ax-dx*t,z-az-dz*t)<r)return true;}return false;}
}
