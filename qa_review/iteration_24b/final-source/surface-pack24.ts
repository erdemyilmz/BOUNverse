import * as T from 'three';
export function packAoRoughness(ao:Uint8ClampedArray,rough:Uint8ClampedArray){
 if(ao.length!==rough.length||ao.length%4)throw Error('Surface channel dimensions differ');
 const data=new Uint8Array(ao.length);for(let i=0;i<data.length;i+=4){data[i]=ao[i];data[i+1]=rough[i+1];data[i+2]=0;data[i+3]=255;}return data;
}
/** Runtime-only packing of existing data maps; no new publisher/source image is written. */
export async function packedGrass24(ao:T.Texture,rough:T.Texture,target:T.DataTexture){
 const started=performance.now();while(!(ao.image as HTMLImageElement|undefined)?.width||!(rough.image as HTMLImageElement|undefined)?.width){if(performance.now()-started>30000)throw Error('Grass data maps unavailable');await new Promise(r=>setTimeout(r,25));}
 const imageA=ao.image as HTMLImageElement,imageR=rough.image as HTMLImageElement;const width=Math.min(1024,imageA.width,imageR.width),height=Math.min(1024,imageA.height,imageR.height),canvas=document.createElement('canvas');canvas.width=width;canvas.height=height;
 const ctx=canvas.getContext('2d',{willReadFrequently:true})!;ctx.drawImage(imageA,0,0,width,height);const a=ctx.getImageData(0,0,width,height).data;ctx.clearRect(0,0,width,height);ctx.drawImage(imageR,0,0,width,height);const r=ctx.getImageData(0,0,width,height).data;
 target.dispose();target.image={data:packAoRoughness(a,r),width,height};target.needsUpdate=true;
}

