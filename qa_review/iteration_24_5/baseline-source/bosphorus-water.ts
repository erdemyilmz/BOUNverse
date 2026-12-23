import {rendering24} from './rendering24';
import {air24GLSL,air24Uniforms} from './aerial24';
import * as T from 'three';
import {Reflector} from 'three/addons/objects/Reflector.js';
import type {Quality} from './environment-lighting';

export const reflectionBudget=(q:Quality)=>q==='low'?{width:0,height:0,hz:0}:q==='medium'?{width:384,height:216,hz:3}:q==='high'?{width:640,height:360,hz:5}:{width:960,height:540,hz:8};
// Non-tiled value-noise derivatives. Independent rotated octaves have no common
// wavelength/repeat tile; derivative filtering prevents distant sparkle aliasing.
export const seaNoise=/* glsl */`
float seaHash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
vec3 seaGradient(vec2 p){vec2 i=floor(p),f=fract(p),u=f*f*(3.-2.*f),du=6.*f*(1.-f);
 float a=seaHash(i),b=seaHash(i+vec2(1,0)),c=seaHash(i+vec2(0,1)),d=seaHash(i+vec2(1,1));
 return vec3(mix(mix(a,b,u.x),mix(c,d,u.x),u.y),du.x*mix(b-a,d-c,u.y),du.y*mix(c-a,d-b,u.x));}
vec2 seaSpectrum(vec2 p,float time,float footprint,float octaves){
 vec2 slope=vec2(0);float frequency=.0217,angle=.37;
 for(int i=0;i<8;i++){if(float(i)>=octaves)break;
  vec2 axis=vec2(cos(angle),sin(angle)),crossAxis=vec2(-axis.y,axis.x);
  vec2 domain=vec2(dot(p,axis),dot(p,crossAxis)*1.19)*frequency;
  vec2 warp=vec2(seaGradient(p*.0061+float(i)*17.).x,seaGradient(p*.0043-29.).x);
  vec3 n=seaGradient(domain+warp*.75+vec2(time*(.036+float(i)*.047),-time*.017)+float(i)*53.7);
  float band=1.-smoothstep(.25,.95,footprint*frequency);
  float amplitude=mix(.055,.018,float(i)/7.);
  slope+=(axis*n.y+crossAxis*n.z)*amplitude*band;
  frequency*=2.137;angle+=2.399963;
 }return slope;
}
`;

