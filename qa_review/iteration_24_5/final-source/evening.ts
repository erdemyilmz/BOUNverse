import {publicSite} from "./site";
import * as T from 'three';

// Isolated Production experiment. Mount only while requested so the extra
// visible lights never add shader variants to normal daylight.
export class Evening {
 readonly active={value:0};
 private lights=new T.Group();
 private last:T.Scene['background']=null;
 private sky=new T.Color(0x243453);
 constructor(private scene:T.Scene){
  // East facade line follows the building axis, not the camera.
  for(const z of publicSite?[34.6,48.4,62.2]:[30,34.6,39.2,43.8,48.4,53,57.6,62.2,66.8]){
   const x=55.76-(z-27.82)*.176;
   const wash=new T.SpotLight(0xffbd52,publicSite?1200:845,40,.77,.82,2);
   wash.position.set(x+7,-9,z+1);wash.target.position.set(x-1,1,z);
   // Reserve the single extra shadow sampler for the stair landing.
   this.lights.add(wash,wash.target);
  }
  for(const [x,y,z,power] of [[80,-10,40,35],[115,-13.65,55,5.5],[124,-13.43,59.7,7.5],[130,-13.3,57.65,6.5],[73,-10,64,20],[64,-7,38,20],[94,-13.6,51.1,2.4],[100,-13.8,55.6,2.4]]){
   if(publicSite&&power<7)continue;
   const lamp=power>30?new T.SpotLight(0xe6efff,52,11,1.14,.72,2):new T.PointLight(0xffe7bb,power,8,2);
   if(lamp instanceof T.SpotLight){
    lamp.target.position.set(78,-14,42);
    lamp.castShadow=true;
    lamp.shadow.mapSize.set(512,512);
    lamp.shadow.normalBias=.025;
    lamp.shadow.bias=-.0004;
    this.lights.add(lamp.target);
   }
   lamp.position.set(x,y,z);
   const cap=new T.Mesh(new T.SphereGeometry(.075,8,6),new T.MeshBasicMaterial({color:0xffedd1}));
   lamp.add(cap);
   const h=power>10?3:.8;
   const post=new T.Mesh(new T.CylinderGeometry(.035,.055,h,8),new T.MeshStandardMaterial({color:0x303637}));
   post.position.y=-h/2;lamp.add(post);this.lights.add(lamp);
  }
 }
 set(enabled:boolean){
  if(enabled===!!this.active.value)return;
  this.active.value=Number(enabled);
  if(enabled){this.last=this.scene.background;this.scene.add(this.lights);}
  else{this.freeShadows();this.scene.remove(this.lights);this.scene.background=this.last;(this.scene.fog as T.FogExp2).color.set(0xc3d1d8);}
 }
 update(sun:T.DirectionalLight,hemi:T.HemisphereLight,fallback:T.Object3D){
  if(!this.active.value)return;
  if(this.scene.background!==this.sky)this.last=this.scene.background;
  this.scene.background=this.sky;fallback.visible=false;
  this.scene.environmentIntensity=.061;sun.intensity=.032;hemi.intensity=.012;
  const fog=this.scene.fog as T.FogExp2;fog.color.copy(this.sky);fog.density=.0028;
 }
 private freeShadows(){
  for(const light of this.lights.children)if(light instanceof T.SpotLight&&light.castShadow){
   light.shadow.dispose();
   light.shadow.map=null;
   light.shadow.mapPass=null;
  }
 }
 dispose(){this.freeShadows();this.lights.traverse(o=>{if(o instanceof T.Mesh){o.geometry.dispose();o.material.dispose();}});}
}

