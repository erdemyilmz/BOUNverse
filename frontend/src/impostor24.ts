import * as T from 'three';
import {validateImpostor24,type Impostor24} from './publication24';
/** Albedo-atlas consumer only. No atlas is generated, and no unpublished asset is activated. */
export function createImpostor24(atlas:T.Texture,contract:Impostor24,observer:{value:T.Vector3},clock:{value:number}){
 validateImpostor24(contract);atlas.colorSpace=T.SRGBColorSpace;atlas.wrapS=atlas.wrapT=T.ClampToEdgeWrapping;
 const colour=new T.MeshStandardMaterial({map:atlas,alphaTest:.35,side:T.DoubleSide,roughness:1,metalness:0,envMapIntensity:.55});
 const depth=new T.MeshDepthMaterial({map:atlas,alphaTest:.35,side:T.DoubleSide,depthPacking:T.RGBADepthPacking});
 const distance=new T.MeshDistanceMaterial({map:atlas,alphaTest:.35,side:T.DoubleSide});
 const grid={value:new T.Vector2(contract.azimuthViews,contract.elevationViews)},size={value:new T.Vector2(...contract.sizeM)},pivot={value:new T.Vector2(...contract.pivot)};
 for(const material of [colour,depth,distance]){
  material.onBeforeCompile=s=>{
   Object.assign(s.uniforms,{impostorObserver24:observer,impostorClock24:clock,impostorGrid24:grid,impostorSize24:size,impostorPivot24:pivot});
   const header='uniform vec3 impostorObserver24;uniform float impostorClock24;uniform vec2 impostorGrid24,impostorSize24,impostorPivot24;varying vec2 atlasA24,atlasB24;varying float atlasBlend24;\n';
   s.vertexShader=header+s.vertexShader;
   s.vertexShader=s.vertexShader.replace('#include <beginnormal_vertex>',`#include <beginnormal_vertex>
    {mat4 m=modelMatrix*instanceMatrix;vec3 aim=normalize(impostorObserver24-m[3].xyz);objectNormal=transpose(mat3(m))*vec3(aim.x,0.,aim.z);}`);
   s.vertexShader=s.vertexShader.replace('#include <begin_vertex>',`#include <begin_vertex>
    mat4 impM24=modelMatrix*instanceMatrix;vec3 root=impM24[3].xyz,aim=normalize(impostorObserver24-root),right=normalize(vec3(aim.z,0.,-aim.x));
    vec2 sz=impostorSize24*vec2(length(impM24[0].xyz),length(impM24[1].xyz));
    float turn=atan(aim.x,aim.z)-atan(impM24[2].x,impM24[2].z);float frame=mod(turn/6.2831853*impostorGrid24.x+impostorGrid24.x,impostorGrid24.x);
    float row=clamp(floor(max(0.,asin(aim.y))/1.5707963*impostorGrid24.y),0.,impostorGrid24.y-1.);
    atlasA24=(vec2(floor(frame),row)+mix(vec2(.003),vec2(.997),uv))/impostorGrid24;atlasB24=(vec2(mod(floor(frame)+1.,impostorGrid24.x),row)+mix(vec2(.003),vec2(.997),uv))/impostorGrid24;atlasBlend24=fract(frame);
    vec2 p=(uv-impostorPivot24)*sz;vec3 world=root+right*p.x+vec3(0.,p.y,0.);world+=right*.025*uv.y*uv.y*sin(impostorClock24*.8+dot(root.xz,vec2(.7,.4)));
    transformed=(inverse(impM24)*vec4(world,1.)).xyz;`);
   s.fragmentShader='varying vec2 atlasA24,atlasB24;varying float atlasBlend24;\n'+s.fragmentShader;
   s.fragmentShader=s.fragmentShader.replace('#include <map_fragment>',`vec4 atlasTexel24=mix(texture2D(map,atlasA24),texture2D(map,atlasB24),atlasBlend24);${contract.alpha==='premultiplied'?'atlasTexel24.rgb/=max(atlasTexel24.a,.001);':''}diffuseColor*=atlasTexel24;`);
  };material.customProgramCacheKey=()=> 'impostor24-albedo-'+contract.alpha;
 }
 return {colour,depth,distance,policy:'albedo atlas, adjacent azimuth interpolation; same root/wind/view transform in colour/depth/distance; far impostors do not cast near-field shadows'};
}
