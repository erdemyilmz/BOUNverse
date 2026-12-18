import {publicSite,siteFetch} from './site';
import sharedTrees from './shared-trees.json';
import * as T from 'three';
import {KTX2Loader} from 'three/addons/loaders/KTX2Loader.js';
import {MeshoptDecoder} from 'three/addons/libs/meshopt_decoder.module.js';
import type {ProductionFile,ProductionManifest} from './production-assets';

export interface CompressedLightmap extends ProductionFile {master:string;masterSha256:string;encoding:'ktx2-rgba16f';colorSpace:'linear'}
type Index={schema:'bounverse.compressed.v1';assets:Record<string,{lod0:ProductionFile;lod1:ProductionFile}>;lightmaps:Record<string,CompressedLightmap>};
let workersConfigured=false;
const safe=(f:ProductionFile)=>/^production\/[\w./-]+\.(glb|ktx2)$/.test(f.url)&&!f.url.includes('..')&&/^[a-f0-9]{64}$/.test(f.sha256)&&Number.isSafeInteger(f.bytes)&&f.bytes>0;
export function validateCompressedIndex(value:unknown):Index {const i=value as Index;if(i?.schema!=='bounverse.compressed.v1'||!i.assets||!i.lightmaps)throw Error('Invalid compression index');for(const levels of Object.values(i.assets))if(!levels.lod0||!levels.lod1||!Object.values(levels).every(safe))throw Error('Invalid compressed LOD');for(const f of Object.values(i.lightmaps))if(!safe(f)||!/^production\/[\w./-]+\.hdr$/.test(f.master)||f.master.includes('..')||!/^[a-f0-9]{64}$/.test(f.masterSha256)||f.encoding!=='ktx2-rgba16f'||f.colorSpace!=='linear')throw Error('Invalid compressed lightmap');return i;}

/** One Basis worker pool and shared decoded Sources; each GLTF receives an owned texture clone. */
export class ProductionCompression {
 readonly loader:KTX2Loader;private originals=new Map<string,Promise<T.Texture>>();private owned=new Set<T.Texture>();private textureBytes=0;private variants=new Map<string,ProductionFile>();private maps=new Map<string,CompressedLightmap>();active=true;ready=false;error='';hits=0;requests=0;
 constructor(renderer:T.WebGLRenderer){
  this.loader=new KTX2Loader().setTranscoderPath('/environment/production/basis/').setWorkerLimit(2).detectSupport(renderer);
  if(!workersConfigured&&MeshoptDecoder.supported){MeshoptDecoder.useWorkers(2);workersConfigured=true;}
  const original=this.loader.load.bind(this.loader);
  this.loader.load=(url,onLoad,onProgress,onError)=>{
   const key=new URL(url,location.href).href;
   if(!this.originals.has(key)){
    this.requests++;
    const source=new Promise<T.Texture>((resolve,reject)=>{
     const done=(t:T.Texture)=>{if(!this.active){t.dispose();reject(Error('Compression owner disposed'));return;}this.owned.add(t);resolve(t);};
     const digest=/^\/environment\/production\/trees19\/([a-f0-9]{64})\.ktx2$/.exec(new URL(key).pathname)?.[1];
     if(!digest){original(url,done,onProgress,reject);return;}
     void siteFetch(new URL(key).pathname,{signal:AbortSignal.timeout(publicSite?180000:30000)}).then(async response=>{
      if(!response.ok)throw Error('Tree texture HTTP '+response.status);
      const data=await response.arrayBuffer();
      const actual=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),x=>x.toString(16).padStart(2,'0')).join('');
      if(actual!==digest||!this.active)throw Error('Tree texture integrity failure or disposed owner');
      this.textureBytes+=data.byteLength;
      this.loader.parse(data,done,reject);
     }).catch(reject);
    });
    this.originals.set(key,source);
   }else this.hits++;
   this.originals.get(key)!.then(t=>{if(!this.active)throw Error('Compression owner disposed');const clone=t.clone();clone.userData.productionCompressed=true;onLoad?.(clone as T.CompressedTexture);}).catch(onError??(()=>{}));
  };
 }
 async publish(url:string,manifest:ProductionManifest){if(!/^production\/[\w./-]+\.json$/.test(url)||url.includes('..'))throw Error('Unsafe compression index');try{const response=await siteFetch('/campus/'+url);if(!response.ok)throw Error('Compression index HTTP '+response.status);const i=validateCompressedIndex(await response.json());for(const asset of [...manifest.library,...(manifest.decals?[manifest.decals]:[])]){const variants=i.assets[asset.id??asset.assetId!];if(variants)for(const lod of ['lod0','lod1'] as const){
 const master=asset.lods[lod],variant=variants[lod];
 if(variant.masterSha256&&variant.masterSha256!==master.sha256||variant.master&&variant.master!==master.url)continue;
 if(master.url.includes('/v19/')&&!variant.masterSha256)continue;
 this.variants.set(master.sha256,(sharedTrees as Record<string,ProductionFile>)[variant.sha256]??variant);
 }}for(const f of Object.values(i.lightmaps))this.maps.set(f.master,f);this.ready=true;}catch(e){this.error=String(e);throw e;}}
 registerPlant(file:ProductionFile&{compressed?:ProductionFile}){
  const c=file.compressed;
  if(c&&/^production\/compressed\/v21\/library\/[\w/-]+\.glb$/.test(c.url)&&/^[a-f0-9]{64}$/.test(c.sha256)&&c.bytes>0&&c.bytes<file.bytes)this.variants.set(file.sha256,c);
 }
 enabled=true;
 variant(file:ProductionFile){if(!this.enabled)return;return this.variants.get(file.sha256);}
 lightmap(url:string,sha256:string){if(!this.enabled)return;const f=this.maps.get(url);return f?.masterSha256===sha256?f:undefined;}
 snapshot(){return {ready:this.ready,error:this.error,variants:this.variants.size,lightmaps:this.maps.size,sharedTreeBytes:this.textureBytes,sharedSources:this.originals.size,textureRequests:this.requests,sharedHits:this.hits,workers:2,policy:'shared decoded texture Sources; owned GLTF clones release GPU references normally'};}
 dispose(){this.active=false;this.loader.dispose();this.owned.forEach(t=>t.dispose());this.owned.clear();this.originals.clear();}
}

