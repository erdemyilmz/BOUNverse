import * as T from 'three';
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
  private contact:T.CanvasTexture;
  private contactBounds:T.Vector4;
  private maps=new Map<string,{color:T.Texture;normal:T.Texture;arm:T.Texture;ao:T.Texture}>();
  constructor(data:Campus,private anisotropy=8){
    const points=data.buildings.flatMap(b=>b.footprint),xs=points.map(p=>p[0]),zs=points.map(p=>p[1]);
    const minX=Math.min(-320,...xs)-15,minZ=Math.min(-320,...zs)-15,maxX=Math.max(320,...xs)+15,maxZ=Math.max(320,...zs)+15;
    this.contactBounds=new T.Vector4(minX,minZ,maxX-minX,maxZ-minZ);
    const canvas=document.createElement('canvas');canvas.width=canvas.height=1024;const ctx=canvas.getContext('2d')!;
    ctx.fillStyle='white';ctx.fillRect(0,0,1024,1024);ctx.fillStyle='#555';ctx.shadowColor='#555';ctx.shadowBlur=2.2;
    const x=(v:number)=>(v-minX)/(maxX-minX)*1024,z=(v:number)=>(v-minZ)/(maxZ-minZ)*1024;
    for(const b of data.buildings){ctx.beginPath();b.footprint.forEach((p,i)=>i?ctx.lineTo(x(p[0]),z(p[1])):ctx.moveTo(x(p[0]),z(p[1])));ctx.closePath();ctx.fill();}
    ctx.fillStyle='#aaa';ctx.shadowColor='#aaa';ctx.shadowBlur=2;
    for(const v of data.vegetation){ctx.beginPath();ctx.ellipse(x(v.position[0]),z(v.position[2]),.8,.8,0,0,Math.PI*2);ctx.fill();}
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
  surface(surface:Surface,landcover?:T.Texture){
    const key=surface+(landcover?':'+landcover.uuid:'');if(this.cache.has(key))return this.cache.get(key)!;
    const maps=this.set(surface==='court'?'concrete':surface),m=new T.MeshStandardMaterial({name:'environment-'+surface,color:surface==='court'?0x407868:0xffffff,map:maps.color,normalMap:maps.normal,normalScale:new T.Vector2(surface==='grass'?.65:surface==='court'?.18:.55,surface==='grass'?.65:surface==='court'?.18:.55),roughnessMap:maps.arm,aoMap:maps.ao,aoMapIntensity:.65,roughness:1,metalness:0});
    const macro=surface==='grass'?this.set('grass-macro').color:maps.color;
    const paving=surface==='grass'&&landcover?this.set('stone').color:maps.color,asphalt=surface==='grass'&&landcover?this.set('asphalt').color:maps.color;
    const meters=surfaceMeters[surface],contact=this.contact,bounds=this.contactBounds,strength=this.contactStrength;
    m.onBeforeCompile=shader=>{
      Object.assign(shader.uniforms,{envLandcover:{value:landcover??maps.color},envPaving:{value:paving},envAsphalt:{value:asphalt},envMacro:{value:macro},envContact:{value:contact},envContactBounds:{value:bounds},envContactStrength:strength});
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
      shader.fragmentShader='varying vec3 envWorld;varying vec2 envLandUv;uniform sampler2D envLandcover;uniform sampler2D envPaving;uniform sampler2D envAsphalt;uniform sampler2D envMacro;uniform sampler2D envContact;uniform vec4 envContactBounds;uniform float envContactStrength;\n'+shader.fragmentShader;
      if(surface==='grass')shader.fragmentShader=shader.fragmentShader.replace('#include <map_fragment>',`#include <map_fragment>
       vec3 envMacroColor=texture2D(envMacro,envWorld.xz/15.0).rgb;
       float envVariation=0.96+0.07*sin(envWorld.x*.085+sin(envWorld.z*.07))*sin(envWorld.z*.11);
       vec3 envGrass=mix(sampledDiffuseColor.rgb,envMacroColor,0.12)*envVariation;
       ${landcover?'vec3 land=texture2D(envLandcover,envLandUv).rgb;float vegetation=smoothstep(0.0,0.045,land.g-land.r)*smoothstep(0.0,0.04,land.g-land.b);float road=1.0-smoothstep(0.07,0.16,dot(land,vec3(0.2126,0.7152,0.0722)));vec3 hardSurface=mix(texture2D(envPaving,envWorld.xz/2.0).rgb,texture2D(envAsphalt,envWorld.xz/3.0).rgb,road);diffuseColor.rgb=mix(hardSurface,envGrass,vegetation);':'diffuseColor.rgb=envGrass;'}
      `);
      // Dry outdoor surfaces: preserve source roughness variation without
      // allowing the HDR sun to turn broad lawns/paving into glossy patches.
      const floor=surface==='grass'?.82:surface==='asphalt'||surface==='concrete'?.8:.68;
      shader.fragmentShader=shader.fragmentShader.replace('#include <roughnessmap_fragment>',`#include <roughnessmap_fragment>\nroughnessFactor=${floor.toFixed(3)}+${(1-floor).toFixed(3)}*roughnessFactor;`);
      shader.fragmentShader=shader.fragmentShader.replace('#include <aomap_fragment>',`#include <aomap_fragment>
       vec2 envContactUv=(envWorld.xz-envContactBounds.xy)/envContactBounds.zw;
       if(all(greaterThanEqual(envContactUv,vec2(0.0)))&&all(lessThanEqual(envContactUv,vec2(1.0)))){
        float contact=texture2D(envContact,envContactUv).r;
        reflectedLight.indirectDiffuse*=mix(1.0,contact,envContactStrength);
       }`);
    };
    m.customProgramCacheKey=()=>`environment-v1-${surface}-${!!landcover}`;
    this.materials.push(m);this.cache.set(key,m);return m;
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
  snapshot(){return {textures:this.textures.length,materials:this.materials.length,pending:this.pending,failed:[...this.failed],contactOcclusion:this.contactStrength.value>0};}
  owns(material:T.Material){return this.materials.includes(material as T.MeshStandardMaterial);}
  dispose(){this.materials.forEach(m=>m.dispose());this.textures.forEach(t=>t.dispose());}
}
