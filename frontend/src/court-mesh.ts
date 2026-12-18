import {publicSite,siteFetch} from './site';
import * as T from 'three';
import {productionPath,type ProductionFile} from './production-assets';

export type Panel=[number[],number[],number[],number[],number,number];

export function fenceGeometry(panels:Panel[]){
 const xyz:number[]=[],uv:number[]=[],index:number[]=[];
 for(const [p,q,a,b,u,v] of panels){
  const i=xyz.length/3;
  xyz.push(...p,...q,...a,...b);
  uv.push(u,0,v,0,u,a[1]-p[1],v,b[1]-q[1]);
  index.push(i,i+1,i+2,i+2,i+1,i+3);
 }
 const g=new T.BufferGeometry();
 g.setAttribute('position',new T.Float32BufferAttribute(xyz,3));
 g.setAttribute('uv',new T.Float32BufferAttribute(uv,2));
 g.setIndex(index);g.computeVertexNormals();
 return g;
}

// Panels use the existing post stations, including both ends of each opening.
// Keep the original wire fallback visible until all three channels verify.
export async function courtMaterial(files:Record<string,ProductionFile>){
 const textures:T.Texture[]=[];
 try{
  for(const channel of ['color','normal','orm']){
   const name='chainlink_'+channel+'.png',file=files[name];
   if(!file||!productionPath(file.url)||file.url!=='production/details/v19/chainlink/'+name)throw Error('Invalid court material');
   const response=await siteFetch('/campus/'+file.url,{priority:'low',signal:AbortSignal.timeout(publicSite?180000:30000)});
   if(!response.ok)throw Error('Court material HTTP '+response.status);
   const data=await response.arrayBuffer();
   const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),x=>x.toString(16).padStart(2,'0')).join('');
   if(digest!==file.sha256||data.byteLength!==file.bytes)throw Error('Court texture mismatch');
   const url=URL.createObjectURL(new Blob([data],{type:'image/png'}));
   try{
    const map=await new T.TextureLoader().loadAsync(url);
    map.wrapS=map.wrapT=T.RepeatWrapping;map.anisotropy=8;
    if(channel==='color')map.colorSpace=T.SRGBColorSpace;
    textures.push(map);
   }finally{URL.revokeObjectURL(url);}
  }
  const [map,normalMap,orm]=textures;
  const material=new T.MeshStandardMaterial({name:'gm-court-chainlink',map,normalMap,roughnessMap:orm,metalnessMap:orm,
    metalness:1,roughness:1,side:T.DoubleSide,transparent:true,depthWrite:false,alphaTest:.005});
  // A hard .5 mask erases subpixel wires. Use filtered coverage when the
  // footprint exceeds a few source texels, retaining sharp wires up close.
  material.forceSinglePass=true;
  material.onBeforeCompile=s=>{
   s.fragmentShader=s.fragmentShader.replace('#include <map_fragment>',`#include <map_fragment>
    float footprint=max(length(dFdx(vMapUv)),length(dFdy(vMapUv)))*1024.;
    float edge=max(.02,.5*fwidth(diffuseColor.a));
    diffuseColor.a=mix(smoothstep(.5-edge,.5+edge,diffuseColor.a),diffuseColor.a,smoothstep(.65,2.,footprint));`);
  };
  return material;
 }catch(e){textures.forEach(t=>t.dispose());throw e;}
}