/** Restore packed attributes after the GLTF node's position dequantization has been applied. */
export function restoreWindAttributes(geometry:T.BufferGeometry,pivots:unknown){
 if(geometry.hasAttribute('_wind'))return;
 const wind=geometry.getAttribute('color_1'),uv=geometry.getAttribute('uv1');if(!wind)return;
 if(wind.itemSize!==4||!uv||uv.itemSize<2||!Array.isArray(pivots))throw Error('Packed wind lacks pivots');
 const values=new Float32Array(wind.count*4),branch=new Float32Array(wind.count*4);
 for(let v=0;v<wind.count;v++){const index=Math.round(uv.getX(v)),p=pivots[index];if(!Array.isArray(p)||p.length!==3||!p.every(Number.isFinite))throw Error('Invalid packed wind pivot');values.set([wind.getX(v),wind.getY(v),wind.getZ(v),wind.getW(v)],v*4);branch.set([...p,T.MathUtils.clamp(uv.getY(v),0,1)],v*4);}
 geometry.setAttribute('_wind',new T.BufferAttribute(values,4));geometry.setAttribute('_branch',new T.BufferAttribute(branch,4));
}

export function transformNativeBranch(geometry:T.BufferGeometry,matrix:T.Matrix4){const b=geometry.getAttribute('_branch');if(!b)return;const p=new T.Vector3();for(let i=0;i<b.count;i++){p.set(b.getX(i),b.getY(i),b.getZ(i)).applyMatrix4(matrix);b.setXYZ(i,p.x,p.y,p.z);}}

/** Baking transforms into quantized integer storage would truncate or wrap transformed metres. */
export function expandTransformAttributes(geometry:T.BufferGeometry){for(const name of ['position','normal','tangent']){const source=geometry.getAttribute(name);if(!source||source.array instanceof Float32Array)continue;const values=new Float32Array(source.count*source.itemSize);for(let i=0;i<source.count;i++)for(let k=0;k<source.itemSize;k++)values[i*source.itemSize+k]=source.getComponent(i,k);geometry.setAttribute(name,new T.BufferAttribute(values,source.itemSize));}return geometry;}
