import * as T from 'three';
import {surfaceGlsl,type PhotoSurface} from './photo-surfaces';
import type {GsplatModifier} from '@sparkjsdev/spark';
import {ReconstructionRegion,regionGlsl,clippedRegionGlsl,nearestPath,gaussianOutlierWeight} from './reconstruction-region';

export function splatRegionModifier(spark:typeof import('@sparkjsdev/spark'),region:ReconstructionRegion,enabled:{value:number},surfaces?:{patches:PhotoSurface[];camera:{value:T.Vector3};rays:{value:T.Vector4[]}}):GsplatModifier {
 const f=region.config.filter;
 return new spark.dyno.Dyno({
  inTypes:{gsplat:spark.dyno.Gsplat},outTypes:{gsplat:spark.dyno.Gsplat},
  generate:({inputs,outputs})=>({globals:['uniform mat4 bounverseWorldToReference;','uniform float bounverseFilterEnabled;',clippedRegionGlsl(region),...(surfaces?['uniform vec3 photoSurfaceEye;',surfaceGlsl(surfaces.patches)]:[])],uniforms:{bounverseWorldToReference:{value:region.worldToReference},bounverseFilterEnabled:enabled,...(surfaces?{photoSurfaceEye:surfaces.camera,photoSurfaceRays:surfaces.rays}:{})},statements:[`
   ${outputs.gsplat}=${inputs.gsplat};
   {
    vec3 p=(bounverseWorldToReference*vec4(${inputs.gsplat}.center,1.0)).xyz;
    vec3 axes=${inputs.gsplat}.scales * length(bounverseWorldToReference[0].xyz);
    float hi=max(max(axes.x,axes.y),axes.z),lo=min(min(axes.x,axes.y),axes.z);
    float middle=axes.x+axes.y+axes.z-hi-lo;
    float w=bounverseRegionClip(p);${surfaces?'w*=photoSurfaceSupport(p,photoSurfaceEye);':''}
    if(bounverseFilterEnabled>0.5){w*=(1.0-smoothstep(${f.maxAxisStart.toFixed(6)},${f.maxAxisEnd.toFixed(6)},hi));
    if(hi>${f.needleAxisMinimum.toFixed(6)})w*=1.0-smoothstep(${f.needleRatioStart.toFixed(6)},${f.needleRatioEnd.toFixed(6)},hi/max(middle,0.000001));
    }
    ${outputs.gsplat}.rgba.a*=w;
    if(w<0.001)${outputs.gsplat}.flags &= ~1u;
   }
  `]})
 });
}

