import * as T from 'three';

export interface WindSettings {enabled:boolean;direction:number;strength:number;gusts:number}
export interface WindProfile {schema?:string;layout?:string;heightM?:number;crownRadiusM?:number;trunkFrequencyHz?:number;branchFrequencyHz?:number;flutterFrequencyHz?:number;maxTrunkBendRad?:number;maxBranchBendRad?:number;maxBendRad?:number;flutterAmplitudeM?:number}
export const isFoliageMaterial=(material:T.Material)=>material.userData.livingTransmissionFactor!==undefined||(!/bark|wood|trunk|branch/i.test(material.name)&&/leaf|leav|foliage|grass|needle|veg18_atlas/i.test(material.name));
export const isTreeCategory=(category:string|undefined)=>category==='tree'||category?.startsWith('tree_')===true;
export const isVegetationCategory=(category:string|undefined)=>isTreeCategory(category)||['grass','shrub','hedge','weed','shrub_low','shrub_clipped','climber','ground_cover'].includes(category??'');
/** One travelling field in campus metres. No per-instance CPU animation. */
export class EnvironmentWind {
 lawn?:import('./photographic-lawn').PhotographicLawn;
 readonly time={value:0};readonly direction={value:new T.Vector2(.86,.51).normalize()};
 readonly strength={value:.65};readonly gusts={value:.65};readonly enabled={value:1};
 private heading=31;
 configure(settings:Partial<WindSettings>){
  if(settings.enabled!==undefined)this.enabled.value=Number(settings.enabled);
  if(Number.isFinite(settings.direction)){this.heading=settings.direction!;const angle=this.heading*Math.PI/180;this.direction.value.set(Math.cos(angle),Math.sin(angle));}
  if(Number.isFinite(settings.strength))this.strength.value=T.MathUtils.clamp(settings.strength!,0,2);
  if(Number.isFinite(settings.gusts))this.gusts.value=T.MathUtils.clamp(settings.gusts!,0,2);
 }
 update(dt:number){this.time.value+=Math.max(0,Math.min(dt,.1));}
 snapshot(){return {enabled:!!this.enabled.value,direction:this.heading,strength:this.strength.value,gusts:this.gusts.value,time:this.time.value,space:'campus world metres',passes:['colour','depth','distance'],cpuPerLeaf:false};}
}

export const windFieldGLSL=/* glsl */`
uniform float livingTime,livingStrength,livingGusts,livingEnabled;
uniform vec2 livingDirection;
float livingField(vec2 world){
 float travel=dot(world,livingDirection)*.115-livingTime*.63;
 float crossWind=dot(world,vec2(-livingDirection.y,livingDirection.x))*.071;
 float gust=pow(.5+.5*sin(travel+sin(crossWind)*.75),3.0);
 float weather=.82+.18*sin(livingTime*.047)+.08*sin(livingTime*.113);
 return livingEnabled*livingStrength*weather*(.43+livingGusts*gust);
}
`;

export type WindOptions={height:number;foliage:boolean;grass?:boolean;authored?:boolean;branchRig?:boolean;profile?:WindProfile};
const number=(value:number|undefined,fallback:number)=>Number.isFinite(value)?value!:fallback;
function rigSource(){return /* glsl */`
 uniform float livingModelHeight,livingTrunkBend,livingBranchBend,livingFlutter,livingTrunkHz,livingBranchHz,livingFlutterHz;
 attribute vec4 _wind;attribute vec4 _branch;
 vec3 livingRotate(vec3 v,vec3 axis,float a){return v*cos(a)+cross(axis,v)*sin(a)+axis*dot(axis,v)*(1.0-cos(a));}
 void livingRig(inout vec3 p,inout vec3 n,mat4 m){
  if(livingEnabled<.5||livingStrength<=0.0||_wind.x<=0.0)return;
  vec3 root=m[3].xyz;float phase=dot(root.xz,vec2(.71,.39));
  float clockTree=livingTime*(.97+.06*fract(sin(phase)*427.31));
  float twigPhase=dot(_branch.xyz,vec3(.87,.21,.53));float gust=min(livingField(root.xz),2.0);
  vec3 axisWorld=vec3(livingDirection.y,0.0,-livingDirection.x);
  vec3 axis=normalize(vec3(dot(axisWorld,m[0].xyz)/max(.00001,dot(m[0].xyz,m[0].xyz)),dot(axisWorld,m[1].xyz)/max(.00001,dot(m[1].xyz,m[1].xyz)),dot(axisWorld,m[2].xyz)/max(.00001,dot(m[2].xyz,m[2].xyz))));
  float h=clamp(p.y/livingModelHeight,0.0,1.0);float anchor=smoothstep(.001,.035,h);
  float trunk=pow(h,1.5)*livingTrunkBend*gust*(.55+.45*sin(clockTree*livingTrunkHz+phase))*anchor;
  float branch=_wind.w*livingBranchBend*(1.0-clamp(_branch.w,0.0,1.0))*gust*sin(clockTree*livingBranchHz+_wind.y*6.283185+phase)*anchor;
  vec3 pivot=livingRotate(_branch.xyz,axis,trunk);p=livingRotate(p,axis,trunk);n=livingRotate(n,axis,trunk);
  p=pivot+livingRotate(p-pivot,axis,branch);n=livingRotate(n,axis,branch);
  p+=normalize(n)*_wind.z*livingFlutter*gust*sin(clockTree*livingFlutterHz+twigPhase+_wind.y*6.283185+phase)*anchor;
  n=normalize(n);
 }
 `;}
