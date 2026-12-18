import * as T from 'three';

/** Validate the publisher's conformed floor without flattening its curbs or changing baked geometry. */
export async function verifyConformedGround(root:T.Object3D,support:(x:number,z:number)=>number|undefined){
 root.updateMatrixWorld(true);const deviations:number[]=[],outliers:number[][]=[];let missing=0,probes=0;
 const meshes:T.Mesh[]=[];root.traverse(o=>{if(o instanceof T.Mesh&&/^ground_/.test(o.name)&&!o.name.includes('curb'))meshes.push(o);});
 const perMesh:Record<string,{samples:number;max:number;over2cm:number}>={};
 for(const mesh of meshes){if(mesh.name.endsWith('_detail'))continue;const position=mesh.geometry.attributes.position,index=mesh.geometry.index,a=new T.Vector3(),b=new T.Vector3(),c=new T.Vector3(),ab=new T.Vector3(),ac=new T.Vector3(),centre=new T.Vector3();const stats={samples:0,max:0,over2cm:0};perMesh[mesh.name]=stats;
  for(let i=0;i<(index?.count??position.count);i+=3){const ids=[0,1,2].map(k=>index?index.getX(i+k):i+k);a.fromBufferAttribute(position,ids[0]).applyMatrix4(mesh.matrixWorld);b.fromBufferAttribute(position,ids[1]).applyMatrix4(mesh.matrixWorld);c.fromBufferAttribute(position,ids[2]).applyMatrix4(mesh.matrixWorld);const normal=ab.subVectors(b,a).cross(ac.subVectors(c,a));if(normal.y/Math.max(.000001,normal.length())<=.35)continue;
   centre.copy(a).add(b).add(c).multiplyScalar(1/3);for(const vertex of [a,b,c]){const probe=vertex.clone().lerp(centre,.001);const y=support(probe.x,probe.z);if(y===undefined)missing++;else{const d=Math.abs(vertex.y-y-.015);deviations.push(d);stats.samples++;stats.max=Math.max(stats.max,d);if(d>.02)stats.over2cm++;if(d>.02&&outliers.length<40)outliers.push([vertex.x,vertex.y,vertex.z,d]);}if(++probes%600===0)await new Promise<void>(r=>setTimeout(r,0));}
  }
 }
 deviations.sort((a,b)=>a-b);const p99=deviations[Math.floor(deviations.length*.99)]??Infinity,max=deviations.at(-1)??Infinity;
 const valid=deviations.length>100&&missing/Math.max(1,probes)<.01&&p99<=.02&&Object.values(perMesh).reduce((n,s)=>n+s.over2cm,0)/Math.max(1,probes)<.005;
 return {valid,alignmentComplete:max<=.02,reviewRequired:max>.02,checked:probes,missing,p99,max,outliers,perMesh,geometryChanged:false,policy:'upward paving vertices checked 0.1% toward their triangle interior against support +0.015 m (float32 boundary vertices may belong to the neighbouring floor); vertical curbs/skirts and authored steps preserved'};
}

// Union at texel centres. Independent antialiased canvas fills left translucent
// diagonals inside solid paving. Never dilate into uncovered terrain.
export function rasterFloor(data:Uint8Array,width:number,height:number,points:T.Vector3[]){
 const xs=points.map(p=>(p.x-20)*width/240),ys=points.map(p=>p.z*height/180);
 const end=Math.min(height,Math.ceil(Math.max(...ys)-.5));
 for(let row=Math.max(0,Math.ceil(Math.min(...ys)-.5));row<end;row++){
  const y=row+.5;let left=Infinity,right=-Infinity;
  for(let i=0;i<3;i++){
   const j=(i+1)%3;
   if((ys[i]>y)===(ys[j]>y))continue;
   const x=xs[i]+(y-ys[i])*(xs[j]-xs[i])/(ys[j]-ys[i]);
   left=Math.min(left,x);right=Math.max(right,x);
  }
  if(right>left&&right>0&&left<width)data.fill(255,row*width+Math.max(0,Math.ceil(left-.5)),row*width+Math.min(width,Math.ceil(right-.5)));
 }
}

export async function groundCoverage(root:T.Object3D){
 const width=4096,height=3072,pixels=new Uint8Array(width*height);
 root.updateMatrixWorld(true);let triangles=0;
 const meshes:T.Mesh[]=[];root.traverse(o=>{if(o instanceof T.Mesh)meshes.push(o);});
 const p=[new T.Vector3(),new T.Vector3(),new T.Vector3()];
 for(const mesh of meshes){
  const position=mesh.geometry.attributes.position,index=mesh.geometry.index;
  for(let i=0;i<(index?.count??position.count);i+=3){
   for(let k=0;k<3;k++)p[k].fromBufferAttribute(position,index?index.getX(i+k):i+k).applyMatrix4(mesh.matrixWorld);
   rasterFloor(pixels,width,height,p);
   if(++triangles%1500===0)await new Promise<void>(r=>setTimeout(r,0));
  }
 }
 const texture=new T.DataTexture(pixels,width,height,T.RedFormat);
 texture.userData.currentGroundCoverage=true;texture.needsUpdate=true;
 return {texture,triangles};
}
