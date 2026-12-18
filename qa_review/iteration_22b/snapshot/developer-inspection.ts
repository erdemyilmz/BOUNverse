import * as T from 'three';
import type {Campus,Vec3} from './types';
import {insidePolygon,nearestPolyline} from './pedestrian-geometry';

/** Exterior destinations are derived from existing mapped paths, never building centres. */
export function buildingDestination(data:Campus,id:string,height:(x:number,z:number)=>number|undefined,allows:(x:number,z:number)=>boolean):Vec3|undefined {
  const building=data.buildings.find(b=>b.id===id);if(!building)return;
  const centre=building.footprint.reduce((v,p)=>v.add(new T.Vector2(...p)),new T.Vector2()).multiplyScalar(1/building.footprint.length);
  let best=Infinity,result:Vec3|undefined;
  for(const path of data.paths)for(let i=1;i<path.points.length;i++){
    const a=path.points[i-1],b=path.points[i],n=Math.max(1,Math.ceil(Math.hypot(b[0]-a[0],b[2]-a[2])));
    for(let j=0;j<=n;j++){const x=T.MathUtils.lerp(a[0],b[0],j/n),z=T.MathUtils.lerp(a[2],b[2],j/n),d=Math.hypot(x-centre.x,z-centre.y);if(d>=best||!allows(x,z))continue;
      if(data.buildings.some(b=>insidePolygon(x,z,b.footprint)||nearestPolyline(x,z,[...b.footprint,b.footprint[0]].map(p=>[p[0],0,p[1]])).distance<1))continue;
      const y=height(x,z);if(y!==undefined){best=d;result=[x,y,z];}
    }
  }return result;
}

/** Runtime material flags only; source files and Spark's shader are untouched. */
export class WireframeInspection {
  enabled=false;private changed=new Set<T.Material>();
  set(value:boolean,root:T.Object3D){this.enabled=value;if(!value){for(const m of this.changed)if('wireframe' in m)(m as T.MeshStandardMaterial).wireframe=!!m.userData.developerWireframeBase;this.changed.clear();}else this.update(root);return value;}
  update(root:T.Object3D){if(!this.enabled)return;root.traverse(o=>{if(!(o instanceof T.Mesh))return;for(const m of Array.isArray(o.material)?o.material:[o.material])if('wireframe'in m){if(m.userData.developerWireframeBase===undefined)m.userData.developerWireframeBase=(m as T.MeshStandardMaterial).wireframe;this.changed.add(m);(m as T.MeshStandardMaterial).wireframe=true;}});}
}
