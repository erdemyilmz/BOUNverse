import * as T from 'three';
import {HDRLoader} from 'three/addons/loaders/HDRLoader.js';
import {Sky} from 'three/addons/objects/Sky.js';
import {analyzeDaylight} from './daylight-analysis';

export type Quality='low'|'medium'|'high';
export const qualitySettings={
  low:{pixelRatio:1,shadowSize:1024,shadowRadius:40,shadows:false,anisotropy:2,nearTrees:24,farTrees:85,contact:false},
  medium:{pixelRatio:1.5,shadowSize:2048,shadowRadius:38,shadows:true,anisotropy:8,nearTrees:42,farTrees:130,contact:true},
  high:{pixelRatio:2,shadowSize:4096,shadowRadius:64,shadows:true,anisotropy:16,nearTrees:65,farTrees:190,contact:true},
} as const;
/** A forward-rendered environment: no depth override/post-processing of Gaussian Splats. */
export class EnvironmentLighting {
  readonly sun=new T.DirectionalLight(0xfff6ee,3);
  private hemisphere=new T.HemisphereLight(0xd8e6f2,0x77705c,.35);
  private fallback=new Sky();private pmrem?:T.WebGLRenderTarget;private skyTexture?:T.DataTexture;
  quality:Quality='medium';ready=false;error='';loadMs=0;
  readonly direction=new T.Vector3(-55,100,-65).normalize();private peakRadiance=0;
  private nextgen=false;
  constructor(private renderer:T.WebGLRenderer,private scene:T.Scene){
    renderer.outputColorSpace=T.SRGBColorSpace;renderer.toneMapping=T.AgXToneMapping;renderer.toneMappingExposure=1;
    renderer.shadowMap.type=T.PCFShadowMap;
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
    this.direction.copy(daylight.direction);this.peakRadiance=daylight.peakRadiance;
    (this.scene.fog as T.FogExp2).color.copy(daylight.horizon);
    this.skyTexture=texture;this.scene.environment=this.pmrem.texture;this.scene.environmentIntensity=.95;
    this.hemisphere.intensity=this.nextgen?1.05:.12;
    this.scene.background=texture;this.scene.backgroundIntensity=1;this.scene.backgroundBlurriness=0;
    // One panorama orientation drives both reflections and the extracted sun.
    this.scene.backgroundRotation.y=.35;this.scene.environmentRotation.y=.35;
    this.fallback.visible=false;this.ready=true;this.loadMs=performance.now()-start;
  }catch(e){this.error=String(e);}}
  setQuality(q:Quality){
    this.quality=q;const s=qualitySettings[q];this.renderer.setPixelRatio(Math.min(devicePixelRatio,s.pixelRatio));this.renderer.shadowMap.enabled=s.shadows;
    this.sun.shadow.mapSize.setScalar(s.shadowSize);Object.assign(this.sun.shadow.camera,{left:-s.shadowRadius,right:s.shadowRadius,top:s.shadowRadius,bottom:-s.shadowRadius});this.sun.shadow.camera.updateProjectionMatrix();
    this.sun.shadow.radius=q==='high'?2.5:1.5;
    this.sun.shadow.map?.dispose();this.sun.shadow.map=null;this.sun.shadow.needsUpdate=true;
  }
  setNextGen(enabled:boolean){this.nextgen=enabled;(this.scene.fog as T.FogExp2).density=enabled?.00018:.0008;this.hemisphere.intensity=enabled?1.05:this.ready?.12:.35;this.sun.intensity=enabled?2.7:3;}
  update(camera:T.Camera){
    const s=qualitySettings[this.quality],texel=2*s.shadowRadius/s.shadowSize;
    // Stable texel-sized target steps reduce crawling contact shadows.
    this.sun.target.position.copy(camera.position);this.sun.target.position.x=Math.round(camera.position.x/texel)*texel;this.sun.target.position.z=Math.round(camera.position.z/texel)*texel;
    this.sun.position.copy(this.sun.target.position).addScaledVector(this.direction,175);
  }
  snapshot(){return {quality:this.quality,hdrReady:this.ready,error:this.error,loadMs:this.loadMs,shadows:this.renderer.shadowMap.enabled,shadowMap:this.sun.shadow.mapSize.toArray(),shadowRadius:qualitySettings[this.quality].shadowRadius,shadowFilter:'PCF with configurable physical footprint',sunDirection:this.direction.toArray(),hdrPeakRadiance:this.peakRadiance,environmentIntensity:this.scene.environmentIntensity,toneMapping:'AgX',exposure:this.renderer.toneMappingExposure,ambientOcclusion:'authored AO + foundation contact + optional GTAO',fogDensity:(this.scene.fog as T.FogExp2).density};}
  dispose(){this.pmrem?.dispose();this.skyTexture?.dispose();this.fallback.geometry.dispose();this.fallback.material.dispose();this.sun.shadow.map?.dispose();}
}
