import * as T from 'three';
/** Horizontal production floor indices only; original files and colliders stay unchanged. */
export function repairGroundWinding(geometry:T.BufferGeometry,matrix=new T.Matrix4()){
 const position=geometry.attributes.position,index=geometry.index,keep:number[]=[],a=new T.Vector3(),b=new T.Vector3(),c=new T.Vector3();let reversed=0,degenerate=0;
 for(let i=0;i<(index?.count??position.count);i+=3){const ia=index?index.getX(i):i,ib=index?index.getX(i+1):i+1,ic=index?index.getX(i+2):i+2;a.fromBufferAttribute(position,ia).applyMatrix4(matrix);b.fromBufferAttribute(position,ib).applyMatrix4(matrix);c.fromBufferAttribute(position,ic).applyMatrix4(matrix);const up=(b.z-a.z)*(c.x-a.x)-(b.x-a.x)*(c.z-a.z);if(Math.abs(up)<1e-10){degenerate++;continue;}if(up<0){keep.push(ia,ic,ib);reversed++;}else keep.push(ia,ib,ic);}
 if(reversed||degenerate)geometry.setIndex(keep);return {reversed,degenerate};
}
