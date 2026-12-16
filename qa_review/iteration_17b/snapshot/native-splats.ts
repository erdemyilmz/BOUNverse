import {updateSurfaceRays} from './photo-surfaces';
import * as T from "three";
import { assetUrl } from "./data";
import registration from "./reconstructions/hamlin-washburn.json";
import type { Campus } from "./types";
import type { SplatMesh, SparkRenderer } from "@sparkjsdev/spark";
import regionConfig from './reconstructions/hamlin-washburn-region.json';
import {ReconstructionRegion,nearestPath,type ReconstructionRegionConfig} from './reconstruction-region';
import {ReconstructionEffects,splatRegionModifier} from './reconstruction-effects';
import {representationPolicy,type RepresentationMode} from './representation-policy';
import type {PhotoCandidate,PhotographicZone} from './photographic-contract';
import type {BuildingRepresentation} from './types';

export type ReconstructionMode = RepresentationMode;
export { registration };
export class NativeSplats {
  private registration=registration;
  private regionConfig:ReconstructionRegionConfig=regionConfig;
  private sharedSpark=false;
  mode: ReconstructionMode = "architecture";
  private representation?:BuildingRepresentation;
  private representationStatus=representationPolicy('architecture',undefined,new Set());
  private architectureFallbackVisible=false;
  state: "idle" | "loading" | "ready" | "error" = "idle";
  error = "";
  loadMs = 0;fetchMs=0;decodeMs=0;private inactiveSeconds=0;
  count = 0;
  bytes = 0;
  private active = true;
  private splat?: SplatMesh;
  private spark?: SparkRenderer;
  private parent = new T.Group();
  private abort?: AbortController;
  private asset?: Campus["assets"][number];
  readonly region?:ReconstructionRegion;
  readonly effects?:ReconstructionEffects;
  readonly filtersEnabled={value:1};
  private visualRoots=new Map<T.Object3D,{cores:T.Mesh[];facades:T.Mesh[]}>();
  private resourceDistance=Infinity;
  private architectureRoots=new Set<T.Object3D>();
  comparisonExclusive=false;previewMode=false;previewGroundAllowed=true;hashVerified=false;private previewCoverageEligible=false;
  readonly surfaceCamera={value:new T.Vector3()};private lastSurfaceCamera=new T.Vector3(1e6,1e6,1e6);
  get previewWeight(){return this.previewMode?this.region?.opacity??0:0;}
  get renderRoots(){return this.spark?[this.parent,this.spark]:[];}
  /** Sparse diagnostics only: photographs never generate collision support. */
  samplePhotographicGround(){const mesh=this.splat,packed=mesh?.packedSplats,region=this.region;if(!mesh||!packed||!region)return [];mesh.updateWorldMatrix(true,false);const points:T.Vector3[]=[];for(let i=0;i<packed.numSplats;i+=Math.max(1,Math.floor(packed.numSplats/6000))){const s=packed.getSplat(i);if(s.opacity<.4)continue;const v=s.scales,min=Math.min(v.x,v.y,v.z),normal=new T.Vector3(Number(min===v.x),Number(min===v.y),Number(min===v.z)).applyQuaternion(s.quaternion).transformDirection(mesh.matrixWorld);if(Math.abs(normal.y)<.7)continue;const world=s.center.clone().applyMatrix4(mesh.matrixWorld),p=region.referencePoint(world),near=nearestPath(p,region.config.validViews.path);if(near.distance<2&&Math.abs(p.y-(near.height-.85))<.65&&region.clipWeight(p)>.9)points.push(world);}return points;}
  deactivate(){if(this.region){this.region.opacity=0;this.region.target=0;}if(this.effects){this.effects.blend.value=0;this.effects.meshBlend.value=0;this.effects.previewBlend.value=0;}if(this.splat){this.splat.visible=false;this.splat.opacity=0;}}
  private surfaceRays={value:Array.from({length:12},()=>new T.Vector4())};
  constructor(
    data: Campus,
    private scene: T.Scene,
    private renderer: T.WebGLRenderer,
    private warn: (message: string) => void,
    private options?:{candidate:PhotoCandidate;zone:PhotographicZone;spark:(module:typeof import('@sparkjsdev/spark'))=>SparkRenderer},
  ) {
    if(options){const c=options.candidate;
      this.registration={...registration,assetId:c.legacyAssetId??c.id,meshUrl:c.meshUrl??'',colliderUrl:c.colliderUrl??'',splatUrl:c.splatUrl,rawToAsset:c.rawToAsset};
      this.regionConfig=c.region;
    }
    this.representation=data.representations?.find(r=>r.splatAssetId===this.registration.assetId);
    this.asset = data.assets.find(
      (a) =>
        a.id === this.registration.assetId &&
        a.url === this.registration.meshUrl &&
        a.colliderUrl === this.registration.colliderUrl,
    );
    if(options){this.asset={id:this.registration.assetId,type:'reconstruction',url:options.candidate.meshUrl??'',...options.candidate.anchor};this.representation={id:options.zone.id,splatAssetId:this.registration.assetId,assetIds:options.zone.architecturalAssetIds,validated:true,hybridValidated:options.candidate.validated&&options.candidate.alignment.blendValidated};}
    if (this.asset) {
      this.parent.position.set(...this.asset.position);
      this.parent.rotation.set(...this.asset.rotation);
      this.parent.scale.set(...this.asset.scale);
      scene.add(this.parent);
      this.region=new ReconstructionRegion(this.regionConfig,this.parent,options?.candidate.replacementVolumes);
      this.effects=new ReconstructionEffects(this.region);
      if(options)this.effects.groundEnabled.value=Number(options.candidate.groundCoverageValidated);
    }
  }
  get available() {
    return !!this.asset;
  }
  get visuallyActive(){return this.splat?.visible??false;}
  async load() {
    if (!this.asset || this.state === "loading" || this.state === "ready")
      return;
    this.state = "loading";
    this.error = "";
    const start = performance.now();
    this.abort = new AbortController();
    let mesh: SplatMesh | undefined;
    try {
      const [spark, response] = await Promise.all([
        import("@sparkjsdev/spark"),
        fetch(this.options?.candidate.assetRoot==='rendering'?assetUrl(this.registration.splatUrl).replace('/campus/','/reconstruction-assets/'):assetUrl(this.registration.splatUrl), {
          cache: "no-store",
          signal: AbortSignal.any([
            this.abort.signal,
            AbortSignal.timeout(60000),
          ]),
        }),
      ]);
      if (!response.ok) throw Error(`SPZ request failed (${response.status})`);
      const buffer = await response.arrayBuffer();
      if (!this.active) return;
      if(this.options?.candidate.experimentalPreview){const expected=this.options.candidate.experimentalPreview.sha256,actual=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',buffer))).map(n=>n.toString(16).padStart(2,'0')).join('');if(actual!==expected)throw Error('Photographic candidate hash mismatch');this.hashVerified=true;}
      this.fetchMs=performance.now()-start;const decodeStart=performance.now();
      this.bytes = buffer.byteLength;
      mesh = new spark.SplatMesh({
        fileBytes: buffer,
        fileName: this.registration.splatUrl,
        lod: this.options?.candidate.rendering?.lod==='quality'?'quality':false,
        enableLod: this.options?.candidate.rendering?.lod==='quality',
        raycastable: false,
      });
      mesh.position.fromArray(this.registration.rawToAsset.position);
      mesh.rotation.set(
        ...(this.registration.rawToAsset.rotation as [number, number, number]),
      );
      mesh.scale.fromArray(this.registration.rawToAsset.scale);
      mesh.visible = false;
      await mesh.initialized;this.decodeMs=performance.now()-decodeStart;
      if (!this.active) {
        mesh.dispose();
        return;
      }
      const region=this.region!,effects=this.effects!;
      mesh.worldModifier=splatRegionModifier(spark,region,this.filtersEnabled,this.options?.candidate.surfacePatches?{patches:this.options.candidate.surfacePatches,camera:this.surfaceCamera,rays:this.surfaceRays}:undefined);
      mesh.updateGenerator();
      mesh.updateMatrix();
      effects.buildGroundMask(mesh,region.referenceMatrix.clone().multiply(mesh.matrix),!!effects.groundEnabled.value,!!this.options?.candidate.experimentalPreview);
      this.sharedSpark=!!this.options;
      this.spark = this.options?this.options.spark(spark):new spark.SparkRenderer({
        renderer: this.renderer,
        enableLod: false,
        sortRadial: false,
      });
      if(!this.sharedSpark)this.scene.add(this.spark);
      this.splat = mesh;
      this.parent.add(mesh);
      this.count = mesh.numSplats;
      this.loadMs = performance.now() - start;
      this.state = "ready";
    } catch (error) {
      mesh?.dispose();
      if (!this.active) return;
      this.error = error instanceof Error ? error.message : String(error);
      this.state = "error";
      this.warn(
        "Gaussian Splat unavailable; keeping clean building geometry. Use settings to retry.",
      );
    }
  }
  setMode(mode: ReconstructionMode) {
    if(mode==='hybrid'&&!this.representation?.hybridValidated)mode='architecture';
    this.mode = mode;
    if((mode==='splat'||mode==='hybrid')&&this.state==='error')this.state='idle';
  }
  registerVisuals(root:T.Object3D){if(!this.options?.candidate.surfacePatches&&this.options?.candidate.experimentalPreview&&root.userData.assetType!=='building'&&root.userData.assetType!=='reconstruction')this.effects?.registerPreviewProps(root);if(this.options?.candidate.validated&&this.options.candidate.replaceProceduralVisuals)this.effects?.registerProcedural(root);}
  registerGround(root:T.Object3D){if(!this.options||this.options.candidate.groundCoverageValidated)this.effects?.registerGround(root);}
  releaseRoot(root:T.Object3D){this.effects?.releaseRoot(root);this.visualRoots.delete(root);this.architectureRoots.delete(root);}
  private prepareRoot(root:T.Object3D){
    if(this.visualRoots.has(root)||!this.effects)return;
    const cores:T.Mesh[]=[],facades:T.Mesh[]=[];
    root.traverse(o=>{if(o instanceof T.Mesh){if(this.regionConfig.cleanMeshPrefixes.some(prefix=>o.name.startsWith(prefix)))cores.push(o);else facades.push(o);}});
    // If a later exporter renames/removes the cores, a visual clone of the
    // existing footprint collider is a safe, clean proxy. Never change physics.
    if(!cores.length&&root.userData.collider){
      root.updateWorldMatrix(true,true);const inverse=root.matrixWorld.clone().invert();
      root.userData.collider.updateWorldMatrix(true,true);
      root.userData.collider.traverse((o:T.Object3D)=>{if(o instanceof T.Mesh){const geometry=o.geometry.clone().applyMatrix4(inverse.clone().multiply(o.matrixWorld));const core=new T.Mesh(geometry,new T.MeshStandardMaterial({color:0xaaa394,roughness:.95}));core.name='clean-footprint-proxy';core.castShadow=true;core.receiveShadow=true;root.add(core);cores.push(core);}});
    }
    cores.forEach(mesh=>this.effects!.registerCore(mesh));facades.forEach(mesh=>this.effects!.registerComparison(mesh));
    this.visualRoots.set(root,{cores,facades});
  }
  update(position: T.Vector3, meshRoots: T.Object3D[],dt:number,architectureRoots:T.Object3D[]=[] ) {
    if (!this.asset||!this.region||!this.effects) return;
    if(this.mode==="architecture")this.inactiveSeconds+=Math.min(dt,.1);else this.inactiveSeconds=0;if(this.inactiveSeconds>60&&this.state==="ready")this.unload();
    const region=this.region,effects=this.effects;region.updateAnchor(this.parent);
    const p=region.referencePoint(position),near=nearestPath(p,region.config.validViews.path);
    this.resourceDistance=Math.hypot(near.distance,p.y-near.height);
    const spatial=!!this.options?.candidate.surfacePatches;this.surfaceCamera.value.copy(position).y+=.72;if(spatial)updateSurfaceRays(this.surfaceRays.value,this.options?.candidate.region.validViews.direction?.headings??[],this.surfaceCamera.value);if(spatial&&this.surfaceCamera.value.distanceToSquared(this.lastSurfaceCamera)>.04){this.lastSurfaceCamera.copy(this.surfaceCamera.value);this.splat?.updateVersion();}
    const desired=spatial?Number(this.resourceDistance<55):region.viewWeight(position);
    const policy=this.representationStatus=representationPolicy(this.mode,this.representation,new Set(architectureRoots.map(r=>r.userData.assetId)));
    effects.architectureHybrid.value=Number(!!this.options?.candidate.replacementVolumes||this.mode==='hybrid'&&policy.hybridReady);
    for(const root of architectureRoots){root.visible=policy.architectureVisible;if(!this.options?.candidate.experimentalPreview&&!this.architectureRoots.has(root)){root.traverse(o=>{if(o instanceof T.Mesh)effects.registerArchitecture(o);});this.architectureRoots.add(root);}}
    if(this.resourceDistance<region.config.transition.prefetchDistance&&policy.splatRequested&&this.state==='idle')void this.load();
    const requested=policy.splatRequested&&this.state==='ready'&&(!this.previewMode||this.previewGroundAllowed);
    let alpha=region.update(position,dt,requested);
    const local=!!this.options?.candidate.validated&&!!this.options.candidate.replacementVolumes;
    const exclusive=!this.previewMode&&policy.architectureReady&&(!this.representation?.hybridValidated||this.comparisonExclusive);
    // Misregistered photographic/model surfaces must never blend. Comparison is
    // an exclusive, explicit mode; continuous normal exploration uses architecture.
    if(exclusive){alpha=requested&&desired>=.5?1:0;region.opacity=alpha;for(const root of architectureRoots)root.visible=policy.architectureVisible&&(local||alpha===0);}
    this.architectureFallbackVisible=architectureRoots.some(root=>root.visible)&&alpha===0;
    if(this.previewMode){
      if(!this.options?.candidate.alignment.blendValidated){
        // Unreviewed geometry switches exclusively. Hysteresis limits boundary jitter;
        // never conceal registration errors with an overlapping dissolve.
        if(desired>=.75)this.previewCoverageEligible=true;else if(desired<=.25)this.previewCoverageEligible=false;
        alpha=requested&&this.previewCoverageEligible?1:0;
      }else alpha=Math.min(alpha,desired);
      region.opacity=alpha;for(const root of architectureRoots)root.visible=true;
    }
    this.architectureFallbackVisible=architectureRoots.some(root=>root.visible)&&alpha===0;
    effects.previewBlend.value=!spatial&&this.previewMode&&alpha>.05?1:0;
    effects.blend.value=this.previewMode?0:alpha;
    effects.meshBlend.value=T.MathUtils.damp(effects.meshBlend.value,this.mode==='mesh'?desired:0,1/region.config.transition.seconds,Math.min(dt,.1));
    if(effects.meshBlend.value<.0001)effects.meshBlend.value=0;
    if(this.splat){this.splat.visible=alpha>0;this.splat.opacity=this.previewMode?1:alpha;}
    if(this.spark&&!this.sharedSpark)this.spark.visible=alpha>0;
    for(const root of meshRoots){this.prepareRoot(root);const parts=this.visualRoots.get(root)!;root.visible=(!policy.architectureVisible&&alpha<1)||effects.meshBlend.value>0;parts.cores.forEach(mesh=>mesh.visible=!policy.architectureVisible&&alpha<1);parts.facades.forEach(mesh=>mesh.visible=this.mode==='mesh'&&effects.meshBlend.value>0);}
    if(this.resourceDistance>region.config.transition.releaseDistance&&alpha===0&&this.state==='ready')this.unload();
  }
  setOverrides(options:{filtersEnabled?:boolean;groundMaskEnabled?:boolean}){
    if(options.filtersEnabled!==undefined){this.filtersEnabled.value=Number(options.filtersEnabled);this.splat?.updateVersion();}
    if(options.groundMaskEnabled!==undefined&&this.effects&&(!this.options||this.options.candidate.groundCoverageValidated))this.effects.groundEnabled.value=Number(options.groundMaskEnabled);
  }
  releaseVisual(){if(!this.visuallyActive&&this.state==="ready")this.unload();}
  private unload() {
    this.splat?.removeFromParent();
    this.splat?.dispose();
    this.splat = undefined;
    if(!this.sharedSpark){this.spark?.removeFromParent();this.spark?.dispose();}
    this.spark = undefined;
    this.state = "idle";
  }
  snapshot() {
    return {
      available: this.available,
      mode: this.mode,previewMode:this.previewMode,previewWeight:this.previewWeight,hashVerified:this.hashVerified,previewGroundAllowed:this.previewGroundAllowed,
      exclusiveArchitectureComparison:!this.previewMode&&!!this.representationStatus.architectureReady&&(!this.representation?.hybridValidated||this.comparisonExclusive),
      representation:{...this.representationStatus,configuredAssetIds:this.representation?.assetIds??[],fallbackReason:this.representationStatus.architectureReady?'':'Standalone models for this zone are not fully loaded.'},
      state: this.state,
      error: this.error,
      loadMs: this.loadMs,fetchMs:this.fetchMs,decodeMs:this.decodeMs,
      decodedPackedBytes:(this.splat?.packedSplats?.packedArray?.byteLength??0)+Object.values(this.splat?.packedSplats?.extra??{}).reduce<number>((n,v)=>n+(v instanceof Uint32Array?v.byteLength:0),0),
      lod:this.options?.candidate.rendering?.lod??'off',lodTarget:this.options?.candidate.rendering?.targetSplats,
      splats: this.count,
      bytes: this.bytes,
      splatVisible: this.splat?.visible ?? false,
      transform: this.parent.matrixWorld.toArray(),
      rawToAsset: this.registration.rawToAsset,
      region:this.region?.snapshot(),
      resourceDistance:this.resourceDistance,
      filtersEnabled:!!this.filtersEnabled.value,
      filterStats:this.effects?.filterStats,filterStatsEstimated:this.effects?.filterStatsEstimated,filterStatsSamples:this.effects?.filterStatsSamples,
      groundMaskEnabled:!!this.effects?.groundEnabled.value,
      groundCells:this.effects?.groundCells??0,
      cleanFallbackVisible:this.architectureFallbackVisible||[...this.visualRoots].some(([root,parts])=>root.visible&&parts.cores.some(m=>m.visible)),
      damagedMeshVisible:[...this.visualRoots].some(([root,parts])=>root.visible&&parts.facades.some(m=>m.visible)),
    };
  }
  dispose() {
    this.active = false;
    this.abort?.abort();
    this.unload();
    this.effects?.dispose();
    this.visualRoots.clear();this.architectureRoots.clear();
    this.parent.removeFromParent();
  }
}
