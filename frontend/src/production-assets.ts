import {configureMeshopt245,meshopt245State} from './meshopt245';
import {siteFetch,publicSite} from './site';
import {ProductionCompression} from './production-compression';
import type {WindProfile} from './environment-wind';
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {MeshoptDecoder} from 'three/addons/libs/meshopt_decoder.module.js';
export type ProductionLod='lod0'|'lod1';
export interface ProductionFile {masterSha256?:string;master?:string;url:string;sha256:string;bytes:number}
export interface ProductionAsset {presentation?:Partial<Record<ProductionLod,{sizeM:number[];materials:string[]}>>;alsoReplaces?:string[];id?:string;assetId?:string;name?:string;category?:string;position?:number[];rotation?:number[];scale?:number[];height_m?:number;footprint_m?:number;wind?:WindProfile;lods:Record<ProductionLod,ProductionFile>}
export interface ProductionManifest {distant22?:{sha256:string};landscape21?:import("./landscape21").LandscapeIndex;schema:'bounverse.production.v1';frame:{origin:{lat:number;lon:number;elevation:number}};buildings:ProductionAsset[];ground:ProductionAsset&{replaces_stair_assets:string[];step18?:{supportConformed?:string;lift_m?:number}};library:ProductionAsset[];lightmaps?:string;decals?:ProductionAsset;lighting?:string;generated?:string;step?:string;details?:{'guney-setts'?:{assetId:string;position:number[];collidable:boolean;lods:{lod0:ProductionFile}};'chainlink-material'?:{files:Record<string,ProductionFile>}};compression?:{step18?:{index:string};step19?:{index:string}}}
// Publication slots are historical. Compare their versioned URLs.
export function compressionIndex(manifest:ProductionManifest){
 const urls=Object.values(manifest.compression??{}).map(v=>v?.index).filter((v):v is string=>typeof v==='string');
 const version=(s:string)=>Number(s.match(/\/v(\d+)\//)?.[1]??0);
 return urls.sort((a,b)=>version(b)-version(a))[0];
}
export const productionPath=(url:string)=>typeof url==='string'&&/^production\/[\w./-]+\.(glb|json|hdr|exr|png|jpg|webp|ktx2)$/.test(url)&&!url.includes('..');
export function validateProduction(input:unknown,origin:ProductionManifest['frame']['origin']):ProductionManifest {
 const m=input as ProductionManifest;if(m?.schema!=='bounverse.production.v1'||!m.frame?.origin||!Object.keys(origin).every(k=>Math.abs(origin[k as keyof typeof origin]-m.frame.origin[k as keyof typeof origin])<1e-7)||!Array.isArray(m.buildings)||!Array.isArray(m.library)||!m.ground)throw Error('Production manifest/origin mismatch');
 const ids=new Set<string>();for(const a of [...m.buildings,m.ground,...m.library,...(m.decals?[m.decals]:[])]){const id=a.assetId??a.id;if(a.alsoReplaces&&(!Array.isArray(a.alsoReplaces)||a.alsoReplaces.some(id=>typeof id!=='string'||!id)))throw Error('Invalid production aliases');if(!id||ids.has(id)||!a.lods||!a.lods.lod0||!a.lods.lod1||Object.values(a.lods).length!==2||Object.values(a.lods).some(f=>!productionPath(f.url)||!Number.isSafeInteger(f.bytes)||f.bytes<=0||!/^[a-f0-9]{64}$/.test(f.sha256)))throw Error('Unsafe production asset');ids.add(id);}
 for(const a of m.buildings)if(![a.position,a.rotation,a.scale].every(v=>v?.length===3&&v.every(Number.isFinite))||a.scale!.some(n=>n<=0))throw Error('Unsafe production transform');
 if(m.decals&&(!m.decals.position||m.decals.position.length!==3||m.decals.position.some(v=>v!==0)))throw Error('Decals must use absolute campus coordinates');
 if(m.ground.position?.length!==3||m.ground.position.some(v=>v!==0))throw Error('Production ground must remain in absolute campus coordinates');
 return m;
}
export function disposeProductionObject(root:T.Object3D){const geometry=new Set<T.BufferGeometry>(),materials=new Set<T.Material>(),textures=new Set<T.Texture>();root.traverse(o=>{if(o instanceof T.Mesh){if(o instanceof T.InstancedMesh)o.dispose();o.customDepthMaterial?.dispose();o.customDistanceMaterial?.dispose();geometry.add(o.geometry);for(const m of Array.isArray(o.material)?o.material:[o.material]){materials.add(m);if(m.userData.livingTransmissionMap instanceof T.Texture)textures.add(m.userData.livingTransmissionMap);Object.values(m).forEach(t=>{if(t instanceof T.Texture)if(!t.userData.productionLightmapShared)textures.add(t);});}}});root.removeFromParent();geometry.forEach(g=>g.dispose());materials.forEach(m=>m.dispose());textures.forEach(t=>t.dispose());}
/** Bounded fetch/decode concurrency; no collection-wide preload or physics access. */
function runtimeUrl(file:ProductionFile){
 return file.url==='environment/production/trees19/'+file.sha256+'.glb'?'/'+file.url:'/campus/'+file.url;
}
export class ProductionStore {
 compression?:ProductionCompression;compressionFallbacks:string[]=[];private loader=new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);private running=0;private queue:(()=>void)[]=[];private priorityQueue:(()=>void)[]=[];private active=true;private preparedTextures=new WeakSet<T.Texture>();private preparations:Promise<void>=Promise.resolve();private preparing=0;private uploadStats={textures:0,maxUploadMs:0,compileMs:0,prepared:0};private prefetched=new Map<string,{file:ProductionFile;buffer:ArrayBuffer;used:number}>();private prefetching=new Set<string>();private cachedBytes=0;private prefetchStats={hits:0,filesFetched:0,bytesFetched:0};
 bytes=0;requests:{url:string;bytes:number;requestedUrl?:string;compressed?:boolean;fetchMs:number;decodeMs:number;sha256:string}[]=[];
 configure(renderer:T.WebGLRenderer){configureMeshopt245();if(this.compression)return;this.compression=new ProductionCompression(renderer);this.loader.setKTX2Loader(this.compression.loader);this.loader.register((parser:any)=>({name:'BOUNVERSE_diffuse_transmission',afterRoot:async(result:any)=>{const materials=new Set<T.MeshStandardMaterial>();result.scene.traverse((o:T.Object3D)=>{if(o instanceof T.Mesh)for(const m of Array.isArray(o.material)?o.material:[o.material])if(m instanceof T.MeshStandardMaterial)materials.add(m);});for(const m of materials){const index=parser.associations.get(m)?.materials,extension=parser.json.materials?.[index]?.extensions?.KHR_materials_diffuse_transmission;if(!extension)continue;m.userData.livingTransmissionFactor=T.MathUtils.clamp(extension.diffuseTransmissionFactor??0,0,1);m.userData.livingTransmissionColor=extension.diffuseTransmissionColorFactor??[1,1,1];if(extension.diffuseTransmissionTexture){const params:any={};await parser.assignTexture(params,'map',extension.diffuseTransmissionTexture,T.NoColorSpace);m.userData.livingTransmissionMap=params.map;}}}}));}
 async load(file:ProductionFile,priority=false){await new Promise<void>(resolve=>{if(this.running<3){this.running++;resolve();}else (priority?this.priorityQueue:this.queue).push(resolve);});try{const preferred=this.compression?.variant(file)??file;try{return await this.decode(preferred,file);}catch(error){if(preferred===file)throw error;this.compressionFallbacks.push(preferred.url+': '+String(error));return await this.decode(file,file);}}finally{this.running--;const next=this.priorityQueue.shift()??this.queue.shift();if(next){this.running++;next();}}}
 private transfers=new Map<string,Promise<ArrayBuffer>>();
 private joined=0;
 private transfer(file:ProductionFile,priority:RequestPriority){
  const active=this.transfers.get(file.sha256);
  if(active){this.joined++;return active;}
  const url=runtimeUrl(file)+'?sha256='+file.sha256;
  const pending=siteFetch(url,{priority,signal:AbortSignal.timeout(publicSite?180000:60000)}).then(r=>{
   if(!r.ok)throw Error('Production HTTP '+r.status);
   return r.arrayBuffer();
  }).finally(()=>this.transfers.delete(file.sha256));
  this.transfers.set(file.sha256,pending);return pending;
 }
 private async decode(file:ProductionFile,requested:ProductionFile){
  if(!this.active)throw Error('Production store disposed');const start=performance.now(),cached=this.prefetched.get(file.sha256);let buffer:ArrayBuffer;if(cached){this.prefetchStats.hits++;buffer=cached.buffer;this.prefetched.delete(file.sha256);this.cachedBytes-=buffer.byteLength;}else{buffer=await this.transfer(file,'auto');}
  const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',buffer))).map(v=>v.toString(16).padStart(2,'0')).join('');if(hash!==file.sha256||buffer.byteLength!==file.bytes)throw Error('Production integrity mismatch: '+file.url);const fetched=performance.now(),root=(await this.loader.parseAsync(buffer,new URL('.',new URL(runtimeUrl(file),location.href)).href)).scene;
  if(file.url.startsWith('environment/production/trees19/')){
   let incomplete=false;
   root.traverse(o=>{if(o instanceof T.Mesh)for(const m of Array.isArray(o.material)?o.material:[o.material]){
    if(!m.map||!m.normalMap||!m.roughnessMap||m.userData.livingTransmissionFactor!==undefined&&!m.userData.livingTransmissionMap)incomplete=true;
   }});
   if(incomplete){disposeProductionObject(root);throw Error('Missing shared texture');}
  }
  if(!this.active){disposeProductionObject(root);throw Error('Production store disposed');}root.userData.productionLoadedFile=file.url;root.userData.productionLoadedSha256=hash;this.bytes+=buffer.byteLength;this.requests.push({url:file.url,requestedUrl:requested.url,compressed:file!==requested,bytes:buffer.byteLength,fetchMs:fetched-start,decodeMs:performance.now()-fetched,sha256:hash});return root;
 }
 /** Globally serialized GPU preparation: up to three compact textures per frame within a 2 ms scheduling window. */
 async prepare(root:T.Object3D,renderer:T.WebGLRenderer,camera:T.Camera,scene?:T.Scene){this.preparing++;const task=this.preparations.then(async()=>{const textures=new Set<T.Texture>();root.traverse(o=>{if(o instanceof T.Mesh)for(const m of Array.isArray(o.material)?o.material:[o.material])for(const value of [...Object.values(m),m.userData.livingTransmissionMap])if(value instanceof T.Texture)textures.add(value);});let slice=-Infinity,batch=0;for(const texture of textures){if(this.preparedTextures.has(texture))continue;if(!(texture instanceof T.CompressedTexture)||performance.now()-slice>2||batch>=3){await new Promise<void>(r=>requestAnimationFrame(()=>r()));slice=performance.now();batch=0;}batch++;if(!this.active)return;const start=performance.now();renderer.initTexture(texture);this.uploadStats.maxUploadMs=Math.max(this.uploadStats.maxUploadMs,performance.now()-start);this.uploadStats.textures++;this.preparedTextures.add(texture);}if(!this.active)return;const start=performance.now();await renderer.compileAsync(root,camera,scene);const shadowCompiles:Promise<unknown>[]=[];root.traverse(o=>{if(!(o instanceof T.InstancedMesh))return;for(const material of [o.customDepthMaterial,o.customDistanceMaterial])if(material){const proxy=new T.InstancedMesh(o.geometry,material,1);shadowCompiles.push(renderer.compileAsync(proxy,camera,scene).finally(()=>proxy.dispose()));}});await Promise.all(shadowCompiles);this.uploadStats.compileMs+=performance.now()-start;this.uploadStats.prepared++;});this.preparations=task.catch(()=>{});try{await task;}finally{this.preparing--;}}
 async prefetch(file:ProductionFile){file=this.compression?.variant(file)??file;if(!this.active||this.prefetched.has(file.sha256)||this.prefetching.has(file.sha256)||this.prefetching.size>=1||this.running||this.queue.length||this.priorityQueue.length||file.bytes>32e6)return;this.prefetching.add(file.sha256);try{const buffer=await this.transfer(file,'low');if(!this.active||buffer.byteLength!==file.bytes)return;const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',buffer))).map(v=>v.toString(16).padStart(2,'0')).join('');if(hash!==file.sha256)return;while(this.cachedBytes+buffer.byteLength>48e6&&this.prefetched.size){const [key,old]=[...this.prefetched].sort((a,b)=>a[1].used-b[1].used)[0];this.cachedBytes-=old.buffer.byteLength;this.prefetched.delete(key);}this.prefetched.set(hash,{file,buffer,used:performance.now()});this.cachedBytes+=buffer.byteLength;this.prefetchStats.filesFetched++;this.prefetchStats.bytesFetched+=buffer.byteLength;}catch{/* Speculative network failure must never interrupt normal exploration. */}finally{this.prefetching.delete(file.sha256);}}
 snapshot(){return {meshopt245:meshopt245State(),joined:this.joined,compression:this.compression?.snapshot(),compressionFallbacks:this.compressionFallbacks,preparation:{pending:this.preparing,...this.uploadStats},prefetch:{...this.prefetchStats,bytes:this.cachedBytes,budget:48e6,files:this.prefetched.size,inFlight:this.prefetching.size},bytes:this.bytes,inFlight:this.running,queued:this.queue.length+this.priorityQueue.length,requests:this.requests};}
 dispose(){this.active=false;this.compression?.dispose();this.prefetched.clear();this.cachedBytes=0;this.priorityQueue.splice(0).concat(this.queue.splice(0)).forEach(r=>{this.running++;r();});}
}
