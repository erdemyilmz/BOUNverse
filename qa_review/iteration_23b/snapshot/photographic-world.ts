import * as T from 'three';
import {PhotoSurfacePalette,updateSurfaceRays} from './photo-surfaces';
import {PhotographicPreviewComposer} from './photographic-preview';
import {nearestPath,DirectionGate,smooth} from './reconstruction-region';
import type {SparkRenderer} from '@sparkjsdev/spark';
import type {Campus} from './types';
import {NativeSplats,registration,type ReconstructionMode} from './native-splats';
import region from './reconstructions/hamlin-washburn-region.json';
import type {PhotographicRegistry,PhotoCandidate,PhotographicZone} from './photographic-contract';
export type PhotoViewMode='architectural'|'photorealistic'|'comparison'|'preview';
type Entry={zone:PhotographicZone;candidate:PhotoCandidate;native:NativeSplats};
export function legacyPhotographicRegistry(data:Campus):PhotographicRegistry {
 const a=data.assets.find(a=>a.id===registration.assetId);
 return {version:1,origin:data.origin,zones:a?[{id:'hamlin-washburn',label:'Hamlin–Washburn passage',priority:0,architecturalAssetIds:data.representations?.find(r=>r.splatAssetId===a.id)?.assetIds??[],preferredCandidateId:'atlas-original',candidates:[{id:'atlas-original',label:'Original Atlas · alignment limited',splatUrl:registration.splatUrl,anchor:{position:a.position,rotation:a.rotation,scale:a.scale},rawToAsset:registration.rawToAsset as PhotoCandidate['rawToAsset'],region,legacyAssetId:a.id,meshUrl:a.url,colliderUrl:a.colliderUrl,validated:false,comparisonEnabled:true,alignment:{blendValidated:false,notes:'Passage useful; approximately 0.82 footprint scale. Comparison only. No surveyed alignment control points published.',controlPoints:[]},groundCoverageValidated:false}]}]:[]};
}
/** Owns visual resources only. Never receives a physics world. */
export class PhotographicWorld {
 readonly entries:Entry[]=[];viewMode:PhotoViewMode='architectural';mode:ReconstructionMode='architecture';
 private composer?:PhotographicPreviewComposer;private groundSampler?:(x:number,z:number)=>number|undefined;private terrainHash='';private groundGap:number|undefined;private previewModels:T.Object3D[]=[];private headingDifference:number|undefined;
 private shared?:SparkRenderer;private selected=new Map<string,string>();private debug=new T.Group();private bounds=false;private controls=false;
 private cameraYaw=0;private cameraPitch=0;private directionGates=new Map<string,DirectionGate>();private directionStatus:{difference:number;confidence:number;eligible:boolean}|undefined;
 readonly continuous=typeof location==='undefined'||!new URLSearchParams(location.search).has('legacyPhoto');private palette?:PhotoSurfacePalette;private roots=new Set<T.Object3D>();
 private groundProbes=new Map<string,{samples:number;p5:number;p50:number;p95:number;certified:false}>();
 constructor(data:Campus,private scene:T.Scene,renderer:T.WebGLRenderer,warn:(s:string)=>void){
  const registry=data.photographicRegistry??legacyPhotographicRegistry(data);
  for(const zone of [...registry.zones].sort((a,b)=>b.priority-a.priority)){
   this.selected.set(zone.id,zone.preferredCandidateId??zone.candidates[0]?.id);
   for(const candidate of zone.candidates){const native=new NativeSplats(data,scene,renderer,warn,{candidate,zone,spark:module=>{if(!this.shared){this.shared=new module.SparkRenderer({renderer,enableLod:false,sortRadial:false});scene.add(this.shared);}return this.shared;}});this.entries.push({zone,candidate,native});}
  }const surfaces=this.entries.flatMap(e=>e.candidate.surfacePatches??[]);if(surfaces.length&&typeof document!=='undefined')this.palette=new PhotoSurfacePalette(surfaces,'/reconstruction-assets/'+this.entries.find(e=>e.candidate.surfaceAtlas)!.candidate.surfaceAtlas,renderer.capabilities.getMaxAnisotropy());this.debug.name='reconstruction-inspection';scene.add(this.debug);
 }
 get available(){return this.entries.some(e=>e.native.available);}
 get visuallyActive(){return this.entries.some(e=>e.native.visuallyActive);}
 private get primary(){return this.entries.find(e=>e.native.visuallyActive)??this.entries.find(e=>this.selected.get(e.zone.id)===e.candidate.id)??this.entries[0];}
 setMode(mode:ReconstructionMode){this.mode=mode;this.viewMode=mode==='architecture'||mode==='hybrid'?'architectural':'comparison';if(mode==='hybrid')this.mode='architecture';}
 setViewMode(mode:PhotoViewMode){if(!['architectural','photorealistic','comparison','preview'].includes(mode))return false;this.viewMode=mode;if(mode==='preview')for(const e of this.entries)if(e.zone.previewCandidateId&&!this.entries.some(p=>p.zone.id===e.zone.id&&this.selected.get(e.zone.id)===p.candidate.id&&p.candidate.experimentalPreview?.enabled))this.selected.set(e.zone.id,e.zone.previewCandidateId);this.mode=mode==='architectural'?'architecture':'splat';return true;}
 selectCandidate(zone:string,id:string){const e=this.entries.find(e=>e.zone.id===zone&&e.candidate.id===id&&e.candidate.comparisonEnabled);if(!e)return false;this.selected.set(zone,id);this.updateInspection();return true;}
 async preload(zone?:string,id?:string){if(!zone&&this.viewMode==='preview'&&this.continuous){const patches=this.entries.filter(e=>e.candidate.surfacePatches);if(patches.length){await Promise.all(patches.map(e=>e.native.load()));return patches.every(e=>e.native.state==='ready');}}const e=zone?this.entries.find(e=>e.zone.id===zone&&e.candidate.id===(id??this.selected.get(zone))):this.primary;if(e)await e.native.load();return e?.native.state==='ready';}
 registerVisuals(root:T.Object3D){this.roots.add(root);if(this.continuous)this.palette?.register(root);this.entries.forEach(e=>e.native.registerVisuals(root));}
 registerGround(root:T.Object3D){this.roots.add(root);if(this.continuous)this.palette?.register(root);this.entries.forEach(e=>e.native.registerGround(root));}
 releaseRoot(root:T.Object3D){this.roots.delete(root);[...this.entries].reverse().forEach(e=>e.native.releaseRoot(root));this.palette?.release(root);}
 setOverrides(v:{filtersEnabled?:boolean;groundMaskEnabled?:boolean}){this.entries.forEach(e=>e.native.setOverrides(v));}
 update(position:T.Vector3,roots:T.Object3D[],dt:number){
  // Restore clean architecture once, then let only the selected candidate suppress it.
  const ids=new Set(this.entries.flatMap(e=>e.zone.architecturalAssetIds));for(const root of roots)if(ids.has(root.userData.assetId))root.visible=true;
  this.directionStatus=undefined;
  if(this.palette){const headings=this.entries.find(e=>e.candidate.surfacePatches?.some(p=>p.kind==='facade'))?.candidate.region.validViews.direction?.headings??[];updateSurfaceRays(this.palette.rays.value,headings,position);}
  const accepted:Entry[]=[],activeEntries:Entry[]=[];
  for(const e of this.entries){
   const preferred=e.zone.candidates.find(c=>c.id===e.zone.preferredCandidateId&&c.validated)??e.zone.candidates.find(c=>c.validated);
   let chosen=this.viewMode==='preview'?this.selected.get(e.zone.id)===e.candidate.id&&!!e.candidate.experimentalPreview?.enabled:this.viewMode==='photorealistic'?e.candidate===preferred:this.viewMode==='comparison'&&this.selected.get(e.zone.id)===e.candidate.id&&e.candidate.comparisonEnabled;
   const localized=this.viewMode==='preview'&&this.continuous&&this.entries.some(v=>v.candidate.surfacePatches);if(e.candidate.surfacePatches)chosen=localized;else if(localized)chosen=false;
   const direction=e.candidate.region.validViews.direction;if(chosen&&this.viewMode==='preview'&&direction&&!e.candidate.surfacePatches){let gate=this.directionGates.get(e.candidate.id);if(!gate){gate=new DirectionGate();this.directionGates.set(e.candidate.id,gate);}const difference=e.native.region!.directionDifference(position,this.cameraYaw,this.cameraPitch),eligible=gate.update(difference,dt,direction);this.directionStatus={difference,confidence:1-smooth(direction.enterDegrees,direction.exitDegrees,difference),eligible};chosen=eligible;}
   const conflict=!e.candidate.surfacePatches&&accepted.some(other=>other.zone.id===e.zone.id||other.native.region!.worldBounds.intersectsBox(e.native.region!.worldBounds));
   if(chosen&&!conflict){activeEntries.push(e);if(e.native.region!.viewWeight(position)>0||e.native.region!.opacity>0)accepted.push(e);}
  }
  // Inactive effects go to zero before any selected representation hides roots.
  for(const e of [...this.entries.filter(e=>!activeEntries.includes(e)),...activeEntries]){
   const active=activeEntries.includes(e),mode=active?(this.mode==='mesh'?(e.candidate.legacyAssetId?'mesh':'architecture'):'splat'):'architecture';if(e.native.mode!==mode)e.native.setMode(mode);
   e.native.previewMode=(this.viewMode==='preview'||this.viewMode==='comparison')&&active&&!!e.candidate.experimentalPreview?.enabled;
   e.native.previewGroundAllowed=true;
   if(!e.candidate.surfacePatches&&e.native.previewMode&&this.viewMode==='preview'&&this.groundSampler){const c=e.candidate,near=nearestPath(position,c.region.validViews.path),ground=this.groundSampler(position.x,position.z),expected=near.height-.85;this.groundGap=ground===undefined?undefined:expected-ground;e.native.previewGroundAllowed=ground!==undefined&&Math.abs(this.groundGap!)<1.75;}
   e.native.comparisonExclusive=this.viewMode==='comparison';
   e.native.update(position,roots.filter(r=>e.candidate.legacyAssetId!==undefined&&r.userData.assetId===e.candidate.legacyAssetId),dt,roots.filter(r=>e.zone.architecturalAssetIds.includes(r.userData.assetId)));
   if(!active)e.native.deactivate();
   if(e.native.state==='ready'&&e.candidate.experimentalPreview&&this.groundSampler&&!this.groundProbes.has(e.candidate.id)){const values=e.native.samplePhotographicGround().flatMap(p=>{const ground=this.groundSampler!(p.x,p.z);return ground===undefined?[]:[p.y-ground];}).sort((a,b)=>a-b);if(values.length)this.groundProbes.set(e.candidate.id,{samples:values.length,p5:values[Math.floor(values.length*.05)],p50:values[Math.floor(values.length*.5)],p95:values[Math.floor(values.length*.95)],certified:false});}
  }
  this.previewModels=roots.filter(r=>activeEntries.some(e=>e.native.previewMode&&!e.candidate.surfacePatches&&[...e.zone.architecturalAssetIds,...(e.candidate.experimentalPreview?.hideAssetIds??[])].includes(r.userData.assetId)));
  if(this.shared){this.shared.visible=this.visuallyActive;const adaptive=activeEntries.find(e=>e.candidate.rendering?.lod==='quality');this.shared.enableLod=!!adaptive;this.shared.lodSplatCount=adaptive?.candidate.rendering?.targetSplats??2500000;}
 }
 setMeshExclusions(bounds:{min:number[];max:number[]}[]){if(this.palette)this.palette.proxyScene.children.forEach((o,i)=>{const p=this.palette!.patches[i];o.visible=!bounds.some(b=>Math.max(p.a[0],p.b[0])>=b.min[0]&&Math.min(p.a[0],p.b[0])<=b.max[0]&&Math.max(p.a[1],p.b[1])>=b.min[2]&&Math.min(p.a[1],p.b[1])<=b.max[2]);});}
 setPhysicalGround(hash:string,sample:(x:number,z:number)=>number|undefined){this.terrainHash=hash;this.groundSampler=sample;}
 renderPreview(renderer:T.WebGLRenderer,camera:T.Camera){const localized=this.viewMode==='preview'&&this.continuous&&this.palette;const active=this.entries.filter(e=>e.candidate.surfacePatches&&e.native.visuallyActive);if(localized&&active.length){this.composer??=new PhotographicPreviewComposer();this.composer.render(renderer,this.scene,camera,[...new Set(active.flatMap(e=>e.native.renderRoots))],[],1,()=>{},this.palette!.proxyScene,this.palette!.ownerScene);return true;}const e=this.entries.find(e=>e.native.previewMode&&e.native.visuallyActive);if(!e)return false;const h=e.candidate.experimentalPreview!.observedHeadings.reduce((a,b)=>Math.hypot(a.x-camera.position.x,a.z-camera.position.z)<Math.hypot(b.x-camera.position.x,b.z-camera.position.z)?a:b),yaw=new T.Euler().setFromQuaternion(camera.quaternion,'YXZ').y;this.headingDifference=Math.abs(Math.atan2(Math.sin(yaw+h.yaw_deg*Math.PI/180),Math.cos(yaw+h.yaw_deg*Math.PI/180)))*180/Math.PI;this.composer??=new PhotographicPreviewComposer();this.composer.render(renderer,this.scene,camera,e.native.renderRoots,this.previewModels,e.native.previewWeight,enabled=>{if(e.native.effects)e.native.effects.previewBlend.value=Number(enabled);});return true;}
 sampleCoverage(renderer:T.WebGLRenderer){return this.visuallyActive?this.composer?.sampleCoverage(renderer)??{nativePixelFraction:0,opaquePixelFraction:0,samples:0,qualityValidated:false}:{nativePixelFraction:0,opaquePixelFraction:0,samples:0,qualityValidated:false};}
 setViewCamera(camera:T.Camera){const e=new T.Euler().setFromQuaternion(camera.quaternion,'YXZ');this.cameraYaw=e.y;this.cameraPitch=e.x;}
 setSurfacePaletteEnabled(enabled:boolean){if(this.palette)this.palette.enabled.value=Number(enabled);}
 releaseUnusedCandidates(){for(const e of this.entries)if(!e.native.visuallyActive)e.native.releaseVisual();}
 recommendedPreviewId(){const candidates=this.entries.filter(e=>e.candidate.experimentalPreview?.enabled&&!e.candidate.surfacePatches);return candidates.find(e=>e.candidate.experimentalPreview?.preferred)?.candidate.id??candidates.find(e=>e.candidate.experimentalPreview!.terrainConformed===(!this.terrainHash||e.candidate.experimentalPreview!.publishedTerrainSha256===this.terrainHash))?.candidate.id??candidates[0]?.candidate.id;}
 previewCandidate(){return this.entries.find(e=>e.candidate.experimentalPreview?.enabled&&this.selected.get(e.zone.id)===e.candidate.id)??this.entries.find(e=>e.candidate.id===e.zone.previewCandidateId);}
 setInspection(bounds:boolean,controls:boolean){this.bounds=bounds;this.controls=controls;this.updateInspection();}
 private updateInspection(){
  for(const child of [...this.debug.children]){child.removeFromParent();(child as T.Mesh).geometry?.dispose();const m=(child as T.Mesh).material;if(Array.isArray(m))m.forEach(x=>x.dispose());else m?.dispose();}
  const seen=new Set<string>();for(const e of this.entries){if(this.selected.get(e.zone.id)!==e.candidate.id||seen.has(e.zone.id))continue;seen.add(e.zone.id);const r=e.native.region!;
   if(this.bounds){this.debug.add(new T.Box3Helper(r.worldBounds,e.candidate.validated?0x44ff88:0xffbb44));const points=r.config.validViews.path.map(p=>new T.Vector3().fromArray(p).applyMatrix4(r.referenceToWorld));this.debug.add(new T.Line(new T.BufferGeometry().setFromPoints(points),new T.LineBasicMaterial({color:0x44bbff,depthTest:false})));}
   if(this.controls){const c=e.candidate,transform=(t:PhotoCandidate['anchor'])=>new T.Matrix4().compose(new T.Vector3(...t.position),new T.Quaternion().setFromEuler(new T.Euler(...t.rotation)),new T.Vector3(...t.scale)),matrix=transform(c.anchor).multiply(transform(c.rawToAsset));for(const p of c.alignment.controlPoints){const world=new T.Vector3(...p.world),actual=new T.Vector3(...p.raw).applyMatrix4(matrix);this.debug.add(new T.Line(new T.BufferGeometry().setFromPoints([world,actual]),new T.LineBasicMaterial({color:0xff4488,depthTest:false})));for(const [v,color]of [[world,0x44ff88],[actual,0xff4488]] as const){const marker=new T.Mesh(new T.SphereGeometry(.13,8,6),new T.MeshBasicMaterial({color,depthTest:false}));marker.position.copy(v);this.debug.add(marker);}}}
  }
 }
 snapshot(){return {...this.primary?.native.snapshot(),available:this.available,mode:this.mode,viewMode:this.viewMode,splatVisible:this.visuallyActive,zones:this.entries.map(e=>({zoneId:e.zone.id,id:e.candidate.id,label:e.candidate.label,validated:e.candidate.validated,comparisonEnabled:e.candidate.comparisonEnabled,selected:this.selected.get(e.zone.id)===e.candidate.id,alignment:e.candidate.alignment,groundCoverageValidated:e.candidate.groundCoverageValidated,...e.native.snapshot()})),residentBytes:this.entries.reduce((n,e)=>n+(e.native.state==='ready'?e.native.bytes:0),0),surfaceRendering:{enabled:this.continuous,loadingIds:this.entries.filter(e=>e.candidate.surfacePatches&&e.native.state==='loading').map(e=>e.candidate.id),activeIds:this.entries.filter(e=>e.candidate.surfacePatches&&e.native.visuallyActive).map(e=>e.candidate.id),palette:this.palette?.snapshot()},rendererCount:Number(!!this.shared),preview:{experimental:true,active:this.viewMode==='preview',candidateId:this.previewCandidate()?.candidate.id,groundGap:this.groundGap,groundProbe:this.groundProbes.get(this.previewCandidate()?.candidate.id??''),direction:this.directionStatus,headingDifferenceDeg:this.headingDifference,terrainHash:this.terrainHash,terrainMatchesPublished:this.previewCandidate()?.candidate.experimentalPreview?.publishedTerrainSha256===this.terrainHash,compositor:this.composer?.snapshot()}};}
 dispose(){this.composer?.dispose();[...this.entries].reverse().forEach(e=>e.native.dispose());this.palette?.dispose();this.shared?.removeFromParent();this.shared?.dispose();this.bounds=false;this.controls=false;this.updateInspection();this.debug.removeFromParent();}
}
