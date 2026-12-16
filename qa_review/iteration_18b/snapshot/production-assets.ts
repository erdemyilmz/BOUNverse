import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {MeshoptDecoder} from 'three/addons/libs/meshopt_decoder.module.js';
export type ProductionLod='lod0'|'lod1';
export interface ProductionFile {url:string;sha256:string;bytes:number}
export interface ProductionAsset {alsoReplaces?:string[];id?:string;assetId?:string;name?:string;category?:string;position?:number[];rotation?:number[];scale?:number[];height_m?:number;lods:Record<ProductionLod,ProductionFile>}
export interface ProductionManifest {schema:'bounverse.production.v1';frame:{origin:{lat:number;lon:number;elevation:number}};buildings:ProductionAsset[];ground:ProductionAsset&{replaces_stair_assets:string[]};library:ProductionAsset[];lightmaps?:string}
export const productionPath=(url:string)=>typeof url==='string'&&/^production\/[\w./-]+\.(glb|json|hdr|exr|png|jpg|webp)$/.test(url)&&!url.includes('..');
export function validateProduction(input:unknown,origin:ProductionManifest['frame']['origin']):ProductionManifest {
 const m=input as ProductionManifest;if(m?.schema!=='bounverse.production.v1'||!m.frame?.origin||!Object.keys(origin).every(k=>Math.abs(origin[k as keyof typeof origin]-m.frame.origin[k as keyof typeof origin])<1e-7)||!Array.isArray(m.buildings)||!Array.isArray(m.library)||!m.ground)throw Error('Production manifest/origin mismatch');
 const ids=new Set<string>();for(const a of [...m.buildings,m.ground,...m.library]){const id=a.assetId??a.id;if(a.alsoReplaces&&(!Array.isArray(a.alsoReplaces)||a.alsoReplaces.some(id=>typeof id!=='string'||!id)))throw Error('Invalid production aliases');if(!id||ids.has(id)||!a.lods||!a.lods.lod0||!a.lods.lod1||Object.values(a.lods).length!==2||Object.values(a.lods).some(f=>!productionPath(f.url)||!Number.isSafeInteger(f.bytes)||f.bytes<=0||!/^[a-f0-9]{64}$/.test(f.sha256)))throw Error('Unsafe production asset');ids.add(id);}
 for(const a of m.buildings)if(![a.position,a.rotation,a.scale].every(v=>v?.length===3&&v.every(Number.isFinite))||a.scale!.some(n=>n<=0))throw Error('Unsafe production transform');
 if(m.ground.position?.length!==3||m.ground.position.some(v=>v!==0))throw Error('Production ground must remain in absolute campus coordinates');
 return m;
}
export function disposeProductionObject(root:T.Object3D){const geometry=new Set<T.BufferGeometry>(),materials=new Set<T.Material>(),textures=new Set<T.Texture>();root.traverse(o=>{if(o instanceof T.Mesh){if(o instanceof T.InstancedMesh)o.dispose();geometry.add(o.geometry);for(const m of Array.isArray(o.material)?o.material:[o.material]){materials.add(m);Object.values(m).forEach(t=>{if(t instanceof T.Texture)if(!t.userData.productionLightmapShared)textures.add(t);});}}});root.removeFromParent();geometry.forEach(g=>g.dispose());materials.forEach(m=>m.dispose());textures.forEach(t=>t.dispose());}
/** Bounded fetch/decode concurrency; no collection-wide preload or physics access. */
export class ProductionStore {
 private loader=new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);private running=0;private queue:(()=>void)[]=[];private active=true;
 bytes=0;requests:{url:string;bytes:number;fetchMs:number;decodeMs:number;sha256:string}[]=[];
 async load(file:ProductionFile){await new Promise<void>(resolve=>{if(this.running<2){this.running++;resolve();}else this.queue.push(resolve);});try{
  if(!this.active)throw Error('Production store disposed');const start=performance.now(),response=await fetch('/campus/'+file.url,{signal:AbortSignal.timeout(60000)});if(!response.ok)throw Error('Production HTTP '+response.status);const buffer=await response.arrayBuffer();const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',buffer))).map(v=>v.toString(16).padStart(2,'0')).join('');if(hash!==file.sha256||buffer.byteLength!==file.bytes)throw Error('Production integrity mismatch: '+file.url);const fetched=performance.now(),root=(await this.loader.parseAsync(buffer,'/campus/'+file.url.slice(0,file.url.lastIndexOf('/')+1))).scene;
  if(!this.active){disposeProductionObject(root);throw Error('Production store disposed');}this.bytes+=buffer.byteLength;this.requests.push({url:file.url,bytes:buffer.byteLength,fetchMs:fetched-start,decodeMs:performance.now()-fetched,sha256:hash});return root;
 }finally{this.running--;const next=this.queue.shift();if(next){this.running++;next();}}}
 snapshot(){return {bytes:this.bytes,inFlight:this.running,queued:this.queue.length,requests:this.requests};}
 dispose(){this.active=false;this.queue.splice(0).forEach(r=>{this.running++;r();});}
}
