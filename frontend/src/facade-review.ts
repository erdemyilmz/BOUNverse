import * as T from 'three';
import type {ProductionAsset,ProductionLod} from './production-assets';

// Optional world AABB and required shader slots supplied per revision/LOD.
export function reviewBuilding(root:T.Group,a:ProductionAsset,lod:ProductionLod){
 const box=new T.Box3().setFromObject(root,true),size=box.getSize(new T.Vector3()).toArray();
 const names=new Set<string>();
 root.traverse(o=>{if(o instanceof T.Mesh)for(const m of Array.isArray(o.material)?o.material:[o.material])names.add(m.name);});
 const expected=a.presentation?.[lod];
 if(box.isEmpty()||size.some(n=>!Number.isFinite(n)||n<=0)||!names.size)throw Error('Invalid building bounds or materials');
 if(expected){
  const {sizeM,materials}=expected;
  if(sizeM.length!==3||sizeM.some((n,i)=>!Number.isFinite(n)||Math.abs(size[i]-n)>.05)||materials.some(n=>!names.has(n)))throw Error('Building revision fails presentation check');
 }
 return {size,min:box.min.toArray(),max:box.max.toArray(),materials:[...names],lod,sha256:a.lods[lod].sha256};
}
export function facadeLighting(m:T.MeshStandardMaterial,night:{value:number},day:{value:number}){
 const glass=/(^|_)(glass|glazing|window_glass)(_|$)/i.test(m.name);
 const stone=/^(wash|ham)_stone_photo(_rt)?$/.test(m.name);
 const gardenStone=/^BSC-(018|050)_stone(_rt)?$/.test(m.name);
 if(!glass&&!stone&&!gardenStone)return;
 const previous=m.onBeforeCompile.bind(m);
 m.onBeforeCompile=(s,r)=>{
  previous(s,r);
  s.uniforms.approachNight=night;s.uniforms.stoneDay=day;
  s.fragmentShader='uniform float approachNight, stoneDay;\n'+s.fragmentShader;
  if(glass){
   s.vertexShader='varying vec3 panePoint;\n'+s.vertexShader.replace('#include <project_vertex>','#include <project_vertex>\npanePoint=(modelMatrix*vec4(transformed,1.)).xyz;');
   s.fragmentShader='varying vec3 panePoint;\n'+s.fragmentShader.replace('#include <emissivemap_fragment>',`#include <emissivemap_fragment>
    // Sparse interior pools behind reflective panes in the eastern wing.
    float pane=1.-smoothstep(1.,2.3,abs(panePoint.z-38.));
    pane+=1.-smoothstep(.9,2.,abs(panePoint.z-54.));
    totalEmissiveRadiance+=vec3(.36,.19,.065)*approachNight*pane*step(48.,panePoint.x)*step(panePoint.x,60.)*(1.-smoothstep(2.,3.,abs(panePoint.y-1.)));
   `);
  }else s.fragmentShader=s.fragmentShader.replace('#include <lights_fragment_end>',`#include <lights_fragment_end>
   reflectedLight.indirectDiffuse*=mix(vec3(1.),${gardenStone?'vec3(1.11,1.075,1.035)':'vec3(1.30,1.16,1.04)'},stoneDay);
  `);
 };
 m.customProgramCacheKey=()=>glass?'approach-glass-1':gardenStone?'garden-stone-1':'stone-sky-1';
}
