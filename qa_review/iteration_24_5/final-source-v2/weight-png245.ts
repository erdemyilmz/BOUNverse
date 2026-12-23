import {unzlibSync} from 'three/addons/libs/fflate.module.js';
/** Weight PNGs use RGBA as four independent linear channels, including RGB at A=0.
 * Decode verified 8-bit, non-interlaced RGBA publications without Canvas premultiplication.
 */
export function decodeWeightPng245(bytes:Uint8Array){
 const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);if(view.getUint32(0)!==0x89504e47||view.getUint32(4)!==0x0d0a1a0a)throw Error('Not a PNG');
 let width=0,height=0,total=0;const chunks:Uint8Array[]=[];
 for(let at=8;at+12<=bytes.length;){const n=view.getUint32(at),type=view.getUint32(at+4);if(at+12+n>bytes.length)throw Error('Truncated PNG');if(type===0x49484452){width=view.getUint32(at+8);height=view.getUint32(at+12);if(n!==13||bytes[at+16]!==8||bytes[at+17]!==6||bytes[at+18]||bytes[at+19]||bytes[at+20]||width<1||height<1||width>2048||height>2048)throw Error('Unsupported weight PNG contract');}if(type===0x49444154){chunks.push(bytes.subarray(at+8,at+8+n));total+=n;}at+=n+12;if(type===0x49454e44)break;}
 if(!width||!chunks.length)throw Error('Missing weight PNG data');const compressed=new Uint8Array(total);let offset=0;for(const c of chunks){compressed.set(c,offset);offset+=c.length;}const row=width*4,raw=unzlibSync(compressed),data=new Uint8Array(row*height);if(raw.length!==(row+1)*height)throw Error('Invalid weight PNG length');
 for(let y=0;y<height;y++){const filter=raw[y*(row+1)];if(filter>4)throw Error('Invalid PNG filter');for(let x=0;x<row;x++){const i=y*row+x,a=x>=4?data[i-4]:0,b=y?data[i-row]:0,c=y&&x>=4?data[i-row-4]:0,p=a+b-c,pa=Math.abs(p-a),pb=Math.abs(p-b),pc=Math.abs(p-c),prediction=filter===0?0:filter===1?a:filter===2?b:filter===3?Math.floor((a+b)/2):pa<=pb&&pa<=pc?a:pb<=pc?b:c;data[i]=(raw[y*(row+1)+1+x]+prediction)&255;}}
 return {width,height,data};
}
