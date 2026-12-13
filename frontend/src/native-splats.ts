import * as T from "three";
import { assetUrl } from "./data";
import registration from "./reconstructions/hamlin-washburn.json";
import type { Campus } from "./types";
import type { SplatMesh, SparkRenderer } from "@sparkjsdev/spark";
import regionConfig from './reconstructions/hamlin-washburn-region.json';
import {ReconstructionRegion,nearestPath} from './reconstruction-region';
import {ReconstructionEffects,splatRegionModifier} from './reconstruction-effects';
import {representationPolicy,type RepresentationMode} from './representation-policy';
import type {BuildingRepresentation} from './types';

export type ReconstructionMode = RepresentationMode;
export { registration };
export class NativeSplats {
  mode: ReconstructionMode = "architecture";
  private representation?:BuildingRepresentation;
  private representationStatus=representationPolicy('architecture',undefined,new Set());
  private architectureFallbackVisible=false;
  state: "idle" | "loading" | "ready" | "error" = "idle";
  error = "";
  loadMs = 0;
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
  constructor(
    data: Campus,
    private scene: T.Scene,
    private renderer: T.WebGLRenderer,
    private warn: (message: string) => void,
  ) {
    this.representation=data.representations?.find(r=>r.splatAssetId===registration.assetId);
    this.asset = data.assets.find(
      (a) =>
        a.id === registration.assetId &&
        a.url === registration.meshUrl &&
        a.colliderUrl === registration.colliderUrl,
    );
    if (this.asset) {
      this.parent.position.set(...this.asset.position);
      this.parent.rotation.set(...this.asset.rotation);
      this.parent.scale.set(...this.asset.scale);
      scene.add(this.parent);
      this.region=new ReconstructionRegion(regionConfig,this.parent);
      this.effects=new ReconstructionEffects(this.region);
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
        fetch(assetUrl(registration.splatUrl), {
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
      this.bytes = buffer.byteLength;
      mesh = new spark.SplatMesh({
        fileBytes: buffer,
        fileName: registration.splatUrl,
        lod: false,
        enableLod: false,
        raycastable: false,
      });
      mesh.position.fromArray(registration.rawToAsset.position);
      mesh.rotation.set(
        ...(registration.rawToAsset.rotation as [number, number, number]),
      );
      mesh.scale.fromArray(registration.rawToAsset.scale);
      mesh.visible = false;
      await mesh.initialized;
      if (!this.active) {
        mesh.dispose();
        return;
      }
      const region=this.region!,effects=this.effects!;
      mesh.worldModifier=splatRegionModifier(spark,region,this.filtersEnabled);
      mesh.updateGenerator();
      mesh.updateMatrix();
      effects.buildGroundMask(mesh,region.referenceMatrix.clone().multiply(mesh.matrix));
      this.spark = new spark.SparkRenderer({
        renderer: this.renderer,
        enableLod: false,
        sortRadial: false,
      });
      this.scene.add(this.spark);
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
  registerGround(root:T.Object3D){this.effects?.registerGround(root);}
  releaseRoot(root:T.Object3D){this.effects?.releaseRoot(root);this.visualRoots.delete(root);}
  private prepareRoot(root:T.Object3D){
    if(this.visualRoots.has(root)||!this.effects)return;
    const cores:T.Mesh[]=[],facades:T.Mesh[]=[];
    root.traverse(o=>{if(o instanceof T.Mesh){if(regionConfig.cleanMeshPrefixes.some(prefix=>o.name.startsWith(prefix)))cores.push(o);else facades.push(o);}});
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
    const region=this.region,effects=this.effects;region.updateAnchor(this.parent);
    const p=region.referencePoint(position),near=nearestPath(p,region.config.validViews.path);
    this.resourceDistance=Math.hypot(near.distance,p.y-near.height);
    const desired=region.viewWeight(position);
    const policy=this.representationStatus=representationPolicy(this.mode,this.representation,new Set(architectureRoots.map(r=>r.userData.assetId)));
    effects.architectureHybrid.value=Number(this.mode==='hybrid'&&policy.hybridReady);
    for(const root of architectureRoots){root.visible=policy.architectureVisible;root.traverse(o=>{if(o instanceof T.Mesh)effects.registerArchitecture(o);});}
    if(this.resourceDistance<region.config.transition.prefetchDistance&&policy.splatRequested&&this.state==='idle')void this.load();
    const requested=policy.splatRequested&&this.state==='ready';
    let alpha=region.update(position,dt,requested);
    const exclusive=policy.architectureReady&&!this.representation?.hybridValidated;
    // Misregistered photographic/model surfaces must never blend. Comparison is
    // an exclusive, explicit mode; continuous normal exploration uses architecture.
    if(exclusive){alpha=requested&&desired>=.5?1:0;region.opacity=alpha;for(const root of architectureRoots)root.visible=policy.architectureVisible&&alpha===0;}
    this.architectureFallbackVisible=architectureRoots.some(root=>root.visible)&&alpha===0;
    effects.blend.value=alpha;
    effects.meshBlend.value=T.MathUtils.damp(effects.meshBlend.value,this.mode==='mesh'?desired:0,1/region.config.transition.seconds,Math.min(dt,.1));
    if(effects.meshBlend.value<.0001)effects.meshBlend.value=0;
    if(this.splat){this.splat.visible=alpha>0;this.splat.opacity=alpha;}
    if(this.spark)this.spark.visible=alpha>0;
    for(const root of meshRoots){this.prepareRoot(root);const parts=this.visualRoots.get(root)!;root.visible=(!policy.architectureVisible&&alpha<1)||effects.meshBlend.value>0;parts.cores.forEach(mesh=>mesh.visible=!policy.architectureVisible&&alpha<1);parts.facades.forEach(mesh=>mesh.visible=this.mode==='mesh'&&effects.meshBlend.value>0);}
    if(this.resourceDistance>region.config.transition.releaseDistance&&alpha===0&&this.state==='ready')this.unload();
  }
  setOverrides(options:{filtersEnabled?:boolean;groundMaskEnabled?:boolean}){
    if(options.filtersEnabled!==undefined){this.filtersEnabled.value=Number(options.filtersEnabled);this.splat?.updateVersion();}
    if(options.groundMaskEnabled!==undefined&&this.effects)this.effects.groundEnabled.value=Number(options.groundMaskEnabled);
  }
  private unload() {
    this.splat?.removeFromParent();
    this.splat?.dispose();
    this.splat = undefined;
    this.spark?.removeFromParent();
    this.spark?.dispose();
    this.spark = undefined;
    this.state = "idle";
  }
  snapshot() {
    return {
      available: this.available,
      mode: this.mode,
      exclusiveArchitectureComparison:!!this.representationStatus.architectureReady&&!this.representation?.hybridValidated,
      representation:{...this.representationStatus,configuredAssetIds:this.representation?.assetIds??[],fallbackReason:this.representationStatus.architectureReady?'':'Validated standalone Hamlin–Washburn models are not yet available.'},
      state: this.state,
      error: this.error,
      loadMs: this.loadMs,
      splats: this.count,
      bytes: this.bytes,
      splatVisible: this.splat?.visible ?? false,
      transform: this.parent.matrixWorld.toArray(),
      rawToAsset: registration.rawToAsset,
      region:this.region?.snapshot(),
      resourceDistance:this.resourceDistance,
      filtersEnabled:!!this.filtersEnabled.value,
      filterStats:this.effects?.filterStats,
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
    this.visualRoots.clear();
    this.parent.removeFromParent();
  }
}
