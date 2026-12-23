import type {ProductionStore,ProductionAsset} from './production-assets';
import {LivingMeadow} from './living-meadow';
import {EnvironmentWind} from './environment-wind';
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {MeshoptDecoder} from 'three/addons/libs/meshopt_decoder.module.js';
import type {Campus} from './types';
import type {Quality} from './environment-lighting';
import {stableSeed,treeAppearance} from './environment-vegetation';
import {hedgeRegions} from './hedge-regions';
import {hardSurfaceAt} from './ground-cover';
import {GrassExclusionIndex} from './grass-exclusions';

type Part={geometry:T.BufferGeometry;material:T.Material|T.Material[]};
type Plant={matrix:T.Matrix4;position:T.Vector3;pine:boolean;seed:number};
type Batch={mesh:T.InstancedMesh;part:Part;tier:number;pine:boolean;capacity:number};
type Hedge={source:T.Mesh;parts:T.InstancedMesh[];instances:T.Matrix4[];visible:boolean;original:T.Material|T.Material[];core:T.Material|T.Material[]};
const up=new T.Vector3(0,1,0);
const hash=(x:number,z:number)=>{let h=Math.imul(x|0,374761393)^Math.imul(z|0,668265263);h=Math.imul(h^(h>>>13),1274126177);return ((h^(h>>>16))>>>0)/4294967296;};

