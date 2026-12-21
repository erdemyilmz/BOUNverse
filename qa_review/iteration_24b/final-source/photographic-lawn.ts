import {siteFetch} from './site';
import * as T from 'three';

// One sampler for five RGB/normal/ORH triplets and two linear, independent RGBA controls.
// Raw controls avoid browser premultiplication erasing dry/lush weights when soil alpha is zero.
export class PhotographicLawn {
  readonly tiles={value:new T.DataArrayTexture(new Uint8Array(4),1,1,1)};
  readonly strength={value:0};
  private active=true;
  private enabled=false;
  state='idle';
  setEnabled(on:boolean){
    this.enabled=on;
    this.strength.value=Number(on&&this.state==='ready');
    if(on&&this.state==='idle')void this.load().catch(e=>{this.state=String(e);});
  }
  private async load(){
    this.state='loading';
    const size=512,bytes=size*size*4,data=new Uint8Array(bytes*17);
    const read=async(name:string)=>{
      const r=await siteFetch('/environment/lawn19/'+name,{priority:'low'});
      if(!r.ok)throw Error(name);
      return r;
    };
    const response=await read('controls.gz');
    const stream=response.headers.get('content-encoding')?response.body!:response.body!.pipeThrough(new DecompressionStream('gzip'));
    const controls=new Uint8Array(await new Response(stream).arrayBuffer());
    if(controls.length!==2*bytes)throw Error('Invalid control dimensions');
    data.set(controls,15*bytes);
    const ctx=new OffscreenCanvas(size,size).getContext('2d',{willReadFrequently:true})!;
    let i=0;
    for(const layer of ['base','dry','lush','thin','soil']){
      if(!this.active)return;
      for(const suffix of ['albedo','normal','orh']){
        const bitmap=await createImageBitmap(await (await read(layer+'_'+suffix+'.jpg')).blob(),{colorSpaceConversion:'none',imageOrientation:'flipY'});
        ctx.drawImage(bitmap,0,0);bitmap.close();
        data.set(ctx.getImageData(0,0,size,size).data,bytes*i++);
      }
      await new Promise(requestAnimationFrame);
    }
    if(!this.active)return;
    const tex=new T.DataArrayTexture(data,size,size,17);
    tex.wrapS=tex.wrapT=T.RepeatWrapping;tex.generateMipmaps=true;
    tex.magFilter=T.LinearFilter;tex.minFilter=T.LinearMipmapLinearFilter;tex.anisotropy=4;
    tex.needsUpdate=true;this.tiles.value.dispose();this.tiles.value=tex;
    this.state='ready';this.strength.value=Number(this.enabled);
  }
  dispose(){this.active=false;this.tiles.value.dispose();}
}

export const lawnShader=`
uniform highp sampler2DArray lawnTiles;
uniform float lawnEnabled;
vec4 lawnSample(vec2 uv,float layer){
 return textureGrad(lawnTiles,vec3(uv,layer),dFdx(uv),dFdy(uv));
}
void lawnLayer(vec2 uv,float index,float weight,inout vec3 albedo,inout vec4 normalTex,inout vec4 orh){
 vec3 c=lawnSample(uv,index).rgb;
 albedo+=weight*sRGBTransferEOTF(vec4(c,1.)).rgb;
 normalTex+=weight*lawnSample(uv,index+1.);
 orh+=weight*lawnSample(uv,index+2.);
}
`;
export const lawnBlend=`
 vec2 localLawn=(envWorld.xz-vec2(20.,0.))/vec2(240.,180.);
 vec2 margin=min(localLawn,1.-localLawn)*vec2(240.,180.);
 float lawnMix=lawnEnabled*smoothstep(0.,4.,min(margin.x,margin.y));
 vec4 lawnN=vec4(0.),lawnOrh=vec4(0.);
 if(lawnMix>0.){
   vec4 w=lawnSample(localLawn,15.);
   vec4 control=lawnSample(localLawn,16.);
   lawnMix*=smoothstep(.1,.9,control.r);
   // Edge distance is stored in metres * 25/255. Keep wear inside the lawn.
   float worn=(1.-smoothstep(.03,.43,control.a*10.2))*control.r;
   w=mix(w,vec4(.16,.0,.42,.30),worn*.62);
   w/=max(1.,dot(w,vec4(1.)));
   vec3 base=vec3(0.);
   vec2 p=envWorld.xz;
   vec2 q=p+.09*sin(p.yx*.79+sin(p*.37));
   lawnLayer(q/2.2,0.,1.-dot(w,vec4(1.)),base,lawnN,lawnOrh);
   lawnLayer(q/2.6,3.,w.r,base,lawnN,lawnOrh);
   lawnLayer(q/2.4,6.,w.g,base,lawnN,lawnOrh);
   lawnLayer(q/2.,9.,w.b,base,lawnN,lawnOrh);
   lawnLayer(q/1.8,12.,w.a,base,lawnN,lawnOrh);
   base*=(.5+control.g)*(vec3(1.)+(control.b-.5)*vec3(.52,0.,-.55));
   envGrass=mix(envGrass,base,lawnMix);
 }
`;
