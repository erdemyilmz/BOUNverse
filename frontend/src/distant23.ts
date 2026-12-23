import {configureMeshopt245,meshopt245State} from './meshopt245';
import {outsideDiskIndex} from './spatial-batches245';
import {performance245} from './rendering245';
import {Spatial24} from './spatial24';
import {renderBytes} from './residency';
import {rendering24} from './rendering24';
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {MeshoptDecoder} from 'three/addons/libs/meshopt_decoder.module.js';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import {contextCells,distantGeometry,releaseStrait} from './strait22';
import type {Quality} from './environment-lighting';

/** Bake the shared gltfpack UV reparameterization before sharing texture objects. */
export function bakeTextureTransform(g:T.BufferGeometry,material:T.MeshStandardMaterial){
 const maps=[material.map,material.emissiveMap,material.normalMap,material.roughnessMap,material.metalnessMap,material.aoMap].filter((t):t is T.Texture=>!!t);
 maps.forEach(t=>t.updateMatrix());if(!maps.length)return true;
 if(maps.some(t=>t.channel!==0||!t.matrix.elements.every((v,i)=>Math.abs(v-maps[0].matrix.elements[i])<1e-6)))return false;
 const uv=g.attributes.uv,v=new T.Vector2();for(let i=0;i<uv.count;i++){v.set(uv.getX(i),uv.getY(i)).applyMatrix3(maps[0].matrix);uv.setXY(i,v.x,v.y);}return true;
}
type File={bytes:number;sha256:string};
type Chunk={bounds_xz:number[];lods:Record<string,{file:string}>};
const tick=()=>new Promise<void>(r=>requestAnimationFrame(()=>r()));
/** Normalize quantized attributes BEFORE applying gltfpack's node transform. */
export function worldGeometry(mesh:T.Mesh){
 const source=mesh.geometry,g=new T.BufferGeometry(),count=source.attributes.position.count;
 for(const [name,size]of [['position',3],['normal',3],['uv',2],['color',3]] as const){
  const a=source.attributes[name],values=new Float32Array(count*size);
  for(let i=0;i<count;i++)for(let k=0;k<size;k++)values[i*size+k]=a?a.getComponent(i,k):name==='color'?1:0;
  g.setAttribute(name,new T.BufferAttribute(values,size));
 }
 if(source.index)g.setIndex(source.index.clone());
 if(!source.attributes.normal)g.computeVertexNormals();
 return g.applyMatrix4(mesh.matrixWorld);
}
export function geographicLod(chunk:Chunk,thresholds:number[],q:Quality){
 const b=chunk.bounds_xz,d=Math.hypot((b[0]+b[2])/2-150,(b[1]+b[3])/2-80);
 let k=thresholds.findIndex(v=>d<v);if(k<0)k=thresholds.length-1;if(q==='low')k++;
 const keys=Object.keys(chunk.lods).sort((a,b)=>Number(a.slice(3))-Number(b.slice(3)));
 return keys.find(v=>Number(v.slice(3))>=k)??keys.at(-1)!;
}

