import * as T from 'three';
import {EffectComposer} from 'three/addons/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/addons/postprocessing/RenderPass.js';
import {GTAOPass} from 'three/addons/postprocessing/GTAOPass.js';
import {OutputPass} from 'three/addons/postprocessing/OutputPass.js';
import type {Quality} from './environment-lighting';

/** Optional geometry contact occlusion; native Gaussian comparison stays forward rendered. */
export class EnvironmentPost {
  private composer?:EffectComposer;private ao?:GTAOPass;private size=new T.Vector2();
  private width=0;private height=0;sceneCalls=0;sceneTriangles=0;
  enabled=false;active=false;private excluded:T.Object3D[]=[];
  constructor(private renderer:T.WebGLRenderer,private scene:T.Scene,private camera:T.PerspectiveCamera){}
  setQuality(q:Quality){this.enabled=q!=='low';}
  render(splats:boolean,excluded:T.Object3D[]){
    this.active=this.enabled&&!splats;
    if(!this.active){this.renderer.render(this.scene,this.camera);this.sceneCalls=this.renderer.info.render.calls;this.sceneTriangles=this.renderer.info.render.triangles;return;}
    if(!this.composer){
      this.composer=new EffectComposer(this.renderer);this.composer.renderTarget1.samples=this.composer.renderTarget2.samples=Math.min(4,this.renderer.capabilities.maxSamples);
      const color=new RenderPass(this.scene,this.camera),draw=color.render.bind(color);color.render=(...args)=>{draw(...args);this.sceneCalls=this.renderer.info.render.calls;this.sceneTriangles=this.renderer.info.render.triangles;};this.composer.addPass(color);
      this.ao=new GTAOPass(this.scene,this.camera);this.ao.blendIntensity=.38;
      this.ao.updateGtaoMaterial({radius:.65,thickness:1,distanceExponent:2,distanceFallOff:1,samples:8});
      this.ao.updatePdMaterial({radius:4,samples:8,rings:2});
      const render=this.ao.render.bind(this.ao);
      this.ao.render=(renderer,write,read,dt,mask)=>{
        const visibility=this.excluded.map(o=>o.visible);this.excluded.forEach(o=>o.visible=false);
        try{render(renderer,write,read,dt,mask);}finally{this.excluded.forEach((o,i)=>o.visible=visibility[i]);}
      };
      this.composer.addPass(this.ao);this.composer.addPass(new OutputPass());
    }
    this.renderer.getDrawingBufferSize(this.size);const width=this.size.x,height=this.size.y;
    if(this.width!==width||this.height!==height){this.width=width;this.height=height;this.composer.setPixelRatio(1);this.composer.setSize(width,height);this.ao!.setSize(Math.max(1,Math.round(width*.5)),Math.max(1,Math.round(height*.5)));}
    this.excluded=excluded;this.composer.render();
  }
  snapshot(){return {requested:this.enabled,active:this.active,method:'half-resolution GTAO, 0.65 m radius',gaussianBypass:true,bloom:false,blur:false};}
}
