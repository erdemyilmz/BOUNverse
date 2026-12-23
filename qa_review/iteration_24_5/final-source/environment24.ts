import * as T from 'three';
import{Assets24}from'./environment24-assets';
import{Vegetation24}from'./environment24-vegetation';
import{Buildings24}from'./environment24-buildings';
import{Props24}from'./environment24-props';
import{Terrain24}from'./environment24-terrain';
import{EnvironmentWind}from'./environment-wind';
import type{Distant23}from'./distant23';
import type{Quality}from'./environment-lighting';
/** Independent, ready-before-replace visual layers over an unchanged physical world. */
export class Environment24{
 readonly group=new T.Group();readonly assets=new Assets24();readonly vegetation:Vegetation24;readonly buildings:Buildings24;readonly props:Props24;readonly terrain:Terrain24;private enabled=true;private active=true;private started=performance.now();private timings245:Record<string,number>={};private errors:string[]=[];
 constructor(renderer:T.WebGLRenderer,scene:T.Scene,camera:T.Camera,wind:EnvironmentWind,quality:Quality,background:T.Group,private fallback:Distant23,private changed:()=>void,protectedRect?:T.Vector4){this.assets.setQuality(quality);this.group.name='24A published environmental layers';this.vegetation=new Vegetation24(this.assets,renderer,scene,camera,wind,quality);this.buildings=new Buildings24(this.assets,renderer,scene,camera,quality);this.props=new Props24(this.assets,renderer,scene,camera,quality);this.terrain=new Terrain24(this.assets,background,scene,quality,protectedRect);for(const part of [this.vegetation,this.buildings,this.props,this.terrain]){part.group.visible=false;this.group.add(part.group);}}
 async initialize(publication:string){await this.assets.initialize();if(this.assets.registry.basePublication!==publication)throw Error('24A base geography binding mismatch');const jobs=[['vegetation',this.vegetation],['buildings',this.buildings],['props',this.props],['terrain',this.terrain]]as const;await Promise.allSettled(jobs.map(async([name,part])=>{if(!this.assets.registry.layers[name])return;try{const start245=performance.now();await part.initialize();this.timings245[name]=performance.now()-start245;if(!this.active)return;if(name==='vegetation'){this.vegetation.update(1);this.fallback.setVegetation24(true);}if(name==='buildings')this.fallback.setBuildings24(true);if(name==='props')this.props.update(1,0);part.group.visible=true;if(name==='terrain')this.terrain.setEnabled(this.enabled);this.changed();}catch(e){part.error=String(e);this.errors.push(name+': '+String(e));this.changed();}}));}
 setQuality(q:Quality){this.assets.setQuality(q);this.vegetation.setQuality(q);this.buildings.setQuality(q);this.props.setQuality(q);}
 update(dt:number,night:number,enabled:boolean,reflection?:T.Camera){this.enabled=enabled;this.group.visible=enabled;this.terrain.setEnabled(enabled&&this.terrain.ready);if(!enabled)return;this.vegetation.update(dt,reflection);this.buildings.update(dt,night);this.props.update(dt,night);}
 snapshot(){return{layerLoadMs245:this.timings245,ready:[this.vegetation,this.buildings,this.props,this.terrain].every(p=>p.ready),errors:this.errors,ms:performance.now()-this.started,publication:'/campus/production/env/v24/env24.json',geographicallyValidated:false,vegetation:this.vegetation.snapshot(),buildings:this.buildings.snapshot(),props:this.props.snapshot(),terrain:this.terrain.snapshot(),loading:this.assets.snapshot(),physics:'unchanged; no layer owns Rapier or navigation'};}
 dispose(){this.active=false;this.fallback.setBuildings24(false);this.fallback.setVegetation24(false);this.vegetation.dispose();this.buildings.dispose();this.props.dispose();this.terrain.dispose();this.assets.dispose();this.group.removeFromParent();}
}

