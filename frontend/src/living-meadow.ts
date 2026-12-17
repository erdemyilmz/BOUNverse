import {ProductionStore,disposeProductionObject,type ProductionAsset} from './production-assets';
import {restoreWindAttributes,transformNativeBranch,expandTransformAttributes} from './production-compression';
import * as T from 'three';
import type {Campus} from './types';
import type {Quality} from './environment-lighting';
import {EnvironmentWind,patchWind,foliageLighting,animatedShadows} from './environment-wind';

function yieldMeadow(){
 const scheduler=(globalThis as {scheduler?:{yield():Promise<void>}}).scheduler;
 return scheduler?scheduler.yield():new Promise<void>(r=>setTimeout(r,0));
}
export function meadowRandom(x:number,z:number){let h=Math.imul(x|0,374761393)^Math.imul(z|0,668265263);h=Math.imul(h^(h>>>13),1274126177);return ((h^(h>>>16))>>>0)/4294967296;}
export function meadowPatch(x:number,z:number){return .5+.25*Math.sin(x*.31+Math.sin(z*.19))+.25*Math.sin(z*.43+x*.09);}
export function meadowConfig(q:Quality){return q==='ultra'?{near:24,far:62,density:1,shadows:true}:q==='high'?{near:19,far:48,density:.83,shadows:true}:q==='low'?{near:8,far:20,density:.30,shadows:false}:{near:14,far:35,density:.62,shadows:false};}

export function grassGeometry(blades:number){
 const positions:number[]=[],uv:number[]=[],indices:number[]=[];
 for(let blade=0;blade<blades;blade++){
  const a=meadowRandom(blade,19)*Math.PI*2,r=Math.sqrt(meadowRandom(blade,7))*2.1,bx=Math.cos(a)*r,bz=Math.sin(a)*r,h=.48+meadowRandom(blade,21)*.6,w=.018+meadowRandom(blade,37)*.025,bend=.18+meadowRandom(blade,57)*.45,start=positions.length/3;
  for(let row=0;row<=4;row++){const t=row/4,width=w*(1-t)+.0005;for(const side of [-1,1]){positions.push(bx+Math.cos(a)*bend*t*t+Math.sin(a)*width*side,h*t,bz+Math.sin(a)*bend*t*t-Math.cos(a)*width*side);uv.push((side+1)/2,t);}if(row<4){const i=start+row*2;indices.push(i,i+1,i+2,i+1,i+3,i+2);}}
 }
 const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(positions,3));g.setAttribute('uv',new T.Float32BufferAttribute(uv,2));g.setIndex(indices);g.computeVertexNormals();const normals=g.attributes.normal;for(let i=0;i<normals.count;i++){const n=new T.Vector3(normals.getX(i)*.65,Math.abs(normals.getY(i))*.65+.35,normals.getZ(i)*.65).normalize();normals.setXYZ(i,n.x,n.y,n.z);}return g;
}

function groundLeafGeometry(clover:boolean){
 const p:number[]=[],uv:number[]=[],ix:number[]=[];
 for(let leaf=0;leaf<(clover?9:5);leaf++){
  const angle=leaf*(clover?2.094:2.4),cx=clover?Math.floor(leaf/3)*.18-.18:0,cz=clover?Math.floor(leaf/3)*.13-.13:0,r=clover?.24:.33,start=p.length/3;
  p.push(cx,.18,cz);uv.push(.5,.5);
  for(let j=0;j<=16;j++){const a=j/16*Math.PI*2,along=r*(.55+.48*Math.cos(a)),side=Math.sin(a)*r*(clover?.48:.24);p.push(cx+Math.cos(angle)*along-Math.sin(angle)*side,.16+Math.sin(a)*.025+along*.24,cz+Math.sin(angle)*along+Math.cos(angle)*side);uv.push(.5+.5*Math.cos(a),.5+.5*Math.sin(a));if(j<16)ix.push(start,start+j+1,start+j+2);}
 }
 const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(p,3));g.setAttribute('uv',new T.Float32BufferAttribute(uv,2));g.setIndex(ix);g.computeVertexNormals();return g;
}