/** Detailed licensed plants, attached after collision creation. No physics mutations. */
export class NextGenVegetation {
 readonly group=new T.Group();ready=false;error='';loadMs=0;grassReady=false;
 private started=false;private active=true;private enabled=false;private quality:Quality='medium';
 private meadow?:LivingMeadow;private clock={value:0};private windStrength={value:1};setWind(enabled:boolean){this.windStrength.value=Number(enabled);this.options.wind?.configure({enabled});}private grassRange={value:30};
 private models=new Map<string,Part[]>();private batches:Batch[]=[];private plants:Plant[]=[];
 private shrubs:{mesh:T.InstancedMesh;plants:{matrix:T.Matrix4;position:T.Vector3}[]}[]=[];
 private roots=new Set<T.Object3D>();private hedges=new Map<T.Object3D,Hedge[]>();
 private grassChunks:{mesh:T.InstancedMesh;centre:T.Vector3}[]=[];
 private geometries=new Set<T.BufferGeometry>();private materials=new Set<T.Material>();private textures=new Set<T.Texture>();
 private last=new T.Vector3(Infinity,0,0);private elapsed=0;
 private camera?:T.Camera;private frustum=new T.Frustum();private lastRotation=new T.Quaternion();
 private exclusion?:GrassExclusionIndex;private terrain?:T.Mesh;private land?:{pixels:Uint8ClampedArray;width:number;height:number;u:T.Vector3;v:T.Vector3};
 constructor(private data:Campus,private ground:(x:number,z:number)=>number|undefined,private options:{grassOnly?:boolean;wind?:EnvironmentWind}={}){this.group.name='nextgen-detailed-vegetation';this.group.visible=false;if(options.wind){this.meadow=new LivingMeadow(options.wind,ground,(x,z)=>this.isLawn(x,z),data);this.group.add(this.meadow.group);}}
 attachNative(store:ProductionStore,assets:ProductionAsset[],prepare?:(mesh:T.InstancedMesh)=>Promise<void>){void this.meadow?.attachNative(store,assets,prepare);}
 setEnabled(enabled:boolean){this.enabled=enabled;this.group.visible=enabled;if(enabled&&!this.started)void this.load();this.updateHedges();}
 setQuality(quality:Quality){this.quality=quality;this.meadow?.setQuality(quality);this.grassRange.value=quality==='ultra'?55:quality==='low'?18:quality==='high'?38:28;this.last.setScalar(Infinity);}
 setCamera(camera:T.Camera){this.camera=camera;}
 private async load(){this.started=true;const start=performance.now();try{
  if(this.options.grassOnly){this.exclusion=new GrassExclusionIndex(this.data);this.ready=true;void this.buildGrass();this.loadMs=performance.now()-start;return;}
  const loader=new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  await Promise.all(['tree_small_02','pine_sapling_small'].flatMap(name=>[0,1].map(async tier=>{
   const model=await loader.loadAsync(`/environment/nextgen/vegetation/${name}-lod${tier}.glb`);
   // These publications contain a display row of variants, not a single plant.
   if(name!=='tree_small_02')model.scene.children.slice(1).forEach(o=>o.removeFromParent());model.scene.updateMatrixWorld(true);
   const box=new T.Box3().setFromObject(model.scene),centre=box.getCenter(new T.Vector3()),height=box.max.y-box.min.y;
   const normalize=new T.Matrix4().makeScale(1/height,1/height,1/height).multiply(new T.Matrix4().makeTranslation(-centre.x,-box.min.y,-centre.z));
   const parts:Part[]=[];model.scene.traverse(o=>{if(!(o instanceof T.Mesh))return;const geometry=o.geometry.clone(),p=geometry.attributes.position,points=new Float32Array(p.count*3);for(let i=0;i<p.count;i++){points[i*3]=p.getX(i);points[i*3+1]=p.getY(i);points[i*3+2]=p.getZ(i);}geometry.setAttribute('position',new T.BufferAttribute(points,3));geometry.applyMatrix4(normalize.clone().multiply(o.matrixWorld));this.geometries.add(geometry);
    const materials=(Array.isArray(o.material)?o.material:[o.material]).map(m=>{if(m instanceof T.MeshStandardMaterial){m.roughness=1;m.metalness=0;m.envMapIntensity=.8;m.aoMapIntensity=.45;m.normalScale.setScalar(.3);m.side=T.DoubleSide;if(m.transparent){m.transparent=false;m.alphaTest=.35;m.depthWrite=true;}for(const key of ['map','normalMap','roughnessMap','metalnessMap','aoMap'] as const){const t=m[key];if(t){t.anisotropy=8;this.textures.add(t);}}this.wind(m,false);}this.materials.add(m);return m;});
    parts.push({geometry,material:Array.isArray(o.material)?materials:materials[0]});o.geometry.dispose();
   });this.models.set(`${name}-${tier}`,parts);
  })));
  if(!this.active){this.dispose();return;}this.buildHedgeCanopy();this.buildTrees();this.ready=true;for(const root of this.roots)this.buildHedges(root);void this.buildGrass();this.loadMs=performance.now()-start;
 }catch(error){this.error=String(error);}}
 private wind(material:T.Material,grass:boolean){
  material.onBeforeCompile=shader=>{shader.uniforms.ngWindTime=this.clock;shader.uniforms.ngWindStrength=this.windStrength;shader.uniforms.ngGrassRange=this.grassRange;
   shader.vertexShader='uniform float ngWindTime;uniform float ngWindStrength;uniform float ngGrassRange;varying float ngPlantDistance;\n'+shader.vertexShader;
   shader.vertexShader=shader.vertexShader.replace('#include <begin_vertex>',`#include <begin_vertex>
    vec3 ngCentre=(modelMatrix*instanceMatrix*vec4(0,0,0,1)).xyz;ngPlantDistance=distance(cameraPosition,ngCentre);
    float ngWeight=pow(clamp(position.y,0.0,1.0),2.0);float ngPhase=ngCentre.x*.37+ngCentre.z*.23;
    transformed.x+=sin(ngWindTime*1.1+ngPhase+position.y*1.9)*ngWeight*${grass?'.065':'.012'}*ngWindStrength;
    transformed.z+=cos(ngWindTime*.83+ngPhase)*ngWeight*${grass?'.035':'.008'}*ngWindStrength;`);
   if(grass){shader.fragmentShader='uniform float ngGrassRange;varying float ngPlantDistance;\n'+shader.fragmentShader;shader.fragmentShader=shader.fragmentShader.replace('#include <clipping_planes_fragment>',`#include <clipping_planes_fragment>
    float ngFade=1.0-smoothstep(ngGrassRange-7.0,ngGrassRange,ngPlantDistance);float ngNoise=fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));if(ngNoise>ngFade)discard;`);}
  };material.customProgramCacheKey=()=>`nextgen-plant-wind-${grass}`;
 }
 private buildTrees(){
  for(const record of this.data.vegetation){if(record.type==='shrub')continue;const seed=stableSeed(record.id),style=treeAppearance(record.type,record.id),pine=style==='conifer';
   const height=(pine?8.5:style==='umbrella'?8:9)*( .83+(seed%37)/100),width=style==='umbrella'?1.35:.9+(seed%23)/100;
   const position=new T.Vector3(...record.position),matrix=new T.Matrix4().compose(position,new T.Quaternion().setFromAxisAngle(up,(seed%6283)/1000),new T.Vector3(height*width,height,height*width));
   this.plants.push({position,matrix,pine,seed});
  }
  for(const pine of [false,true])for(const tier of [0,1])for(const part of this.models.get(`${pine?'pine_sapling_small':'tree_small_02'}-${tier}`)??[]){
   const capacity=Math.max(1,this.plants.filter(p=>p.pine===pine).length),mesh=new T.InstancedMesh(part.geometry,part.material,capacity);mesh.count=0;mesh.castShadow=true;mesh.receiveShadow=true;mesh.name=`nextgen-${pine?'pine':'broadleaf'}-lod${tier}`;this.group.add(mesh);this.batches.push({mesh,part,tier,pine,capacity});
  }
 }
 register(root:T.Object3D){if(this.roots.has(root))return;this.roots.add(root);root.traverse(o=>{if(o instanceof T.Mesh&&o.name==='terrain'){this.terrain=o;void this.readLandcover(o);}});if(this.ready&&!this.options.grassOnly)this.buildHedges(root);}
 private async readLandcover(mesh:T.Mesh){try{
  const texture=await new T.TextureLoader().loadAsync('/campus/textures/landcover.png');if(!this.active){texture.dispose();return;}
  const image=texture.image as HTMLImageElement,canvas=document.createElement('canvas');canvas.width=image.width;canvas.height=image.height;const ctx=canvas.getContext('2d',{willReadFrequently:true})!;ctx.drawImage(image,0,0);texture.dispose();
  const positions=mesh.geometry.attributes.position,uv=mesh.geometry.attributes.uv;if(!uv)return;mesh.updateWorldMatrix(true,false);
  const indices=[0,Math.floor(positions.count*.37),Math.floor(positions.count*.79)];let matrix:T.Matrix3|undefined;
  // Pick three non-collinear source vertices; UVs are the authored landcover registration.
  for(let attempt=0;attempt<20;attempt++){indices[1]=Math.floor(positions.count*(.17+attempt*.031));indices[2]=Math.floor(positions.count*(.58+attempt*.017));const p=indices.map(i=>new T.Vector3().fromBufferAttribute(positions,i).applyMatrix4(mesh.matrixWorld));const m=new T.Matrix3().set(p[0].x,p[0].z,1,p[1].x,p[1].z,1,p[2].x,p[2].z,1);if(Math.abs(m.determinant())>1){matrix=m.invert();break;}}
  if(!matrix)return;const u=new T.Vector3(...indices.map(i=>uv.getX(i)) as [number,number,number]).applyMatrix3(matrix),v=new T.Vector3(...indices.map(i=>uv.getY(i)) as [number,number,number]).applyMatrix3(matrix);
  this.land={pixels:ctx.getImageData(0,0,image.width,image.height).data,width:image.width,height:image.height,u,v};if(this.ready&&!this.grassReady)void this.buildGrass();
 }catch{/* Missing landcover means no guessed lawn geometry. */}}
 private green(x:number,z:number){const l=this.land;if(!l)return false;const u=l.u.x*x+l.u.y*z+l.u.z,v=l.v.x*x+l.v.y*z+l.v.z;if(u<0||v<0||u>1||v>1)return false;
  const i=(Math.min(l.height-1,Math.floor(v*l.height))*l.width+Math.min(l.width-1,Math.floor(u*l.width)))*4;const r=l.pixels[i],g=l.pixels[i+1],b=l.pixels[i+2];return g-r>8&&g-b>7;
 }
 isLawn(x:number,z:number){return this.green(x,z)&&!this.buildingOrPath(x,z);}
 private buildingOrPath(x:number,z:number){
  if(this.exclusion)return this.exclusion.blocked(x,z);
  if(hardSurfaceAt(this.data.areas??[],x,z))return true;
  for(const b of this.data.buildings){let inside=false;for(let i=0,j=b.footprint.length-1;i<b.footprint.length;j=i++){const a=b.footprint[i],c=b.footprint[j];if((a[1]>z)!==(c[1]>z)&&x<(c[0]-a[0])*(z-a[1])/(c[1]-a[1])+a[0])inside=!inside;}if(inside)return true;}
  for(const path of this.data.paths)for(let i=1;i<path.points.length;i++){const a=path.points[i-1],b=path.points[i],dx=b[0]-a[0],dz=b[2]-a[2],u=T.MathUtils.clamp(((x-a[0])*dx+(z-a[2])*dz)/(dx*dx+dz*dz||1),0,1);if(Math.hypot(x-a[0]-dx*u,z-a[2]-dz*u)<path.width/2+.3)return true;}return false;
 }
 private grassBuilding=false;
 private buildHedgeCanopy(){const leaf=this.models.get('tree_small_02-1')?.find(p=>(Array.isArray(p.material)?p.material:[p.material]).some(m=>/leav|foliage/i.test(m.name)));if(!leaf)return;
  const geometry=leaf.geometry.clone();geometry.computeBoundingBox();const box=geometry.boundingBox!,centre=box.getCenter(new T.Vector3()),height=box.max.y-box.min.y;geometry.translate(-centre.x,-box.min.y,-centre.z);geometry.scale(1/height,1/height,1/height);this.geometries.add(geometry);this.models.set('hedge-canopy',[{geometry,material:leaf.material}]);
  const plants=this.data.vegetation.filter(p=>p.type==='shrub').map(p=>{const h=stableSeed(p.id),position=new T.Vector3(...p.position),size=.9+(h%45)/100;return {position,matrix:new T.Matrix4().compose(position,new T.Quaternion().setFromAxisAngle(up,h%6283/1000),new T.Vector3(size,size,size))};});
  if(plants.length){const mesh=new T.InstancedMesh(geometry,leaf.material,plants.length);mesh.count=0;mesh.name='nextgen-registered-shrubs';mesh.castShadow=mesh.receiveShadow=true;this.group.add(mesh);this.shrubs.push({mesh,plants});}
 }
 private async buildGrass(){if(this.grassBuilding||this.grassReady||!this.land||!this.ready)return;this.grassBuilding=true;if(this.meadow){await this.meadow.build();this.grassReady=this.meadow.ready;this.grassBuilding=false;return;}
  // Curved/tapered geometry represents short maintained lawn, rather than
  // instancing a library display row of wild/dead/seedling specimens.
  const positions:number[]=[],uv:number[]=[],indices:number[]=[];
  for(let blade=0;blade<28;blade++){const angle=hash(blade,91)*Math.PI*2,radius=Math.sqrt(hash(blade,17))*2.7,bx=Math.cos(angle)*radius,bz=Math.sin(angle)*radius,height=.55+hash(blade,33)*.45,width=.035+hash(blade,69)*.055,bend=.15+hash(blade,71)*.45,start=positions.length/3;
   for(let row=0;row<=4;row++){const t=row/4,w=width*(1-t)+.001;for(const side of [-1,1]){positions.push(bx+Math.cos(angle)*bend*t*t+Math.sin(angle)*w*side,height*t,bz+Math.sin(angle)*bend*t*t-Math.cos(angle)*w*side);uv.push((side+1)/2,t);}if(row<4){const i=start+row*2;indices.push(i,i+1,i+2,i+1,i+3,i+2);}}
  }
  const geometry=new T.BufferGeometry();geometry.setAttribute('position',new T.Float32BufferAttribute(positions,3));geometry.setAttribute('uv',new T.Float32BufferAttribute(uv,2));geometry.setIndex(indices);geometry.computeVertexNormals();this.geometries.add(geometry);
  const material=new T.MeshStandardMaterial({name:'nextgen-curved-lawn-blades',color:0x688443,roughness:.96,metalness:0,side:T.DoubleSide,envMapIntensity:.8});this.wind(material,true);this.materials.add(material);
  const buckets=new Map<string,T.Matrix4[]>();let probes=0;
  const spacing=this.options.grassOnly?.46:.65;
  for(let z=-25;z<165;z+=spacing)for(let x=45;x<260;x+=spacing){
   if(!this.active)return;if(++probes%350===0)await new Promise<void>(r=>setTimeout(r,0));
   const px=x+(hash(Math.round(x*100),Math.round(z*100))-.5)*.62,pz=z+(hash(Math.round(z*37),Math.round(x*61))-.5)*.62;
   if(!this.green(px,pz)||this.buildingOrPath(px,pz))continue;const height=this.ground(px,pz);if(height===undefined)continue;
   const h=.10+hash(Math.round(px*91),Math.round(pz*77))*.06,scale=h*(.8+hash(Math.round(px*12),Math.round(pz*13))*.4),matrix=new T.Matrix4().compose(new T.Vector3(px,height+.002,pz),new T.Quaternion().setFromAxisAngle(up,hash(Math.round(px*63),Math.round(pz*61))*Math.PI*2),new T.Vector3(scale,h,scale));
   const key=`${Math.floor(px/8)},${Math.floor(pz/8)}`;if(!buckets.has(key))buckets.set(key,[]);buckets.get(key)!.push(matrix);
  }
  if(!this.active)return;for(const [key,matrices]of buckets){const [x,z]=key.split(',').map(Number),mesh=new T.InstancedMesh(geometry,material,matrices.length);matrices.forEach((m,i)=>{mesh.setMatrixAt(i,m);const n=hash(x*100+i,z*80);mesh.setColorAt(i,new T.Color().setRGB(.75+n*.18,.85+n*.12,.65+n*.15));});mesh.receiveShadow=true;mesh.castShadow=false;mesh.name='nextgen-real-grass';mesh.computeBoundingSphere();this.group.add(mesh);this.grassChunks.push({mesh,centre:new T.Vector3(x*8+4,0,z*8+4)});}
  this.grassReady=true;this.grassBuilding=false;
 }
 private buildHedges(root:T.Object3D){if(this.hedges.has(root))return;const result:Hedge[]=[];root.updateWorldMatrix(true,true);const sources:T.Mesh[]=[];
  root.traverse(o=>{if(o instanceof T.Mesh&&!(o instanceof T.InstancedMesh)&&(Array.isArray(o.material)?o.material:[o.material]).some(m=>/(box|privet|juniper)_foliage/.test(m.name)))sources.push(o);});
  for(const source of sources){const boxes=hedgeRegions(source),parts=this.models.get('hedge-canopy')??[],meshes:T.InstancedMesh[]=[];
   const transforms:T.Matrix4[]=[];
   for(const box of boxes){const size=box.getSize(new T.Vector3()),nx=Math.max(1,Math.ceil(size.x/.9)),nz=Math.max(1,Math.ceil(size.z/.9));
    for(let z=0;z<nz;z++)for(let x=0;x<nx;x++){const seed=x+z*nx,height=size.y*(.91+hash(seed,nx)*.15),width=Math.min(size.x/nx,size.z/nz)*.62;
     transforms.push(new T.Matrix4().compose(new T.Vector3(box.min.x+(x+.5)*size.x/nx,box.min.y,box.min.z+(z+.5)*size.z/nz),new T.Quaternion().setFromAxisAngle(up,hash(seed,15)*6.283),new T.Vector3(width,height,width)));}
   }
   if(!transforms.length)continue;
   for(const part of parts){const mesh=new T.InstancedMesh(part.geometry,part.material,transforms.length);transforms.forEach((m,i)=>mesh.setMatrixAt(i,m));mesh.castShadow=true;mesh.receiveShadow=true;mesh.name='nextgen-dense-hedge';mesh.computeBoundingSphere();this.group.add(mesh);meshes.push(mesh);}
   const original=source.material,core=(Array.isArray(original)?original:[original]).map(m=>{const c=m.clone();if(c instanceof T.MeshStandardMaterial){c.color.set(0x4a5b2b);c.roughness=1;c.metalness=0;}this.materials.add(c);return c;});result.push({source,parts:meshes,instances:transforms,visible:source.visible,original,core:Array.isArray(original)?core:core[0]});
  }this.hedges.set(root,result);this.updateHedges();
 }
 private updateHedges(){for(const hedges of this.hedges.values())for(const h of hedges){h.source.visible=h.visible;h.source.material=this.enabled&&this.ready?h.core:h.original;h.parts.forEach(m=>m.visible=this.enabled&&this.ready);}}
 update(position:T.Vector3,dt:number){this.clock.value+=dt;if(!this.enabled||!this.ready)return;this.elapsed+=dt;const turned=this.camera&&Math.abs(this.camera.quaternion.dot(this.lastRotation))<.99999;if(position.distanceToSquared(this.last)<1&&this.elapsed<.25&&!turned)return;this.last.copy(position);this.elapsed=0;this.meadow?.update(position,this.camera);if(this.camera){this.camera.updateMatrixWorld();this.lastRotation.copy(this.camera.quaternion);this.frustum.setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(this.camera.projectionMatrix,this.camera.matrixWorldInverse));}
  const near=this.quality==='low'?20:this.quality==='high'?55:35,far=this.quality==='low'?110:this.quality==='high'?200:155;
  const visible=this.plants.filter(p=>p.position.distanceTo(position)<far&&(!this.camera||this.frustum.intersectsSphere(new T.Sphere(p.position.clone().add(new T.Vector3(0,5,0)),10))));
  for(const batch of this.shrubs){const selected=batch.plants.filter(p=>p.position.distanceTo(position)<Math.min(far,100)&&(!this.camera||this.frustum.intersectsSphere(new T.Sphere(p.position.clone().add(new T.Vector3(0,.6,0)),2))));selected.forEach((p,i)=>batch.mesh.setMatrixAt(i,p.matrix));batch.mesh.count=selected.length;batch.mesh.visible=selected.length>0;batch.mesh.castShadow=this.quality!=='low';batch.mesh.instanceMatrix.needsUpdate=true;batch.mesh.computeBoundingSphere();}
  for(const batch of this.batches){let count=0;for(const plant of visible){if(plant.pine!==batch.pine)continue;const d=plant.position.distanceTo(position);if(batch.tier===0?d>near:d<=near)continue;batch.mesh.setMatrixAt(count,plant.matrix);const n=(plant.seed%100)/100;batch.mesh.setColorAt(count,new T.Color().setRGB(.9+n*.1,.94+n*.06,.85+n*.1));count++;}batch.mesh.count=count;batch.mesh.visible=count>0;batch.mesh.castShadow=this.quality!=='low'&&batch.tier===0;batch.mesh.instanceMatrix.needsUpdate=true;if(batch.mesh.instanceColor)batch.mesh.instanceColor.needsUpdate=true;batch.mesh.computeBoundingSphere();}
  const hedgeRange=this.quality==='low'?7:this.quality==='high'?24:14;
  for(const hedges of this.hedges.values())for(const hedge of hedges){const selected=hedge.instances.filter(matrix=>{const e=matrix.elements;return Math.hypot(e[12]-position.x,e[14]-position.z)<hedgeRange&&(!this.camera||this.frustum.intersectsSphere(new T.Sphere(new T.Vector3(e[12],e[13]+1,e[14]),2)));});for(const mesh of hedge.parts){selected.forEach((matrix,i)=>mesh.setMatrixAt(i,matrix));mesh.count=selected.length;mesh.visible=selected.length>0;mesh.castShadow=this.quality!=='low';mesh.instanceMatrix.needsUpdate=true;mesh.computeBoundingSphere();}}
  for(const chunk of this.grassChunks){const d=Math.hypot(chunk.centre.x-position.x,chunk.centre.z-position.z);chunk.mesh.visible=d<this.grassRange.value+6;chunk.mesh.count=this.options.grassOnly&&this.quality!=='ultra'?Math.ceil(chunk.mesh.instanceMatrix.count*(this.quality==='low'?.27:this.quality==='medium'?.52:.75)):this.quality==='low'?Math.ceil(chunk.mesh.instanceMatrix.count*.5):chunk.mesh.instanceMatrix.count;}
 }
 release(root:T.Object3D){this.roots.delete(root);for(const h of this.hedges.get(root)??[]){h.source.visible=h.visible;h.source.material=h.original;h.parts.forEach(m=>{m.removeFromParent();m.dispose();});}this.hedges.delete(root);}
 snapshot(){return {enabled:this.enabled,ready:this.ready,error:this.error,loadMs:this.loadMs,trees:this.plants.length,treeInstances:this.batches.map(b=>({pine:b.pine,tier:b.tier,count:b.mesh.count})),grassReady:this.grassReady,meadow:this.meadow?.snapshot(),grassClumps:this.grassChunks.reduce((n,c)=>n+c.mesh.instanceMatrix.count,0),visibleGrass:this.grassChunks.filter(c=>c.mesh.visible).reduce((n,c)=>n+c.mesh.count,0),grassDistance:this.grassRange.value,hedgeSources:[...this.hedges.values()].reduce((n,a)=>n+a.length,0),collisionGeometryUnchanged:true};}
 dispose(){this.meadow?.dispose();this.active=false;this.enabled=false;this.updateHedges();for(const root of [...this.roots])this.release(root);this.group.traverse(o=>{if(o instanceof T.InstancedMesh)o.dispose();});this.group.removeFromParent();this.geometries.forEach(g=>g.dispose());this.materials.forEach(m=>m.dispose());this.textures.forEach(t=>t.dispose());}
}
