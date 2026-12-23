import {night245} from './rendering245';
import {rendering24} from './rendering24';
import * as T from 'three';
import {Sky} from 'three/addons/objects/Sky.js';

export type AtmospherePreset='morning'|'sunset'|'bluehour'|'night';
export const atmospherePresets={
 morning:{label:'Clear morning · experimental',azimuth:124,altitude:18,turbidity:2.4,rayleigh:1.8,sun:1.95,colour:0xffeed5,environment:.85,night:0,cloud:.12,horizon:0xb4c9d8,zenith:0x24629a},
 sunset:{label:'Golden-hour sunset · experimental',azimuth:236,altitude:4,turbidity:4.4,rayleigh:2.1,sun:1.35,colour:0xffc18a,environment:.68,night:.12,cloud:.22,horizon:0xd49d80,zenith:0x41638c},
 bluehour:{label:'Bosphorus blue hour · experimental',azimuth:245,altitude:-4,turbidity:3,rayleigh:2.1,sun:0,colour:0xa5b9db,environment:.52,night:.72,cloud:.12,horizon:0x657e9c,zenith:0x152e56},
 night:{label:'Anderson evening',azimuth:252,altitude:-12,turbidity:3,rayleigh:2,sun:0,colour:0x8194be,environment:.20,night:1,cloud:.08,horizon:0x283b56,zenith:0x071326},
} as const;
/** Compass bearings clockwise from north; campus +X east, +Z south. Illustrative seasonal presets, not live ephemerides. */
export function sunDirection(azimuth:number,altitude:number){const az=T.MathUtils.degToRad(azimuth),a=T.MathUtils.degToRad(altitude);return new T.Vector3(Math.sin(az)*Math.cos(a),Math.sin(a),-Math.cos(az)*Math.cos(a));}
const cloudNoise=/* glsl */`
float cloudHash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float cloudNoise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(cloudHash(i),cloudHash(i+vec2(1,0)),f.x),mix(cloudHash(i+vec2(0,1)),cloudHash(i+vec2(1,1)),f.x),f.y);}
float cloudField(vec2 p){return cloudNoise(p)*.55+cloudNoise(p*2.03+31.)*.27+cloudNoise(p*4.11-71.)*.12+cloudNoise(p*8.19)*.06;}
`;
type Entry={sky:Sky;environment:T.WebGLRenderTarget};
/** Analytic Rayleigh/Mie Sky + sparse evolving cloud layer, with a sun-free matching PMREM. */
export class Atmosphere23{
 private cache=new Map<AtmospherePreset,Promise<Entry>>();private owned:Entry[]=[];private requested?:AtmospherePreset;private entry?:Entry;private active=true;private preparing=false;private error='';private clock=0;
 readonly air={colour:{value:new T.Color(0xc3d1d8)},night:{value:0},sun:{value:new T.Vector3(.65,.74,.16)}};
 constructor(private renderer:T.WebGLRenderer,private scene:T.Scene){}
 set(id:AtmospherePreset|undefined){this.requested=id;this.error='';if(!id){this.entry?.sky.removeFromParent();this.entry=undefined;this.preparing=false;return;}this.preparing=true;
  if(!this.cache.has(id))this.cache.set(id,this.prepare(id));
  void this.cache.get(id)!.then(e=>{if(!this.active||this.requested!==id)return;this.entry?.sky.removeFromParent();this.entry=e;this.scene.add(e.sky);this.preparing=false;}).catch(e=>{if(this.requested===id){this.error=String(e);this.preparing=false;}});
 }
 private async prepare(id:AtmospherePreset){await new Promise<void>(r=>requestAnimationFrame(()=>r()));const p=atmospherePresets[id],sky=new Sky(),u=sky.material.uniforms;
  sky.name='seasonal-atmosphere-'+id;sky.scale.setScalar(45000);sky.frustumCulled=false;sky.layers.enable(2);
  u.sunPosition.value.copy(sunDirection(p.azimuth,p.altitude));u.turbidity.value=p.turbidity;u.rayleigh.value=p.rayleigh;u.mieCoefficient.value=.004;u.mieDirectionalG.value=.78;
  Object.assign(u,{cloudTime:{value:0},cloudCover:{value:p.cloud},solarDisc:{value:0},twilight:{value:p.night},nightHorizon:{value:new T.Color(p.horizon)},nightZenith:{value:new T.Color(p.zenith)}});
  sky.material.fragmentShader=cloudNoise+'uniform float cloudTime,cloudCover,solarDisc,twilight;uniform vec3 nightHorizon,nightZenith;\n'+sky.material.fragmentShader;
  sky.material.fragmentShader=sky.material.fragmentShader.replace('float sundisk = smoothstep( sunAngularDiameterCos, sunAngularDiameterCos + 0.00002, cosTheta );','float sundisk = solarDisc * smoothstep( sunAngularDiameterCos, sunAngularDiameterCos + 0.00002, cosTheta );');
  if(rendering24){u.moonDirection24={value:sunDirection(60,35)};u.moonStrength24={value:id==='night'?1:0};sky.material.fragmentShader='uniform vec3 moonDirection24;uniform float moonStrength24;\n'+sky.material.fragmentShader;}
  sky.material.fragmentShader=sky.material.fragmentShader.replace('gl_FragColor = vec4( retColor, 1.0 );',`
   vec3 blueSky=mix(nightHorizon,nightZenith,pow(max(direction.y,0.),.48));
   retColor=mix(retColor,blueSky,smoothstep(.15,.72,twilight));
   vec2 cloudUv=direction.xz/max(.08,direction.y)*1.35+vec2(cloudTime*.0023,cloudTime*.0009);
   float cloud=cloudField(cloudUv);float cover=smoothstep(.72-cloudCover,.91-cloudCover,cloud)*smoothstep(.015,.22,direction.y);
   vec3 cloudColour=mix(vec3(.72,.77,.79),mix(nightHorizon,nightZenith,.35)*1.15,twilight);
   cloudColour=mix(cloudColour,vec3(.92,.57,.36),max(0.,1.-abs(vSunDirection.y)*8.)*(1.-twilight)*.45);
   retColor=mix(retColor,cloudColour,cover*.72);
   ${rendering24?'float lunarDisc24=smoothstep(.999986,.999992,dot(direction,moonDirection24));retColor+=vec3(.55,.61,.72)*lunarDisc24*moonStrength24*solarDisc;':''}
   gl_FragColor = vec4(retColor,1.);`);
  const capture=new T.Scene();capture.add(sky);const generator=new T.PMREMGenerator(this.renderer);let environment:T.WebGLRenderTarget;
  try{environment=generator.fromScene(capture,0,.1,1000,{size:128});}finally{generator.dispose();sky.removeFromParent();}
  u.solarDisc.value=1;const entry={sky,environment};if(!this.active){sky.geometry.dispose();sky.material.dispose();environment.dispose();throw Error('Atmosphere owner disposed');}this.owned.push(entry);return entry;
 }
 update(camera:T.Camera,sun:T.DirectionalLight,hemi:T.HemisphereLight,direction:T.Vector3){
  this.clock=performance.now()*.001;const e=this.entry,id=this.requested;if(!e||!id)return;const p=atmospherePresets[id];
  e.sky.position.copy(camera.position);e.sky.material.uniforms.cloudTime.value=this.clock;
  direction.copy(sunDirection(p.azimuth,p.altitude));sun.intensity=p.sun;sun.color.set(p.colour);hemi.intensity=0;if(rendering24&&id==='night'){direction.copy(sunDirection(60,35));sun.intensity=night245?.12:.018;if(night245){hemi.color.set(0xa4b7d4);hemi.groundColor.set(0x70644f);hemi.intensity=.14;}sun.color.set(0xc4d2e8);}
  this.scene.background=null;this.scene.environment=e.environment.texture;this.scene.environmentIntensity=p.environment;this.scene.environmentRotation.set(0,0,0);
  const fog=this.scene.fog as T.FogExp2;fog.color.set(p.horizon);fog.density=id==='night'?.0002:.00014;
  this.air.colour.value.set(p.horizon);this.air.night.value=p.night;this.air.sun.value.copy(direction);
 }
 snapshot(){return {preset:this.requested??'daylight',ready:!this.preparing,error:this.error,cached:this.owned.length,night:this.requested?atmospherePresets[this.requested].night:0,solarDisc:this.requested?{azimuth:atmospherePresets[this.requested].azimuth,altitude:atmospherePresets[this.requested].altitude}:undefined,nightKey:rendering24?{type:'illustrative moon key',azimuth:60,altitude:35,intensity:night245?.12:.018,skyFill:night245?.14:0,photometricallyCalibrated:false}:undefined,method:'Rayleigh/Mie analytic sky, sparse procedural clouds, sun-free PMREM; illustrative seasonal directions, not live ephemerides',daytimeBakeAllowed:!this.requested};}
 dispose(){this.active=false;this.entry?.sky.removeFromParent();for(const e of this.owned){e.sky.geometry.dispose();e.sky.material.dispose();e.environment.dispose();}this.owned=[];}
}