/** The exact same displacement source is compiled into all three passes. */
export function patchWind(material:T.Material,wind:EnvironmentWind,options:WindOptions){
 const before=material.onBeforeCompile.bind(material),key=material.customProgramCacheKey();
 material.onBeforeCompile=(shader,renderer)=>{
  before(shader,renderer);const p=options.profile??{};Object.assign(shader.uniforms,{livingTime:wind.time,livingDirection:wind.direction,livingStrength:wind.strength,livingGusts:wind.gusts,livingEnabled:wind.enabled,livingModelHeight:{value:Math.max(.01,options.height)},livingTrunkBend:{value:options.grass?0:number(p.maxTrunkBendRad,.025)},livingBranchBend:{value:number(p.maxBranchBendRad,p.maxBendRad??.12)},livingFlutter:{value:number(p.flutterAmplitudeM,options.grass?.04:.035)},livingTrunkHz:{value:number(p.trunkFrequencyHz,.18)*Math.PI*2},livingBranchHz:{value:number(p.branchFrequencyHz,.6)*Math.PI*2},livingFlutterHz:{value:number(p.flutterFrequencyHz,3)*Math.PI*2}});
  if(options.branchRig){shader.vertexShader=windFieldGLSL+rigSource()+shader.vertexShader;const matrix=`mat4 livingM=modelMatrix;\n#ifdef USE_INSTANCING\nlivingM=modelMatrix*instanceMatrix;\n#endif\n`;
   shader.vertexShader=shader.vertexShader.replace('#include <beginnormal_vertex>',`#include <beginnormal_vertex>\n{${matrix}vec3 livingP=position;livingRig(livingP,objectNormal,livingM);}`);
   shader.vertexShader=shader.vertexShader.replace('#include <begin_vertex>',`#include <begin_vertex>\n{${matrix}vec3 livingN=normal;livingRig(transformed,livingN,livingM);}`);
   return;
  }
  shader.vertexShader=windFieldGLSL+'uniform float livingModelHeight;\n'+(options.authored?'attribute vec2 _wind;\n':'')+shader.vertexShader;
  shader.vertexShader=shader.vertexShader.replace('#include <begin_vertex>',`#include <begin_vertex>
   mat4 livingMatrix=modelMatrix;
   #ifdef USE_INSTANCING
    livingMatrix=modelMatrix*instanceMatrix;
   #endif
   vec3 livingRoot=livingMatrix[3].xyz;
   float livingH=clamp(position.y/livingModelHeight,0.0,1.0);
   float livingAnchor=smoothstep(.015,.18,livingH);
   float livingWeight=${options.authored?'clamp(_wind.x,0.0,1.0)':'livingH*livingH'}*livingAnchor;
   float livingPhase=${options.authored?'_wind.y*6.283185+dot(livingRoot.xz,vec2(.71,.39))':'dot(livingRoot.xz,vec2(.71,.39))'};
   float livingGust=livingField(livingRoot.xz);
   float livingHeight=livingModelHeight*length(livingMatrix[1].xyz);
   float livingStiffness=.86+.14*sin(dot(livingRoot.xz,vec2(.19,.37)));
   float livingSway=(.72+.2*sin(livingTime*.77+livingPhase)) * livingStiffness * livingWeight * livingHeight * ${options.grass?'.12':options.foliage?'.016':'.007'};
   vec2 livingOffset=livingDirection*livingGust*livingSway;
   livingOffset+=vec2(-livingDirection.y,livingDirection.x)*sin(livingTime*1.67+livingPhase+livingH*2.0)*livingGust*livingWeight*livingHeight*${options.grass?'.025':'.003'};
   ${options.foliage?`livingOffset+=vec2(sin(livingTime*5.1+livingPhase+position.x*2.7),cos(livingTime*4.3+livingPhase+position.z*2.3))*livingGust*livingWeight*min(livingHeight,2.0)*${options.grass?'.012':'.007'};`:''}
   vec3 livingWorldOffset=vec3(livingOffset.x,0.0,livingOffset.y);
   transformed+=vec3(dot(livingWorldOffset,livingMatrix[0].xyz)/max(.00001,dot(livingMatrix[0].xyz,livingMatrix[0].xyz)),dot(livingWorldOffset,livingMatrix[1].xyz)/max(.00001,dot(livingMatrix[1].xyz,livingMatrix[1].xyz)),dot(livingWorldOffset,livingMatrix[2].xyz)/max(.00001,dot(livingMatrix[2].xyz,livingMatrix[2].xyz)));
  `);
 };
 material.customProgramCacheKey=()=>key+':living-wind-v3:'+(options.branchRig?'native-rig':JSON.stringify({authored:!!options.authored,foliage:!!options.foliage,grass:!!options.grass}));material.userData.livingWind=true;
}

