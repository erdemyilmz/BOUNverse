import * as T from 'three';
/** Calibrated conventional masonry; unreliable photographed openings/sky use clean PBR. */
export class NextGenMasonry {
 private textures=new Map<string,T.Texture>();private pending?:Promise<void>;private active=true;
 preload(){return this.pending??=this.load();}
 private async load(){const loader=new T.TextureLoader();await Promise.all(['color','normal','arm','BSC-018','BSC-021'].map(async id=>{
  const url=id.startsWith('BSC')?`/environment/nextgen/architecture/${id}-confidence.webp`:`/environment/nextgen/materials/stone_wall_02/${id}.jpg`,t=await loader.loadAsync(url);t.colorSpace=id==='color'?T.SRGBColorSpace:T.NoColorSpace;t.anisotropy=8;t.flipY=id.startsWith('BSC')?false:true;if(!id.startsWith('BSC'))t.wrapS=t.wrapT=T.RepeatWrapping;if(this.active)this.textures.set(id,t);else t.dispose();
 }));}
 configure(m:T.MeshStandardMaterial,id:string){
  const confidence=this.textures.get(id.replace('nextgen-delit-',''))!;
  m.name='nextgen-delit-masonry';m.normalMap=this.textures.get('normal')!.clone();m.normalMap.needsUpdate=true;m.normalScale.setScalar(.35);m.roughnessMap=m.aoMap=this.textures.get('arm')!.clone();m.roughnessMap.needsUpdate=true;m.metalnessMap=null;m.metalness=0;m.roughness=1;m.aoMapIntensity=.6;m.envMapIntensity=.85;
  m.onBeforeCompile=shader=>{Object.assign(shader.uniforms,{ngMasonryConfidence:{value:confidence},ngMasonryColor:{value:this.textures.get('color')}});
   shader.vertexShader='varying vec2 ngMasonryUv;\n'+shader.vertexShader;
   shader.vertexShader=shader.vertexShader.replace('#include <uv_vertex>',`#include <uv_vertex>
    vec3 ngMasonryWorld=(modelMatrix*vec4(position,1.0)).xyz;vec3 ngMasonryNormal=abs(mat3(modelMatrix)*normal);ngMasonryUv=(ngMasonryNormal.x>ngMasonryNormal.z?ngMasonryWorld.zy:ngMasonryWorld.xy)/1.6;
    vNormalMapUv=ngMasonryUv;vRoughnessMapUv=ngMasonryUv;vAoMapUv=ngMasonryUv;`);
   shader.fragmentShader='varying vec2 ngMasonryUv;uniform sampler2D ngMasonryConfidence;uniform sampler2D ngMasonryColor;\n'+shader.fragmentShader;
   shader.fragmentShader=shader.fragmentShader.replace('#include <map_fragment>',`#include <map_fragment>
    float ngPhotoWeight=texture2D(ngMasonryConfidence,vMapUv).r;float ngAlbedoL=dot(diffuseColor.rgb,vec3(.2126,.7152,.0722));vec3 ngPhoto=min(vec3(.75),diffuseColor.rgb*mix(1.0,2.8,smoothstep(.008,.035,ngAlbedoL)));diffuseColor.rgb=mix(texture2D(ngMasonryColor,ngMasonryUv).rgb,ngPhoto,ngPhotoWeight*.8);`);
   shader.fragmentShader=shader.fragmentShader.replace('#include <roughnessmap_fragment>','#include <roughnessmap_fragment>\nroughnessFactor=max(.8,roughnessFactor);');
  };m.customProgramCacheKey=()=>`nextgen-masonry-confidence-${id}`;
 }
 dispose(){this.active=false;this.textures.forEach(t=>t.dispose());this.textures.clear();}
}
