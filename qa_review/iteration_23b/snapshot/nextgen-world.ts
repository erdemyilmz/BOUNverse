import {siteFetch} from './site';
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {AlignedMeshWorld} from './aligned-meshes';
import type {EnvironmentWind} from './environment-wind';
import {NextGenVegetation} from './nextgen-vegetation';
import type {Campus} from './types';
import type {Quality} from './environment-lighting';
import {NextGenDetail} from './nextgen-detail';
import {NextGenMasonry} from './nextgen-masonry';

/** Isolated mesh-first visual world. Deliberately owns no colliders. */
export class NextGenWorld {
 readonly group=new T.Group();readonly meshes:AlignedMeshWorld;readonly vegetation:NextGenVegetation;readonly detail:NextGenDetail;
 private masonry=new NextGenMasonry();
 enabled=false;private contextLoaded=false;private contextReady=false;private active=true;private contextError='';
 private adapted=new Map<T.MeshStandardMaterial,{color:T.Color;roughness:number;metalness:number;envMapIntensity:number}>();
 constructor(data:Campus,private scene:T.Scene,renderer:T.WebGLRenderer,ground:(x:number,z:number)=>number|undefined,private options:{environmentOnly?:boolean;wind?:EnvironmentWind}={}){
  this.group.name='nextgen-visual-world';this.group.visible=false;scene.add(this.group);
  // Pure-sky HDRs have no photographed ground hemisphere. Complete the visual
  // horizon behind the DSM, with sea at the published geographic datum. Neither
  // surface participates in navigation, terrain sampling or Rapier collision.
  const horizon=new T.Mesh(new T.SphereGeometry(7000,32,8,0,Math.PI*2,Math.PI/2,Math.PI/2),new T.MeshBasicMaterial({color:0xa1b4bf,side:T.BackSide,depthWrite:false}));
  horizon.name='nextgen-lower-sky-hemisphere';horizon.renderOrder=-10;this.group.add(horizon);
  const sea=new T.Mesh(new T.PlaneGeometry(12000,12000),new T.MeshStandardMaterial({color:0x507f89,roughness:.3,metalness:.05,envMapIntensity:.85}));
  sea.name='nextgen-sea-level-visual-only';sea.rotation.x=-Math.PI/2;sea.position.y=-data.origin.elevation;this.group.add(sea);
  this.meshes=new AlignedMeshWorld(scene,renderer,data.origin,{registryUrl:'/environment/nextgen/mesh-zones.json',assetBase:'/',experimental:true,enabled:false,material:(m,zone)=>this.masonry.configure(m,zone.id)});
  this.vegetation=new NextGenVegetation(data,ground,{grassOnly:options.environmentOnly,wind:options.wind});this.group.add(this.vegetation.group);
  this.detail=new NextGenDetail(data,ground,this.vegetation,!options.environmentOnly);this.group.add(this.detail.group);
 }
 setEnabled(enabled:boolean){this.enabled=enabled;this.group.visible=enabled;if(enabled&&!this.options.environmentOnly)void this.masonry.preload().then(()=>{if(this.enabled&&this.active)this.meshes.setEnabled(true);}).catch(error=>this.contextError='Masonry maps: '+String(error));else this.meshes.setEnabled(false);this.vegetation.setEnabled(enabled);this.detail.setEnabled(enabled);if(enabled&&!this.contextLoaded)void this.loadContext();this.adaptMaterials();}
 private async loadContext(){this.contextLoaded=true;try{
  const gltf=await new GLTFLoader().loadAsync('/environment/nextgen/bosphorus-context.glb');if(!this.active){this.disposeObject(gltf.scene);return;}
  gltf.scene.name='georeferenced-distant-Bosphorus';gltf.scene.traverse(o=>{if(o instanceof T.Mesh){o.castShadow=false;o.receiveShadow=false;o.frustumCulled=true;if(o.name.includes('Bosphorus'))o.material=new T.MeshStandardMaterial({color:0x507f89,roughness:.26,metalness:.12,envMapIntensity:.85});else if(o.material instanceof T.MeshStandardMaterial){o.material.roughness=1;o.material.metalness=0;}}});this.group.add(gltf.scene);this.contextReady=true;
  const context=await (await siteFetch('/environment/nextgen/distant-urban-context.json')).json() as {points:number[][]};if(!this.active)return;const mesh=new T.InstancedMesh(new T.BoxGeometry(1,1,1),new T.MeshStandardMaterial({roughness:.93,metalness:0}),context.points.length);context.points.forEach((p,i)=>{const seed=Math.abs(Math.sin(i*91.17)),height=6+seed*18;mesh.setMatrixAt(i,new T.Matrix4().compose(new T.Vector3(p[0],p[1]+height/2-3,p[2]),new T.Quaternion(),new T.Vector3(8+seed*12,height,8+seed*16)));mesh.setColorAt(i,new T.Color().setHSL(.09,.08,.58+seed*.18));});mesh.name='approximate-distant-urban-mass-not-surveyed';mesh.computeBoundingSphere();this.group.add(mesh);
 }catch(error){this.contextError=String(error);}}
 register(root:T.Object3D){this.meshes.register(root);this.vegetation.register(root);this.detail.register(root);
  if(this.options.environmentOnly)return;
  root.traverse(o=>{if(!(o instanceof T.Mesh))return;for(const m of Array.isArray(o.material)?o.material:[o.material]){
   if(!(m instanceof T.MeshStandardMaterial)||this.adapted.has(m))continue;
   if(/(?:metal|steel|iron|fence|railing|bench|wood|bin)/i.test(m.name)){this.adapted.set(m,{color:m.color.clone(),roughness:m.roughness,metalness:m.metalness,envMapIntensity:m.envMapIntensity});}
  }});this.adaptMaterials();
 }
 private adaptMaterials(){for(const [m,old]of this.adapted){m.color.copy(old.color);m.roughness=old.roughness;m.metalness=old.metalness;m.envMapIntensity=old.envMapIntensity;if(this.enabled){if(/metal|steel|iron|fence|railing/i.test(m.name)){m.roughness=.58;m.metalness=.65;m.envMapIntensity=.75;}else{m.roughness=.88;m.envMapIntensity=.65;}}}}
 release(root:T.Object3D){this.detail.release(root);this.meshes.release(root);this.vegetation.release(root);const released=new Set<T.Material>();root.traverse(o=>{if(o instanceof T.Mesh)(Array.isArray(o.material)?o.material:[o.material]).forEach(m=>released.add(m));});for(const m of this.adapted.keys())if(released.has(m))this.adapted.delete(m);}
 setQuality(q:Quality){this.vegetation.setQuality(q);}
 setCamera(camera:T.Camera){this.vegetation.setCamera(camera);}
 update(position:T.Vector3,dt:number){this.meshes.update(position);this.vegetation.update(position,dt);this.detail.update();}
 get replacesTrees(){return this.enabled&&this.vegetation.ready;}
  snapshot(){return {enabled:this.enabled,experimental:true,representation:'conventional delit textured meshes',directionDependent:false,gaussianEnhancements:false,meshes:this.meshes.snapshot(),vegetation:this.vegetation.snapshot(),detail:this.detail.snapshot(),context:{loaded:this.contextReady,loading:this.contextLoaded&&!this.contextReady&&!this.contextError,error:this.contextError,source:'existing Copernicus DSM, visual only, 60 m distant grid; sea datum and lower sky complete the panorama'},materialPolicy:'confidence-masked partially delit albedo + calibrated stone normal/ARM + physical daylight; no unlit baked-photo promotion'};}
 private disposeObject(root:T.Object3D){root.traverse(o=>{if(o instanceof T.Mesh){if(o instanceof T.InstancedMesh)o.dispose();o.geometry.dispose();for(const m of Array.isArray(o.material)?o.material:[o.material])m.dispose();}});}
 dispose(){this.active=false;this.setEnabled(false);this.meshes.dispose();this.masonry.dispose();this.detail.dispose();this.vegetation.dispose();this.disposeObject(this.group);this.group.removeFromParent();this.adapted.clear();}
}
