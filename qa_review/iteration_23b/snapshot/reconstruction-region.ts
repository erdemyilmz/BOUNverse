import * as T from 'three';
import type {Vec3} from './types';

export interface RegionBounds {min:number[];max:number[];feather:number}
export interface ClipVolume extends RegionBounds {shape:'box'|'ellipsoid';operation:'include'|'exclude'}
export interface ReconstructionRegionConfig {
 version:number;id:string;assetId:string;
 referenceTransform:{position:number[];rotation:number[];scale:number[]};
 bounds:RegionBounds;
 validViews:{path:number[][];innerRadius:number;outerRadius:number;verticalInner:number;verticalOuter:number;direction?:{headings:{position:number[];yaw:number;pitch?:number}[];enterDegrees:number;exitDegrees:number;settleSeconds:number}};
 clippingVolumes:ClipVolume[];
 transition:{seconds:number;prefetchDistance:number;releaseDistance:number};
 filter:{maxAxisStart:number;maxAxisEnd:number;needleAxisMinimum:number;needleRatioStart:number;needleRatioEnd:number};
 ground:{enabled:boolean;cellSize:number;pathRadius:number;cameraHeight:number;heightTolerance:number};
 cleanMeshPrefixes:string[];
}
export const smooth=(a:number,b:number,x:number)=>{const t=T.MathUtils.clamp((x-a)/Math.max(b-a,1e-6),0,1);return t*t*(3-2*t);};
/** Exclusive eligibility with angular hysteresis and dwell; never constrains the camera. */
export class DirectionGate {
 eligible=false;private elapsed=0;
 update(degrees:number,dt:number,config:{enterDegrees:number;exitDegrees:number;settleSeconds:number}){const change=this.eligible?degrees>config.exitDegrees:degrees<config.enterDegrees;if(change)this.elapsed+=Math.max(0,Math.min(dt,.1));else this.elapsed=0;if(this.elapsed>=config.settleSeconds){this.eligible=!this.eligible;this.elapsed=0;}return this.eligible;}
}
export function nearestPath(point:T.Vector3,path:number[][]){
 let distance=Infinity,height=0;
 for(let i=1;i<path.length;i++){
  const a=path[i-1],b=path[i],dx=b[0]-a[0],dz=b[2]-a[2];
  const t=T.MathUtils.clamp(((point.x-a[0])*dx+(point.z-a[2])*dz)/Math.max(dx*dx+dz*dz,1e-9),0,1);
  const d=Math.hypot(point.x-a[0]-t*dx,point.z-a[2]-t*dz);
  if(d<distance){distance=d;height=T.MathUtils.lerp(a[1],b[1],t);}
 }return {distance,height};
}
export function boundsWeight(point:T.Vector3,b:RegionBounds){
 const edge=Math.min(point.x-b.min[0],point.y-b.min[1],point.z-b.min[2],b.max[0]-point.x,b.max[1]-point.y,b.max[2]-point.z);
 return b.feather>0?smooth(0,b.feather,edge):Number(edge>=0);
}
export function gaussianOutlierWeight(axes:T.Vector3,filter:ReconstructionRegionConfig['filter']){
 const hi=Math.max(axes.x,axes.y,axes.z),lo=Math.min(axes.x,axes.y,axes.z),middle=axes.x+axes.y+axes.z-hi-lo;
 const large=1-smooth(filter.maxAxisStart,filter.maxAxisEnd,hi);
 // Use largest / middle, not largest / smallest: legitimate facade surfels are thin.
 const needle=hi>filter.needleAxisMinimum?1-smooth(filter.needleRatioStart,filter.needleRatioEnd,hi/Math.max(middle,1e-6)):1;
 return large*needle;
}
export class ReconstructionRegion {
 private coverageRegion?:ReconstructionRegion;
 readonly referenceMatrix:T.Matrix4;readonly worldToReference=new T.Matrix4();readonly referenceToWorld=new T.Matrix4();
 opacity=0;target=0;viewDistance=Infinity;
 constructor(readonly config:ReconstructionRegionConfig,anchor:T.Object3D,readonly coverage?:ClipVolume[]){
  const ref=config.referenceTransform;
  this.referenceMatrix=new T.Matrix4().compose(new T.Vector3().fromArray(ref.position),new T.Quaternion().setFromEuler(new T.Euler(...ref.rotation as Vec3)),new T.Vector3().fromArray(ref.scale));
  this.updateAnchor(anchor);
  if(coverage)this.coverageRegion=new ReconstructionRegion({...config,clippingVolumes:coverage},anchor);
 }
 updateAnchor(anchor:T.Object3D){anchor.updateWorldMatrix(true,false);this.worldToReference.copy(this.referenceMatrix).multiply(anchor.matrixWorld.clone().invert());this.referenceToWorld.copy(this.worldToReference).invert();}
 referencePoint(world:T.Vector3){return world.clone().applyMatrix4(this.worldToReference);}
 viewWeight(world:T.Vector3){
  const p=this.referencePoint(world),v=this.config.validViews,near=nearestPath(p,v.path);this.viewDistance=near.distance;
  return (1-smooth(v.innerRadius,v.outerRadius,near.distance))*(1-smooth(v.verticalInner,v.verticalOuter,Math.abs(p.y-near.height)));
 }
 directionDifference(world:T.Vector3,worldYaw:number,worldPitch=0){const headings=this.config.validViews.direction?.headings;if(!headings?.length)return 0;const p=this.referencePoint(world),distance=(h:typeof headings[number])=>Math.hypot(h.position[0]-p.x,h.position[2]-p.z),nearest=Math.min(...headings.map(distance)),forward=new T.Vector3(-Math.sin(worldYaw)*Math.cos(worldPitch),Math.sin(worldPitch),-Math.cos(worldYaw)*Math.cos(worldPitch)).transformDirection(this.worldToReference);return Math.min(...headings.filter(h=>distance(h)<=nearest+.5).map(h=>{const pitch=h.pitch??0,observed=new T.Vector3(-Math.sin(h.yaw)*Math.cos(pitch),Math.sin(pitch),-Math.cos(h.yaw)*Math.cos(pitch));return Math.acos(T.MathUtils.clamp(forward.dot(observed),-1,1))*180/Math.PI;}));}

