import {siteFetch} from "./site";
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import type {Campus} from './types';
export type TreeAppearance='broadleaf'|'umbrella'|'conifer';
export function stableSeed(id:string){let h=2166136261;for(const c of id)h=Math.imul(h^c.charCodeAt(0),16777619);return h>>>0;}
/** Unknown records receive visual variety, not an inferred botanical identification. */
export function treeAppearance(type:string,id:string):TreeAppearance {
  if(/umbrella/.test(type))return 'umbrella';
  if(/pine|conifer|needle/.test(type))return 'conifer';
  if(/broadleaf|shrub/.test(type))return 'broadleaf';
  const n=stableSeed(id)%10;return n<7?'broadleaf':n<9?'umbrella':'conifer';
}
export function lodRanges(distance:number,near:number,far:number):[number,number][] {
  const a=T.MathUtils.smoothstep(distance,near*.88,near*1.12),b=T.MathUtils.smoothstep(distance,far*.9,far*1.1);
  return [[0,1-a],[1-a,1-b],[1-b,1]];
}
type Model={id:string;style:TreeAppearance;variant:number;leaf:string;url:string;impostor:{width:number;height:number;url:string}};
type Plant={position:T.Vector3;matrix:T.Matrix4;color:T.Color;model:number};
type Batch={mesh:T.InstancedMesh;range:T.InstancedBufferAttribute;model:number;tier:number;count:number};
const noise='float envDither(vec2 p){return fract(52.9829189*fract(dot(p,vec2(0.06711056,0.00583715))));}';
function fadeMaterial(material:T.Material,impostor=false,height=0,wind?:{time:{value:number};strength:{value:number}},foliage=false,sun?:{value:T.Vector3}){
  material.onBeforeCompile=shader=>{
    if(wind)Object.assign(shader.uniforms,{envWindTime:wind.time,envWindStrength:wind.strength,envFoliageSun:sun??{value:new T.Vector3(0,1,0)}});
    shader.vertexShader='attribute vec2 envLodRange;varying vec2 vEnvLodRange;'+(impostor?'varying float envAtlasFrame;':'')+'\n'+shader.vertexShader;
    shader.vertexShader=shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\nvEnvLodRange=envLodRange;');
    if(wind&&!impostor){shader.vertexShader='uniform float envWindTime;uniform float envWindStrength;\n'+shader.vertexShader;shader.vertexShader=shader.vertexShader.replace('#include <begin_vertex>',`#include <begin_vertex>
      float windPhase=instanceMatrix[3].x*.13+instanceMatrix[3].z*.19;
      float windWeight=pow(clamp(position.y/12.0,0.0,1.0),2.0);
      transformed.xz+=vec2(sin(envWindTime*.8+windPhase),cos(envWindTime*.61+windPhase))*windWeight*envWindStrength;
      ${foliage?'transformed.x+=sin(envWindTime*2.1+position.x*3.0+position.z*1.7+windPhase)*windWeight*envWindStrength*.12;':''}`);}
    if(foliage&&wind){shader.fragmentShader='uniform vec3 envFoliageSun;\n'+shader.fragmentShader;shader.fragmentShader=shader.fragmentShader.replace('#include <lights_fragment_end>',`#include <lights_fragment_end>
      vec3 foliageLight=normalize(mat3(viewMatrix)*envFoliageSun);
      float foliageTransmission=pow(clamp(dot(-normal,foliageLight),0.0,1.0),2.0)*.12;
      reflectedLight.directDiffuse+=diffuseColor.rgb*vec3(1.0,.96,.84)*foliageTransmission;`);}
    if(impostor){
      shader.vertexShader=shader.vertexShader.replace('#include <project_vertex>',`
       vec4 envCenter=modelMatrix*instanceMatrix*vec4(0.0,0.0,0.0,1.0);
       vec3 envToCamera=cameraPosition-envCenter.xyz;
       vec3 envDirection=normalize(vec3(envToCamera.x+0.00001,0.0,envToCamera.z));
       vec3 envRight=vec3(envDirection.z,0.0,-envDirection.x);
       float envScale=length(instanceMatrix[0].xyz);float envHeightScale=length(instanceMatrix[1].xyz);
       float envYaw=atan(instanceMatrix[2].x,instanceMatrix[2].z);
       float envAngle=atan(envDirection.x,envDirection.z)-envYaw;
       envAtlasFrame=mod(floor(envAngle/0.785398163+0.5)+8.0,8.0);
       vec3 envBillboard=envCenter.xyz+envRight*position.x*envScale+vec3(0.0,position.y*envHeightScale,0.0);
       if(envToCamera.y>length(envToCamera.xz)*1.2){
         envAtlasFrame=8.0;
         vec3 envTopRight=vec3(cos(envYaw),0.0,-sin(envYaw));
         vec3 envTopUp=vec3(-sin(envYaw),0.0,-cos(envYaw));
         envBillboard=envCenter.xyz+(envTopRight*position.x+envTopUp*(position.y-${(height/2).toFixed(6)}))*envScale+vec3(0.0,${(height*.7).toFixed(6)}*envHeightScale,0.0);
       }
       vec4 mvPosition=viewMatrix*vec4(envBillboard,1.0);gl_Position=projectionMatrix*mvPosition;`);
      shader.fragmentShader='varying float envAtlasFrame;\n'+shader.fragmentShader;
      shader.fragmentShader=shader.fragmentShader.replace('#include <map_fragment>',`vec4 sampledDiffuseColor=texture2D(map,vec2((vMapUv.x+envAtlasFrame)/9.0,vMapUv.y));diffuseColor*=sampledDiffuseColor;`);
    }
    shader.fragmentShader='varying vec2 vEnvLodRange;'+noise+'\n'+shader.fragmentShader;
    shader.fragmentShader=shader.fragmentShader.replace('#include <clipping_planes_fragment>',`#include <clipping_planes_fragment>\nfloat envNoise=envDither(gl_FragCoord.xy);if(envNoise<vEnvLodRange.x||envNoise>=vEnvLodRange.y)discard;`);
  };
  material.customProgramCacheKey=()=>`environment-tree-fade-wind-v3-${impostor}-${height}-${foliage}-${!!wind}`;
}

