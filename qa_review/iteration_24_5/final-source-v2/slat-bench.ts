import * as T from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';

// Observed timber boards on iron legs (gm-054..057). Local front is +Z.
export function slatBench(){
 const parts:T.BufferGeometry[]=[];
 function board(w:number,h:number,d:number,x:number,y:number,z:number,hex:number,angle=0){
  const g=new T.BoxGeometry(w,h,d);g.rotateX(angle);g.translate(x,y,z);
  const colors=new Float32Array(g.attributes.position.count*3),color=new T.Color(hex);
  for(let i=0;i<colors.length;i+=3)color.toArray(colors,i);
  g.setAttribute('color',new T.BufferAttribute(colors,3));parts.push(g);
 }
 for(let i=0;i<5;i++)board(1.82,.04,.09,0,.46,.225-i*.105,[0x8e542f,0xa06641,0x834928][i%3]);
 for(let i=0;i<3;i++)board(1.82,.105,.035,0,.59+.127*i,-.23-.022*i,0x905535,-.17);
 for(const x of [-.72,.72]){
  for(const z of [-.18,.19]){
   board(.058,.445,.055,x,.2225,z,0x292d2d);
   board(.10,.019,.11,x,.0095,z,0x202324);
  }
  board(.057,.06,.55,x,.413,0,0x262929);
  board(.048,.5,.05,x,.655,-.298,0x262929,-.17);
 }
 const geometry=mergeGeometries(parts);parts.forEach(g=>g.dispose());
 return new T.Mesh(geometry,new T.MeshStandardMaterial({vertexColors:true,roughness:.73,name:'slatted-timber-iron'}));
}
