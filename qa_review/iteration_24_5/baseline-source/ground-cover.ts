import type {SurfaceArea,Vec2} from './types';
const bounds=new WeakMap<SurfaceArea,{minX:number;maxX:number;minZ:number;maxZ:number}>();
function contains(polygon:Vec2[],x:number,z:number){let inside=false;for(let i=0,j=polygon.length-1;i<polygon.length;j=i++){const a=polygon[i],b=polygon[j];if((a[1]>z)!==(b[1]>z)&&x<(b[0]-a[0])*(z-a[1])/(b[1]-a[1])+a[0])inside=!inside;}return inside;}
/** Semantic hardscape takes precedence over a green pixel in the landcover image. */
export function hardSurfaceAt(areas:SurfaceArea[],x:number,z:number,padding=.45){
 return areas.some(area=>{if(area.enabled===false||area.material==='grass')return false;let box=bounds.get(area);if(!box){box={minX:Math.min(...area.polygon.map(p=>p[0])),maxX:Math.max(...area.polygon.map(p=>p[0])),minZ:Math.min(...area.polygon.map(p=>p[1])),maxZ:Math.max(...area.polygon.map(p=>p[1]))};bounds.set(area,box);}if(x<box.minX-padding||x>box.maxX+padding||z<box.minZ-padding||z>box.maxZ+padding)return false;if(area.holes?.some(h=>contains(h,x,z)))return false;if(contains(area.polygon,x,z))return true;
  for(let i=0;i<area.polygon.length;i++){const a=area.polygon[i],b=area.polygon[(i+1)%area.polygon.length],dx=b[0]-a[0],dz=b[1]-a[1],t=Math.max(0,Math.min(1,((x-a[0])*dx+(z-a[1])*dz)/(dx*dx+dz*dz||1)));if(Math.hypot(x-a[0]-t*dx,z-a[1]-t*dz)<padding)return true;}return false;
 });
}