/** Publisher geometry is read-only. Reuses 22A sea/terrain; owns visual replacements only. */
export class Distant23{
 readonly group=new T.Group();private active=true;private controller=new AbortController();
 private registry!: {basePublication:string;root:string;files:Record<string,File>};
 private urls:string[]=[];private textures=new Set<T.Texture>();private sourceMaterials=new Set<T.Material>();
 private materials=new Map<string,T.MeshStandardMaterial>();private maps=new Map<string,T.Texture>();
 private buckets=new Map<string,{material:T.MeshStandardMaterial;geometries:T.BufferGeometry[];canopy:boolean;replace24:boolean}>();
 private hierarchy?:Spatial24;private estimate=0;private canopy:T.Mesh[]=[];private working=false;private ready=false;private error='';private bytes=0;private loaded=0;private expected=0;private start=performance.now();private loadMs=0;private committed=false;
 private requestedBuildings245=false;private requestedVegetation245=false;private clipped245=new Map<T.Mesh,T.BufferAttribute>();private canopy24={value:0};private loader:GLTFLoader;private night=-1;private building24:T.Mesh[]=[];private crown24=new Map<T.InstancedMesh,{matrix:Float32Array;colour?:Float32Array;count:number}>();
 constructor(private renderer:T.WebGLRenderer,private scene:T.Scene,private camera:T.Camera,private quality:Quality,private air:(m:T.MeshStandardMaterial)=>void){
  configureMeshopt245();this.group.name='23A geographic visual replacements';const manager=new T.LoadingManager();this.loader=new GLTFLoader(manager).setMeshoptDecoder(MeshoptDecoder);
 }
 private async verified(path:string){
  const url=path.startsWith('/')?path:this.registry.root+path,f=this.registry.files[url];if(!f||!url.startsWith(this.registry.root)||url.includes('..'))throw Error('Unregistered scenery asset: '+url);
  const response=await fetch(url,{signal:this.controller.signal,priority:'low'}),bytes=await response.arrayBuffer();
  const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),v=>v.toString(16).padStart(2,'0')).join('');
  if(!response.ok||bytes.byteLength!==f.bytes||hash!==f.sha256)throw Error('23A scenery integrity mismatch: '+url);this.bytes+=bytes.byteLength;return bytes;
 }
 private async json(path:string){return JSON.parse(new TextDecoder().decode(await this.verified(path)));}
 private material(source:T.MeshStandardMaterial,canopy:boolean,baked:boolean){
  this.sourceMaterials.add(source);const maps=['map','normalMap','roughnessMap','metalnessMap','emissiveMap','aoMap'] as const;
  const bindings:Partial<Record<typeof maps[number],T.Texture>>={};const signatures=[];for(const name of maps){const t=source[name];if(!t)continue;this.textures.add(t);const key=[t.name||(t.image as {src?:string})?.src||t.uuid,t.colorSpace,t.channel,t.wrapS,t.wrapT,baked?'baked':[t.repeat.toArray(),t.offset.toArray(),t.rotation].join(',')].join('|');
   let shared=this.maps.get(key);if(!shared){shared=t.clone();if(baked){shared.repeat.set(1,1);shared.offset.set(0,0);shared.rotation=0;shared.updateMatrix();}this.maps.set(key,shared);this.textures.add(shared);}bindings[name]=shared;signatures.push(name+':'+key);
  }
  const key=[source.name,source.color.getHex(),source.roughness,source.metalness,canopy,...signatures].join('|');let m=this.materials.get(key);
  if(!m){m=source.clone();Object.assign(m,bindings);m.vertexColors=true;m.envMapIntensity=canopy?.35:1;m.userData.contextKind='published23';this.air(m);if(canopy){const before=m.onBeforeCompile.bind(m);m.onBeforeCompile=(s,r)=>{before(s,r);s.uniforms.canopyReplacement24=this.canopy24;s.fragmentShader='uniform float canopyReplacement24;\n'+s.fragmentShader;s.fragmentShader=s.fragmentShader.replace('#include <opaque_fragment>',`if(canopyReplacement24>.5&&distance(${rendering24?'aerialWorld24':'livingAirWorld'}.xz,vec2(150.,80.))<1600.)discard;if(distance(cameraPosition,${rendering24?'aerialWorld24':'livingAirWorld'})<120.)discard;\n#include <opaque_fragment>`);};const cache=m.customProgramCacheKey();m.customProgramCacheKey=()=>cache+':canopy120';}this.materials.set(key,m);}return m;
 }
 private async model(path:string,bounds:number[],canopy=false,replace24=false){
  const bytes=await this.verified(path),root=(await this.loader.parseAsync(bytes,this.registry.root+path.slice(0,path.lastIndexOf('/')+1))).scene;root.updateMatrixWorld(true);
  const sources=new Set<T.BufferGeometry>();root.traverse(o=>{
   if(o instanceof T.Mesh){sources.add(o.geometry);const materials=Array.isArray(o.material)?o.material:[o.material];if(materials.length!==1)throw Error('23A unexpected multi-material primitive');
    const g=worldGeometry(o),baked=bakeTextureTransform(g,materials[0] as T.MeshStandardMaterial),material=this.material(materials[0] as T.MeshStandardMaterial,canopy,baked),cell=canopy?Math.floor((bounds[0]+bounds[2])/2/1000)+','+Math.floor((bounds[1]+bounds[3])/2/1000):Math.floor((bounds[0]+bounds[2])/2/4000)+','+Math.floor((bounds[1]+bounds[3])/2/4000);
    const key=cell+'|'+material.uuid+'|'+Number(replace24),bucket=this.buckets.get(key)??{material,geometries:[],canopy,replace24};bucket.geometries.push(g);this.buckets.set(key,bucket);
   }else if(o instanceof T.LineSegments){const a=o.geometry.attributes.position,values=new Float32Array(a.count*3);for(let i=0;i<a.count;i++)for(let k=0;k<3;k++)values[i*3+k]=a.getComponent(i,k);const g=new T.BufferGeometry().setAttribute('position',new T.BufferAttribute(values,3));if(o.geometry.index)g.setIndex(o.geometry.index.clone());g.applyMatrix4(o.matrixWorld);const mat=new T.LineBasicMaterial({color:0x72818b,transparent:true,opacity:.35});this.sourceMaterials.add(mat);const line=new T.LineSegments(g,mat);line.layers.enable(2);this.group.add(line);sources.add(o.geometry);}
  });sources.forEach(g=>g.dispose());
  // Only canonical texture clones and merged materials remain resident. Close
  // duplicate decoded ImageBitmaps; keep the image shared by a canonical Source.
  root.traverse(o=>{if(o instanceof T.Mesh)for(const m of Array.isArray(o.material)?o.material:[o.material]){m.dispose();this.sourceMaterials.delete(m);}});
  const canonical=new Set(this.maps.values()),images=new Set([...canonical].map(t=>t.image)),closed=new Set();
  for(const t of this.textures)if(!canonical.has(t)){t.dispose();this.textures.delete(t);const image=t.image as {close?:()=>void};if(image&&!images.has(image)&&!closed.has(image)){image.close?.();closed.add(image);}}
  this.loaded++;await tick();
 }
 async load(publication:string){this.working=true;try{
  this.registry=await (await fetch('/environment/distant23/index.json',{signal:this.controller.signal})).json();if(this.registry.basePublication!==publication)throw Error('23A base geography mismatch');
  const env=await this.json('environment23.json');if(env.schema!=='bounverse.distant.v2'||Math.abs(env.water.sea_y+101.118)>.02)throw Error('23A sea/frame mismatch');
  const blobs=new Map<string,string>();for(const url of Object.keys(this.registry.files).filter(p=>p.endsWith('.jpg'))){const bytes=await this.verified(url),blob=URL.createObjectURL(new Blob([bytes],{type:'image/jpeg'}));blobs.set(url,blob);this.urls.push(blob);await tick();}
  this.loader.manager.setURLModifier(url=>blobs.get(new URL(url,location.origin).pathname)??url);
  const buildings=await this.json('buildings/buildings23.json'),canopy=await this.json('canopy/canopy23.json'),bridges=await this.json('bridges/bridges23.json'),waterfront=await this.json('waterfront/waterfront23.json');
  this.expected=buildings.chunks.length+canopy.chunks.length+bridges.bridges.length+waterfront.tiles.length;
  for(const [directory,descriptor,isCanopy]of [['buildings/',buildings,false],['canopy/',canopy,true]] as const){
   const chunks=[...descriptor.chunks].sort((a:Chunk,b:Chunk)=>Math.hypot(a.bounds_xz[0],a.bounds_xz[1])-Math.hypot(b.bounds_xz[0],b.bounds_xz[1]));
   for(const chunk of chunks){this.controller.signal.throwIfAborted();const lod=geographicLod(chunk,descriptor.lod_distance_m,this.quality);await this.model(directory+chunk.lods[lod].file,chunk.bounds_xz,isCanopy,!isCanopy&&/^b_(-2|-1|0|1)_(-2|-1|0|1)$/.test(chunk.id));}
  }
  for(const bridge of bridges.bridges){if(rendering24)for(const path of bridge.night_lighting?.cable_led??[]){const g=new T.BufferGeometry().setFromPoints(path.map((p:number[])=>new T.Vector3(...p as [number,number,number]))),m=new T.LineBasicMaterial({color:0x8bbfff,transparent:true,opacity:0,toneMapped:false});this.sourceMaterials.add(m);const line=new T.Line(g,m);line.name='24B published bridge cable lighting';line.layers.enable(2);this.group.add(line);}const p=bridge.evidence.tower_xz[0],chunk={bounds_xz:[p[0],p[1],p[0],p[1]],lods:bridge.lods},lod=geographicLod(chunk,bridge.lod_distance_m,this.quality);await this.model('bridges/'+bridge.lods[lod].file,chunk.bounds_xz);}
  for(const tile of waterfront.tiles)await this.model('waterfront/'+tile.file,tile.bounds_xz);
  // Reshaped publisher crowns retain explicit near-campus exclusion.
  const vegetation=await this.json('vegetation/vegetation.json'),geometry=distantGeometry('crown'),material=new T.MeshStandardMaterial({roughness:1,flatShading:true,envMapIntensity:.35});this.air(material);this.sourceMaterials.add(material);
  const matrix=new T.Matrix4(),q=new T.Quaternion(),up=new T.Vector3(0,1,0),colour=new T.Color();
  for(const batch of vegetation.batches){const values=new Float32Array(await this.verified('vegetation/'+batch.file));if(values.length!==batch.count*10)throw Error('23A crown stride mismatch');for(const [cell,offsets]of contextCells(values)){
    const filtered=offsets.filter(i=>Math.hypot(values[i]-150,values[i+2]-80)>=150),mesh=new T.InstancedMesh(geometry,material,filtered.length);mesh.name='23A crowns '+cell;
    filtered.forEach((i,n)=>{matrix.compose(new T.Vector3(values[i],values[i+1],values[i+2]),q.setFromAxisAngle(up,values[i+3]),new T.Vector3(values[i+4],values[i+5],values[i+6]));mesh.setMatrixAt(n,matrix);mesh.setColorAt(n,colour.setRGB(values[i+7],values[i+8],values[i+9],T.SRGBColorSpace));});mesh.computeBoundingSphere();mesh.layers.enable(2);this.group.add(mesh);
   }await tick();}
  if(rendering24)for(const texture of this.maps.values()){this.controller.signal.throwIfAborted();this.renderer.initTexture(texture);await tick();}
  for(const {material,geometries,canopy,replace24}of this.buckets.values()){
   this.controller.signal.throwIfAborted();const geometry=mergeGeometries(geometries);if(!geometry)throw Error('23A merge attribute mismatch');geometries.forEach(g=>g.dispose());const mesh=new T.Mesh(geometry,material);mesh.name=canopy?'23A canopy cell':'23A material/cell batch';mesh.layers.enable(2);geometry.computeBoundingSphere();this.group.add(mesh);if(canopy)this.canopy.push(mesh);if(replace24)this.building24.push(mesh);
   await this.renderer.compileAsync(mesh,this.camera,this.scene);await tick();
  }
  this.buckets.clear();if(!this.active)return;if(rendering24)this.hierarchy=new Spatial24(this.group);this.estimate=renderBytes(this.group);this.ready=true;if(performance245){this.setBuildings24(this.requestedBuildings245);this.setVegetation24(this.requestedVegetation245);}
 }catch(e){this.error=String(e);}finally{this.loadMs=performance.now()-this.start;this.working=false;if(!this.active)this.dispose();}return this.ready;}
 setBuildings24(value:boolean){this.requestedBuildings245=value;for(const mesh of this.building24)mesh.visible=!value;}
 setVegetation24(value:boolean){this.requestedVegetation245=value;this.canopy24.value=Number(value);if(performance245)for(const mesh of this.canopy){if(value&&!this.clipped245.has(mesh)&&mesh.geometry.index){this.clipped245.set(mesh,mesh.geometry.index);mesh.geometry.setIndex(outsideDiskIndex(mesh.geometry,150,80,1600));}else if(!value&&this.clipped245.has(mesh)){mesh.geometry.setIndex(this.clipped245.get(mesh)!);this.clipped245.delete(mesh);}}this.group.traverse(o=>{if(!(o instanceof T.InstancedMesh)||!o.name.startsWith('23A crowns'))return;if(value&&!this.crown24.has(o)){const matrix=new Float32Array(o.instanceMatrix.array),colour=o.instanceColor?new Float32Array(o.instanceColor.array):undefined,count=o.count;this.crown24.set(o,{matrix,colour,count});let n=0;for(let i=0;i<count;i++){if(Math.hypot(matrix[i*16+12]-150,matrix[i*16+14]-80)<5000)continue;o.instanceMatrix.array.set(matrix.subarray(i*16,i*16+16),n*16);if(colour&&o.instanceColor)o.instanceColor.array.set(colour.subarray(i*3,i*3+3),n*3);n++;}o.count=n;}else if(!value&&this.crown24.has(o)){const saved=this.crown24.get(o)!;o.instanceMatrix.array.set(saved.matrix);if(saved.colour&&o.instanceColor)o.instanceColor.array.set(saved.colour);o.count=saved.count;this.crown24.delete(o);}o.instanceMatrix.needsUpdate=true;if(o.instanceColor)o.instanceColor.needsUpdate=true;o.boundingSphere=null;o.computeBoundingSphere();});}
 commit(){this.committed=true;}
 update(night:number,camera:T.Camera,reflection?:T.Camera){
  this.hierarchy?.update(camera,reflection);
  for(const mesh of this.canopy)mesh.visible=!performance245||!!mesh.geometry.index?.count;
  if(Math.abs(night-this.night)<.005)return;this.night=night;this.group.traverse(o=>{if(o.name==='24B published bridge cable lighting'){o.visible=night>.03;(o as T.Line).material instanceof T.LineBasicMaterial&&((o as T.Line<T.BufferGeometry,T.LineBasicMaterial>).material.opacity=night*.65);}});for(const m of this.materials.values()){if(m.userData.night_emissive){m.emissive.fromArray(m.userData.night_emissive);m.emissiveIntensity=(m.userData.night_emissive_strength??1)*night*2.5;}}
 }
 snapshot(){return {hierarchy24:this.hierarchy?.snapshot(),maskedCanopy245:this.clipped245.size,gpuResourceEstimateBytes:this.estimate,ready:this.ready,committed:this.committed,error:this.error,bytes:this.bytes,loaded:this.loaded,expected:this.expected,ms:this.loadMs||performance.now()-this.start,drawables:this.hierarchy?.snapshot().sourceDrawables??this.group.children.length,materials:this.materials.size,textures:this.maps.size,quality:this.quality,lodPolicy:'campus-centred published LOD, lower on Low; merged 4km material cells / 1km canopy cells; no physics',accuracy:'OSM/Overture-derived; mostly inferred heights/facade types, not an accurate digital twin'};}
 dispose(){this.active=false;this.controller.abort();if(this.working)return;this.group.traverse(o=>{if(o instanceof T.Line)o.geometry.dispose();});const sentinel=new T.Material();releaseStrait(this.group,sentinel);sentinel.dispose();for(const b of this.buckets.values())b.geometries.forEach(g=>g.dispose());this.buckets.clear();this.sourceMaterials.forEach(m=>m.dispose());this.materials.forEach(m=>m.dispose());this.textures.forEach(t=>t.dispose());this.urls.forEach(u=>URL.revokeObjectURL(u));}
}



