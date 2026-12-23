import {night245} from './rendering245';
import {aerial24} from './aerial24';
import {rendering24} from './rendering24';
import {Atmosphere23,type AtmospherePreset} from './atmosphere23';
import {Evening} from './evening';
import * as T from 'three';
import {HDRLoader} from 'three/addons/loaders/HDRLoader.js';
import {Sky} from 'three/addons/objects/Sky.js';
import {analyzeDaylight} from './daylight-analysis';

export type Quality='low'|'medium'|'high'|'ultra';
export const qualitySettings={
  low:{pixelRatio:1,shadowSize:1024,shadowRadius:40,shadows:false,anisotropy:2,nearTrees:24,farTrees:85,contact:false},
  medium:{pixelRatio:1.5,shadowSize:2048,shadowRadius:38,shadows:true,anisotropy:8,nearTrees:42,farTrees:130,contact:true},
  high:{pixelRatio:2,shadowSize:4096,shadowRadius:64,shadows:true,anisotropy:16,nearTrees:65,farTrees:190,contact:true},
  ultra:{pixelRatio:2,shadowSize:8192,shadowRadius:48,shadows:true,anisotropy:16,nearTrees:95,farTrees:260,contact:true},
} as const;
/** A forward-rendered environment: no depth override/post-processing of Gaussian Splats. */
export class EnvironmentLighting {
  readonly evening:Evening;readonly atmosphere23:Atmosphere23;private dayDirection=new T.Vector3(-55,100,-65).normalize();
  readonly sun=new T.DirectionalLight(0xfff6ee,3);
  private hemisphere=new T.HemisphereLight(0xd8e6f2,0x77705c,.35);
  private fallback=new Sky();private pmrem?:T.WebGLRenderTarget;private skyTexture?:T.DataTexture;
  quality:Quality='medium';ready=false;error='';loadMs=0;
  readonly direction=new T.Vector3(-55,100,-65).normalize();private peakRadiance=0;
  private ultraDiffuse?:T.WebGLRenderTarget;private ultraTexture?:T.DataTexture;private ultraLoading=false;private ultraError='';private ultraRequest=0;private active=true;private skyDiffuse?:T.WebGLRenderTarget;private sunSuppressionTexels=0;private nextgen=false;private production:'off'|'reference'|'daylight'='off';private adaptation245=0;private last245=performance.now();
  constructor(private renderer:T.WebGLRenderer,private scene:T.Scene){
    renderer.outputColorSpace=T.SRGBColorSpace;renderer.toneMapping=T.AgXToneMapping;renderer.toneMappingExposure=1;
    renderer.shadowMap.type=T.PCFShadowMap;
    this.evening=new Evening(scene);this.atmosphere23=new Atmosphere23(renderer,scene);
    scene.fog=new T.FogExp2(0xc3d1d8,.0008);scene.background=new T.Color(0xc3d1d8);
    this.sun.castShadow=true;this.sun.shadow.normalBias=.012;this.sun.shadow.bias=-.00004;
    this.sun.shadow.camera.near=.5;this.sun.shadow.camera.far=360;
    this.fallback.scale.setScalar(1400);const u=this.fallback.material.uniforms;u.turbidity.value=3;u.rayleigh.value=1.5;u.sunPosition.value.copy(this.direction);
    scene.add(this.sun,this.sun.target,this.hemisphere,this.fallback);
    this.setQuality('medium');void this.loadSky();
  }
  private async loadSky(){const start=performance.now();try{
    const texture=await new HDRLoader().loadAsync('/environment/sky/daylight.hdr');texture.mapping=T.EquirectangularReflectionMapping;
    const generator=new T.PMREMGenerator(this.renderer);this.pmrem=generator.fromEquirectangular(texture);generator.dispose();
    const daylight=analyzeDaylight(texture.image.data as Uint16Array,texture.image.width,texture.image.height,.35);
    this.direction.copy(daylight.direction);this.dayDirection.copy(daylight.direction);this.peakRadiance=daylight.peakRadiance;
    // The directional light supplies direct sunlight. Remove its hot region
    // from production IBL so direct sunlight is not also unshadowed sky fill.
    const sunless=await this.makeSunless(texture);this.skyDiffuse=sunless.target;this.sunSuppressionTexels=sunless.suppressed;
    (this.scene.fog as T.FogExp2).color.copy(daylight.horizon);
    this.skyTexture=texture;this.scene.environment=this.pmrem.texture;this.scene.environmentIntensity=.95;
    this.hemisphere.intensity=this.nextgen?1.05:.12;
    this.scene.background=texture;this.scene.backgroundIntensity=1;this.scene.backgroundBlurriness=0;
    // One panorama orientation drives both reflections and the extracted sun.
    this.scene.backgroundRotation.y=.35;this.scene.environmentRotation.y=.35;
    this.fallback.visible=false;this.ready=true;this.setProduction(this.production);this.loadMs=performance.now()-start;
  }catch(e){this.error=String(e);}}
  private async makeSunless(texture:T.DataTexture,chunked=false){
    let suppressed=0;const daylight=analyzeDaylight(texture.image.data as Uint16Array,texture.image.width,texture.image.height,.35);
    const image=texture.image as {data:Uint16Array;width:number;height:number},copy=image.data.slice(),channels=copy.length/(image.width*image.height),cap=Math.max(1,daylight.peakRadiance*.08),direction=new T.Vector3();
    for(let y=0;y<image.height*.48;y++){if(chunked&&y%16===0)await new Promise<void>(r=>setTimeout(r,0));for(let x=0;x<image.width;x++){const latitude=Math.PI*(.5-(y+.5)/image.height),longitude=2*Math.PI*((x+.5)/image.width-.5);direction.set(Math.cos(latitude)*Math.cos(longitude),Math.sin(latitude),Math.cos(latitude)*Math.sin(longitude)).applyAxisAngle(T.Object3D.DEFAULT_UP,.35);if(direction.dot(daylight.direction)<Math.cos(Math.PI/15))continue;const i=(y*image.width+x)*channels,r=T.DataUtils.fromHalfFloat(copy[i]),g=T.DataUtils.fromHalfFloat(copy[i+1]),b=T.DataUtils.fromHalfFloat(copy[i+2]),lum=.2126*r+.7152*g+.0722*b;if(lum>cap){copy[i]=T.DataUtils.toHalfFloat(r*cap/lum);copy[i+1]=T.DataUtils.toHalfFloat(g*cap/lum);copy[i+2]=T.DataUtils.toHalfFloat(b*cap/lum);suppressed++;}}}
    const diffuse=new T.DataTexture(copy,image.width,image.height,texture.format as T.PixelFormat,texture.type);diffuse.mapping=texture.mapping;diffuse.colorSpace=texture.colorSpace;diffuse.flipY=texture.flipY;diffuse.minFilter=texture.minFilter;diffuse.magFilter=texture.magFilter;diffuse.needsUpdate=true;const productionPMREM=new T.PMREMGenerator(this.renderer);const target=productionPMREM.fromEquirectangular(diffuse);productionPMREM.dispose();diffuse.dispose();return {target,suppressed};

  }
  private async loadUltraSky(){if(this.ultraLoading||this.ultraTexture||this.ultraError)return;this.ultraLoading=true;const request=++this.ultraRequest;try{const texture=await new HDRLoader().loadAsync('/environment/production/daylight-4k.hdr');texture.mapping=T.EquirectangularReflectionMapping;if(!this.active||request!==this.ultraRequest){texture.dispose();return;}const sunless=await this.makeSunless(texture,true);if(!this.active||request!==this.ultraRequest){texture.dispose();sunless.target.dispose();return;}this.ultraTexture=texture;this.ultraDiffuse=sunless.target;this.setProduction(this.production);}catch(e){this.ultraError=String(e);}finally{if(request===this.ultraRequest)this.ultraLoading=false;}}
  setQuality(q:Quality){
    this.quality=q;const s=qualitySettings[q];this.renderer.setPixelRatio(Math.min(devicePixelRatio,s.pixelRatio));this.renderer.shadowMap.enabled=s.shadows;
    this.sun.shadow.mapSize.setScalar(Math.min(s.shadowSize,this.renderer.capabilities.maxTextureSize));Object.assign(this.sun.shadow.camera,{left:-s.shadowRadius,right:s.shadowRadius,top:s.shadowRadius,bottom:-s.shadowRadius});this.sun.shadow.camera.updateProjectionMatrix();
    this.sun.shadow.radius=q==='ultra'?3:q==='high'?2.5:1.5;
    this.sun.shadow.map?.dispose();this.sun.shadow.map=null;this.sun.shadow.needsUpdate=true;this.setProduction(this.production);if(q!=='ultra'){this.ultraRequest++;this.ultraLoading=false;this.ultraDiffuse?.dispose();this.ultraTexture?.dispose();this.ultraDiffuse=undefined;this.ultraTexture=undefined;}
  }
  setNextGen(enabled:boolean){this.nextgen=enabled;(this.scene.fog as T.FogExp2).density=enabled?.00018:.0008;this.hemisphere.intensity=enabled?1.05:this.ready?.12:.35;this.sun.intensity=enabled?2.7:3;}
  setProduction(profile:'off'|'reference'|'daylight'){this.direction.copy(this.dayDirection);this.scene.environmentRotation.set(0,.35,0);this.scene.backgroundRotation.set(0,.35,0);this.production=profile;if(this.skyTexture)this.scene.background=profile==='daylight'&&this.quality==='ultra'&&this.ultraTexture?this.ultraTexture:this.skyTexture;if(profile==='off'){this.renderer.toneMapping=T.AgXToneMapping;this.renderer.toneMappingExposure=1;this.scene.environment=this.pmrem?.texture??null;this.scene.environmentIntensity=.95;this.hemisphere.color.set(0xd8e6f2);this.hemisphere.groundColor.set(0x77705c);this.sun.color.set(0xfff6ee);this.setNextGen(this.nextgen);return;}
    const reference=profile==='reference';if(!reference&&this.quality==='ultra')void this.loadUltraSky();this.scene.environment=(reference?this.pmrem:this.quality==='ultra'&&this.ultraDiffuse?this.ultraDiffuse:this.skyDiffuse)?.texture??this.pmrem?.texture??null;this.renderer.toneMapping=reference?T.AgXToneMapping:T.NeutralToneMapping;this.renderer.toneMappingExposure=1;this.scene.environmentIntensity=reference?.95:1.15;this.hemisphere.color.set(reference?0xd8e6f2:0xe6ebed);this.hemisphere.groundColor.set(reference?0x77705c:0xa49b84);this.hemisphere.intensity=reference?.12:this.ready?0:.35;this.sun.color.set(reference?0xfff6ee:0xfff3df);this.sun.intensity=reference?3:2.8;(this.scene.fog as T.FogExp2).density=.00024;
  }
  setAtmosphere(id:AtmospherePreset|undefined){this.atmosphere23.set(id);}
  get nightAmount(){const p=this.atmosphere23.snapshot();return p.preset==='daylight'?this.evening.active.value:p.night;}
  update(camera:T.Camera){
    // Exchange the daylight shadow sampler for the landing lamp on 16-unit GPUs.
    this.sun.castShadow=!this.evening.active.value;
    this.evening.update(this.sun,this.hemisphere,this.fallback);this.atmosphere23.update(camera,this.sun,this.hemisphere,this.direction);if(rendering24){this.sun.castShadow=this.sun.intensity>.05&&!this.evening.active.value&&this.atmosphere23.snapshot().preset!=='night';aerial24.colour.value.copy((this.scene.fog as T.FogExp2).color);aerial24.sun.value.copy(this.direction);aerial24.night.value=this.nightAmount;}
    if(night245){const now=performance.now(),dt=Math.min(.1,(now-this.last245)/1000),night=this.atmosphere23.snapshot().preset==='night';this.last245=now;this.adaptation245=T.MathUtils.damp(this.adaptation245,night?1:0,night?.65:3,dt);if(this.production==='daylight')this.renderer.toneMappingExposure=1+.45*this.adaptation245;}
    const s=qualitySettings[this.quality],texel=2*s.shadowRadius/s.shadowSize;
    // Stable texel-sized target steps reduce crawling contact shadows.
    this.sun.target.position.copy(camera.position);this.sun.target.position.x=Math.round(camera.position.x/texel)*texel;this.sun.target.position.z=Math.round(camera.position.z/texel)*texel;
    this.sun.position.copy(this.sun.target.position).addScaledVector(this.direction,175);
  }
  snapshot(){return {atmosphere:this.atmosphere23.snapshot(),quality:this.quality,hdrReady:this.ready,error:this.error,loadMs:this.loadMs,shadows:this.renderer.shadowMap.enabled,shadowMap:this.sun.shadow.mapSize.toArray(),shadowRadius:qualitySettings[this.quality].shadowRadius,shadowFilter:'PCF with configurable physical footprint',sunDirection:this.direction.toArray(),hdrPeakRadiance:this.peakRadiance,environmentIntensity:this.scene.environmentIntensity,hemisphereIntensity:this.hemisphere.intensity,productionProfile:this.production,sunSuppressedIbl:this.production==='daylight',sunSuppressionTexels:this.sunSuppressionTexels,ultraSky:{loaded:!!this.ultraTexture,loading:this.ultraLoading,error:this.ultraError,resolution:this.ultraTexture?[this.ultraTexture.image.width,this.ultraTexture.image.height]:undefined},toneMapping:this.production==='daylight'?'Neutral':'AgX',exposure:this.renderer.toneMappingExposure,ambientOcclusion:'authored AO + foundation contact + optional GTAO',fogDensity:(this.scene.fog as T.FogExp2).density};}
  dispose(){this.atmosphere23.dispose();this.evening.dispose();this.active=false;this.ultraRequest++;this.ultraTexture?.dispose();this.ultraDiffuse?.dispose();this.pmrem?.dispose();this.skyDiffuse?.dispose();this.skyTexture?.dispose();this.fallback.geometry.dispose();this.fallback.material.dispose();this.sun.shadow.map?.dispose();}
}