/** Thin diffuse transmission is evaluated per already-shadowed light, not emissive fill. */
export function foliageLighting(material:T.MeshStandardMaterial,transmission=.17){
 material.side=T.DoubleSide;material.transparent=false;material.alphaToCoverage=material.alphaTest>0;material.metalness=0;material.roughness=Math.max(.78,material.roughness);material.envMapIntensity=.75;
 if(material.normalMap)material.normalScale.multiplyScalar(.68);
 const sourceFactor=material.userData.livingTransmissionFactor as number|undefined,texture=material.userData.livingTransmissionMap as T.Texture|undefined,colour=material.userData.livingTransmissionColor??[1,1,1],native=sourceFactor!==undefined;
 // Published atlases contain near-opaque A values; use an explicit conservative preview calibration.
 if(native)transmission=T.MathUtils.clamp(sourceFactor,0,1)*T.MathUtils.clamp(material.userData.livingTransmissionScale??.35,0,1);
 const before=material.onBeforeCompile.bind(material),key=material.customProgramCacheKey();
 material.onBeforeCompile=(shader,renderer)=>{before(shader,renderer);// Center the MSAA ramp around the cutout. Preserve the authored cutoff without MSAA.
 // Model space keeps illumination attached to each crown across camera turns.
 if(material.userData.canopyBounds){
  shader.uniforms.crownSize={value:new T.Vector2().fromArray(material.userData.canopyBounds)};
  shader.vertexShader='uniform vec2 crownSize; varying vec2 crownLight;\n'+shader.vertexShader.replace('#include <uv_vertex>',`#include <uv_vertex>
   vec2 crownRoot=modelMatrix[3].xz;
   #ifdef USE_INSTANCING
    crownRoot=instanceMatrix[3].xz;
   #endif
   float radial=length(position.xz)/max(.01,crownSize.y);
   float top=position.y/max(.01,crownSize.x);
   crownLight.x=(1.-smoothstep(.12,.87,radial))*(1.-smoothstep(.54,.96,top));
   crownLight.y=.965+.07*fract(sin(dot(crownRoot,vec2(.71,.39)))*427.31);
  `);
  shader.fragmentShader='varying vec2 crownLight;\n'+shader.fragmentShader
   .replace('#include <color_fragment>','#include <color_fragment>\ndiffuseColor.rgb*=crownLight.y;')
   .replace('#include <lights_fragment_end>','#include <lights_fragment_end>\nreflectedLight.indirectDiffuse*=1.-.095*crownLight.x;');
 }
 shader.fragmentShader=shader.fragmentShader.replace('#include <alphatest_fragment>',T.ShaderChunk.alphatest_fragment.replace('alphaTest, alphaTest + fwidth( diffuseColor.a )','alphaTest - max(.025,.65*fwidth(diffuseColor.a)), alphaTest + max(.025,.65*fwidth(diffuseColor.a))'));
 if(material.userData.canopyBounds)shader.fragmentShader=shader.fragmentShader.replaceAll('max(.025,.65*fwidth(diffuseColor.a))','clamp(.78*fwidth(diffuseColor.a),.035,.38)');
 if(material.userData.calibratedLeaf)shader.fragmentShader=shader.fragmentShader.replace('#include <lights_physical_fragment>','#include <lights_physical_fragment>\nmaterial.specularColor*=.30; material.roughness=max(material.roughness,.78);');
 shader.uniforms.livingLeafGain={value:transmission};shader.fragmentShader='uniform float livingLeafGain;\n'+shader.fragmentShader;if(texture){texture.updateMatrix();shader.uniforms.livingLeafMap={value:texture};shader.uniforms.livingLeafMatrix={value:texture.matrix};shader.vertexShader='uniform mat3 livingLeafMatrix;varying vec2 livingLeafUv;\n'+shader.vertexShader;shader.vertexShader=shader.vertexShader.replace('#include <uv_vertex>','#include <uv_vertex>\nlivingLeafUv=(livingLeafMatrix*vec3(uv,1.0)).xy;');shader.fragmentShader='uniform sampler2D livingLeafMap;varying vec2 livingLeafUv;\n'+shader.fragmentShader;}shader.fragmentShader=shader.fragmentShader.replace('#include <lights_physical_pars_fragment>',`#include <lights_physical_pars_fragment>
 void RE_Direct_Living(const in IncidentLight directLight,const in vec3 geometryPosition,const in vec3 geometryNormal,const in vec3 geometryViewDir,const in vec3 geometryClearcoatNormal,const in PhysicalMaterial material,inout ReflectedLight reflectedLight){
  vec3 livingPrevious=reflectedLight.directDiffuse;
  RE_Direct_Physical(directLight,geometryPosition,geometryNormal,geometryViewDir,geometryClearcoatNormal,material,reflectedLight);
  float livingTransmission=livingLeafGain${texture?'*texture2D(livingLeafMap,livingLeafUv).'+(material.userData.livingTransmissionChannel??'a'):''};
  ${native?`reflectedLight.directDiffuse=livingPrevious+(reflectedLight.directDiffuse-livingPrevious)*(1.0-livingTransmission);
  vec3 livingColour=mix(vec3(1.),sqrt(max(material.diffuseColor,vec3(0.))),.55)*vec3(${colour.map((n:number)=>Number(n).toFixed(6)).join(',')});
  #if defined(USE_COLOR) || defined(USE_COLOR_ALPHA)
   livingColour*=vColor.rgb;
  #endif
  reflectedLight.directDiffuse+=directLight.color*mix(.94,1.06,smoothstep(.1,1.,dot(geometryViewDir,-directLight.direction)))*livingColour*livingTransmission*max(0.0,-dot(geometryNormal,directLight.direction))*RECIPROCAL_PI;`:`
  float leafBack=pow(clamp(dot(geometryViewDir,-directLight.direction)*.5+.5,0.0,1.0),3.0);
  float leafEdge=.35+.65*(1.0-abs(dot(geometryNormal,directLight.direction)));
  reflectedLight.directDiffuse+=directLight.color*material.diffuseColor*livingTransmission*leafBack*leafEdge*RECIPROCAL_PI;`}
 }
 #undef RE_Direct
 #define RE_Direct RE_Direct_Living
 `);};material.customProgramCacheKey=()=>key+':thin-leaf-v5-'+Number(!!material.userData.canopyBounds)+'-'+Number(!!material.userData.calibratedLeaf)+'-'+Number(native)+'-'+Number(!!texture)+'-'+JSON.stringify(colour)+'-'+(material.userData.livingTransmissionChannel??'a');material.userData.livingTransmission=transmission;
}

export function animatedShadows(mesh:T.Mesh,wind:EnvironmentWind,options:WindOptions){
 // GLB parts have one material per primitive; custom shadow maps retain the exact alpha cutout.
 const source=(Array.isArray(mesh.material)?mesh.material[0]:mesh.material) as T.MeshStandardMaterial;
 const depth=new T.MeshDepthMaterial({depthPacking:T.RGBADepthPacking,map:source.map,alphaMap:source.alphaMap,alphaTest:source.alphaTest,side:source.side});
 const distance=new T.MeshDistanceMaterial({map:source.map,alphaMap:source.alphaMap,alphaTest:source.alphaTest,side:source.side});
 patchWind(depth,wind,options);patchWind(distance,wind,options);mesh.customDepthMaterial=depth;mesh.customDistanceMaterial=distance;
 mesh.addEventListener('removed',()=>{depth.dispose();distance.dispose();});
}