let effectSerial=0;
export class ReconstructionEffects {
 private namespace=`bounverse${++effectSerial}`;
 readonly previewBlend={value:0};
 readonly blend={value:0};readonly meshBlend={value:0};readonly groundEnabled={value:1};
 readonly groundTexture={value:new T.DataTexture(new Uint8Array(4),1,1)};
 groundCells=0;filterStats={total:0,clipped:0,outliers:0,retained:0};filterStatsEstimated=false;filterStatsSamples=0;
 private materials=new Map<T.Mesh,{original:T.Material|T.Material[];clones:T.Material[]}>();
 constructor(readonly region:ReconstructionRegion){this.groundTexture.value.needsUpdate=true;}
 /** Derive a conservative ground confidence mask from unmodified decoded Gaussians. */
 buildGroundMask(mesh:import('@sparkjsdev/spark').SplatMesh,rawToReference:T.Matrix4,includeGround=true,sampleDiagnostics=false){
  const c=this.region.config,b=c.bounds,step=c.ground.cellSize,w=Math.ceil((b.max[0]-b.min[0])/step),h=Math.ceil((b.max[2]-b.min[2])/step);
  const density=new Float32Array(includeGround?w*h:0),heights=new Float32Array(includeGround?w*h:0),points=new T.Vector3(),axes=new T.Vector3(),normal=new T.Vector3();
  const rotation=new T.Quaternion(),scale=new T.Vector3();rawToReference.decompose(new T.Vector3(),rotation,scale);
  this.filterStats={total:0,clipped:0,outliers:0,retained:0};
  const inspect=(_i:number,center:T.Vector3,sizes:T.Vector3,q:T.Quaternion,opacity:number)=>{
   this.filterStats.total++;points.copy(center).applyMatrix4(rawToReference);const clip=this.region.clipWeight(points);if(clip<.001){this.filterStats.clipped++;return;}
   axes.copy(sizes).multiplyScalar(scale.x);if(gaussianOutlierWeight(axes,c.filter)<.01){this.filterStats.outliers++;return;}this.filterStats.retained++;
   if(!includeGround||!c.ground.enabled||opacity<.08||Math.max(axes.x,axes.y,axes.z)>.6)return;
   const path=nearestPath(points,c.validViews.path);if(path.distance>c.ground.pathRadius||Math.abs(points.y-(path.height-c.ground.cameraHeight))>c.ground.heightTolerance)return;
   // Ground surfels: the thin axis must point approximately up, not into a wall.
   const minimum=Math.min(sizes.x,sizes.y,sizes.z);normal.set(Number(minimum===sizes.x),Number(minimum===sizes.y),Number(minimum===sizes.z)).applyQuaternion(q).applyQuaternion(rotation);if(Math.abs(normal.y)<.65)return;
   const ix=Math.floor((points.x-b.min[0])/step),iz=Math.floor((points.z-b.min[2])/step);
   if(ix<0||iz<0||ix>=w||iz>=h)return;const index=iz*w+ix;density[index]+=opacity;heights[index]+=points.y*opacity;
  };
  this.filterStatsEstimated=sampleDiagnostics&&!includeGround&&!!mesh.packedSplats;this.filterStatsSamples=0;
  if(this.filterStatsEstimated){const packed=mesh.packedSplats!,stride=Math.max(1,Math.floor(packed.numSplats/10000));for(let i=0;i<packed.numSplats;i+=stride){const s=packed.getSplat(i);inspect(i,s.center,s.scales,s.quaternion,s.opacity);this.filterStatsSamples++;}const count=this.filterStats.total;for(const key of ['clipped','outliers','retained'] as const)this.filterStats[key]=Math.round(this.filterStats[key]*packed.numSplats/count);this.filterStats.total=packed.numSplats;}
  else mesh.forEachSplat(inspect);
  if(!includeGround){this.groundCells=0;return;}
  const bytes=new Uint8Array(w*h*4);this.groundCells=0;
  for(let z=0;z<h;z++)for(let x=0;x<w;x++){
   const i=z*w+x;if(density[i]<1.2)continue;const groundY=heights[i]/density[i];
   bytes[i*4]=Math.round(Math.min(1,density[i]/4)*255);bytes[i*4+1]=Math.round(T.MathUtils.clamp((groundY-b.min[1])/(b.max[1]-b.min[1]),0,1)*255);bytes[i*4+3]=255;this.groundCells++;
  }
  const texture=new T.DataTexture(bytes,w,h);texture.minFilter=T.LinearFilter;texture.magFilter=T.LinearFilter;texture.needsUpdate=true;this.groundTexture.value.dispose();this.groundTexture.value=texture;
 }
 readonly architectureHybrid={value:0};
 private attach(mesh:T.Mesh,kind:'ground'|'core'|'comparison'|'architecture'|'previewProp'){
  if(this.materials.has(mesh))return;
  const original=mesh.material;const clones=(Array.isArray(original)?original:[original]).map(material=>{
   const clone=material.clone();const previous=material.onBeforeCompile.bind(clone),key=material.customProgramCacheKey();
   clone.onBeforeCompile=(shader,renderer)=>{
    previous(shader,renderer);const ns=(s:string)=>s.replace(/bounverse/g,this.namespace);const uniforms={bounversePreviewBlend:this.previewBlend,bounverseArchitectureHybrid:this.architectureHybrid,bounverseBlend:this.blend,bounverseMeshBlend:this.meshBlend,bounverseGroundEnabled:this.groundEnabled,bounverseGroundMask:this.groundTexture,bounverseWorldToReference:{value:this.region.worldToReference}};for(const [k,v]of Object.entries(uniforms))shader.uniforms[ns(k)]=v;
    shader.vertexShader=ns('varying vec3 bounverseReferencePosition;\nuniform mat4 bounverseWorldToReference;\n')+shader.vertexShader;
    shader.vertexShader=shader.vertexShader.replace('#include <worldpos_vertex>',ns(`#include <worldpos_vertex>\nvec4 bounverseLocal=vec4(${kind==='previewProp'&&mesh.userData.photographicVegetation?'vec3(0.0)':'transformed'},1.0);\n#ifdef USE_INSTANCING\nbounverseLocal=instanceMatrix*bounverseLocal;\n#endif\nbounverseReferencePosition=(bounverseWorldToReference*${mesh.userData.photographicImpostor&&kind!=='previewProp'?'vec4(envBillboard,1.0)':'modelMatrix*bounverseLocal'}).xyz;`));
    const b=this.region.config.bounds;
    shader.fragmentShader=ns(`uniform float bounversePreviewBlend;uniform float bounverseArchitectureHybrid;uniform float bounverseBlend;uniform float bounverseMeshBlend;uniform float bounverseGroundEnabled;uniform sampler2D bounverseGroundMask;varying vec3 bounverseReferencePosition;
    ${kind==='comparison'||kind==='architecture'||kind==='previewProp'?regionGlsl(kind==='architecture'&&this.region.coverage?{...this.region.config,clippingVolumes:this.region.coverage}:this.region.config):''}
    float bounverseNoise(vec2 p){return fract(52.9829189*fract(dot(p,vec2(0.06711056,0.00583715))));}\n`)+shader.fragmentShader;
    const mask=kind==='previewProp'?'(bounversePreviewBlend*bounverseRegionClip(bounverseReferencePosition))':kind==='comparison'?'(1.0-bounverseMeshBlend*bounverseRegionClip(bounverseReferencePosition))':kind==='architecture'?'(bounverseBlend*mix(1.0,bounverseRegionClip(bounverseReferencePosition),bounverseArchitectureHybrid))':kind==='core'?'bounverseBlend':`(smoothstep(0.45,0.98,bounverseBlend)*bounverseGroundEnabled * ((all(greaterThanEqual(uvMask,vec2(0.0)))&&all(lessThanEqual(uvMask,vec2(1.0)))&&abs(bounverseReferencePosition.y-groundY)<0.85)?maskSample.r:0.0))`;
    const setup=kind==='ground'?`vec2 uvMask=(bounverseReferencePosition.xz-vec2(${b.min[0].toFixed(6)},${b.min[2].toFixed(6)}))/vec2(${(b.max[0]-b.min[0]).toFixed(6)},${(b.max[2]-b.min[2]).toFixed(6)});vec4 maskSample=texture2D(bounverseGroundMask,uvMask);float groundY=mix(${b.min[1].toFixed(6)},${b.max[1].toFixed(6)},maskSample.g);`:'';
    const discard=`${setup}\nif(${mask}>bounverseNoise(gl_FragCoord.xy))discard;`;
    // Outside the active passage, do not pay for a terrain texture lookup.
    shader.fragmentShader=shader.fragmentShader.replace('#include <clipping_planes_fragment>',ns(`#include <clipping_planes_fragment>\n${kind==='ground'?`if(bounverseBlend>0.45&&bounverseGroundEnabled>0.5){${discard}}`:kind==='previewProp'?`if(bounversePreviewBlend>0.001){${discard}}`:discard}`));
   };
   clone.customProgramCacheKey=()=>`${key}:bounverse-${this.region.config.id}-${this.namespace}-${kind}-v2`;
   return clone;
  });
  mesh.material=Array.isArray(original)?clones:clones[0];this.materials.set(mesh,{original,clones});
 }
 registerPreviewProps(root:T.Object3D){const foliage=root.name==='environment-instanced-vegetation';root.traverse(o=>{if(o instanceof T.Mesh&&!o.userData.reconstructionGround&&!o.userData.photographicFallback&&o.name!=='sea'){if(foliage)o.userData.photographicVegetation=true;this.attach(o,'previewProp');}});}
 registerGround(root:T.Object3D){root.traverse(o=>{if(o instanceof T.Mesh&&o.userData.reconstructionGround)this.attach(o,'ground');});}
 registerProcedural(root:T.Object3D){root.traverse(o=>{if(o instanceof T.Mesh&&!o.userData.reconstructionGround&&o.name!=='sea')this.attach(o,'architecture');});}
 registerCore(mesh:T.Mesh){this.attach(mesh,'core');}
 registerArchitecture(mesh:T.Mesh){this.attach(mesh,'architecture');}
 registerComparison(mesh:T.Mesh){this.attach(mesh,'comparison');}
 releaseRoot(root:T.Object3D){root.traverse(o=>{if(!(o instanceof T.Mesh))return;const record=this.materials.get(o);if(record){o.material=record.original;record.clones.forEach(m=>m.dispose());this.materials.delete(o);}});}
 dispose(){for(const [mesh,record]of this.materials){mesh.material=record.original;record.clones.forEach(m=>m.dispose());}this.materials.clear();this.groundTexture.value.dispose();}
}