 update(world:T.Vector3,dt:number,ready:boolean){this.target=ready?this.viewWeight(world):0;this.opacity=T.MathUtils.damp(this.opacity,this.target,1/this.config.transition.seconds,Math.min(dt,.1));if(this.opacity<.0001)this.opacity=0;if(this.opacity>.9999)this.opacity=1;return this.opacity;}
 clipWeight(p:T.Vector3){
  let value=boundsWeight(p,this.config.bounds);const includes=this.config.clippingVolumes.filter(v=>v.operation==='include');
  const volume=(v:ClipVolume)=>{if(v.shape==='box')return boundsWeight(p,v);const center=new T.Vector3().fromArray(v.min).add(new T.Vector3().fromArray(v.max)).multiplyScalar(.5),r=new T.Vector3().fromArray(v.max).sub(new T.Vector3().fromArray(v.min)).multiplyScalar(.5);const q=p.clone().sub(center).divide(r);return v.feather>0?1-smooth(Math.max(0,1-v.feather/Math.max(r.x,r.y,r.z)),1,q.length()):Number(q.length()<=1);};
  if(this.coverageRegion)value*=this.coverageRegion.clipWeight(p);
  if(includes.length)value*=Math.max(...includes.map(volume));for(const v of this.config.clippingVolumes.filter(v=>v.operation==='exclude'))value*=1-volume(v);return value;
 }
 get worldBounds(){return new T.Box3(new T.Vector3().fromArray(this.config.bounds.min),new T.Vector3().fromArray(this.config.bounds.max)).applyMatrix4(this.referenceToWorld);}
 snapshot(){const b=this.worldBounds;return {id:this.config.id,opacity:this.opacity,target:this.target,viewDistance:this.viewDistance,worldBounds:{min:b.min.toArray(),max:b.max.toArray()}};}
}
const f=(n:number)=>`(${Number(n).toFixed(6)})`;
const vec=(n:number[])=>`vec3(${n.map(f).join(',')})`;
export function regionGlsl(config:ReconstructionRegionConfig){
 const bound=(b:RegionBounds,p:string)=>{const edge=`min(min(min(${p}.x-${f(b.min[0])},${p}.y-${f(b.min[1])}),${p}.z-${f(b.min[2])}),min(min(${f(b.max[0])}-${p}.x,${f(b.max[1])}-${p}.y),${f(b.max[2])}-${p}.z))`;return b.feather>0?`smoothstep(0.0,${f(b.feather)},${edge})`:`step(0.0,${edge})`;};
 const volume=(v:ClipVolume)=>{if(v.shape==='box')return bound(v,'p');const radius=`length((p-(${vec(v.min)}+${vec(v.max)})*0.5)/((${vec(v.max)}-${vec(v.min)})*0.5))`;return v.feather>0?`(1.0-smoothstep(${f(Math.max(0,1-v.feather/Math.max(...v.max.map((x,i)=>(x-v.min[i])/2))))},1.0,${radius}))`:`step(${radius},1.0)`;};
 const includes=config.clippingVolumes.filter(v=>v.operation==='include').map(volume);
 return `float bounverseRegionClip(vec3 p){float w=${bound(config.bounds,'p')};${includes.length?`w*= ${includes.reduce((a,b)=>`max(${a},${b})`)};`:''}${config.clippingVolumes.filter(v=>v.operation==='exclude').map(v=>`w*=1.0-${volume(v)};`).join('')}return w;}`;
}

/** Coverage is intersected with source cleanup, never unioned with its include volumes. */
export function clippedRegionGlsl(region:ReconstructionRegion){
 const base=regionGlsl(region.config);if(!region.coverage)return base;
 return base.replace(/bounverseRegionClip/g,'bounverseSourceClip')+'\n'+regionGlsl({...region.config,clippingVolumes:region.coverage}).replace(/bounverseRegionClip/g,'bounverseCoverageClip')+'\nfloat bounverseRegionClip(vec3 p){return bounverseSourceClip(p)*bounverseCoverageClip(p);}';
}
