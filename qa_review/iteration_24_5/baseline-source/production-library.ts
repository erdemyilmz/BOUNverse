import {rendering24} from './rendering24';
import {transitionLod,patchLod24,type LodTransition} from './vegetation-lod24';
import {patchAerial24} from './aerial24';
import {Residency,renderBytes} from './residency';
import {restoreWindAttributes,transformNativeBranch} from './production-compression';
import {EnvironmentWind,patchWind,foliageLighting,animatedShadows,isTreeCategory,isVegetationCategory,isFoliageMaterial} from './environment-wind';
import leafCalibration from './leaf-calibration.json';
import {slatBench} from './slat-bench';
import * as T from 'three';
import {productionVariantBand,cropProductionGeometry} from './production-variants';
import type {Campus} from './types';
import type {Quality} from './environment-lighting';
import {stableSeed,treeAppearance} from './environment-vegetation';
import {ProductionStore,disposeProductionObject,type ProductionAsset,type ProductionLod} from './production-assets';
export interface EvidenceItem {id:string;kind:string;xz:[number,number];to?:[number,number];face?:[number,number];small?:boolean;status:string;source:string}
export interface PlacedLibrary {id:string;asset:string;position:T.Vector3;matrix:T.Matrix4;kind:string;radius:number;height:number;source?:string;ready:boolean;lod?:ProductionLod;transition24?:LodTransition;wanted24?:ProductionLod}
type Parts={meshes:T.InstancedMesh[];lastUsed:number};
type Entry={asset:ProductionAsset;placements:PlacedLibrary[];levels:Partial<Record<ProductionLod,Parts>>;loading:Set<ProductionLod>;error:string};
// A nearby tree can cast into view even when its trunk is behind the camera.
export function canopyRange(quality:Quality){
 return {low:0,medium:23,high:31,ultra:40}[quality];
}
export function treeLodDistance(near:number,height:number){
 // Reduce synchronized changes along a row. Keep larger crowns near longer.
 return near*T.MathUtils.clamp(.82+height*.019,.92,1.18);
}
const up=new T.Vector3(0,1,0);
/** All 25 assets registered; only evidenced placements request geometry/textures. */
export class ProductionLibrary {
 readonly group=new T.Group();private entries=new Map<string,Entry>();private enabled=false;private active=true;private camera?:T.Camera;private frustum=new T.Frustum();private position=new T.Vector3();private quality:Quality='medium';private elapsed=0;private revision=0;private disabledAt=0;private byId=new Map<string,PlacedLibrary>();private byPosition=new Map<string,PlacedLibrary>();private rotation=new T.Quaternion();private accentsBuilt=false;private ownership='';
 private sphere=new T.Sphere();
 private clip=new T.Matrix4();
 private retained=new Residency<Parts>(16*1024*1024,p=>p.meshes.forEach(disposeProductionObject));
 private lastGroups=new WeakMap<T.InstancedMesh,PlacedLibrary[]>();
 private instance=new T.Matrix4();
 private rotationScratch=new T.Quaternion();
 private scaleScratch=new T.Vector3();
 private translationScratch=new T.Vector3();
 readonly placements:PlacedLibrary[]=[];
 constructor(private store:ProductionStore,private ground:(x:number,z:number)=>number|undefined,private changed:()=>void,private wind=new EnvironmentWind(),private renderer?:T.WebGLRenderer,private scene?:T.Scene){this.group.name='production-evidenced-library';this.group.visible=false;}
 initialize(assets:ProductionAsset[],data:Campus,items:EvidenceItem[],plan?:Awaited<ReturnType<typeof import("./landscape21").readLandscape>>){for(const asset of assets)this.entries.set(asset.id!,{asset,placements:[],levels:{},loading:new Set(),error:''});
  const add=(id:string,asset:string,x:number,z:number,yaw:number,height:number,width:number,depth:number,kind:string,source?:string)=>{const entry=this.entries.get(asset);if(!entry)return;const p={id,asset,position:new T.Vector3(x,0,z),matrix:new T.Matrix4(),kind,radius:Math.hypot(width,depth)/2,height,source,ready:false};p.matrix.compose(p.position,new T.Quaternion().setFromAxisAngle(up,yaw),new T.Vector3(width,height,depth));entry.placements.push(p);this.placements.push(p);this.byId.set(id,p);if(kind.startsWith('registered'))this.byPosition.set(x.toFixed(3)+','+z.toFixed(3),p);};
  for(const p of data.vegetation){const [x,,z]=p.position;if(x<20||x>260||z<0||z>180)continue;const seed=stableSeed(p.id),style=treeAppearance(p.type,p.id);if(p.type==='shrub'){add(p.id,this.entries.has('veg_shrub_low')?'veg_shrub_low':'shrub_02',x,z,seed%6283/1000,1.1,1.5,1.5,'registered-shrub');}else if(p.type==='tree_conifer_cedar'&&['cedar_a','cedar_b','cedar_c'].every(id=>this.entries.get(id)?.asset.category==='tree_cedar')){
 const id=['cedar_a','cedar_b','cedar_c'][seed%3],a=this.entries.get(id)!.asset,h=16*(.9+seed%21/100),width=2*(a.wind?.crownRadiusM??4);
 add(p.id,id,x,z,seed%6283/1000,h,width,width,'registered-tree');
 }else if(style==='conifer'&&this.entries.has('cypress_procedural')){const h=10*(.9+(seed%21)/100);add(p.id,['cypress_procedural','cypress_b','cypress_c'].filter(id=>this.entries.has(id))[seed%(['cypress_procedural','cypress_b','cypress_c'].filter(id=>this.entries.has(id)).length)],x,z,seed%6283/1000,h,h*.3,h*.3,'registered-tree');}else if(style==='umbrella'&&this.entries.has('stonepine_a')){const h=10*(.9+(seed%21)/100);add(p.id,['stonepine_a','stonepine_b','stonepine_c','stonepine_young'].filter(id=>this.entries.has(id))[seed%(['stonepine_a','stonepine_b','stonepine_c','stonepine_young'].filter(id=>this.entries.has(id)).length)],x,z,seed%6283/1000,h,h,h,'registered-tree');}else if(style==='broadleaf'){const small=/small|birch/.test(p.type),h=(small?5.5:9)*( .9+(seed%21)/100);add(p.id,this.entries.has('broadleaf_a')?(small?'broadleaf_young':['plane_a','plane_b','plane_old','broadleaf_a','broadleaf_b'][seed%5]):(small?'tree_small_02':this.entries.has('plane_a')&&seed%3===0?seed%2?'plane_a':'plane_b':seed%2?'island_tree_02_mature':'tree_small_02_mature'),x,z,seed%6283/1000,h,h*.9,h*.9,'registered-tree');}}
  if(plan){
   for(const p of plan.placements){
    const h=p.height_m,w=p.asset==='hedge_box21'?2.15:h;
    add(p.id,p.asset,...p.xz,p.yaw,h,w,w,'landscape',p.status);
   }
   for(const [i,p] of plan.groundcover.entries()){
    const h=this.entries.get(p.asset)!.asset.height_m!*p.scale;
    add('bank-cover-'+i,p.asset,...p.xz,p.yaw,h,1,1,'ground-accent');
   }
  }
  // Inferred terrace planting between the two mapped flights, based on
  // the lower approach photographs. Keep both flight corridors open.
  for(const [i,[x,z,h]] of [[63,44,7],[64,55,8.5],[71,49,5],[66,34,8],[61,63,7.5]].entries()){
   add('anderson-crown-'+i,'broadleaf_young',x,z,1.7*i,h,5,5,'terrace-plant','20A garden reference');
  }
  for(const [row,x] of [62,67,72].entries())for(let k=0;k<4;k++){
   add('anderson-hedge-'+row+'-'+k,'hedge_procedural',x-.46*k,45+3*k+row*.6,1.42,1.15,3.1,1.1,'terrace-plant','20A garden reference');
  }
  // Approximate tree line beyond the court from r09/r10. No collision or replacement claims.
  for(const [i,[x,z,h]] of [[228,98,12],[234,94,16],[241,88,11],[247,80,14],[239,105,13],[248,101,16]].entries()){
   add('terrace-pine-'+i,['stonepine_a','stonepine_b','stonepine_c'][i%3],x,z,i*2.4,h,8,8,'context-pine','r09/r10 silhouette, inferred positions');
  }
  let bench=0,cafe=0;for(const item of items){const [x,z]=item.xz,yaw=item.face?Math.atan2(item.face[0]-x,item.face[1]-z):0,seed=stableSeed(item.id),source=item.status+': '+item.source;
   if(item.kind==='bench')add(item.id,'painted_wooden_bench',x,z,yaw,.9,1.9,.75,item.kind,source);
   if(item.kind==='cafe_set'){if(cafe++%2===0)add(item.id,'outdoor_table_chair_set_01',x,z,yaw,.9,1.8,1.8,item.kind,source);else{add(item.id,'round_wooden_table_01',x,z,yaw,.75,.85,.85,item.kind,source);for(let i=0;i<3;i++){const a=i*Math.PI/2,dx=.62*Math.sin(a),dz=.62*Math.cos(a);add(item.id+'-chair-'+i,i===1?'bar_chair_round_01':'gallinera_chair',x+dx*Math.cos(yaw)+dz*Math.sin(yaw),z-dx*Math.sin(yaw)+dz*Math.cos(yaw),yaw+a+.2,.88,.46,.48,'cafe-chair',source);}}}
   // Composite rusty can/lid set does not match the evidenced campus bin footprint; retain existing bins.
   if(item.kind==='picnic_table')add(item.id,'outdoor_table_chair_set_01',x,z,yaw,.9,2.1,1.8,item.kind,source);
   if(item.kind==='globe_lamp')add(item.id,'street_lamp_01',x,z,yaw,3,.4,.4,item.kind,source);
   if(item.kind==='cypress')add(item.id,'cypress_procedural',x,z,yaw,8,2.3,2.3,item.kind,source);
   if(item.kind==='weeping_tree')add(item.id,this.entries.has(item.small?'weeping_small':'weeping_a')?(item.small?'weeping_small':'weeping_a'):'island_tree_02_mature',x,z,seed%6283/1000,item.small?3.5:6.5,item.small?3.2:6,item.small?3.2:6,item.kind,source);
   if(item.kind==='shrub_ball')add(item.id,'shrub_02',x,z,yaw,1,1.5,1.5,item.kind,source);
   if(item.kind==='hedge'&&item.to){const dx=item.to[0]-x,dz=item.to[1]-z,length=Math.hypot(dx,dz),count=Math.ceil(length/3.7);for(let i=0;i<count;i++)add(item.id+'-'+i,'hedge_procedural',x+dx*(i+.5)/count,z+dz*(i+.5)/count,Math.atan2(-dz,dx),1.1,length/count+.08,.9,item.kind,source);}
   if(item.kind==='juniper_bed'&&item.to){const dx=item.to[0]-x,dz=item.to[1]-z,length=Math.hypot(dx,dz),count=Math.ceil(length/.9);for(let i=0;i<count;i++)add(item.id+'-'+i,'shrub_04',x+dx*(i+.5)/count,z+dz*(i+.5)/count,seed%6283/1000,.45,1.8,1.8,item.kind,source);}
  }
 }
 addGroundAccents(isLawn:(x:number,z:number)=>boolean){if(this.accentsBuilt||this.entries.has('veg_lawn_short'))return;this.accentsBuilt=true;for(const tree of this.placements.filter(p=>p.kind==='registered-tree'))for(let n=0;n<4;n++){const a=n*1.57+(stableSeed(tree.id)%628)/100,x=tree.position.x+Math.cos(a)*1.2,z=tree.position.z+Math.sin(a)*1.2;if(!isLawn(x,z))continue;const asset=n%2?'grass_medium_01':'grass_medium_02',entry=this.entries.get(asset);if(!entry)continue;const position=new T.Vector3(x,0,z),id=tree.id+'-grass-'+n,p={id,asset,position,matrix:new T.Matrix4().compose(position,new T.Quaternion().setFromAxisAngle(up,a),new T.Vector3(.4,.22,.4)),kind:'ground-accent',radius:.3,height:.22,ready:false};entry.placements.push(p);this.placements.push(p);this.byId.set(id,p);}}
 setEnabled(value:boolean){this.enabled=value;this.disabledAt=performance.now();this.group.visible=value;this.revision++;this.changed();}
 setQuality(value:Quality){this.quality=value;this.retained.trim(({low:0,medium:16,high:24,ultra:40}[value])*1024*1024);this.elapsed=1;const anisotropy=value==='low'?2:value==='medium'?8:16;for(const e of this.entries.values())for(const level of Object.values(e.levels))for(const mesh of level?.meshes??[])for(const material of Array.isArray(mesh.material)?mesh.material:[mesh.material])if(material instanceof T.MeshStandardMaterial)for(const key of ['map','normalMap','roughnessMap','metalnessMap','aoMap'] as const){const texture=material[key];if(texture&&texture.anisotropy!==anisotropy){texture.anisotropy=anisotropy;texture.needsUpdate=true;}}}
 setCamera(camera:T.Camera){this.camera=camera;}
 setWind(value:boolean){this.wind.configure({enabled:value});}
 private observer24={value:new T.Vector3()};private shadows24={value:31};
 private settings(){return this.quality==='ultra'?{near:65,far:260,props:110}:this.quality==='high'?{near:45,far:210,props:90}:this.quality==='low'?{near:15,far:95,props:45}:{near:30,far:160,props:70};}
 private tree(e:Entry){return isTreeCategory(e.asset.category);}
 has(id:string){const e=this.entries.get(this.byId.get(id)?.asset??'');return !!e&&(!!e.levels.lod0||!!e.levels.lod1);}
 replacesPosition(position:T.Vector3){const p=this.byPosition.get(position.x.toFixed(3)+','+position.z.toFixed(3));return this.enabled&&!!p&&this.has(p.id)&&p.position.distanceTo(this.position)<this.settings().far;}
 get replacementCandidates(){return this.placements.filter(p=>!p.kind.startsWith('registered')&&p.kind!=='cafe-chair'&&p.kind!=='ground-accent'&&p.kind!=='context-pine'&&p.kind!=='terrace-plant'&&p.kind!=='landscape');}
 get replacementItems(){return this.enabled?this.replacementCandidates.filter(p=>p.ready&&this.has(p.id)&&p.position.distanceTo(this.position)<(this.entries.get(p.asset)?.asset.category?.startsWith('tree')?this.settings().far:this.settings().props)):[];}
 localReady(position:T.Vector3){
  for(const e of this.entries.values()){
   if(e.error||!this.tree(e))continue;
   if(e.placements.some(p=>p.position.distanceToSquared(position)<55*55&&(!p.ready||!p.lod||!e.levels[p.lod])))return false;
  }
  return true;
 }
 private external24:string[]=[];setExternalProps24(ids:string[]){if(this.external24.join('|')===ids.join('|'))return;this.external24=[...ids];this.elapsed=1;this.changed();}private covered(p:PlacedLibrary){if(this.external24.some(id=>p.id===id||p.id.startsWith(id+'-')))return true;
  if(p.kind==='landscape'||p.kind==='ground-accent'||!this.entries.has('hedge_box21'))return false;
  if(/^gm-(036|037|038|hedge-stepler)-/.test(p.id)||p.id.startsWith('anderson-hedge-'))return this.has('and-terrace-hedge-00');
  if(p.kind==='context-pine')return this.has('court-pine-1')&&this.has('court-pine-2')&&this.has('court-pine-3');
  if(p.kind==='terrace-plant')return ['and-n1','and-c2','and-c1','and-s1','and-south-mass'].every(id=>this.has(id));
  return false;
 }
 update(position:T.Vector3,dt:number){this.observer24.value.copy(position);this.shadows24.value=canopyRange(this.quality);this.position.copy(position);if(!this.enabled){if(performance.now()-this.disabledAt>12000)for(const e of this.entries.values())for(const lod of ['lod0','lod1'] as ProductionLod[]){e.levels[lod]?.meshes.forEach(disposeProductionObject);delete e.levels[lod];}return;}this.elapsed+=dt;const turned=this.camera&&Math.abs(this.camera.quaternion.dot(this.rotation))<.99999;if(this.elapsed<.18&&!turned)return;this.elapsed=0;if(this.camera){this.camera.updateMatrixWorld();this.rotation.copy(this.camera.quaternion);this.frustum.setFromProjectionMatrix(this.clip.multiplyMatrices(this.camera.projectionMatrix,this.camera.matrixWorldInverse));}const cfg=this.settings();
  for(const e of this.entries.values()){const far=e.asset.category==='grass'?22:this.tree(e)?cfg.far:cfg.props,near=e.asset.category==='grass'?7:this.tree(e)?cfg.near:Math.min(25,cfg.near);const selected=e.placements.filter(p=>p.position.distanceTo(position)<far);
   for(const p of selected)if(!p.ready){const y=this.ground(p.position.x,p.position.z);if(y!==undefined){p.position.y=y;p.matrix.setPosition(p.position);p.ready=true;}}
   for(const p of selected){const d=p.position.distanceTo(position),threshold=this.tree(e)?treeLodDistance(near,p.height):near;
    if(rendering24&&this.tree(e)){if(!p.wanted24||Math.abs(d-threshold)>4)p.wanted24=d<threshold?'lod0':'lod1';const state=transitionLod(p.lod,p.wanted24,e.levels,this.wind.time.value,p.transition24);p.lod=state.current;p.transition24=state.transition;}else if(!p.lod||Math.abs(d-threshold)>4)p.lod=d<threshold?'lod0':'lod1';}const needed=new Set(selected.filter(p=>p.ready).flatMap(p=>rendering24&&this.tree(e)?[p.lod!,p.wanted24??p.lod!]:[p.lod!]) as ProductionLod[]);
   for(const lod of needed)if(!e.levels[lod]&&!e.loading.has(lod)&&!e.error){
    const reuse=this.retained.take(e.asset.lods[lod].sha256);
    if(reuse){e.levels[lod]=reuse;reuse.lastUsed=performance.now();for(const m of reuse.meshes)this.group.add(m);this.revision++;this.changed();}
    else void this.load(e,lod);
   }
   const tree=this.tree(e),shadowRange=canopyRange(this.quality);
   for(const lod of ['lod0','lod1'] as ProductionLod[]){
    const parts=e.levels[lod];if(!parts)continue;
    const group=selected.filter(p=>{
     if(!p.ready||this.covered(p)||(p.transition24?![p.transition24.from,p.transition24.to].includes(lod):p.lod!==lod&&!!e.levels[p.lod!]))return false;
     if(!this.camera||tree&&p.position.distanceToSquared(position)<shadowRange*shadowRange)return true;
     this.sphere.center.copy(p.position);this.sphere.center.y+=p.height*.5;
     this.sphere.radius=Math.hypot(p.radius,p.height*.5)+(tree?.35:0);
     return this.frustum.intersectsSphere(this.sphere);
    });
    if(group.length)parts.lastUsed=performance.now();
    for(const mesh of parts.meshes){
     mesh.castShadow=this.quality!=='low'&&e.asset.category!=='grass'&&(!rendering24||!tree||group.some(p=>p.position.distanceToSquared(position)<shadowRange*shadowRange));
     const old=this.lastGroups.get(mesh);
     const key24=rendering24&&tree?group.map(p=>p.id+':'+(p.transition24?.start??'')+':'+(p.transition24?.to??'')).join('|'):'';if(old&&old.length===group.length&&group.every((p,i)=>old[i]===p)&&mesh.userData.lodKey24===key24)continue;mesh.userData.lodKey24=key24;
     this.lastGroups.set(mesh,group);
     const native=mesh.userData.nativeSize as T.Vector3;
     for(let i=0;i<group.length;i++){
      const p=group[i],scale=this.scaleScratch;
      p.matrix.decompose(this.translationScratch,this.rotationScratch,scale);
      if(e.asset.id==='hedge_procedural')scale.divide(native);
      else scale.setScalar(scale.y/native.y);
      mesh.setMatrixAt(i,this.instance.compose(this.translationScratch,this.rotationScratch,scale));if(rendering24&&tree){const a=mesh.geometry.attributes.instanceLod24 as T.InstancedBufferAttribute,t=p.transition24;a.setXY(i,t?.start??0,t?(lod===t.to?1:-1):0);}
     }
     if(rendering24&&tree)(mesh.geometry.attributes.instanceLod24 as T.InstancedBufferAttribute).needsUpdate=true;mesh.count=group.length;mesh.visible=group.length>0;mesh.instanceMatrix.needsUpdate=true;
     if(group.length){mesh.computeBoundingSphere();if(tree&&mesh.boundingSphere)mesh.boundingSphere.radius+=.45;}
    }
    if(!needed.has(lod)&&performance.now()-parts.lastUsed>12000){for(const m of parts.meshes)m.removeFromParent();
     this.retained.put(e.asset.lods[lod].sha256,parts,parts.meshes.reduce((n,m)=>n+renderBytes(m),0));delete e.levels[lod];this.revision++;this.changed();}
   }
  }
 const ownership=this.replacementItems.map(p=>p.id).join('|');if(ownership!==this.ownership){this.ownership=ownership;this.revision++;this.changed();}
 }
 private async load(e:Entry,lod:ProductionLod){e.loading.add(lod);const parts:T.InstancedMesh[]=[];try{const root=e.asset.id==='painted_wooden_bench'?new T.Group().add(slatBench()):await this.store.load(e.asset.lods[lod]);if(!this.active){disposeProductionObject(root);return;}root.updateMatrixWorld(true);let anchored=e.asset.wind?.layout==='v1-final';root.traverse(n=>{if(n.userData.windLayout==='v1-final')anchored=true;});const band=anchored?undefined:productionVariantBand(root,e.asset.category),prepared:{source:T.Mesh;geometry:T.BufferGeometry}[]=[],box=new T.Box3();root.traverse(o=>{if(o instanceof T.Mesh){const geometry=cropProductionGeometry(o.geometry,o.matrixWorld,band);if(geometry){transformNativeBranch(geometry,o.matrixWorld);let ancestor:T.Object3D|null=o;while(ancestor&&!ancestor.userData.windPivots)ancestor=ancestor.parent;restoreWindAttributes(geometry,ancestor?.userData.windPivots);box.union(geometry.boundingBox!);prepared.push({source:o,geometry});}}});const size=box.getSize(new T.Vector3()),centre=box.getCenter(new T.Vector3());for(const {source:o,geometry}of prepared){if(!anchored){const shift=new T.Matrix4().makeTranslation(-centre.x,-box.min.y,-centre.z);geometry.applyMatrix4(shift);transformNativeBranch(geometry,shift);}const material=o.material;for(const m of Array.isArray(material)?material:[material])if(m instanceof T.MeshStandardMaterial){m.metalness=Math.min(m.metalness,.8);m.envMapIntensity=.9;for(const key of ['map','normalMap','roughnessMap','metalnessMap','aoMap'] as const)if(m[key]){m[key]!.anisotropy=this.quality==='low'?2:this.quality==='medium'?8:16;}const plant=isVegetationCategory(e.asset.category)||/cypress/.test(e.asset.id??''),leaf=isFoliageMaterial(m);if(plant&&!m.userData.livingWind){if(leaf){
 if(this.tree(e))m.userData.canopyBounds=[size.y,Math.max(size.x,size.z)*.5];
 const gain=(leafCalibration as Record<string,number[]>)[e.asset.lods[lod].sha256];
 if(gain&&m.userData.livingTransmissionFactor!==undefined){
   m.color.multiply(new T.Color().fromArray(gain));
   m.userData.calibratedLeaf=true;
 }
 m.alphaTest=m.map?Math.max(m.alphaTest,.35):m.alphaTest;foliageLighting(m);}patchWind(m,this.wind,{height:Math.max(.1,size.y),foliage:leaf,grass:e.asset.category==='grass',authored:geometry.hasAttribute('_wind'),branchRig:geometry.hasAttribute('_branch'),profile:e.asset.wind});}}
    for(const m of Array.isArray(material)?material:[material])if(m instanceof T.MeshStandardMaterial)patchAerial24(m);const mesh=new T.InstancedMesh(geometry,material,Math.max(1,e.placements.length));mesh.count=0;mesh.receiveShadow=true;mesh.name='production-library-'+e.asset.id+'-'+lod;mesh.userData.nativeSize=size;mesh.userData.productionVariantBand=band;if(isVegetationCategory(e.asset.category)||/cypress/.test(e.asset.id??''))animatedShadows(mesh,this.wind,{height:Math.max(.1,size.y),foliage:isFoliageMaterial(Array.isArray(material)?material[0]:material),grass:e.asset.category==='grass',authored:geometry.hasAttribute('_wind'),branchRig:geometry.hasAttribute('_branch'),profile:e.asset.wind});if(rendering24&&this.tree(e)){geometry.setAttribute('instanceLod24',new T.InstancedBufferAttribute(new Float32Array(Math.max(1,e.placements.length)*2),2));for(const m of Array.isArray(material)?material:[material])patchLod24(m,this.wind.time,this.observer24,this.shadows24);if(mesh.customDepthMaterial)patchLod24(mesh.customDepthMaterial,this.wind.time,this.observer24,this.shadows24,true);if(mesh.customDistanceMaterial)patchLod24(mesh.customDistanceMaterial,this.wind.time,this.observer24,this.shadows24,true);}parts.push(mesh);if(this.renderer&&this.camera)await this.store.prepare(mesh,this.renderer,this.camera,this.scene);if(!this.active){parts.forEach(disposeProductionObject);return;}this.group.add(mesh);}root.traverse(o=>{if(o instanceof T.Mesh)o.geometry.dispose();});e.levels[lod]={meshes:parts,lastUsed:performance.now()};this.revision++;this.changed();}catch(error){parts.forEach(disposeProductionObject);e.error=String(error);}finally{e.loading.delete(lod);}}
 snapshot(){return {lod24:{enabled:rendering24,durationSeconds:.8,shadowRadius:canopyRange(this.quality),transitions:this.placements.filter(p=>p.transition24).length,passes:['colour','depth','distance']},residency:this.retained.snapshot(),registered:this.entries.size,placed:this.placements.length,revision:this.revision,assets:[...this.entries.values()].map(e=>({id:e.asset.id,placements:e.placements.length,nativeBounds:Object.values(e.levels)[0]?.meshes[0]?.userData.nativeSize?.toArray(),variantBand:Object.values(e.levels)[0]?.meshes[0]?.userData.productionVariantBand,loaded:Object.keys(e.levels),loading:[...e.loading],error:e.error,instances:Object.values(e.levels).reduce((n,p)=>n+(p?.meshes[0]?.count??0),0)}))};}
 dispose(){this.active=false;this.retained.trim(0);for(const e of this.entries.values())for(const p of Object.values(e.levels))p?.meshes.forEach(disposeProductionObject);this.group.removeFromParent();}
}

