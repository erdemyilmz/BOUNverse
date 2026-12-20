import * as T from 'three';
type Level='lod0'|'lod1';
export type LodTransition={from:Level;to:Level;start:number};
/** Keep a resident silhouette until the requested replacement exists. */
export function transitionLod(current:Level|undefined,wanted:Level,ready:Partial<Record<Level,unknown>>,time:number,transition?:LodTransition){
 if(!current||!ready[current])current=ready[wanted]?wanted:ready.lod0?'lod0':ready.lod1?'lod1':wanted;
 if(transition&&time-transition.start>=.8){current=transition.to;transition=undefined;}
 if(!transition&&wanted!==current&&ready[wanted])transition={from:current,to:wanted,start:time};
 return {current,transition};
}
export function patchLod24(material:T.Material,time:{value:number},observer:{value:T.Vector3},shadowRange:{value:number},shadow=false){
 if(material.userData.lod24)return;material.userData.lod24=true;const before=material.onBeforeCompile.bind(material),key=material.customProgramCacheKey();
 material.onBeforeCompile=(s,r)=>{before(s,r);Object.assign(s.uniforms,{lodClock24:time,lodObserver24:observer,lodShadow24:shadowRange});
  s.vertexShader='attribute vec2 instanceLod24;varying vec3 lodAnchor24;varying vec3 lodRoot24;varying vec2 lodTransition24;\n'+s.vertexShader;
  s.vertexShader=s.vertexShader.replace('#include <begin_vertex>',`#include <begin_vertex>
   mat4 lodM24=modelMatrix*instanceMatrix;lodAnchor24=(lodM24*vec4(position,1.)).xyz;lodRoot24=lodM24[3].xyz;lodTransition24=instanceLod24;`);
  s.fragmentShader='varying vec3 lodAnchor24,lodRoot24;varying vec2 lodTransition24;uniform float lodClock24,lodShadow24;uniform vec3 lodObserver24;\n'+s.fragmentShader;
  s.fragmentShader=s.fragmentShader.replace('#include <alphatest_fragment>',`#include <alphatest_fragment>
   float lodCoverage24=1.;
   if(lodTransition24.y!=0.){lodCoverage24=smoothstep(0.,.8,max(0.,lodClock24-lodTransition24.x));if(lodTransition24.y<0.)lodCoverage24=1.-lodCoverage24;}
   ${shadow?'lodCoverage24*=1.-smoothstep(max(0.,lodShadow24-6.),max(.01,lodShadow24),distance(lodRoot24,lodObserver24));':''}
   if(lodCoverage24<=0.)discard;
   if(lodCoverage24<1.){vec3 lodCell24=floor(lodAnchor24*43.);float lodNoise24=fract(sin(dot(lodCell24,vec3(12.9898,78.233,37.719)))*43758.5453);if(lodNoise24>=lodCoverage24)discard;}`);
 };material.customProgramCacheKey=()=>key+':stable-lod24-'+Number(shadow);material.needsUpdate=true;
}
