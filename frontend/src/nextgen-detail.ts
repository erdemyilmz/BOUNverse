import * as T from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import type {Campus} from './types';
import type {NextGenVegetation} from './nextgen-vegetation';
type Saved={map:T.Texture|null;normal:T.Texture|null;rough:T.Texture|null;ao:T.Texture|null;color:T.Color;normalScale:T.Vector2;roughness:number;aoIntensity:number;compile:T.Material['onBeforeCompile'];key:T.Material['customProgramCacheKey']};
const random=(n:number)=>{const s=Math.sin(n*12.9898+78.233)*43758.5453;return s-Math.floor(s);};
/** Reversible furniture PBR and ground microgeometry, never physical obstacles. */
export class NextGenDetail {
 readonly group=new T.Group();private enabled=false;private active=true;private started=false;private ready=false;private built=false;private error='';
 private wood?:{color:T.Texture;normal:T.Texture;arm:T.Texture};private soil?:{color:T.Texture;normal:T.Texture;arm:T.Texture};private saved=new Map<T.MeshStandardMaterial,Saved>();
 private textures:T.Texture[]=[];private geometries:T.BufferGeometry[]=[];private materials:T.Material[]=[];private patchCount=0;
 constructor(private data:Campus,private ground:(x:number,z:number)=>number|undefined,private plants:NextGenVegetation,private furniture=true){this.group.name='nextgen-ground-and-furniture-detail';this.group.visible=false;}
 register(root:T.Object3D){if(!this.furniture)return;root.traverse(o=>{if(!(o instanceof T.Mesh))return;for(const m of Array.isArray(o.material)?o.material:[o.material])if(m instanceof T.MeshStandardMaterial&&/wood|(?:^|_)(seat|table|bench_top)(?:_|$)/i.test(m.name)&&!this.saved.has(m)){this.saved.set(m,{map:m.map,normal:m.normalMap,rough:m.roughnessMap,ao:m.aoMap,color:m.color.clone(),normalScale:m.normalScale.clone(),roughness:m.roughness,aoIntensity:m.aoMapIntensity,compile:m.onBeforeCompile,key:m.customProgramCacheKey});if(this.enabled&&this.ready)this.apply(m);}});}
 private apply(m:T.MeshStandardMaterial){if(!this.wood)return;const old=this.saved.get(m)!;m.map=this.wood.color;m.normalMap=this.wood.normal;m.roughnessMap=m.aoMap=this.wood.arm;m.color.set(0xffffff);m.normalScale.setScalar(.25);m.roughness=1;m.aoMapIntensity=.45;
  m.onBeforeCompile=(shader,renderer)=>{old.compile.call(m,shader,renderer);shader.vertexShader=shader.vertexShader.replace('#include <uv_vertex>',`#include <uv_vertex>
   vec4 ngWoodPosition=vec4(position,1.0);
   #ifdef USE_INSTANCING
   ngWoodPosition=instanceMatrix*ngWoodPosition;
   #endif
   vec3 ngWoodWorld=(modelMatrix*ngWoodPosition).xyz;vec3 ngWoodN=abs(mat3(modelMatrix)*normal);vec2 ngWoodUv=(ngWoodN.y>max(ngWoodN.x,ngWoodN.z)?ngWoodWorld.xz:ngWoodN.x>ngWoodN.z?ngWoodWorld.zy:ngWoodWorld.xy)/.8;
   vMapUv=ngWoodUv;vNormalMapUv=ngWoodUv;vRoughnessMapUv=ngWoodUv;vAoMapUv=ngWoodUv;`);};
  m.customProgramCacheKey=()=>old.key.call(m)+':nextgen-weathered-wood';m.needsUpdate=true;
 }
 private restore(m:T.MeshStandardMaterial,s:Saved){m.map=s.map;m.normalMap=s.normal;m.roughnessMap=s.rough;m.aoMap=s.ao;m.color.copy(s.color);m.normalScale.copy(s.normalScale);m.roughness=s.roughness;m.aoMapIntensity=s.aoIntensity;m.onBeforeCompile=s.compile;m.customProgramCacheKey=s.key;m.needsUpdate=true;}
 setEnabled(enabled:boolean){this.enabled=enabled;this.group.visible=enabled;if(enabled&&!this.started)void this.load();for(const [m,s]of this.saved)if(enabled&&this.ready)this.apply(m);else this.restore(m,s);}
 private async load(){this.started=true;try{const loader=new T.TextureLoader();const maps=async(name:string)=>{const list=await Promise.all(['color','normal','arm'].map(async role=>{const t=await loader.loadAsync(`/environment/nextgen/materials/${name}/${role}.jpg`);t.wrapS=t.wrapT=T.RepeatWrapping;t.anisotropy=8;t.colorSpace=role==='color'?T.SRGBColorSpace:T.NoColorSpace;this.textures.push(t);return t;}));return {color:list[0],normal:list[1],arm:list[2]};};[this.wood,this.soil]=await Promise.all([maps('wood_table_001'),maps('brown_mud_03')]);if(!this.active){this.dispose();return;}this.ready=true;if(this.enabled)for(const m of this.saved.keys())this.apply(m);}catch(error){this.error=String(error);}}
 update(){if(!this.enabled||!this.ready||!this.plants.grassReady||this.built)return;this.built=true;this.buildGround();}
 private buildGround(){const parts:T.BufferGeometry[]=[],leaves:T.Matrix4[]=[];let seed=1;
  for(const tree of this.data.vegetation){const [x,,z]=tree.position;if(x<45||x>260||z< -25||z>165||!this.plants.isLawn(x,z))continue;const g=new T.CircleGeometry(.45+random(seed++)*.45,18),p=g.attributes.position;let valid=true;
   for(let i=0;i<p.count;i++){const px=p.getX(i)+x,pz=-p.getY(i)+z,h=this.ground(px,pz);if(h===undefined||!this.plants.isLawn(px,pz)){valid=false;break;}p.setXYZ(i,px,h+.004,pz);}
   if(valid){g.computeVertexNormals();parts.push(g);this.patchCount++;}else g.dispose();
   for(let k=0;k<5;k++){const angle=random(seed++)*6.283,radius=.5+random(seed++)*1.8,px=x+Math.cos(angle)*radius,pz=z+Math.sin(angle)*radius;if(!this.plants.isLawn(px,pz))continue;const h=this.ground(px,pz);if(h===undefined)continue;const size=.04+random(seed++)*.06;leaves.push(new T.Matrix4().compose(new T.Vector3(px,h+.012,pz),new T.Quaternion().setFromEuler(new T.Euler(-Math.PI/2,0,angle)),new T.Vector3(size,size*1.4,1)));}
  }
  if(parts.length){const geometry=mergeGeometries(parts,false)!;parts.forEach(p=>p.dispose());this.geometries.push(geometry);const maps=this.soil!,material=new T.MeshStandardMaterial({name:'nextgen-natural-soil',map:maps.color,normalMap:maps.normal,normalScale:new T.Vector2(.45,.45),roughnessMap:maps.arm,aoMap:maps.arm,aoMapIntensity:.5,roughness:1,metalness:0,polygonOffset:true,polygonOffsetFactor:-1,polygonOffsetUnits:-1});
   material.onBeforeCompile=shader=>{shader.fragmentShader=shader.fragmentShader.replace('#include <roughnessmap_fragment>','#include <roughnessmap_fragment>\nroughnessFactor=max(.9,roughnessFactor);');shader.fragmentShader=shader.fragmentShader.replace('#include <clipping_planes_fragment>',`#include <clipping_planes_fragment>
    float ngSoilEdge=1.0-smoothstep(.34,.5,length(vMapUv-vec2(.5)));float ngSoilNoise=fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));if(ngSoilNoise>ngSoilEdge)discard;`);};material.customProgramCacheKey=()=> 'nextgen-soil-feather';this.materials.push(material);const mesh=new T.Mesh(geometry,material);mesh.receiveShadow=true;this.group.add(mesh);
  }
  if(leaves.length){const texture=new T.TextureLoader().load('/environment/vegetation/oak.png');texture.colorSpace=T.SRGBColorSpace;this.textures.push(texture);const geometry=new T.PlaneGeometry(1,1),material=new T.MeshStandardMaterial({map:texture,color:0x9d864f,alphaTest:.5,side:T.DoubleSide,roughness:.95,metalness:0});this.materials.push(material);this.geometries.push(geometry);const mesh=new T.InstancedMesh(geometry,material,leaves.length);leaves.forEach((m,i)=>mesh.setMatrixAt(i,m));mesh.receiveShadow=true;mesh.computeBoundingSphere();this.group.add(mesh);}
 }
 release(root:T.Object3D){root.traverse(o=>{if(o instanceof T.Mesh)for(const m of Array.isArray(o.material)?o.material:[o.material])if(m instanceof T.MeshStandardMaterial){const s=this.saved.get(m);if(s){this.restore(m,s);this.saved.delete(m);}}});}
 snapshot(){return {ready:this.ready,error:this.error,woodMaterials:this.saved.size,soilPatches:this.patchCount,groundMicrodetailBuilt:this.built,collisionGeometryUnchanged:true};}
 dispose(){this.active=false;for(const [m,s]of this.saved)this.restore(m,s);this.saved.clear();this.group.traverse(o=>{if(o instanceof T.InstancedMesh)o.dispose();});this.geometries.forEach(g=>g.dispose());this.materials.forEach(m=>m.dispose());this.textures.forEach(t=>t.dispose());this.group.removeFromParent();}
}
