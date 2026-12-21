import * as T from 'three';
import {rendering24} from './rendering24';
export type Air24={colour:{value:T.Color};sun:{value:T.Vector3};night:{value:number}};
export const airStrength24={value:1};
export const aerial24:Air24={colour:{value:new T.Color(0xc3d1d8)},sun:{value:new T.Vector3(.65,.74,.16)},night:{value:0}};
export function columnDensity(distance:number,h0:number,h1:number,height:number){
 const a=Math.max(0,h0)/height,b=Math.max(0,h1)/height,d=b-a;
 return distance*Math.exp(-a)*(Math.abs(d)<1e-5?1:-Math.expm1(-d)/d);
}
export const air24GLSL=/* glsl */`
uniform vec3 air24Colour,air24Sun;uniform float air24Night,airStrength24;
float air24Column(float d,float a,float b,float scaleH){
 a=max(0.,a)/scaleH;b=max(0.,b)/scaleH;float delta=b-a;
 return d*exp(-a)*(abs(delta)<.0001?1.:(1.-exp(-delta))/delta);
}
vec3 air24Apply(vec3 radiance,vec3 world){
 vec3 delta=world-cameraPosition;float d=length(delta),path=max(0.,d-140.);
 if(d<=140.||airStrength24<=0.)return radiance;
 float ray=air24Column(path,cameraPosition.y+101.118,world.y+101.118,8000.);
 float mie=air24Column(path,cameraPosition.y+101.118,world.y+101.118,650.);
 vec3 optical=vec3(.0000058,.0000135,.0000331)*ray+vec3(.000035)*mie;
 vec3 transmission=exp(-optical*airStrength24*smoothstep(140.,300.,d));
 float mu=dot(delta/max(d,.001),normalize(air24Sun));
 float phase=.94+.06*mu*mu+.10*pow(max(0.,mu),8.)*(1.-air24Night);
 return radiance*transmission+air24Colour*(1.-transmission)*phase;
}
`;
export function air24Uniforms(air:Air24){return {airStrength24,air24Colour:air.colour,air24Sun:air.sun,air24Night:air.night};}
/** Shared linear-light path integral; no duplicated uniform fog on these materials. */
export function patchAerial24(material:T.MeshStandardMaterial,air:Air24=aerial24){
 if(!rendering24||material.userData.aerial24)return;material.userData.aerial24=true;
 const before=material.onBeforeCompile.bind(material),key=material.customProgramCacheKey();
 material.onBeforeCompile=(s,r)=>{before(s,r);Object.assign(s.uniforms,air24Uniforms(air));
  s.vertexShader='varying vec3 aerialWorld24;\n'+s.vertexShader;
  s.vertexShader=s.vertexShader.replace('#include <worldpos_vertex>',`#include <worldpos_vertex>
   vec4 aerialPoint24=vec4(transformed,1.);
   #ifdef USE_INSTANCING
   aerialPoint24=instanceMatrix*aerialPoint24;
   #endif
   aerialWorld24=(modelMatrix*aerialPoint24).xyz;`);
  s.fragmentShader='varying vec3 aerialWorld24;\n'+air24GLSL+s.fragmentShader;
  s.fragmentShader=s.fragmentShader.replace('#include <opaque_fragment>','outgoingLight=air24Apply(outgoingLight,aerialWorld24);\n#include <opaque_fragment>').replace('#include <fog_fragment>','');
 };material.customProgramCacheKey=()=>key+':height-air24';material.needsUpdate=true;
}