type Chunk={mesh:T.InstancedMesh;centre:T.Vector3;near:boolean};
/** Resident seeded lawn tiles, tapered ribbons near the eye and sparse silhouettes at distance. */
export class LivingMeadow {
 readonly group=new T.Group();ready=false;private active=true;private building=false;private quality:Quality='medium';private chunks:Chunk[]=[];
 private density={value:.62};private near={value:14};private far={value:35};private geometries:T.BufferGeometry[]=[];private materials:T.Material[]=[];private count=0;private micros=0;private buildMs=0;private nativeState='unpublished';private nativeError='';private nativeCount=0;private nativeRoots:T.Object3D[]=[];private accents:Chunk[]=[];
 constructor(private wind:EnvironmentWind,private ground:(x:number,z:number)=>number|undefined,private lawn:(x:number,z:number)=>boolean,private data:Campus){this.group.name='living-spatial-meadow';}
 setQuality(q:Quality){this.quality=q;const c=meadowConfig(q);this.density.value=c.density;this.near.value=c.near;this.far.value=c.far;}
 private material(near:boolean,source?:T.MeshStandardMaterial,asset?:ProductionAsset,geometry?:T.BufferGeometry){
  const m=source??new T.MeshStandardMaterial({name:near?'living-curved-grass-near':'living-grass-silhouette-far',color:0x82935c,side:T.DoubleSide,roughness:.96,metalness:0,envMapIntensity:.7});
  foliageLighting(m,.20);patchWind(m,this.wind,{height:1.1,foliage:true,grass:true,authored:geometry?.hasAttribute('_wind'),branchRig:geometry?.hasAttribute('_branch'),profile:asset?.wind?{...asset.wind,flutterAmplitudeM:.035}:undefined});
  const before=m.onBeforeCompile.bind(m),key=m.customProgramCacheKey();m.onBeforeCompile=(s,r)=>{before(s,r);s.uniforms.meadowDensity=this.density;s.uniforms.meadowNear=this.near;s.uniforms.meadowFar=this.far;s.vertexShader='varying vec3 meadowRoot;varying float meadowHeight;\n'+s.vertexShader;s.vertexShader=s.vertexShader.replace('#include <begin_vertex>',`#include <begin_vertex>\nmeadowRoot=(modelMatrix*instanceMatrix*vec4(0.0,0.0,0.0,1.0)).xyz;meadowHeight=uv.y;`);s.fragmentShader='uniform float meadowDensity,meadowNear,meadowFar;varying vec3 meadowRoot;varying float meadowHeight;\n'+s.fragmentShader;s.fragmentShader=s.fragmentShader.replace('#include <clipping_planes_fragment>',`#include <clipping_planes_fragment>
    float meadowD=distance(cameraPosition.xz,meadowRoot.xz);
    float meadowHash=fract(sin(dot(meadowRoot.xz,vec2(12.9898,78.233)))*43758.5453);
    float meadowMix=smoothstep(meadowNear-4.0,meadowNear+4.0,meadowD);
    if(${near?'meadowHash<meadowMix':'meadowHash>=meadowMix'})discard;
    float meadowKeep=min(1.,meadowDensity*(1.+.22*(1.-smoothstep(3.,12.,meadowD))))*(1.0-.3*smoothstep(8.0,meadowFar,meadowD));
    if(fract(meadowHash*17.31)>meadowKeep)discard;
    float meadowFade=1.0-smoothstep(meadowFar-8.0,meadowFar,meadowD);
    if(meadowHash>meadowFade)discard;
   `);const lawn=this.wind.lawn;
   if(lawn){
     s.uniforms.meadowTiles=lawn.tiles;s.uniforms.meadowControl=lawn.strength;
     s.vertexShader='uniform highp sampler2DArray meadowTiles;uniform float meadowControl;varying vec3 meadowTint;\n'+s.vertexShader;
     s.vertexShader=s.vertexShader.replace('meadowHeight=uv.y;',`meadowHeight=uv.y;
       vec2 zone=(meadowRoot.xz-vec2(20.,0.))/vec2(240.,180.);
       vec4 weights=textureLod(meadowTiles,vec3(zone,15.),0.);
       vec4 ctrl=textureLod(meadowTiles,vec3(zone,16.),0.);
       float within=step(0.,min(zone.x,zone.y))*step(max(zone.x,zone.y),1.);
       vec3 tint=vec3(1.,.9,.67)+weights.r*vec3(.46,.09,.14)-weights.g*vec3(.21,.11,.07)-weights.b*vec3(.12,.2,.08);
       meadowTint=mix(vec3(1.),tint*(.5+ctrl.g),within*ctrl.r*meadowControl);
     `);
     s.fragmentShader='varying vec3 meadowTint;\n'+s.fragmentShader.replace('#include <map_fragment>','#include <map_fragment>\ndiffuseColor.rgb*=meadowTint;');
   }
   if(!source)s.fragmentShader=s.fragmentShader.replace('#include <color_fragment>',`#include <color_fragment>
    float meadowDry=smoothstep(.75,.94,.5+.25*sin(meadowRoot.x*.31+sin(meadowRoot.z*.19))+.25*sin(meadowRoot.z*.43+meadowRoot.x*.09));
    diffuseColor.rgb*=mix(vec3(.64,.76,.52),vec3(1.07,1.01,.83),smoothstep(.02,.85,meadowHeight));
    diffuseColor.rgb=mix(diffuseColor.rgb,diffuseColor.rgb*vec3(1.16,1.02,.76),meadowDry*.48);
   `);};m.customProgramCacheKey=()=>key+':meadow-lod-'+near;this.materials.push(m);return m;
 }
 async build(){if(this.ready||this.building)return;this.building=true;const start=performance.now(),buckets=new Map<string,T.Matrix4[]>(),clover:T.Matrix4[]=[],weeds:T.Matrix4[]=[];let probes=0,slice=performance.now();
  for(let iz=0;iz<475;iz++)for(let ix=0;ix<538;ix++){
   if(!this.active)return;if(++probes%128===0&&performance.now()-slice>3){await yieldMeadow();slice=performance.now();}
   const x=45+ix*.4+(meadowRandom(ix,iz)-.5)*.37,z=-25+iz*.4+(meadowRandom(iz,ix+1)-.5)*.37;
   if(!this.lawn(x,z))continue;const y=this.ground(x,z);if(y===undefined)continue;const seed=meadowRandom(ix+39,iz+71),patch=meadowPatch(x,z);
   if(seed<.06+Math.max(0,patch-.7)*.35)continue;
   const height=.10+meadowRandom(ix+91,iz+7)*.09,scale=height*(.9+meadowRandom(ix+12,iz+13)*.35),m=new T.Matrix4().compose(new T.Vector3(x,y+.004,z),new T.Quaternion().setFromAxisAngle(new T.Vector3(0,1,0),seed*6.283),new T.Vector3(scale,height,scale));
   const key=`${Math.floor(x/10)},${Math.floor(z/10)}`;if(!buckets.has(key))buckets.set(key,[]);buckets.get(key)!.push(m);this.count++;
   const edge=!this.lawn(x+.45,z)||!this.lawn(x-.45,z)||!this.lawn(x,z+.45)||!this.lawn(x,z-.45);if(seed>.985||edge&&seed>.92){const micro=m.clone().scale(new T.Vector3(1.7,1.2,1.7));(edge||seed>.996?weeds:clover).push(micro);}
  }
  if(!this.active)return;const geometries=[grassGeometry(72),grassGeometry(8)],materials=[this.material(true),this.material(false)];this.geometries.push(...geometries);
  for(const [key,matrices]of buckets){const [x,z]=key.split(',').map(Number);for(let tier=0;tier<2;tier++){
   const mesh=new T.InstancedMesh(geometries[tier],materials[tier],matrices.length);matrices.forEach((m,i)=>{mesh.setMatrixAt(i,m);const seed=meadowRandom(i,x*31+z*71);mesh.setColorAt(i,new T.Color().setRGB(.86+seed*.12,.9+seed*.08,.81+seed*.13));});mesh.name=tier?'living-meadow-far':'living-meadow-near';mesh.receiveShadow=true;mesh.computeBoundingSphere();this.group.add(mesh);this.chunks.push({mesh,centre:new T.Vector3(x*10+5,0,z*10+5),near:!tier});
  }if(this.chunks.length%30===0)await new Promise<void>(r=>setTimeout(r,0));}
  for(const [matrices,cloverType]of [[clover,true],[weeds,false]] as const){if(!matrices.length)continue;const g=groundLeafGeometry(cloverType),m=new T.MeshStandardMaterial({name:cloverType?'living-clover':'living-sparse-weeds',color:cloverType?0x526c36:0x657541,roughness:.92,side:T.DoubleSide});foliageLighting(m,.14);const previous=m.onBeforeCompile.bind(m),previousKey=m.customProgramCacheKey();m.onBeforeCompile=(shader,renderer)=>{previous(shader,renderer);shader.fragmentShader=shader.fragmentShader.replace('#include <color_fragment>',`#include <color_fragment>
 float livingLeafVein=1.0-smoothstep(.012,.03,abs(vUv.x-.5));
 float livingLeafEdge=smoothstep(.1,.8,length(vUv-vec2(.5)));
 diffuseColor.rgb*=mix(vec3(.70,.82,.64),vec3(1.03,1.03,.86),livingLeafVein*.4+livingLeafEdge*.3);
 `);};m.defines={...m.defines,USE_UV:''};m.customProgramCacheKey=()=>previousKey+':leaf-veins-v1';patchWind(m,this.wind,{height:1,foliage:true,grass:true});this.geometries.push(g);this.materials.push(m);const mesh=new T.InstancedMesh(g,m,matrices.length);matrices.forEach((v,i)=>mesh.setMatrixAt(i,v));mesh.receiveShadow=true;mesh.name=m.name;mesh.computeBoundingSphere();this.group.add(mesh);this.micros+=matrices.length;}
  this.buildNeedles();this.buildMs=performance.now()-start;this.ready=true;this.building=false;
 }

