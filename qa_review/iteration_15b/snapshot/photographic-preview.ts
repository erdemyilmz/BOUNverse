import * as T from 'three';
/** Photo-only RGBA pass over a complete architectural fallback. No physics interface. */
export class PhotographicPreviewComposer {
 private base=new T.WebGLRenderTarget(1,1,{type:T.HalfFloatType});private architecture=new T.WebGLRenderTarget(1,1,{type:T.HalfFloatType});private photo=new T.WebGLRenderTarget(1,1,{type:T.HalfFloatType});private size=new T.Vector2();
 private scene=new T.Scene();private camera=new T.OrthographicCamera(-1,1,1,-1,0,1);
 private material=new T.ShaderMaterial({depthTest:false,depthWrite:false,uniforms:{base:{value:this.base.texture},photo:{value:this.photo.texture},architecture:{value:this.architecture.texture},weight:{value:0}},vertexShader:'varying vec2 vUv;void main(){vUv=uv;gl_Position=vec4(position.xy,0.0,1.0);}',fragmentShader:`uniform sampler2D base;uniform sampler2D photo;uniform sampler2D architecture;uniform float weight;varying vec2 vUv;
 void main(){vec4 p=texture2D(photo,vUv);vec3 b=texture2D(base,vUv).rgb;float a=smoothstep(.06,.65,p.a);vec3 c=p.rgb/max(p.a,.0001);vec3 result=mix(b,c,a);if(weight<.999)result=mix(texture2D(architecture,vUv).rgb,result,weight);gl_FragColor=vec4(result,1.0);
 #include <tonemapping_fragment>
 #include <colorspace_fragment>
 }`});
 private quad=new T.Mesh(new T.PlaneGeometry(2,2),this.material);calls=0;triangles=0;
 constructor(){this.scene.add(this.quad);}
 render(renderer:T.WebGLRenderer,world:T.Scene,camera:T.Camera,roots:T.Object3D[],hiddenModels:T.Object3D[],weight:number,suppress:(enabled:boolean)=>void){
  renderer.getDrawingBufferSize(this.size);if(this.base.width!==this.size.x||this.base.height!==this.size.y){this.base.setSize(this.size.x,this.size.y);this.photo.setSize(this.size.x,this.size.y);}
  const target=renderer.getRenderTarget(),background=world.background,fog=world.fog,clear=renderer.getClearColor(new T.Color()),alpha=renderer.getClearAlpha(),shadow=renderer.shadowMap.autoUpdate;
  const modelsVisibility=new Map(hiddenModels.map(o=>[o,o.visible]));const visibility=new Map(world.children.map(o=>[o,o.visible]));this.calls=0;this.triangles=0;
  try{
   roots.forEach(o=>o.visible=false);
   if(weight<.999){if(this.architecture.width!==this.size.x||this.architecture.height!==this.size.y)this.architecture.setSize(this.size.x,this.size.y);suppress(false);renderer.setRenderTarget(this.architecture);renderer.clear();renderer.render(world,camera);this.calls+=renderer.info.render.calls;this.triangles+=renderer.info.render.triangles;}
   suppress(true);hiddenModels.forEach(o=>o.visible=false);renderer.setRenderTarget(this.base);renderer.clear();renderer.render(world,camera);this.calls+=renderer.info.render.calls;this.triangles+=renderer.info.render.triangles;
   for(const child of world.children)child.visible=roots.includes(child);roots.forEach(o=>o.visible=true);world.background=null;world.fog=null;renderer.shadowMap.autoUpdate=false;
   renderer.setRenderTarget(this.photo);renderer.setClearColor(0,0);renderer.clear();renderer.render(world,camera);this.calls+=renderer.info.render.calls;this.triangles+=renderer.info.render.triangles;
   this.material.uniforms.weight.value=weight;renderer.setRenderTarget(target);renderer.setClearColor(clear,alpha);renderer.render(this.scene,this.camera);this.calls++;
  }finally{suppress(weight>.05);for(const [o,v]of modelsVisibility)o.visible=v;for(const [o,v]of visibility)o.visible=v;world.background=background;world.fog=fog;renderer.shadowMap.autoUpdate=shadow;renderer.setClearColor(clear,alpha);renderer.setRenderTarget(target);}
 }
 snapshot(){return {method:'isolated photographic RGBA + architectural hole fallback',width:this.base.width,height:this.base.height,calls:this.calls,triangles:this.triangles};}
 dispose(){this.base.dispose();this.photo.dispose();this.architecture.dispose();this.quad.geometry.dispose();this.material.dispose();}
}
