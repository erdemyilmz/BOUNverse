import {rendering24} from './rendering24';
import {recomputeShadingNormals} from './shading-normals';
import * as T from 'three';

// Bound to the reviewed campus elevation datum. The boundary fades into each
// original height. No horizontal point, priority, triangle or ramp is removed.
export const gradeTerrain='f04abf230f15a89f336535c060c299401a41e895b8124a9293ca8b6264973f5e';
const legacyGround=new Set(['1ffa828eaa5a94be4d76f9dca489663fa62175432207a42d6b6014fcbd41a0d0','b10cce43015f8960005142f9658ebf269b6be11a49a71ec5f36cb847b697de73']);
const smooth=T.MathUtils.smoothstep;
export function gradeWeight(x:number,z:number){
 const square=smooth(Math.min(x-159,186.5-x,z-54,79-z),0,2);
 // Stop at the lower landing. Mid-flight the terrain bank is up to a
 // metre above the ramp and must not be pulled down onto the treads.
 const foot=(1-smooth(Math.hypot(x-200.365,z-80.263),2.3,4.2))*smooth((x-200.365)*.76+(z-80.263)*.65,-1.6,-.35);
 return Math.max(square,foot);
}
export function gradeAt(x:number,z:number,old:number,terrain:number){
 const weight=gradeWeight(x,z);
 if(!weight)return old;
 let y=terrain+.015;
 // Tie paving to the unchanged ramps. Interpolate along the centre line,
 // feather off the sides and beyond the landings into the surveyed hill.
 for(const [ax,az,ay,bx,bz,by] of [[183.013,65.216,-13.56,186.727,68.592,-15.105],[186.727,68.592,-15.105,200.365,80.263,-17.376]]){
  const dx=bx-ax,dz=bz-az,t=T.MathUtils.clamp(((x-ax)*dx+(z-az)*dz)/(dx*dx+dz*dz),0,1);
  const distance=Math.hypot(x-ax-dx*t,z-az-dz*t);
  const ramp=ay+(by-ay)*t+.025;
  // The topography continues downhill beyond the last tread. Avoid
  // extending the constant ramp endpoint into the lower footpath.
  const blend=1-smooth(distance,.3,1.35);
  y=T.MathUtils.lerp(y,T.MathUtils.clamp(ramp,terrain-.10,terrain+.13),blend);
 }
 return T.MathUtils.lerp(old,y,weight);
}

// Temporary renderer derivative. Retire automatically on a new ground hash.
export function gradeLegacyPaving(root:T.Group,support:(x:number,z:number)=>number|undefined){
 if(!legacyGround.has(root.userData.productionSha256))return;
 let count=0;
 root.traverse(m=>{
  if(!(m instanceof T.Mesh)||!/^ground_(concrete|cobblestone|curbs)/.test(m.name))return;
  const p=m.geometry.attributes.position;let changed=false;
  // Publisher split triangles carry distinct owners on either side of seams.
  const probe=new Map<number,[number,number]>();
  const index=m.geometry.index;
  for(let j=0;j<(index?.count??p.count);j+=3){
   const ids=[0,1,2].map(k=>index?index.getX(j+k):j+k);
   const x=ids.reduce((s,i)=>s+p.getX(i)/3,0),z=ids.reduce((s,i)=>s+p.getZ(i)/3,0);
   if(!gradeWeight(x,z))continue;
   for(const i of ids)probe.set(i,[x,z]);
  }
  for(let i=0;i<p.count;i++){
   const x=p.getX(i),z=p.getZ(i),w=gradeWeight(x,z);if(!w)continue;
   const c=probe.get(i);if(!c)continue;
   const y=support(x+(c[0]-x)*.001,z+(c[1]-z)*.001);if(y===undefined||Math.abs(y-p.getY(i))>.85)continue;
   // Leave the lower end of genuine retaining surfaces intact.
   if(m.name.includes('curb')&&p.getY(i)<y-.45)continue;
   p.setY(i,y+.015);count++;changed=true;
  }
  if(changed){p.needsUpdate=true;if(rendering24)recomputeShadingNormals(m.geometry);else m.geometry.computeVertexNormals();m.geometry.computeBoundingSphere();m.geometry.computeBoundingBox();}
 });
 if(count){root.userData.productionBakeGeometryChanged=true;root.userData.gradedVertices=count;}
}