 async attachNative(store:ProductionStore,assets:ProductionAsset[],prepare?:(mesh:T.InstancedMesh)=>Promise<void>){
  if(this.nativeState!=='unpublished'||!assets.some(a=>a.id==='veg_lawn_short'))return;
  this.nativeState='loading';
  try{
   const short=assets.find(a=>a.id==='veg_lawn_short')!,root=await store.load(short.lods.lod0);if(!this.active){disposeProductionObject(root);return;}root.updateMatrixWorld(true);this.nativeRoots.push(root);while(this.active&&!this.ready)await new Promise(r=>setTimeout(r,50));if(!this.active)return;
   const source:T.Mesh[]=[];root.traverse(o=>{if(o instanceof T.Mesh)source.push(o);});
   const old=this.chunks.filter(c=>c.near),next:Chunk[]=[];
   for(const part of source){const g=expandTransformAttributes(part.geometry.clone());g.applyMatrix4(part.matrixWorld);transformNativeBranch(g,part.matrixWorld);restoreWindAttributes(g,part.userData.windPivots);const normalize=new T.Matrix4().makeScale(1/short.height_m!,1/short.height_m!,1/short.height_m!);g.applyMatrix4(normalize);transformNativeBranch(g,normalize);this.geometries.push(g);const material=this.material(true,part.material as T.MeshStandardMaterial,short,g);if(prepare){const proxy=new T.InstancedMesh(g,material,1);try{await prepare(proxy);}finally{proxy.dispose();}}if(!this.active)return;
    for(const c of old){if(next.length%12===0){await yieldMeadow();if(!this.active)return;}const mesh=new T.InstancedMesh(g,material,c.mesh.count),matrix=new T.Matrix4(),position=new T.Vector3(),rotation=new T.Quaternion(),scale=new T.Vector3();for(let i=0;i<c.mesh.count;i++){c.mesh.getMatrixAt(i,matrix);matrix.decompose(position,rotation,scale);const h=.075+(scale.y-.1)*.35;scale.set(h*1.24,h,h*1.24);mesh.setMatrixAt(i,matrix.compose(position,rotation,scale));}mesh.name='living-native-lawn-short';mesh.receiveShadow=true;mesh.computeBoundingSphere();this.group.add(mesh);next.push({...c,mesh});}
   }
   for(const c of old){c.mesh.removeFromParent();c.mesh.dispose();}this.chunks=this.chunks.filter(c=>!c.near).concat(next);this.nativeCount=next.reduce((n,c)=>n+c.mesh.count,0);
   for(const o of [...this.group.children])if(o.name==='living-clover'||o.name==='living-sparse-weeds'||o.name==='living-ground-needle-litter')o.visible=false;
   let sliceStart=performance.now();const populations=new Map<string,T.Matrix4[]>();const add=(id:string,x:number,z:number,scale=1)=>{if(!this.lawn(x,z))return;const y=this.ground(x,z);if(y===undefined)return;const a=populations.get(id)??[];a.push(new T.Matrix4().compose(new T.Vector3(x,y+.006,z),new T.Quaternion().setFromAxisAngle(new T.Vector3(0,1,0),meadowRandom(Math.round(x*17),Math.round(z*23))*6.283),new T.Vector3(scale,scale,scale)));populations.set(id,a);};
   for(let z=0;z<180;z+=1.8){if(performance.now()-sliceStart>4){await yieldMeadow();if(!this.active)return;sliceStart=performance.now();}for(let x=20;x<260;x+=1.8){const r=meadowRandom(Math.round(x*10),Math.round(z*10)),px=x+r*1.6,pz=z+meadowRandom(Math.round(z*21),Math.round(x*7))*1.6;if(!this.lawn(px,pz))continue;const edge=!this.lawn(px+1,pz)||!this.lawn(px-1,pz)||!this.lawn(px,pz+1)||!this.lawn(px,pz-1);if(edge&&r>.65)add(r>.86?'veg_grass_dry':'veg_grass_long',px,pz,.65+r*.3);else if(r>.96)add(r>.986?'veg_weed_lanceolate':'veg_weed_dandelion',px,pz);else if(r<.12&&meadowPatch(px,pz)>.65)add('veg_clover',px,pz);}}
   for(const tree of this.data.vegetation.filter(t=>t.type!=='shrub')){const [x,,z]=tree.position;for(let i=0;i<5;i++){const angle=i*2.4+meadowRandom(i,Math.round(x)),r=.7+Math.sqrt(meadowRandom(i,Math.round(z)))*1.9,px=x+Math.cos(angle)*r,pz=z+Math.sin(angle)*r;add(i===0?'veg_ground_cover':/pine|conifer|cypress/.test(tree.type)?'veg_litter_needles':i%2?'veg_litter_plane':'veg_litter_mixed',px,pz,.75);}}
   for(const [id,matrices]of populations){const asset=assets.find(a=>a.id===id);if(!asset||!matrices.length)continue;const model=await store.load(asset.lods.lod0);if(!this.active){disposeProductionObject(model);return;}model.updateMatrixWorld(true);this.nativeRoots.push(model);model.traverse(o=>{if(!(o instanceof T.Mesh))return;const geometry=expandTransformAttributes(o.geometry.clone());geometry.applyMatrix4(o.matrixWorld);transformNativeBranch(geometry,o.matrixWorld);restoreWindAttributes(geometry,o.userData.windPivots);this.geometries.push(geometry);const m=o.material as T.MeshStandardMaterial;if(asset.wind){foliageLighting(m);patchWind(m,this.wind,{height:asset.height_m!,grass:true,foliage:true,authored:geometry.hasAttribute('_wind'),branchRig:geometry.hasAttribute('_branch'),profile:{...asset.wind,flutterAmplitudeM:.004}});}this.materials.push(m);const buckets=new Map<string,T.Matrix4[]>();for(const matrix of matrices){const p=new T.Vector3().setFromMatrixPosition(matrix),key=Math.floor(p.x/10)+','+Math.floor(p.z/10),list=buckets.get(key)??[];list.push(matrix);buckets.set(key,list);}for(const [key,list]of buckets){const mesh=new T.InstancedMesh(geometry,m,list.length);list.forEach((v,i)=>mesh.setMatrixAt(i,v));mesh.name='living-native-'+id;mesh.receiveShadow=true;mesh.computeBoundingSphere();this.group.add(mesh);const [x,z]=key.split(',').map(Number);this.accents.push({mesh,centre:new T.Vector3(x*10+5,0,z*10+5),near:true});this.nativeCount+=list.length;}});}
   this.nativeState='ready';
  }catch(e){this.nativeState='error';this.nativeError=String(e);}
 }
 private buildNeedles(){const matrices:T.Matrix4[]=[];
  for(const tree of this.data.vegetation){if(!/pine|conifer|cypress/i.test(tree.type))continue;const [x,,z]=tree.position;for(let n=0;n<40;n++){const seed=meadowRandom(n,Math.round(x*17+z*31)),a=seed*6.283,r=.3+Math.sqrt(meadowRandom(n+1,Math.round(z)))*1.5,px=x+Math.cos(a)*r,pz=z+Math.sin(a)*r;if(!this.lawn(px,pz))continue;const y=this.ground(px,pz);if(y===undefined)continue;matrices.push(new T.Matrix4().compose(new T.Vector3(px,y+.008,pz),new T.Quaternion().setFromEuler(new T.Euler(-Math.PI/2,0,a)),new T.Vector3(.0025,.05+seed*.045,1)));}}
  if(!matrices.length)return;const g=new T.PlaneGeometry(1,1),m=new T.MeshStandardMaterial({name:'living-ground-needle-litter',color:0x71603d,side:T.DoubleSide,roughness:1}),mesh=new T.InstancedMesh(g,m,matrices.length);matrices.forEach((v,i)=>mesh.setMatrixAt(i,v));mesh.receiveShadow=true;mesh.computeBoundingSphere();this.group.add(mesh);this.geometries.push(g);this.materials.push(m);this.micros+=matrices.length;
 }
 update(position:T.Vector3,camera?:T.Camera){const c=meadowConfig(this.quality),frustum=camera?new T.Frustum().setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse)):undefined;
  for(const b of [...this.chunks,...this.accents]){const d=Math.hypot(b.centre.x-position.x,b.centre.z-position.z);b.mesh.visible=d<(b.near?c.near+12:c.far+10)&&(!frustum||frustum.intersectsObject(b.mesh));b.mesh.castShadow=false;}
  // Individual lawn blades are sub-shadow-texel at normal eye height; tree/shrub shadow passes carry wind.
 }
 snapshot(){return {native:{state:this.nativeState,error:this.nativeError,instances:this.nativeCount,assets:this.nativeRoots.length},ready:this.ready,clumps:this.count,microInstances:this.micros,chunks:this.chunks.length,visibleChunks:this.chunks.filter(c=>c.mesh.visible).length,buildMs:this.buildMs,quality:this.quality,...meadowConfig(this.quality),distribution:'seeded jitter, world-space patches, complementary stable stochastic LOD, path/landcover exclusions'};}
 dispose(){this.active=false;this.group.traverse(o=>{if(o instanceof T.InstancedMesh)o.dispose();});this.nativeRoots.forEach(disposeProductionObject);this.geometries.forEach(g=>g.dispose());this.materials.forEach(m=>m.dispose());this.group.removeFromParent();}
}
