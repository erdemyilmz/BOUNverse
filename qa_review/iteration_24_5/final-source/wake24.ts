import * as T from 'three';
import {patchAerial24} from './aerial24';
import type {Quality} from './environment-lighting';
type Sample={x:number;z:number;dx:number;dz:number;birth:number;beam:number;speed:number};
/** World-anchored foam parcels retain curved vessel history instead of pivoting a whole trail. */
export class Wake24{
 readonly mesh:T.InstancedMesh;private samples:Sample[]=[];private last=new Map<number,{x:number;z:number;t:number}>();private clock={value:0};private quality:Quality='medium';private count=0;
 constructor(){
  const geometry=new T.PlaneGeometry(1,1,4,6).rotateX(-Math.PI/2),age=new T.InstancedBufferAttribute(new Float32Array(288*4),4);geometry.setAttribute('wakeParcel',age);
  const material=new T.MeshStandardMaterial({name:'24B advected wake foam',color:0xb9c9c2,roughness:.9,transparent:true,opacity:.32,depthWrite:false,side:T.DoubleSide,polygonOffset:true,polygonOffsetFactor:-1,polygonOffsetUnits:-1});
  material.forceSinglePass=true;material.onBeforeCompile=s=>{
   s.uniforms.wakeClock24=this.clock;s.vertexShader='attribute vec4 wakeParcel;uniform float wakeClock24;varying float wakeAge24;varying vec2 wakeUv24;\n'+s.vertexShader;
   s.vertexShader=s.vertexShader.replace('#include <begin_vertex>',`#include <begin_vertex>
    float age=max(0.,wakeClock24-wakeParcel.x);wakeAge24=age;wakeUv24=uv;
    transformed.x*=wakeParcel.y+age*.36;
    transformed.z*=max(2.,wakeParcel.z*.9)+age*.10;
    transformed.y+=.055*sin(uv.y*12.-age*2.)*exp(-age*.08);`);
   s.fragmentShader='varying float wakeAge24;varying vec2 wakeUv24;\n'+s.fragmentShader;
   s.fragmentShader=s.fragmentShader.replace('#include <alphatest_fragment>',`
    vec2 p=wakeUv24-.5;float edge=abs(abs(p.x)-.32);
    float arm=exp(-edge*edge*240.),wash=exp(-p.x*p.x*90.);
    float n=fract(sin(dot(floor(wakeUv24*vec2(37.,19.)),vec2(12.9898,78.233)))*43758.5453);
    diffuseColor.a*=min(1.,(arm*.7+wash*.5))*(.45+.55*n)*smoothstep(0.,1.,wakeAge24)*(1.-smoothstep(20.,40.,wakeAge24))*exp(-wakeAge24*.035)*(1.-smoothstep(.25,.5,abs(p.y)));
    #include <alphatest_fragment>`);
  };material.customProgramCacheKey=()=> 'advected-foam-parcels-24';patchAerial24(material);
  this.mesh=new T.InstancedMesh(geometry,material,288);this.mesh.count=0;this.mesh.frustumCulled=false;this.mesh.name='24B curved advected vessel wakes';this.mesh.renderOrder=2;
 }
 setQuality(q:Quality){this.quality=q;}
 advance(dt:number){this.clock.value+=Math.min(.1,dt);}
 emit(id:number,p:T.Vector3,direction:T.Vector3,beam:number,length:number,speed:number){
  const t=this.clock.value,prior=this.last.get(id),x=p.x-direction.x*length*.42,z=p.z-direction.z*length*.42;
  if(prior&&t-prior.t<.8)return;
  if(prior&&Math.hypot(x-prior.x,z-prior.z)>35){this.last.set(id,{x,z,t});return;}
  this.samples.push({x,z,dx:direction.x,dz:direction.z,birth:t,beam:beam*.9,speed});this.last.set(id,{x,z,t});
 }
 update(enabled:boolean){
  const budget={low:48,medium:96,high:192,ultra:288}[this.quality];this.samples=this.samples.filter(s=>this.clock.value-s.birth<40).slice(-budget);this.count=this.samples.length;
  const matrix=new T.Matrix4(),q=new T.Quaternion(),up=new T.Vector3(0,1,0),data=this.mesh.geometry.attributes.wakeParcel as T.InstancedBufferAttribute;
  this.samples.forEach((s,i)=>{matrix.compose(new T.Vector3(s.x,-101.105,s.z),q.setFromAxisAngle(up,Math.atan2(s.dx,s.dz)),new T.Vector3(1,1,1));this.mesh.setMatrixAt(i,matrix);data.setXYZW(i,s.birth,s.beam,s.speed,0);});
  this.mesh.count=enabled?this.samples.length:0;this.mesh.visible=enabled;this.mesh.instanceMatrix.needsUpdate=true;data.needsUpdate=true;
 }
 snapshot(){return {parcels:this.count,budget:{low:48,medium:96,high:192,ultra:288}[this.quality],lifetimeSeconds:40,expansionMetersPerSecond:.36,geometryCrestMeters:.055,space:'world anchored; bounded 0.8 s emission; no fluid or collision simulation'};}
 dispose(){this.mesh.geometry.dispose();(this.mesh.material as T.Material).dispose();this.mesh.dispose();this.mesh.removeFromParent();}
}

