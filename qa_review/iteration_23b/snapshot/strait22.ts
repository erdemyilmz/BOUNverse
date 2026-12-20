import {siteFetch} from './site';
import * as T from 'three';
import {mergeVertices} from 'three/addons/utils/BufferGeometryUtils.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';

type Slice=[number,number];
type Surface={xyz:Slice;index:Slice;uv:Slice};
type Index={schema:number;publication:string;bytes:number;sha256:string;seaY:number;mask:Slice;pages:(Surface&{jpg:Slice[]})[];sea:Surface;marks:Slice[];batches:{kind:'crown'|'hip'|'box';data:Slice}[]};
const tick=()=>new Promise<void>(resolve=>requestAnimationFrame(()=>resolve()));

// The distant batches use solid instance colours and derivative face normals.
// Weld UV seams and hard edges only here, never on textured campus assets.
export function distantGeometry(kind:Index['batches'][number]['kind']){
 const raw=kind==='crown'?new T.IcosahedronGeometry(1,0)
  :kind==='hip'?new T.ConeGeometry(Math.SQRT1_2,1,4).rotateY(Math.PI/4).translate(0,.5,0)
  :new T.BoxGeometry().translate(0,.5,0);
 raw.deleteAttribute('normal');
 raw.deleteAttribute('uv');
 const geometry=mergeVertices(raw,1e-6);
 geometry.computeVertexNormals();
 raw.dispose();
 return geometry;
}

export function releaseStrait(group:T.Group,water:T.Material){
 group.removeFromParent();
 group.traverse(o=>{
  if(!(o instanceof T.Mesh))return;
  if(o instanceof T.InstancedMesh)o.dispose();
  o.geometry.dispose();
  for(const m of Array.isArray(o.material)?o.material:[o.material])if(m!==water){m.map?.dispose();m.dispose();}
 });
}

export async function loadStrait(water:T.Material,renderer:T.WebGLRenderer,signal:AbortSignal,seaY:number,publication:string){
 const root='/environment/strait22/';
 const index:Index=await (await siteFetch(root+'index.json',{signal,cache:'no-cache'})).json();
 if(index.publication!==publication||index.schema!==1||!Number.isFinite(index.seaY)||Math.abs(index.seaY-seaY)>.01||!/^[a-f0-9]{64}$/.test(index.sha256))throw Error('Distant reference mismatch');
 const bytes=await (await siteFetch(root+index.sha256+'.bin',{signal,priority:'low'})).arrayBuffer();
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),v=>v.toString(16).padStart(2,'0')).join('');
 if(hash!==index.sha256||bytes.byteLength!==index.bytes)throw Error('Distant geometry integrity mismatch');
 const group=new T.Group();group.name='Bosphorus-22A';
 function mesh(s:Surface,m:T.Material){
  const g=new T.BufferGeometry();
  g.setIndex(new T.BufferAttribute(new Uint32Array(bytes,s.index[0],s.index[1]/4),1));
  for(const [key,a,n] of [['position',s.xyz,3],['uv',s.uv,2]] as const)g.setAttribute(key,new T.BufferAttribute(new Float32Array(bytes,a[0],a[1]/4),n));
  g.computeVertexNormals();g.computeBoundingSphere();group.add(new T.Mesh(g,m));
 }
 let crowns=0,structures=0;
 try{
  mesh(index.sea,water);
  for(const page of index.pages){
   signal.throwIfAborted();
   const canvas=document.createElement('canvas');canvas.width=canvas.height=1024;
   const ctx=canvas.getContext('2d')!;
   for(let i=0;i<page.jpg.length;i+=8){
    await Promise.all(page.jpg.slice(i,i+8).map(async([start,size],j)=>{
     const image=await createImageBitmap(new Blob([bytes.slice(start,start+size)],{type:'image/jpeg'}));
     ctx.drawImage(image,j*128,i/8*128,128,128);image.close();
    }));
    await tick();
   }
   const map=new T.CanvasTexture(canvas);map.flipY=false;map.colorSpace=T.SRGBColorSpace;
   mesh(page,new T.MeshStandardMaterial({map,roughness:1,side:T.DoubleSide}));
   signal.throwIfAborted();renderer.initTexture(map);await tick();
  }
  const loader=new GLTFLoader();
  for(const [offset,length] of index.marks){
   signal.throwIfAborted();
   group.add((await loader.parseAsync(bytes.slice(offset,offset+length),root)).scene);
   await tick();
  }
  const v=new T.Vector3(),scale=new T.Vector3(),q=new T.Quaternion(),up=new T.Vector3(0,1,0),mat=new T.Matrix4(),colour=new T.Color();
  for(const {kind,data:[offset,length]} of index.batches){
   signal.throwIfAborted();
   if(length%40)throw Error('Invalid context instance stride');
   const a=new Float32Array(bytes,offset,length/4),crown=kind==='crown';
   const geometry=distantGeometry(kind);
   const batch=new T.InstancedMesh(geometry,new T.MeshStandardMaterial({roughness:crown?1:.9,flatShading:true}),a.length/10);
   // Publisher minViewDistance protects the near campus vegetation library.
   // Reject the entire instance by centre, including all vertices at its edge.
   if(crown){
    const material=batch.material as T.MeshStandardMaterial;
    material.customProgramCacheKey=()=> 'strait-crown-150m';
    material.onBeforeCompile=shader=>{
     shader.vertexShader=shader.vertexShader.replace('#include <project_vertex>',`#include <project_vertex>
       vec3 crownOffset=(modelMatrix*instanceMatrix[3]).xyz-cameraPosition;
       if(dot(crownOffset,crownOffset)<22500.0) gl_Position=vec4(2.,2.,2.,1.);`);
    };
   }
   for(let i=0;i<a.length;i+=10){
    batch.setMatrixAt(i/10,mat.compose(v.fromArray(a,i),q.setFromAxisAngle(up,a[i+3]),scale.fromArray(a,i+4)));
    batch.setColorAt(i/10,colour.setRGB(a[i+7],a[i+8],a[i+9],T.SRGBColorSpace));
   }
   if(crown)crowns+=batch.count;else structures+=batch.count;
   batch.computeBoundingSphere();group.add(batch);await tick();
  }
  signal.throwIfAborted();
  const mask=new T.DataTexture(new Uint8Array(bytes,index.mask[0],index.mask[1]),2048,2048,T.RedFormat);
  mask.minFilter=mask.magFilter=T.LinearFilter;mask.needsUpdate=true;
  return {group,mask,stats:{hash,crowns,structures,pages:index.pages.length,landmarks:index.marks.length}};
 }catch(e){releaseStrait(group,water);throw e;}
}