/** One throttled reflection of the geographic context, never a second full campus draw. */
export class BosphorusWater {
 readonly sun={value:new T.Vector3(.65,.74,.16)};readonly time={value:0};readonly night={value:0};readonly octaves={value:6};
 readonly wakes={value:Array.from({length:8},()=>new T.Vector4(0,0,0,0))};
 readonly wakeShape={value:Array.from({length:8},()=>new T.Vector4(0,1,0,0))};
 readonly tint={value:new T.Color(0xc3d1d8)};
 private reflection?:Reflector;private quality:Quality='medium';private elapsed=0;
 private map={value:null as T.Texture|null};private matrix={value:new T.Matrix4()};private strength={value:0};
 private renderer?:T.WebGLRenderer;private scene?:T.Scene;private camera?:T.Camera;
 private context?:T.Group;private seaY=-101.118;private enabled=true;private reflectionEnabled=true;
 private updates=0;private lastMs=0;private maxMs=0;private reflectionCalls=0;private reflectionTriangles=0;
 constructor(readonly material:T.MeshPhysicalMaterial,coast:{value:T.Texture},bounds:{value:T.Vector4}){
  material.color.set(0x16434e);material.roughness=.31;material.ior=1.333;material.metalness=0;
  if(rendering24)material.userData.aerial24=true;material.onBeforeCompile=s=>{
   Object.assign(s.uniforms,{seaTime:this.time,seaNight:this.night,seaOctaves:this.octaves,seaCoast:coast,seaBounds:bounds,seaReflection:this.map,seaReflectionMatrix:this.matrix,seaReflectionStrength:this.strength,seaAir:this.tint,seaWakes:this.wakes,seaWakeShape:this.wakeShape});
   if(rendering24)Object.assign(s.uniforms,air24Uniforms({colour:this.tint,sun:this.sun,night:this.night}));
   s.vertexShader='varying vec3 seaWorld;\n'+s.vertexShader;
   s.vertexShader=s.vertexShader.replace('#include <worldpos_vertex>',`#include <worldpos_vertex>\nseaWorld=(modelMatrix*vec4(transformed,1.)).xyz;`);
   s.fragmentShader=(rendering24?air24GLSL:"")+seaNoise+`varying vec3 seaWorld;uniform float seaTime,seaNight,seaOctaves,seaReflectionStrength;uniform sampler2D seaCoast,seaReflection;uniform vec4 seaBounds,seaWakes[8],seaWakeShape[8];uniform mat4 seaReflectionMatrix;uniform vec3 seaAir;\n`+s.fragmentShader;
   s.fragmentShader=s.fragmentShader.replace('#include <normal_fragment_maps>',`#include <normal_fragment_maps>
    float seaRange=distance(cameraPosition,seaWorld);
    float footprint=max(length(dFdx(seaWorld.xz)),length(dFdy(seaWorld.xz)));
    vec2 seaSlope=seaSpectrum(seaWorld.xz,seaTime,footprint,seaOctaves);
    float seaPatch=seaGradient(seaWorld.xz*.014+vec2(seaTime*.012,0)).x;
    seaSlope*=mix(.72,1.35,seaPatch)*mix(1.,.5,smoothstep(700.,7000.,seaRange));
    vec2 cuv=(seaWorld.xz-seaBounds.xy)/seaBounds.zw;
    float nearCoast=texture2D(seaCoast,cuv).r*(1.-smoothstep(.47,.5,max(abs(cuv.x-.5),abs(cuv.y-.5))));
    normal=normalize(mat3(viewMatrix)*normalize(vec3(seaSlope.x,1.,seaSlope.y)));
    roughnessFactor=clamp(.255+.09*seaPatch+.055*smoothstep(200.,6000.,seaRange)+.025*nearCoast,.24,.43);
    diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.016,.079,.074),nearCoast*.33)*mix(1.,.67,seaNight);
    float seaFoam=0.;
    for(int w=0;w<8;w++){
     if(seaWakes[w].w<=0.)continue;
     vec2 forward=seaWakeShape[w].xy,p=seaWorld.xz-seaWakes[w].xy;
     float back=-dot(p,forward),side=abs(dot(p,vec2(-forward.y,forward.x)));
     float lengthM=seaWakes[w].z,beam=seaWakeShape[w].z;float hull=seaWakeShape[w].w;float bow=exp(-pow((back+hull*.42)/max(1.,beam*.22),2.))*exp(-side*side/max(1.,beam*beam*.8));seaFoam+=bow*.07*step(.1,hull);
     float edge=abs(side-(beam*.38+back*.33));
     float arm=exp(-edge*edge/max(1.,1.+back*.035));
     float trail=exp(-side*side/max(1.,beam*.35+back*.016));
     float envelope=smoothstep(0.,7.,back)*(1.-smoothstep(lengthM*.45,lengthM,back));
     float noise=seaGradient(seaWorld.xz*.6+vec2(0,seaTime*.6)).x;
     seaFoam+=seaWakes[w].w*step(seaWakeShape[w].w,.01)*envelope*(arm*.55+trail*.35)*(.55+.45*noise);
    }
    seaFoam+=nearCoast*.012*smoothstep(.65,.95,seaGradient(seaWorld.xz*.23+seaTime*.05).x);
    diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.44,.55,.53),clamp(seaFoam,0.,.38));
   `);
   s.fragmentShader=s.fragmentShader.replace('#include <opaque_fragment>',`
    if(seaReflectionStrength>0.){
     vec4 projected=seaReflectionMatrix*vec4(seaWorld,1.);vec2 uv=projected.xy/projected.w;
     uv+=seaSlope*.035*mix(1.,.25,smoothstep(100.,3000.,seaRange));
     float border=smoothstep(0.,.04,min(min(uv.x,uv.y),min(1.-uv.x,1.-uv.y)));
     float fresnel=.0204+.9796*pow(1.-clamp(dot(normal,normalize(vViewPosition)),0.,1.),5.);
     float blend=seaReflectionStrength*border*float(projected.w>0.);
     float blur=.006+roughnessFactor*.028;
     vec2 dx=vec2(blur,0.),dy=vec2(0.,blur);
     vec3 reflected=texture2D(seaReflection,clamp(uv,.001,.999)).rgb*.4;
     reflected+=(texture2D(seaReflection,clamp(uv+dx,.001,.999)).rgb+texture2D(seaReflection,clamp(uv-dx,.001,.999)).rgb+texture2D(seaReflection,clamp(uv+dy,.001,.999)).rgb+texture2D(seaReflection,clamp(uv-dy,.001,.999)).rgb)*.15;
     outgoingLight=outgoingLight-reflectedLight.indirectSpecular*blend+reflected*fresnel*blend;
    }
    ${rendering24?'outgoingLight=air24Apply(outgoingLight,seaWorld);':'float air=clamp(1.-exp(-seaRange*.00011),0.,.66);outgoingLight=mix(outgoingLight,seaAir,air);'}
    #include <opaque_fragment>`).replace('#include <fog_fragment>','/* spectral water/sky blend is applied in linear light above */');
  };
  material.customProgramCacheKey=()=> 'bosphorus-noise-spectrum-planar-v23';
 }
 setView(renderer:T.WebGLRenderer,scene:T.Scene,camera:T.Camera){this.renderer=renderer;this.scene=scene;this.camera=camera;}
 async warmContext(group:T.Group){
  if(!this.renderer||!this.scene||!this.camera)return;
  const renderer=this.renderer,scene=this.scene,camera=this.camera;
  scene.traverse(o=>{if(o instanceof T.Light)o.layers.enable(2);});
  group.traverse(o=>{if(o instanceof T.Mesh&&o.material!==this.material)o.layers.enable(2);});
  const sea=group.children.filter(o=>o instanceof T.Mesh&&o.material===this.material);sea.forEach(o=>group.remove(o));
  try{
   await renderer.compileAsync(group,camera,scene);
   if(!this.reflection)this.setQuality(this.quality);
   if(this.reflection){const old=renderer.getRenderTarget();let work:Promise<T.Object3D>;
    try{renderer.setRenderTarget(this.reflection.getRenderTarget());work=renderer.compileAsync(group,this.reflection.camera,scene);}finally{renderer.setRenderTarget(old);}
    await work;
   }
  }finally{sea.forEach(o=>group.add(o));}
 }
 setContext(group:T.Group,seaY:number){this.context=group;this.seaY=seaY;group.traverse(o=>{if(o instanceof T.Mesh&&o.material!==this.material)o.layers.enable(2);});}
 setQuality(q:Quality){if(q===this.quality&&this.reflection)return;this.quality=q;this.octaves.value=q==='low'?4:q==='medium'?6:8;this.reflection?.dispose();this.reflection?.geometry.dispose();this.reflection=undefined;this.map.value=null;this.strength.value=0;const b=reflectionBudget(q);if(!b.hz)return;
  this.reflection=new Reflector(new T.PlaneGeometry(1,1),{textureWidth:b.width,textureHeight:b.height,multisample:0});
  this.reflection.rotation.x=-Math.PI/2;this.reflection.position.y=this.seaY;this.reflection.updateMatrixWorld(true);this.reflection.camera.layers.set(2);this.map.value=this.reflection.getRenderTarget().texture;
 }
 get reflectionCamera(){return this.reflection?.camera;}
 setReflection(value:boolean){this.reflectionEnabled=value;if(!value)this.strength.value=0;}
 update(dt:number,night:number,enabled:boolean){this.time.value+=Math.min(dt,.1);this.night.value=night;this.enabled=enabled;if(!enabled)this.strength.value=0;this.elapsed+=dt;if(!this.reflectionEnabled||!enabled||!this.context||!this.renderer||!this.scene||!this.camera)return;
  const b=reflectionBudget(this.quality);if(!b.hz)return;if(!this.reflection)this.setQuality(this.quality);if(this.elapsed<1/b.hz)return;
  const dir=this.camera.getWorldDirection(new T.Vector3());if(dir.y>.72||(this.camera.position.x<450&&dir.x<-.35))return;
  this.elapsed=0;const start=performance.now(),r=this.reflection!;r.position.y=this.seaY;r.updateMatrixWorld(true);
  this.scene.traverse(o=>{if(o instanceof T.Light)o.layers.enable(2);});
  const visible=this.scene.background; // Sky/background belongs to the same atmosphere as the main view.
  try{(r.onBeforeRender as Function)(this.renderer,this.scene,this.camera);this.matrix.value.copy((r.material as T.ShaderMaterial).uniforms.textureMatrix.value).multiply(r.matrixWorld.clone().invert());this.strength.value=this.quality==='ultra'?.28:.21;this.updates++;this.reflectionCalls=this.renderer.info.render.calls;this.reflectionTriangles=this.renderer.info.render.triangles;}finally{this.scene.background=visible;}
  this.lastMs=performance.now()-start;this.maxMs=Math.max(this.maxMs,this.lastMs);
 }
 snapshot(){return {model:'8 rotated non-tiled gradient-noise bands, footprint filtering; dielectric IOR 1.333',quality:this.quality,reflection:{enabled:this.reflectionEnabled,active:this.strength.value>0,...reflectionBudget(this.quality),updates:this.updates,lastCpuMs:this.lastMs,maxCpuMs:this.maxMs,calls:this.reflectionCalls,triangles:this.reflectionTriangles,scope:'sky and geographic context only; local campus/grass excluded'},gpuTargetBytes:reflectionBudget(this.quality).width*reflectionBudget(this.quality).height*12,physics:false};}
 dispose(){this.reflection?.dispose();this.reflection?.geometry.dispose();}
}