export class EnvironmentVegetation {
  readonly group=new T.Group();
  ready=false;error='';loadMs=0;
  private wind={time:{value:0},strength:{value:.12}};
  readonly sunDirection={value:new T.Vector3(0,1,0)};
  private active=true;private plants:Plant[]=[];private batches:Batch[]=[];private textures:T.Texture[]=[];
  private last=new T.Vector3(Infinity,Infinity,Infinity);private elapsed=0;private near=42;private far=130;private shadows=true;private anisotropy=8;
  private geometries=new Set<T.BufferGeometry>();private materials=new Set<T.Material>();
  private modelCounts:number[]=[];private replacement?:(position:T.Vector3)=>boolean;
  setVisualReplacement(predicate?:((position:T.Vector3)=>boolean)){this.replacement=predicate;this.last.setScalar(Infinity);}
  invalidateVisuals(){this.last.setScalar(Infinity);}
  constructor(private data:Campus){this.group.name='environment-instanced-vegetation';if(data.vegetation.length)void this.load();else this.ready=true;}
  private async load(){
    const start=performance.now();try{
      const records:Model[]=await (await siteFetch('/environment/vegetation/models.json')).json();const loader=new T.TextureLoader(),cache=new Map<string,Promise<T.Texture>>();
      const texture=(url:string,color=false)=>{if(!cache.has(url))cache.set(url,(async()=>{const t=await loader.loadAsync('/environment/'+url);if(color)t.colorSpace=T.SRGBColorSpace;t.anisotropy=this.anisotropy;this.textures.push(t);return t;})());return cache.get(url)!;};
      const [bark,normal,arm]=await Promise.all([texture('vegetation/bark-color.jpg',true),texture('vegetation/bark-normal.jpg'),texture('vegetation/bark-arm.jpg')]);
      bark.wrapS=bark.wrapT=normal.wrapS=normal.wrapT=arm.wrapS=arm.wrapT=T.RepeatWrapping;
      this.data.vegetation.forEach(v=>{
        const h=stableSeed(v.id),style=treeAppearance(v.type,v.id),model=records.findIndex(r=>r.style===style&&r.variant===h%2);
        const scalar=v.type==='shrub'?.16+(h%35)/1000:.85+(h%31)/100;
        const width=scalar*(.9+((h>>>8)%21)/100),height=scalar*(.94+((h>>>16)%13)/100);
        const matrix=new T.Matrix4().compose(new T.Vector3(...v.position),new T.Quaternion().setFromAxisAngle(T.Object3D.DEFAULT_UP,(h%6283)/1000),new T.Vector3(width,height,width));
        this.plants.push({position:new T.Vector3(...v.position),matrix,color:new T.Color().setRGB(.86+(h%20)/100,.92+(h%12)/100,.8+(h%20)/100),model});
      });
      this.modelCounts=records.map((_,i)=>this.plants.filter(p=>p.model===i).length);
      await Promise.all(records.map(async(record,model)=>{
        const [gltf,leaf,atlas]=await Promise.all([new GLTFLoader().loadAsync('/environment/'+record.url),texture('vegetation/'+record.leaf+'.png',true),texture(record.impostor.url,true)]);
        const parts:T.Mesh[]=[];gltf.scene.traverse(o=>{if(o instanceof T.Mesh)parts.push(o);});
        for(let tier=0;tier<3;tier++){
          const capacity=Math.max(1,this.modelCounts[model]);
          const sources=tier===2?[null]:parts;
          for(const source of sources){
            let geometry:T.BufferGeometry,material:T.Material;
            if(source){geometry=source.geometry.clone();const foliage=source.name==='foliage';
              if(tier===1&&foliage){
                geometry.computeBoundingBox();const box=geometry.boundingBox!,center=box.getCenter(new T.Vector3()),half=box.getSize(new T.Vector3()).multiplyScalar(.5),p=geometry.attributes.position;
                const original=geometry.index!.array,indices:number[]=[];
                for(let i=0;i<original.length;i+=12){
                  const ids=new Set<number>();for(let k=0;k<12&&i+k<original.length;k++)ids.add(original[i+k]);
                  const leafCenter=new T.Vector3();for(const id of ids)leafCenter.add(new T.Vector3().fromBufferAttribute(p,id));leafCenter.divideScalar(ids.size).sub(center).divide(half);
                  // Keep the canopy boundary and tip cards; thin only the interior.
                  const boundary=leafCenter.x*leafCenter.x+leafCenter.z*leafCenter.z>.5||Math.abs(leafCenter.y)>.7;
                  if(boundary||(i/12)%2===0)for(let k=0;k<12&&i+k<original.length;k++)indices.push(original[i+k]);
                }
                geometry.setIndex(indices);
              }
              material=foliage?new T.MeshStandardMaterial({name:'environment-foliage',map:leaf,alphaTest:.38,side:T.DoubleSide,roughness:.86,color:0xe6eddf}):new T.MeshStandardMaterial({name:'environment-bark',map:bark,normalMap:normal,normalScale:new T.Vector2(.55,.55),roughnessMap:arm,aoMap:arm,aoMapIntensity:.6,roughness:1});
            }else{geometry=new T.PlaneGeometry(record.impostor.width,record.impostor.height);geometry.translate(0,record.impostor.height/2,0);material=new T.MeshBasicMaterial({name:'environment-multiview-tree',map:atlas,alphaTest:.3,side:T.DoubleSide,toneMapped:true});}
            const range=new T.InstancedBufferAttribute(new Float32Array(capacity*2),2);geometry.setAttribute('envLodRange',range);fadeMaterial(material,tier===2,tier===2?record.impostor.height:0,this.wind,source?.name==='foliage',this.sunDirection);
            const mesh=new T.InstancedMesh(geometry,material,capacity);mesh.userData.photographicImpostor=tier===2;mesh.count=0;mesh.frustumCulled=false;mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);mesh.instanceColor=new T.InstancedBufferAttribute(new Float32Array(capacity*3).fill(1),3);mesh.castShadow=tier<2;mesh.receiveShadow=tier<2;
            if(source){const depth=new T.MeshDepthMaterial({depthPacking:T.RGBADepthPacking,map:source.name==='foliage'?leaf:null,alphaTest:source.name==='foliage'?.38:0,side:T.DoubleSide});fadeMaterial(depth,false,0,this.wind,source.name==='foliage');mesh.customDepthMaterial=depth;this.materials.add(depth);}
            this.geometries.add(geometry);this.materials.add(material);this.batches.push({mesh,range,model,tier,count:0});
            if(this.active)this.group.add(mesh);
          }
        }
        parts.forEach(p=>{p.geometry.dispose();(Array.isArray(p.material)?p.material:[p.material]).forEach(m=>m.dispose());});
      }));
      if(!this.active){this.dispose();return;}this.ready=true;this.loadMs=performance.now()-start;
    }catch(e){this.error=String(e);}
  }
  setQuality(near:number,far:number,shadows:boolean,anisotropy:number){this.near=near;this.far=far;this.shadows=shadows;this.anisotropy=anisotropy;this.textures.forEach(t=>{t.anisotropy=anisotropy;t.needsUpdate=true;});this.last.setScalar(Infinity);}
  setWind(enabled:boolean){this.wind.strength.value=enabled?.12:0;}
  update(position:T.Vector3,dt:number){
    this.wind.time.value+=dt;if(!this.ready)return;this.elapsed+=dt;if(position.distanceToSquared(this.last)<.25&&this.elapsed<.25)return;this.last.copy(position);this.elapsed=0;
    this.batches.forEach(b=>b.count=0);
    for(const plant of this.plants){const distance=position.distanceTo(plant.position),ranges=lodRanges(distance,this.near,this.far),end=1-T.MathUtils.smoothstep(distance,620,760);
      if(end===0||this.replacement?.(plant.position))continue;
      for(const b of this.batches){if(b.model!==plant.model)continue;const [lo,hi]=ranges[b.tier];if(hi-lo<.001)continue;const i=b.count++;b.mesh.setMatrixAt(i,plant.matrix);b.mesh.setColorAt(i,plant.color);b.range.setXY(i,lo,lo+(hi-lo)*end);}
    }
    this.batches.forEach(b=>{b.mesh.count=b.count;b.mesh.visible=b.count>0;b.mesh.castShadow=this.shadows&&b.tier<2;b.mesh.instanceMatrix.needsUpdate=true;if(b.mesh.instanceColor)b.mesh.instanceColor.needsUpdate=true;b.range.needsUpdate=true;});
  }
  snapshot(){return {ready:this.ready,error:this.error,loadMs:this.loadMs,plants:this.plants.length,appearances:['broadleaf','umbrella','conifer'],windAmplitude:this.wind.strength.value,windClock:this.wind.time.value,nearDistance:this.near,farDistance:this.far,batches:this.batches.filter(b=>b.count>0).length,instancesByTier:[0,1,2].map(t=>this.batches.filter(b=>b.tier===t).reduce((n,b)=>n+b.count/(t===2?1:2),0))};}
  dispose(){this.active=false;this.group.removeFromParent();this.geometries.forEach(g=>g.dispose());this.materials.forEach(m=>m.dispose());this.textures.forEach(t=>t.dispose());this.group.clear();}
}
