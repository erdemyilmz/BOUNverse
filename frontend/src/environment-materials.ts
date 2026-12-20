import {rendering24} from './rendering24';
import {packedGrass24} from './surface-pack24';
import {patchAerial24} from './aerial24';
import * as T from 'three';
import {PhotographicLawn,lawnShader,lawnBlend} from './photographic-lawn';
import type {Campus} from './types';

export type Surface='grass'|'cobblestone'|'stone'|'asphalt'|'concrete'|'court';
export const surfaceMeters:Record<Surface,number>={grass:1.4,cobblestone:1.5,stone:2,asphalt:3,concrete:2,court:2};
export function pathSurface(type:string):Surface {
  if(['road','service','motorway','residential'].includes(type))return 'asphalt';
  if(type==='steps')return 'stone';
  if(['pedestrian','paved','concrete'].includes(type))return 'concrete';
  if(type==='path'||type==='track')return 'cobblestone';
  return 'stone';
}

/** Rendering-owned texture/material cache. No pipeline geometry or files are edited. */
export class EnvironmentMaterials {
  private textures:T.Texture[]=[];
  private materials:T.MeshStandardMaterial[]=[];
  private cache=new Map<string,T.MeshStandardMaterial>();
  private loader=new T.TextureLoader();
  pending=0;failed:string[]=[];
  readonly contactStrength={value:.45};
  readonly lawn=new PhotographicLawn();
  readonly nextGen={value:0};
  private contact:T.CanvasTexture;
  private contactBounds:T.Vector4;
  private maps=new Map<string,{color:T.Texture;normal:T.Texture;arm:T.Texture;ao:T.Texture}>();
  constructor(data:Campus,private anisotropy=8){
    const points=data.buildings.flatMap(b=>b.footprint),xs=points.map(p=>p[0]),zs=points.map(p=>p[1]);
    const minX=Math.min(-320,...xs)-15,minZ=Math.min(-320,...zs)-15,maxX=Math.max(320,...xs)+15,maxZ=Math.max(320,...zs)+15;
    this.contactBounds=new T.Vector4(minX,minZ,maxX-minX,maxZ-minZ);
    const canvas=document.createElement('canvas');canvas.width=canvas.height=2048;const ctx=canvas.getContext('2d')!;
    ctx.fillStyle='white';ctx.fillRect(0,0,2048,2048);ctx.fillStyle='#555';ctx.shadowColor='#555';ctx.shadowBlur=1.4;
    const x=(v:number)=>(v-minX)/(maxX-minX)*2048,z=(v:number)=>(v-minZ)/(maxZ-minZ)*2048;
    for(const b of data.buildings){ctx.beginPath();b.footprint.forEach((p,i)=>i?ctx.lineTo(x(p[0]),z(p[1])):ctx.moveTo(x(p[0]),z(p[1])));ctx.closePath();ctx.fill();}
    ctx.fillStyle='#aaa';ctx.shadowColor='#aaa';ctx.shadowBlur=2;
    for(const v of data.vegetation){ctx.beginPath();ctx.ellipse(x(v.position[0]),z(v.position[2]),.55,.55,0,0,Math.PI*2);ctx.fill();}
    this.contact=new T.CanvasTexture(canvas);this.contact.flipY=false;this.textures.push(this.contact);
  }
  texture(url:string,color=false){
    this.pending++;
    const texture=this.loader.load('/environment/'+url,()=>{this.pending--;},undefined,()=>{this.pending--;this.failed.push(url);});
    texture.wrapS=texture.wrapT=T.RepeatWrapping;texture.anisotropy=this.anisotropy;
    if(color)texture.colorSpace=T.SRGBColorSpace;
    this.textures.push(texture);return texture;
  }
  private set(name:string){
    if(!this.maps.has(name)){
      if(name==='grass')this.maps.set(name,{color:this.texture('materials/lawn/Grass004_1K-JPG_Color.jpg',true),normal:this.texture('materials/lawn/Grass004_1K-JPG_NormalGL.jpg'),arm:this.texture('materials/lawn/Grass004_1K-JPG_Roughness.jpg'),ao:this.texture('materials/lawn/Grass004_1K-JPG_AmbientOcclusion.jpg')});
      else{const arm=this.texture(`materials/${name}/arm.jpg`);this.maps.set(name,{color:this.texture(`materials/${name}/color.jpg`,true),normal:this.texture(`materials/${name}/normal.jpg`),arm,ao:arm});}
    }
    return this.maps.get(name)!;
  }
  surface(surface:Surface,landcover?:T.Texture,edgeFade=false){
    const key=surface+(landcover?':'+landcover.uuid:'')+(edgeFade?':edge':'');if(this.cache.has(key))return this.cache.get(key)!;
    const maps=this.set(surface==='court'?'concrete':surface),m=new T.MeshStandardMaterial({name:'environment-'+surface,color:surface==='court'?0x407868:0xffffff,map:maps.color,normalMap:maps.normal,normalScale:new T.Vector2(surface==='grass'?.55:surface==='court'?.18:surface==='cobblestone'?.85:.65,surface==='grass'?.55:surface==='court'?.18:surface==='cobblestone'?.85:.65),roughnessMap:maps.arm,aoMap:maps.ao,aoMapIntensity:.8,roughness:1,metalness:0});
    if(rendering24&&surface==='grass'){
      const packed=new T.DataTexture(new Uint8Array([255,255,0,255]),1,1);packed.name='runtime24 AO.R roughness.G';packed.wrapS=packed.wrapT=T.RepeatWrapping;packed.magFilter=T.LinearFilter;packed.minFilter=T.LinearMipmapLinearFilter;packed.generateMipmaps=true;packed.anisotropy=this.anisotropy;packed.needsUpdate=true;this.textures.push(packed);m.roughnessMap=m.aoMap=packed;
      this.pending++;void packedGrass24(maps.ao,maps.arm,packed).catch(e=>this.failed.push(String(e))).finally(()=>this.pending--);
    }
    const macro=surface==='grass'?this.set('grass-macro').color:maps.color;
    const paving=surface==='grass'&&landcover?this.set('stone').color:maps.color,asphalt=surface==='grass'&&landcover?this.set('asphalt').color:maps.color;
    const pavingMaps=surface==='grass'&&landcover?this.set('stone'):maps,asphaltMaps=surface==='grass'&&landcover?this.set('asphalt'):maps;
    const meters=surfaceMeters[surface],contact=this.contact,bounds=this.contactBounds,strength=this.contactStrength;
    const landImage=landcover?.image as {width?:number;height?:number}|undefined;
    m.onBeforeCompile=shader=>{
      Object.assign(shader.uniforms,{envLandcover:{value:landcover??maps.color},envLandTexel:{value:new T.Vector2(1/(landImage?.width??1024),1/(landImage?.height??1024))},envPavingNormal:{value:pavingMaps.normal},envAsphaltNormal:{value:asphaltMaps.normal},envPavingArm:{value:pavingMaps.arm},envAsphaltArm:{value:asphaltMaps.arm},envPaving:{value:paving},envAsphalt:{value:asphalt},envMacro:{value:macro},envContact:{value:contact},envContactBounds:{value:bounds},envContactStrength:strength});
      shader.uniforms.envNextGen=this.nextGen;
      if(surface==='grass'&&landcover){shader.uniforms.lawnTiles=this.lawn.tiles;shader.uniforms.lawnEnabled=this.lawn.strength;shader.fragmentShader=lawnShader+shader.fragmentShader;}
      shader.vertexShader='varying vec3 envWorld;varying vec2 envLandUv;\n'+shader.vertexShader;
      shader.vertexShader=shader.vertexShader.replace('#include <uv_vertex>',`#include <uv_vertex>
      envWorld=(modelMatrix*vec4(position,1.0)).xyz;envLandUv=uv;
      vec3 envN=abs(mat3(modelMatrix)*normal);
      vec2 envUv=(envN.y>=max(envN.x,envN.z)?envWorld.xz:envN.x>envN.z?envWorld.zy:envWorld.xy)/${meters.toFixed(3)};
      #ifdef USE_MAP
      vMapUv=envUv;
      #endif
      #ifdef USE_NORMALMAP
      vNormalMapUv=envUv;
      #endif
      #ifdef USE_ROUGHNESSMAP
      vRoughnessMapUv=envUv;
      #endif
      #ifdef USE_AOMAP
      vAoMapUv=envUv;
      #endif`);
      shader.fragmentShader=`varying vec3 envWorld;varying vec2 envLandUv;uniform sampler2D envLandcover;uniform vec2 envLandTexel;uniform sampler2D envPaving;uniform sampler2D envAsphalt;uniform sampler2D envPavingNormal;uniform sampler2D envAsphaltNormal;uniform sampler2D envPavingArm;uniform sampler2D envAsphaltArm;uniform sampler2D envMacro;uniform sampler2D envContact;uniform vec4 envContactBounds;uniform float envContactStrength;
      uniform float envNextGen;
      float environmentMacro(vec3 p){return sin(p.x*.19+sin(p.z*.13))*sin(p.z*.23)+.35*sin(p.x*.71+p.z*.43);}
      vec2 environmentHash(vec2 p){return fract(sin(vec2(dot(p,vec2(127.1,311.7)),dot(p,vec2(269.5,183.3))))*43758.5453);}
      vec4 grassNoTile(sampler2D tex,vec2 uv){vec2 cell=floor(uv/4.0),f=smoothstep(0.0,1.0,fract(uv/4.0));return mix(mix(texture2D(tex,uv+environmentHash(cell)*19.0),texture2D(tex,uv+environmentHash(cell+vec2(1,0))*19.0),f.x),mix(texture2D(tex,uv+environmentHash(cell+vec2(0,1))*19.0),texture2D(tex,uv+environmentHash(cell+vec2(1,1))*19.0),f.x),f.y);}
      `+shader.fragmentShader;
      if(surface==='grass')shader.fragmentShader=shader.fragmentShader.replace('#include <map_fragment>',`#include <map_fragment>
       vec3 envMacroColor=texture2D(envMacro,envWorld.xz/15.0).rgb;
       float envVariation=0.96+0.07*sin(envWorld.x*.085+sin(envWorld.z*.07))*sin(envWorld.z*.11);
       vec3 envGrass=mix(grassNoTile(map,vMapUv).rgb,envMacroColor,0.06)*envVariation;
       ${landcover?lawnBlend:''}
       ${landcover?'vec3 land=(texture2D(envLandcover,envLandUv).rgb*2.0+texture2D(envLandcover,envLandUv+vec2(envLandTexel.x,0)).rgb+texture2D(envLandcover,envLandUv-vec2(envLandTexel.x,0)).rgb+texture2D(envLandcover,envLandUv+vec2(0,envLandTexel.y)).rgb+texture2D(envLandcover,envLandUv-vec2(0,envLandTexel.y)).rgb)/6.0;float envVegetation=smoothstep(0.0,0.045,land.g-land.r)*smoothstep(0.0,0.04,land.g-land.b);float envRoad=1.0-smoothstep(0.07,0.16,dot(land,vec3(0.2126,0.7152,0.0722)));vec3 hardSurface=mix(texture2D(envPaving,envWorld.xz/2.0).rgb,texture2D(envAsphalt,envWorld.xz/3.0).rgb,envRoad);diffuseColor.rgb=mix(hardSurface,envGrass,envVegetation);':'diffuseColor.rgb=envGrass;'}
      `);
      else shader.fragmentShader=shader.fragmentShader.replace('#include <map_fragment>','#include <map_fragment>\ndiffuseColor.rgb*=1.0+.045*environmentMacro(envWorld);');
      shader.fragmentShader=shader.fragmentShader.replace('#include <lights_physical_fragment>',`${surface==='grass'?`diffuseColor.rgb*=mix(vec3(1.0),vec3(.32,.50,.24),envNextGen*${landcover?'envVegetation*(1.-lawnMix)':'1.0'});`:'if(envNextGen>.5)diffuseColor.rgb=mix(diffuseColor.rgb,grassNoTile(map,vMapUv).rgb*diffuse,.85);'}\n#include <lights_physical_fragment>`);
      if(edgeFade)shader.fragmentShader=shader.fragmentShader.replace('#include <clipping_planes_fragment>',`#include <clipping_planes_fragment>
        float pathCoverage=smoothstep(0.0,.04,min(envLandUv.x,1.0-envLandUv.x)*envLandUv.y);
        float pathNoise=fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));if(pathCoverage<pathNoise)discard;`);
      if(surface==='grass'&&landcover){
        shader.fragmentShader=shader.fragmentShader.replace('#include <roughnessmap_fragment>',T.ShaderChunk.roughnessmap_fragment.replace('texture2D( roughnessMap, vRoughnessMapUv )','mix(mix(texture2D(envPavingArm,envWorld.xz/2.0),texture2D(envAsphaltArm,envWorld.xz/3.0),envRoad),mix(grassNoTile(roughnessMap,vRoughnessMapUv),lawnOrh,lawnMix),envVegetation)')+'\nfloat dryFloor=mix(mix(.65,.80,envRoad),.92,envVegetation);roughnessFactor=dryFloor+(1.0-dryFloor)*roughnessFactor;');
        shader.fragmentShader=shader.fragmentShader.replace('#include <normal_fragment_maps>',T.ShaderChunk.normal_fragment_maps.replace('texture2D( normalMap, vNormalMapUv )','mix(mix(texture2D(envPavingNormal,envWorld.xz/2.0),texture2D(envAsphaltNormal,envWorld.xz/3.0),envRoad),mix(grassNoTile(normalMap,vNormalMapUv),lawnN,lawnMix),envVegetation)'));
      }
      if(surface!=='grass'){
        shader.fragmentShader=shader.fragmentShader.replace('#include <normal_fragment_maps>',T.ShaderChunk.normal_fragment_maps.replace('texture2D( normalMap, vNormalMapUv )','(envNextGen>.5?mix(texture2D(normalMap,vNormalMapUv),grassNoTile(normalMap,vNormalMapUv),.85):texture2D(normalMap,vNormalMapUv))'));
        shader.fragmentShader=shader.fragmentShader.replace('#include <roughnessmap_fragment>',T.ShaderChunk.roughnessmap_fragment.replace('texture2D( roughnessMap, vRoughnessMapUv )','(envNextGen>.5?mix(texture2D(roughnessMap,vRoughnessMapUv),grassNoTile(roughnessMap,vRoughnessMapUv),.85):texture2D(roughnessMap,vRoughnessMapUv))'));
      }
      // Dry outdoor surfaces: preserve source roughness variation without
      // allowing the HDR sun to turn broad lawns/paving into glossy patches.
      const floor=surface==='grass'?.92:surface==='asphalt'||surface==='concrete'?.8:.55;
      shader.fragmentShader=shader.fragmentShader.replace('#include <roughnessmap_fragment>',`#include <roughnessmap_fragment>\nroughnessFactor=${floor.toFixed(3)}+${(1-floor).toFixed(3)}*roughnessFactor;`);
      shader.fragmentShader=shader.fragmentShader.replace('#include <aomap_fragment>',`#include <aomap_fragment>
       vec2 envContactUv=(envWorld.xz-envContactBounds.xy)/envContactBounds.zw;
       if(all(greaterThanEqual(envContactUv,vec2(0.0)))&&all(lessThanEqual(envContactUv,vec2(1.0)))){
        float contact=texture2D(envContact,envContactUv).r;
        reflectedLight.indirectDiffuse*=mix(1.0,contact,envContactStrength);
       }`);
      if(surface==='grass'&&landcover)shader.fragmentShader=shader.fragmentShader.replace('#include <aomap_fragment>',T.ShaderChunk.aomap_fragment.replace('texture2D( aoMap, vAoMapUv )','mix(mix(texture2D(envPavingArm,envWorld.xz/2.0),texture2D(envAsphaltArm,envWorld.xz/3.0),envRoad),mix(grassNoTile(aoMap,vAoMapUv),lawnOrh,lawnMix),envVegetation)'));
    };
    m.customProgramCacheKey=()=>`environment-v4-${surface}-${!!landcover}-${edgeFade}`;
    if(rendering24&&surface==='grass'){const before=m.onBeforeCompile.bind(m);m.onBeforeCompile=(s,r)=>{before(s,r);s.fragmentShader=s.fragmentShader.replace('#include <aomap_pars_fragment>',T.ShaderChunk.aomap_pars_fragment.replace('uniform sampler2D aoMap;','#define aoMap roughnessMap\n'));};const cache=m.customProgramCacheKey();m.customProgramCacheKey=()=>cache+':shared-AO-rough24';}
    patchAerial24(m);this.materials.push(m);this.cache.set(key,m);return m;
  }
  /** Replace known procedural surfaces only; never touch photographic reconstruction materials. */
  apply(root:T.Object3D,kind:string){
    if(kind==='reconstruction')return;
    root.traverse(o=>{if(!(o instanceof T.Mesh))return;
      // Some GLBs omit normals and relied on a flat-shaded source material.
      // Add only a rendering attribute; vertex positions/indices and physics stay identical.
      if(!o.geometry.hasAttribute('normal'))o.geometry.computeVertexNormals();
      const old=Array.isArray(o.material)?o.material:[o.material];
      o.material=old.map(material=>{
        const name=material.name.toLowerCase();
        if(name==='landcover'||o.name==='terrain'){o.castShadow=false;return this.surface('grass',(material as T.MeshStandardMaterial).map??undefined);}
        if(name.includes('stairs')||kind==='stairs')return this.surface('stone');
        return material;
      });if(o.material.length===1)o.material=o.material[0];
    });
  }
  setQuality(anisotropy:number,contact:boolean){this.anisotropy=anisotropy;this.textures.forEach(t=>{t.anisotropy=anisotropy;t.needsUpdate=true;});this.contactStrength.value=contact?.45:0;}
  snapshot(){return {lawn:this.lawn.state,textures:this.textures.length,materials:this.materials.length,pending:this.pending,failed:[...this.failed],contactOcclusion:this.contactStrength.value>0};}
  owns(material:T.Material){return this.materials.includes(material as T.MeshStandardMaterial);}
  dispose(){this.lawn.dispose();this.materials.forEach(m=>m.dispose());this.textures.forEach(t=>t.dispose());}
}
