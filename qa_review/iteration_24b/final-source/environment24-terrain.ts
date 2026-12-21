import * as T from 'three';
import{Assets24,nextFrame24}from'./environment24-assets';
import{patchAerial24}from'./aerial24';
import type{Quality}from'./environment-lighting';
/** PBR coats use the existing vertices. Local playable surfaces retain their calibrated material. */
export class Terrain24{
 readonly group=new T.Group();ready=false;error='';private materials:T.Material[]=[];private geometry:T.BufferGeometry[]=[];private campus:T.Mesh[]=[];private arrays:T.DataArrayTexture[]=[];private controls=0;private model:any;
 constructor(private assets:Assets24,private background:T.Group,private scene:T.Scene,private quality:Quality,private protectedRect=new T.Vector4(20,-20,270,190)){this.group.name='24A geographically controlled terrain materials';}
 private async array(kind:string,srgb:boolean){const size=this.quality==='low'?256:this.quality==='medium'?512:1024,data=new Uint8Array(size*size*4*4);for(const [i,id]of this.model.layer_order.entries()){const texture=await this.assets.texture('terrain/'+this.model.layers[id][kind],srgb),canvas=document.createElement('canvas');canvas.width=canvas.height=size;const c=canvas.getContext('2d')!;c.drawImage(texture.image,0,0,size,size);data.set(c.getImageData(0,0,size,size).data,i*size*size*4);await nextFrame24();}const t=new T.DataArrayTexture(data,size,size,4);t.colorSpace=srgb?T.SRGBColorSpace:T.NoColorSpace;t.wrapS=t.wrapT=T.RepeatWrapping;t.generateMipmaps=true;t.minFilter=T.LinearMipmapLinearFilter;t.magFilter=T.LinearFilter;t.anisotropy=this.quality==='low'?2:8;t.needsUpdate=true;this.arrays.push(t);return t;}
 async initialize(){this.model=await this.assets.json('terrain/terrain24.json');if(this.model.schema!=='bounverse.terrain-materials.v24')throw Error('24A terrain contract mismatch');const albedo=await this.array('albedo',true),normal=await this.array('normal',false),controls=this.model.control.chunks,cell=new Map<string,any>();for(const [id,c]of Object.entries<any>(controls))cell.set(id,c);
  // The renderer's 22A terrain is atlas-page batched. Split only its visual index
  // ranges into covered control cells; do not change a position or physical shape.
  for(const source of this.background.children){if(!(source instanceof T.Mesh)||!(source.material instanceof T.MeshStandardMaterial)||!source.material.map||source instanceof T.InstancedMesh)continue;const g=source.geometry,p=g.attributes.position,index=g.index;if(!index)continue;const buckets=new Map<string,number[]>();for(let i=0;i<index.count;i+=3){const a=index.getX(i),b=index.getX(i+1),c=index.getX(i+2),x=(p.getX(a)+p.getX(b)+p.getX(c))/3,z=(p.getZ(a)+p.getZ(b)+p.getZ(c))/3;if(Math.hypot(x-150,z-80)>3000)continue;const id=(Math.floor((x+500)/1000)*1000-500)+'_'+(Math.floor((z+500)/1000)*1000-500);if(!cell.has(id))continue;const list=buckets.get(id)??[];list.push(a,b,c);buckets.set(id,list);}
   for(const [id,indices]of buckets){const ctl=cell.get(id),geo=new T.BufferGeometry();for(const [key,a]of Object.entries(g.attributes))geo.setAttribute(key,a as T.BufferAttribute);geo.setIndex(indices);const b=ctl.bounds_xz;geo.boundingSphere=new T.Sphere(new T.Vector3((b[0]+b[2])/2,0,(b[1]+b[3])/2),900);const mesh=new T.Mesh(geo,await this.material(source.material,ctl,albedo,normal));mesh.receiveShadow=true;mesh.layers.enable(2);mesh.renderOrder=1;mesh.name='24A terrain control '+id;this.geometry.push(geo);this.group.add(mesh);await nextFrame24();}
  }
  const ctl=this.model.control.campus_rect;const candidates:T.Mesh[]=[];this.scene.traverse(o=>{if(!(o instanceof T.Mesh)||o instanceof T.InstancedMesh)return;let a:T.Object3D|null=o;while(a&&!a.userData.assetId)a=a.parent;if(/^terrain(?:_\\d+)?$/.test(o.name)&&!a?.userData.assetId)candidates.push(o);});
  for(const source of candidates){const geo=source.geometry.clone(),base=new T.MeshStandardMaterial({color:0x6f7a5a,roughness:.95}),overlay=new T.Mesh(geo,await this.material(base,ctl,albedo,normal));base.dispose();overlay.name='24A campus outer-terrain coat — playable area excluded';overlay.renderOrder=1;overlay.receiveShadow=true;source.add(overlay);this.geometry.push(geo);this.campus.push(overlay);}
  this.ready=true;
 }
 private async material(source:T.MeshStandardMaterial,control:any,albedo:T.DataArrayTexture,normal:T.DataArrayTexture){const t=await this.assets.texture('terrain/control/'+control.file);t.flipY=false;t.generateMipmaps=false;t.minFilter=T.LinearFilter;this.controls++;const m=new T.MeshStandardMaterial({map:source.map,color:source.color,roughness:source.roughness,side:source.side,vertexColors:source.vertexColors});m.polygonOffset=true;m.polygonOffsetFactor=-1;m.polygonOffsetUnits=-2;patchAerial24(m);const before=m.onBeforeCompile.bind(m),key=m.customProgramCacheKey(),b=control.bounds_xz;
  m.onBeforeCompile=(s,r)=>{before(s,r);Object.assign(s.uniforms,{terrainAlbedo24:{value:albedo},terrainNormal24:{value:normal},terrainControl24:{value:t},terrainZone24:{value:new T.Vector4(b[0],b[1],b[2]-b[0],b[3]-b[1])},terrainProtect24:{value:this.protectedRect},terrainTiles24:{value:this.model.layer_order.map((k:string)=>this.model.layers[k].tile_m)},terrainRough24:{value:this.model.layer_order.map((k:string)=>this.model.layers[k].roughness)}});
   s.vertexShader='varying vec3 terrainWorld24;\n'+s.vertexShader;s.vertexShader=s.vertexShader.replace('#include <worldpos_vertex>','#include <worldpos_vertex>\nterrainWorld24=(modelMatrix*vec4(transformed,1.)).xyz;');
   s.fragmentShader=`precision highp sampler2DArray;
    uniform sampler2DArray terrainAlbedo24,terrainNormal24;uniform sampler2D terrainControl24;uniform vec4 terrainZone24,terrainProtect24;uniform float terrainTiles24[4],terrainRough24[4];varying vec3 terrainWorld24;
    vec2 terrainHash24(vec2 p){return fract(sin(vec2(dot(p,vec2(127.1,311.7)),dot(p,vec2(269.5,183.3))))*43758.5453);}
    vec4 terrainNoTile24(sampler2DArray t,vec2 uv,float layer){vec2 c=floor(uv),f=fract(uv),dx=dFdx(uv),dy=dFdy(uv);f=f*f*(3.-2.*f);vec4 v=vec4(0.);for(int j=0;j<2;j++)for(int i=0;i<2;i++){vec2 h=terrainHash24(c+vec2(i,j));v+=(i==0?1.-f.x:f.x)*(j==0?1.-f.y:f.y)*textureGrad(t,vec3(uv+h*7.3,layer),dx,dy);}return v;}
    vec4 terrainSample24(sampler2DArray t,int k){float tile=terrainTiles24[k];return mix(terrainNoTile24(t,terrainWorld24.xz/tile,float(k)),terrainNoTile24(t,terrainWorld24.zx*vec2(-1.,1.)/(tile*4.3)+.37,float(k)),.35);}
   `+s.fragmentShader;
   s.fragmentShader=s.fragmentShader.replace('#include <clipping_planes_fragment>',`#include <clipping_planes_fragment>
    vec2 terrainUv24=(terrainWorld24.xz-terrainZone24.xy)/terrainZone24.zw;
    if(terrainWorld24.x>terrainProtect24.x&&terrainWorld24.z>terrainProtect24.y&&terrainWorld24.x<terrainProtect24.z&&terrainWorld24.z<terrainProtect24.w)discard;
    vec4 weights24=texture2D(terrainControl24,terrainUv24);float sum24=dot(weights24,vec4(1.));if(sum24<.004)discard;
    vec3 terrainColour24=vec3(0.),terrainN24=vec3(0.);float rough24=0.;float normalFade24=clamp(1.-distance(cameraPosition,terrainWorld24)/400.,0.,1.);
    for(int k=0;k<4;k++){float w=weights24[k];if(w>.003){terrainColour24+=w*terrainSample24(terrainAlbedo24,k).rgb;rough24+=w*terrainRough24[k];if(normalFade24>0.)terrainN24+=w*(terrainSample24(terrainNormal24,k).xyz*2.-1.);}}
    terrainColour24/=sum24;rough24/=sum24;`)
   .replace('#include <color_fragment>','#include <color_fragment>\ndiffuseColor.rgb=mix(diffuseColor.rgb,terrainColour24,clamp(sum24,0.,1.));')
   .replace('#include <roughnessmap_fragment>','#include <roughnessmap_fragment>\nroughnessFactor=mix(roughnessFactor,rough24,clamp(sum24,0.,1.));')
   .replace('#include <normal_fragment_maps>',`#include <normal_fragment_maps>
    if(normalFade24>0.){vec3 nw=normalize(inverseTransformDirection(normal,viewMatrix)),tn=normalize(terrainN24/sum24+vec3(0.,0.,.001));vec3 tangent=normalize(cross(abs(nw.z)>.99?vec3(1.,0.,0.):vec3(0.,0.,1.),nw)),bitangent=cross(nw,tangent);vec3 pn=normalize(tangent*tn.x*normalFade24-bitangent*tn.y*normalFade24+nw*max(tn.z,.2));normal=normalize(mix(normal,(viewMatrix*vec4(pn,0.)).xyz,clamp(sum24,0.,1.)));}`);
  };m.customProgramCacheKey=()=>key+':terrain24-array-coat';this.materials.push(m);return m;
 }
 setEnabled(value:boolean){this.group.visible=value;this.campus.forEach(m=>m.visible=value&&this.ready);}
 snapshot(){return{ready:this.ready,error:this.error,controlMaps:this.controls,overlays:this.group.children.length,campusOuterOverlays:this.campus.length,playableMaterialPreserved:true,physics:false,policy:'existing vertices; 4 PBR layers; controls within 3 km; local playable rectangle excluded to avoid published forest-floor artefact/sampler conflict'};}
 dispose(){this.campus.forEach(m=>m.removeFromParent());this.geometry.forEach(g=>g.dispose());this.materials.forEach(m=>m.dispose());this.arrays.forEach(t=>t.dispose());this.group.removeFromParent();}
}


