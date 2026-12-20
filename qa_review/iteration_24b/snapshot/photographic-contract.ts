import type {PhotoSurface} from './photo-surfaces';
import type {Vec3} from './types';
import type {ReconstructionRegionConfig} from './reconstruction-region';
export interface PhotoTransform {position:Vec3;rotation:Vec3;scale:Vec3}
export interface PhotoCandidate {
  id:string;label:string;splatUrl:string;assetRoot?:'campus'|'rendering';anchor:PhotoTransform;rawToAsset:PhotoTransform;
  region:ReconstructionRegionConfig;validated:boolean;comparisonEnabled:boolean;
  alignment:{blendValidated:boolean;notes:string;controlPoints:{id:string;raw:Vec3;world:Vec3}[]};
  groundCoverageValidated:boolean;replaceProceduralVisuals?:boolean;replacementVolumes?:ReconstructionRegionConfig['clippingVolumes'];
  experimentalPreview?:{enabled:boolean;terrainConformed:boolean;preferred?:boolean;manifestUrl?:string;hideAssetIds?:string[];sha256:string;publishedTerrainSha256:string;photographicPath:number[][];observedHeadings:{t:number;x:number;y:number;z:number;yaw_deg:number}[];sourceGroundCameraHeight:number};
  legacyAssetId?:string;meshUrl?:string;colliderUrl?:string;
  surfacePatches?:PhotoSurface[];surfaceAtlas?:string;
  rendering?:{lod:'off'|'quality';targetSplats?:number};
}
export interface PhotographicZone {id:string;label:string;priority:number;architecturalAssetIds:string[];candidates:PhotoCandidate[];preferredCandidateId?:string;previewCandidateId?:string}
export interface PhotographicRegistry {version:1;origin:{lat:number;lon:number;elevation:number};zones:PhotographicZone[]}
const finite3=(v:unknown):v is Vec3=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite);
const safeUrl=(s:unknown)=>typeof s==='string'&&s.length>0&&!s.startsWith('/')&&!/[\\:]|\.\./.test(s);
export function validatePhotographicRegistry(input:unknown):PhotographicRegistry {
  const r=input as PhotographicRegistry;
  if(r?.version!==1||!r.origin||![r.origin.lat,r.origin.lon,r.origin.elevation].every(Number.isFinite)||!Array.isArray(r.zones))throw Error('Invalid photographic registry');
  const ids=new Set<string>();
  for(const z of r.zones){if(typeof z.id!=='string'||!z.id||typeof z.label!=='string'||ids.has(z.id)||!Array.isArray(z.candidates)||!Number.isFinite(z.priority)||!Array.isArray(z.architecturalAssetIds)||!z.architecturalAssetIds.every(id=>typeof id==='string'&&id.length>0))throw Error('Invalid or duplicate photographic zone');ids.add(z.id);const candidates=new Set<string>();
    for(const c of z.candidates){if(typeof c.id!=='string'||!c.id||typeof c.label!=='string'||candidates.has(c.id)||!safeUrl(c.splatUrl)||typeof c.validated!=='boolean'||typeof c.comparisonEnabled!=='boolean')throw Error('Invalid photographic candidate');candidates.add(c.id);
      if(c.experimentalPreview){const p=c.experimentalPreview;if(p.manifestUrl!==undefined&&!safeUrl(p.manifestUrl)||p.hideAssetIds!==undefined&&(!Array.isArray(p.hideAssetIds)||!p.hideAssetIds.every(id=>typeof id==='string'&&id.length>0))||p.enabled!==true||typeof p.terrainConformed!=='boolean'||!/^([a-f0-9]{64})$/.test(p.sha256)||!/^([a-f0-9]{64})$/.test(p.publishedTerrainSha256)||!Array.isArray(p.photographicPath)||p.photographicPath.length<2||!p.photographicPath.every(finite3)||!Array.isArray(p.observedHeadings)||!Number.isFinite(p.sourceGroundCameraHeight)||p.sourceGroundCameraHeight<=0)throw Error('Invalid experimental preview metadata');}
      if(c.assetRoot!==undefined&&!['campus','rendering'].includes(c.assetRoot))throw Error('Invalid photographic asset root');
      if(c.surfacePatches&&(!safeUrl(c.surfaceAtlas)||!Array.isArray(c.surfacePatches)||c.surfacePatches.length>64||c.surfacePatches.some(s=>!['facade','ground'].includes(s.kind)||s.a.length!==2||s.b.length!==2||s.normal.length!==2||s.atlasRect.length!==4||![...s.a,...s.b,...s.normal,...s.atlasRect,s.minY,s.maxY,s.width].every(Number.isFinite)||s.width<=0)))throw Error('Invalid surface partition');
      if(c.rendering&&(!['off','quality'].includes(c.rendering.lod)||c.rendering.targetSplats!==undefined&&(!Number.isFinite(c.rendering.targetSplats)||c.rendering.targetSplats<250000||c.rendering.targetSplats>4000000)))throw Error('Invalid photographic LOD budget');
      for(const t of [c.anchor,c.rawToAsset])if(!t||!finite3(t.position)||!finite3(t.rotation)||!finite3(t.scale)||t.scale.some(v=>v<=0||Math.abs(v-t.scale[0])>1e-5))throw Error('Invalid photographic transform');
      const g=c.region;if(!g||!g.id||!finite3(g.bounds?.min)||!finite3(g.bounds?.max)||g.bounds.max.some((v,i)=>v<=g.bounds.min[i])||!Array.isArray(g.validViews?.path)||g.validViews.path.length<2||!g.validViews.path.every(finite3)||!(g.validViews.outerRadius>g.validViews.innerRadius)||!(g.validViews.verticalOuter>g.validViews.verticalInner)||!(g.transition?.releaseDistance>g.transition?.prefetchDistance)||!(g.transition.seconds>0)||!g.filter||!(g.filter.maxAxisEnd>g.filter.maxAxisStart)||!(g.ground?.cellSize>0)||!Array.isArray(g.clippingVolumes))throw Error('Invalid photographic region');
      if(!g.referenceTransform||![g.referenceTransform.position,g.referenceTransform.rotation,g.referenceTransform.scale].every(finite3)||g.referenceTransform.scale.some(x=>x<=0)||typeof c.groundCoverageValidated!=='boolean'||!Array.isArray(g.cleanMeshPrefixes)||!g.cleanMeshPrefixes.every(p=>typeof p==='string')||![g.bounds.feather,...Object.values(g.filter),...Object.values(g.transition),g.validViews.innerRadius,g.validViews.outerRadius,g.validViews.verticalInner,g.validViews.verticalOuter,g.ground.cellSize,g.ground.pathRadius,g.ground.cameraHeight,g.ground.heightTolerance].every(x=>Number.isFinite(x)&&x>=0)||g.validViews.path.length>10000||(g.bounds.max[0]-g.bounds.min[0])*(g.bounds.max[2]-g.bounds.min[2])/g.ground.cellSize**2>4000000||g.filter.needleRatioEnd<=g.filter.needleRatioStart||typeof g.ground.enabled!=='boolean')throw Error('Unsafe photographic region parameters');
      if(!c.alignment||typeof c.alignment.blendValidated!=='boolean'||!Array.isArray(c.alignment.controlPoints)||c.alignment.controlPoints.some(p=>!finite3(p.raw)||!finite3(p.world)))throw Error('Invalid alignment control points');
      if(g.validViews.direction){const d=g.validViews.direction;if(!Array.isArray(d.headings)||d.headings.length<2||d.headings.some(h=>!finite3(h.position)||(!Number.isFinite(h.yaw)||h.pitch!==undefined&&!Number.isFinite(h.pitch)))||!(d.enterDegrees>0&&d.exitDegrees>d.enterDegrees&&d.exitDegrees<=180&&d.settleSeconds>=.1&&d.settleSeconds<=5))throw Error('Invalid directional coverage');}
      for(const v of [...g.clippingVolumes,...(c.replacementVolumes??[])])if(!finite3(v.min)||!finite3(v.max)||v.max.some((x,i)=>x<=v.min[i])||!['box','ellipsoid'].includes(v.shape)||!['include','exclude'].includes(v.operation)||!Number.isFinite(v.feather)||v.feather<0)throw Error('Invalid clipping volume');
      if(c.replaceProceduralVisuals!==undefined&&(typeof c.replaceProceduralVisuals!=='boolean'||c.replaceProceduralVisuals&&!c.validated))throw Error('Procedural replacement requires validated coverage');
      if(c.validated&&(!c.replacementVolumes?.some(v=>v.operation==='include')||c.alignment.controlPoints.length<3))throw Error('Validated photography requires explicit replacement coverage and at least three alignment control points');
    }
    if(z.previewCandidateId&&!z.candidates.some(c=>c.id===z.previewCandidateId&&c.experimentalPreview?.enabled))throw Error('Unknown experimental preview candidate');
    if(z.preferredCandidateId&&!candidates.has(z.preferredCandidateId))throw Error('Unknown preferred photographic candidate');
  }return r;
}
