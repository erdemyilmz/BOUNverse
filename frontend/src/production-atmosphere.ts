import {Environment24} from './environment24';
import {rendering24} from './rendering24';
import {patchAerial24} from './aerial24';
import {Distant23} from './distant23';
import {Maritime23} from './maritime23';
import {BosphorusWater} from './bosphorus-water';
import {publicSite} from './site';
import {siteFetch} from './site';
import {loadStrait,releaseStrait} from './strait22';
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import type {Quality} from './environment-lighting';
import {EnvironmentWind,windFieldGLSL} from './environment-wind';

/** Low-altitude aerial perspective only on the approximate distant context. */
export function distantAir(material:T.MeshStandardMaterial,air?:{night:{value:number};colour:{value:T.Color};sun:{value:T.Vector3}}){
 if(rendering24&&air){if(material.userData.distantAir24)return;material.userData.distantAir24=true;patchAerial24(material,air);if(material.userData.contextKind==='structure'){const before=material.onBeforeCompile.bind(material),key=material.customProgramCacheKey();material.onBeforeCompile=(s,r)=>{before(s,r);s.fragmentShader=s.fragmentShader.replace('outgoingLight=air24Apply',`vec2 cell24=floor(vec2(aerialWorld24.x*.27,(aerialWorld24.y+101.118)*.3));float lamp24=step(.95,fract(sin(dot(cell24,vec2(12.9898,78.233)))*43758.5453));vec3 face24=normalize(cross(dFdx(aerialWorld24),dFdy(aerialWorld24)));outgoingLight+=vec3(.12,.075,.035)*lamp24*air24Night*(1.-smoothstep(.1,.3,abs(face24.y)));outgoingLight=air24Apply`);};material.customProgramCacheKey=()=>key+':fallback-window24';}return;}
 if(material.userData.livingAir)return;material.userData.livingAir=true;
 const before=material.onBeforeCompile.bind(material),key=material.customProgramCacheKey();
 material.onBeforeCompile=(s,r)=>{before(s,r);if(air)Object.assign(s.uniforms,{air23Night:air.night,air23Colour:air.colour,air23Sun:air.sun});s.vertexShader='varying vec3 livingAirWorld;\n'+s.vertexShader;s.vertexShader=s.vertexShader.replace('#include <worldpos_vertex>',`#include <worldpos_vertex>
 vec4 livingAirVertex=vec4(transformed,1.0);
 #ifdef USE_INSTANCING
 livingAirVertex=instanceMatrix*livingAirVertex;
 #endif
 livingAirWorld=(modelMatrix*livingAirVertex).xyz;`);
 s.fragmentShader='varying vec3 livingAirWorld;'+(air?'uniform float air23Night;uniform vec3 air23Colour,air23Sun;':'')+'\n'+s.fragmentShader;if(air){s.fragmentShader=s.fragmentShader.replace('#include <opaque_fragment>',`vec3 airDelta=livingAirWorld-cameraPosition;float airM=length(airDelta);float lowAir=exp(-max(livingAirWorld.y+101.118,0.)/650.);vec3 extinction=vec3(.00009,.00012,.000165)*mix(.55,1.,lowAir);vec3 transmission=max(vec3(.24),exp(-extinction*max(0.,airM-250.)));outgoingLight=outgoingLight*transmission+air23Colour*(1.-transmission);\n#include <opaque_fragment>`).replace('#include <fog_fragment>','');if(material.userData.contextKind==='structure')s.fragmentShader=s.fragmentShader.replace('vec3 airDelta=',`vec3 faceN=normalize(cross(dFdx(livingAirWorld),dFdy(livingAirWorld)));float faceUp=1.-smoothstep(.12,.32,abs(faceN.y));float windowU=mix(livingAirWorld.x,livingAirWorld.z,step(.7,abs(faceN.x)))*.27;float windowV=(livingAirWorld.y+101.118)*.30;vec2 cell=floor(vec2(windowU,windowV)),f=fract(vec2(windowU,windowV));float lit=step(.93,fract(sin(dot(cell,vec2(12.9898,78.233)))*43758.5453));float aa=min(.2,fwidth(windowU)+fwidth(windowV));float pane=smoothstep(.18-aa,.18+aa,f.x)*(1.-smoothstep(.64-aa,.64+aa,f.x))*smoothstep(.22-aa,.22+aa,f.y)*(1.-smoothstep(.62-aa,.62+aa,f.y));outgoingLight+=vec3(.32,.20,.095)*pane*lit*faceUp*air23Night;\nvec3 airDelta=`);return;}
 s.fragmentShader=s.fragmentShader.replace('#include <fog_fragment>',`
 #ifdef USE_FOG
  float airDistance=distance(cameraPosition,livingAirWorld);
  float airHeight=exp(-max(livingAirWorld.y+60.0,0.0)/420.0);
  float airAmount=(1.0-exp(-airDistance*.00019*(.4+.6*airHeight)))*smoothstep(250.0,900.0,airDistance);
  gl_FragColor.rgb=mix(gl_FragColor.rgb,fogColor,clamp(airAmount,0.0,.75));
 #endif
 `);};material.customProgramCacheKey=()=>key+':distant-air-v23-'+Number(!!air)+'-'+(material.userData.contextKind??'surface');material.needsUpdate=true;
}
/** Georeferenced visual context; inferred heights/roofs are deliberately not a digital twin. */
export class ProductionAtmosphere {
 readonly group=new T.Group();private enabled=false;private active=true;private started=false;private ready=false;private adapted=new Set<T.Object3D>();private textures:T.Texture[]=[];private quality:Quality='medium';private time={value:0};private micro={value:1};private error='';
 private controller=new AbortController();
 private strait?:Awaited<ReturnType<typeof loadStrait>>;
 private upgrading=false;
 private contextError='';private scenery23?:Distant23;
 get surface(){return this.water;}
 get geographic(){return !!this.strait;}
 async upgrade(renderer:T.WebGLRenderer,seaY:number,publication:string,changed:()=>void){
  if(this.upgrading||!this.enabled||!this.ready||!this.active)return;
  this.upgrading=true;
  try{
   const next=await loadStrait(this.water,renderer,this.controller.signal,seaY,publication);
   if(!this.active){releaseStrait(next.group,this.water);next.mask.dispose();return;}
   next.group.traverse(o=>{
    if(o instanceof T.Mesh&&o.material!==this.water&&o.material instanceof T.MeshStandardMaterial)distantAir(o.material,this.optics?this.air:undefined);
   });
   await this.optics?.warmContext(next.group);
   if(!this.active){releaseStrait(next.group,this.water);next.mask.dispose();return;}
   this.strait=next;this.optics?.setContext(next.group,seaY);
   this.coastMap.value.dispose();this.coastMap.value=next.mask;
   this.bounds.value.set(-16384,-16384,32768,32768);
   for(const o of this.group.children)o.visible=false;
   this.group.add(next.group);if(this.traffic){this.traffic.group.visible=true;const sea=next.group.children.find(o=>o instanceof T.Mesh&&o.material===this.water) as T.Mesh|undefined;if(sea)void this.traffic.initialize(sea);}changed();
   if(!publicSite&&!new URLSearchParams(location.search).has('legacyEnvironment23')&&!new URLSearchParams(location.search).has('legacyScenery23')&&this.viewCamera){
    const stage=this.scenery23=new Distant23(renderer,(this.viewScene!),this.viewCamera,this.quality,m=>distantAir(m,this.air));
    const valid=await stage.load(publication);if(!this.active){stage.dispose();return;}
    if(valid){await this.optics?.warmContext(stage.group);if(!this.active){stage.dispose();return;}
     // The pack's first three landmarks are the same published bridges, in source order.
     for(const o of next.group.children)if(o.name.startsWith('context-')||[0,1,2].includes(o.userData.contextLandmark))o.visible=false;
     next.group.add(stage.group);stage.commit();this.optics?.setContext(next.group,seaY);changed();if(rendering24&&!new URLSearchParams(location.search).has('legacyAssets24')){const extra=this.environment24=new Environment24(renderer,this.viewScene!,this.viewCamera!,this.wind,this.quality,next.group,stage,changed,this.protectedRect24);this.group.add(extra.group);void extra.initialize(publication).catch(e=>{this.contextError='24A: '+String(e);changed();});}
    }else stage.dispose();
   }
  }catch(e){this.contextError=String(e);}
 }
 private coast=new T.DataTexture(new Uint8Array([0]),1,1,T.RedFormat);
 private coastMap={value:this.coast};
 private bounds={value:new T.Vector4(0,0,1,1)};
 private environment24?:Environment24;get props24(){return this.environment24?.props.ready?this.environment24.props:undefined;}private night={value:0};private optics?:BosphorusWater;private traffic?:Maritime23;private viewCamera?:T.Camera;private viewScene?:T.Scene;private air={night:{value:0},colour:{value:new T.Color(0xc3d1d8)},sun:{value:new T.Vector3(.65,.74,.16)}};
 setView(renderer:T.WebGLRenderer,scene:T.Scene,camera:T.Camera){this.viewScene=scene;this.viewCamera=camera;this.optics?.setView(renderer,scene,camera);}
 setAir(sun:T.Vector3,colour:T.Color,night:number){this.air.sun.value.copy(sun);this.air.colour.value.copy(colour);this.air.night.value=night;if(this.optics){this.optics.tint.value.copy(colour);this.optics.sun.value.copy(sun);}}
 setReflections(value:boolean){this.optics?.setReflection(value);}
 // Build a low-frequency shallows mask from the existing DSM in campus metres.
 // Only a regular height field supplies depth. Unknown terrain keeps deep water.
 private shore(g:T.BufferGeometry){
  const p=g.attributes.position,n=Math.sqrt(p.count);
  if(!Number.isInteger(n)||n<2||n>1024)return;
  g.computeBoundingBox();const b=g.boundingBox!,w=b.max.x-b.min.x,h=b.max.z-b.min.z;
  if(!(w>0&&h>0))return;
  const sea=this.background.getObjectByName('nextgen-sea-level-visual-only');
  if(!sea)return;
  const pixels=new Uint8Array(p.count),seen=new Set<number>();
  for(let i=0;i<p.count;i++){
   const x=Math.round((p.getX(i)-b.min.x)/w*(n-1)),z=Math.round((p.getZ(i)-b.min.z)/h*(n-1));
   const at=z*n+x;
   if(seen.has(at))return;
   seen.add(at);pixels[at]=Math.round(255*T.MathUtils.smoothstep(p.getY(i)-sea.position.y,-14,2));
  }
  this.bounds.value.set(b.min.x,b.min.z,w,h);
  this.coastMap.value.dispose();
  const map=new T.DataTexture(pixels,n,n,T.RedFormat);map.magFilter=map.minFilter=T.LinearFilter;map.needsUpdate=true;this.coastMap.value=map;
 }
 private water=new T.MeshPhysicalMaterial({color:0x214e55,metalness:0,roughness:.29,ior:1.333,specularIntensity:1,envMapIntensity:.94});
 constructor(private background:T.Object3D,private wind=new EnvironmentWind(),origin?:{lat:number;lon:number;elevation:number},private protectedRect24?:T.Vector4){this.coast.needsUpdate=true;this.group.name='production-mapped-opposite-shore';this.group.visible=false;this.water.onBeforeCompile=shader=>{shader.uniforms.shoreMask=this.coastMap;shader.uniforms.shoreBounds=this.bounds;shader.uniforms.shoreNight=this.night;shader.uniforms.shoreTime=this.time;shader.uniforms.shoreMicro=this.micro;Object.assign(shader.uniforms,{livingTime:this.wind.time,livingDirection:this.wind.direction,livingStrength:this.wind.strength,livingGusts:this.wind.gusts,livingEnabled:this.wind.enabled});shader.vertexShader='varying vec3 shoreWorld;\n'+shader.vertexShader;shader.vertexShader=shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\nshoreWorld=(modelMatrix*vec4(transformed,1.0)).xyz;');shader.fragmentShader=windFieldGLSL+'varying vec3 shoreWorld;uniform float shoreTime;uniform float shoreMicro;uniform float shoreNight;uniform vec4 shoreBounds;uniform sampler2D shoreMask;\n'+shader.fragmentShader;shader.fragmentShader=shader.fragmentShader.replace('#include <normal_fragment_maps>',`#include <normal_fragment_maps>
 float shoreFootprint=max(length(dFdx(shoreWorld.xz)),length(dFdy(shoreWorld.xz)));
 float rangeM=distance(cameraPosition,shoreWorld);
 vec2 coastUv=(shoreWorld.xz-shoreBounds.xy)/shoreBounds.zw;
 float shallows=texture2D(shoreMask,coastUv).r*(1.-smoothstep(.47,.5,max(abs(coastUv.x-.5),abs(coastUv.y-.5))));
 float detail=(1.-smoothstep(.15,2.4,shoreFootprint))*(1.-smoothstep(130.,720.,rangeM));
 vec2 xz=shoreWorld.xz;
 float t=shoreTime;
 // Break up long parallel stripes with cross-current phase variation.
 vec2 drift=xz+vec2(4.6*sin(xz.y*.039+t*.14),3.9*sin(xz.x*.057-t*.17));
 drift+=vec2(1.1*cos(dot(xz,vec2(.15,.083))+.4*t),1.3*sin(dot(xz,vec2(.09,-.11))-.33*t));
 vec2 slope=vec2(.023,.014)*sin(dot(drift,vec2(.127,.081))-t*.87)
           +vec2(.009,-.019)*sin(dot(drift,vec2(.094,-.235))-t*1.15)
           +vec2(-.014,.011)*cos(dot(drift,vec2(-.39,.27))+t*1.74);
 float breeze=.45+livingField(xz);
 slope+=vec2(.012,-.016)*cos(dot(drift,vec2(.61,-.83))-.9*t+sin(xz.y*.3))*(1.-smoothstep(.9,4.,shoreFootprint));
 slope+=detail*shoreMicro*breeze*(.031*livingDirection*sin(dot(drift,livingDirection)*2.43-t*2.6)
      +.015*vec2(sin(dot(drift,vec2(3.6,-2.4))+t*3.2),cos(dot(drift,vec2(2.1,4.3))-t*3.7)));
 slope*=mix(1.,.32,smoothstep(360.,2350.,rangeM))*(1.-.24*shallows);
 normal=normalize(mat3(viewMatrix)*normalize(vec3(slope.x,1.,slope.y)));
 diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.035,.145,.128),shallows*.62)*mix(1.,.49,shoreNight);
 roughnessFactor=mix(.21,.385,smoothstep(25.,1250.,rangeM))+.045*shallows;
 `).replace('#include <fog_fragment>',`#include <fog_fragment>
 #ifdef USE_FOG
  gl_FragColor.rgb=mix(gl_FragColor.rgb,fogColor,.36*smoothstep(650.,3850.,rangeM)*(1.-shoreNight));
 #endif`);};this.water.customProgramCacheKey=()=> 'production-water-coast-v2';if(!publicSite&&!new URLSearchParams(location.search).has('legacyEnvironment23'))this.optics=new BosphorusWater(this.water,this.coastMap,this.bounds);if(this.optics&&origin){this.traffic=new Maritime23(origin,this.optics);this.group.add(this.traffic.group);}}
 setEnabled(value:boolean){this.enabled=value;this.group.visible=value;if(value&&!this.started)void this.load();}
 setQuality(value:Quality){this.quality=value;this.environment24?.setQuality(value);this.optics?.setQuality(value);if(rendering24)this.traffic?.setQuality(value);this.micro.value=value==='ultra'?1.5:value==='low'?.35:1;}
 private async load(){this.started=true;try{const root=(await new GLTFLoader().loadAsync('/environment/production/opposite-shore.glb')).scene;if(!this.active){root.traverse(o=>{if(o instanceof T.Mesh)o.geometry.dispose();});return;}root.traverse(o=>{if(o instanceof T.Mesh){o.castShadow=false;o.receiveShadow=false;if(o.material instanceof T.MeshStandardMaterial){o.material.roughness=.95;o.material.side=T.DoubleSide;distantAir(o.material,this.optics?this.air:undefined);}}});this.group.add(root);
  const [data,texture]=await Promise.all([siteFetch('/environment/production/distant-woodland.json').then(r=>r.json()) as Promise<{points:number[][]}>,new T.TextureLoader().loadAsync('/environment/vegetation/broadleaf-0-atlas.png')]);if(!this.active){texture.dispose();return;}texture.colorSpace=T.SRGBColorSpace;this.textures.push(texture);const geometry=new T.PlaneGeometry(1,1);geometry.translate(0,.5,0);const uv=geometry.attributes.uv;for(let i=0;i<uv.count;i++)uv.setXY(i,uv.getX(i)/3,uv.getY(i)/3);const material=new T.MeshBasicMaterial({map:texture,alphaTest:.35,side:T.DoubleSide,color:0xb7c0a5,fog:true});material.onBeforeCompile=shader=>{shader.vertexShader=shader.vertexShader.replace('#include <project_vertex>',`vec4 shoreCentre=modelMatrix*instanceMatrix*vec4(0.0,0.0,0.0,1.0);
 vec4 mvPosition=viewMatrix*shoreCentre;
 mvPosition.xyz+=vec3(position.x*length(instanceMatrix[0].xyz),position.y*length(instanceMatrix[1].xyz),0.0);
 gl_Position=projectionMatrix*mvPosition;`);};material.customProgramCacheKey=()=> 'production-distant-woodland-billboard';const mesh=new T.InstancedMesh(geometry,material,data.points.length);for(let i=0;i<data.points.length;i++){const p=data.points[i],h=11+(i%7);mesh.setMatrixAt(i,new T.Matrix4().compose(new T.Vector3(...p as [number,number,number]),new T.Quaternion(),new T.Vector3(h*.85,h,1)));}mesh.computeBoundingSphere();mesh.name='OSM-woodland-boundaries-inferred-canopy-positions';this.group.add(mesh);this.ready=true;
 }catch(e){this.error=String(e);}}
 update(dt:number,night=0){this.environment24?.update(dt,night,this.enabled,this.optics?.reflectionCamera);if(this.viewCamera)this.scenery23?.update(night,this.viewCamera,this.optics?.reflectionCamera);this.optics?.update(dt,night,this.enabled);this.night.value=night;this.time.value+=dt;if(this.traffic){this.traffic.group.visible=this.enabled;this.traffic.update(dt,this.viewCamera,night,this.enabled);}if(!this.enabled)return;this.background.traverse(o=>{
 if(this.strait&&['georeferenced-distant-Bosphorus','nextgen-sea-level-visual-only','approximate-distant-urban-mass-not-surveyed'].includes(o.name)){o.visible=false;return;}
 if(this.adapted.has(o))return;if(o instanceof T.Mesh&&(o.name.includes('Bosphorus-water')||o.name==='nextgen-sea-level-visual-only')){if(o.material instanceof T.Material)o.material.dispose();o.material=this.water;this.adapted.add(o);}else if(o instanceof T.InstancedMesh&&o.name==='approximate-distant-urban-mass-not-surveyed'&&this.ready){const matrix=new T.Matrix4();for(let i=0;i<o.count;i++){o.getMatrixAt(i,matrix);const x=matrix.elements[12],z=matrix.elements[14];if(x>1200&&x<4000&&z> -1950&&z<1350){matrix.scale(new T.Vector3(0,0,0));o.setMatrixAt(i,matrix);}}o.instanceMatrix.needsUpdate=true;this.adapted.add(o);}else if(o instanceof T.Mesh&&o.name==='distant-terrain'){if(!this.strait)this.shore(o.geometry);o.geometry.computeVertexNormals();for(const m of Array.isArray(o.material)?o.material:[o.material])if(m instanceof T.MeshStandardMaterial)distantAir(m,this.optics?this.air:undefined);this.adapted.add(o);}});}
 snapshot(){return {environment24:this.environment24?.snapshot(),scenery23:this.scenery23?.snapshot(),maritime:this.traffic?.snapshot(),water23:this.optics?.snapshot(),ready:this.ready,error:this.error,shoreGrid:this.coastMap.value.image.width,night:this.night.value,geographic:this.strait?.stats,contextError:this.contextError,mappedBuildings:this.strait?.stats.structures??4287,forestParkCanopies:this.strait?.stats.crowns??2526,water:'dielectric HDR/Fresnel reflection, analytic normal waves, derivative-limited microdetail',aerialPerspective:'distance and altitude dependent, distant context only; near campus unmodified',windLinkedWater:!this.optics,accuracy:this.strait?'22A terrain, shoreline, landmark and instance batches. Inferred heights and shapes. Fixed campus-centred distance bands.':'OSM footprints and park/wood polygons on existing DSM; most heights, roofs and canopy positions inferred; no physical geometry',quality:this.quality};}
 dispose(){this.environment24?.dispose();this.scenery23?.dispose();this.traffic?.dispose();this.optics?.dispose();this.active=false;this.controller.abort();if(this.strait)releaseStrait(this.strait.group,this.water);this.group.traverse(o=>{if(o instanceof T.Mesh){if(o instanceof T.InstancedMesh)o.dispose();o.geometry.dispose();for(const m of Array.isArray(o.material)?o.material:[o.material])m.dispose();}});this.group.removeFromParent();this.coastMap.value.dispose();this.water.dispose();this.textures.forEach(t=>t.dispose());}
}


