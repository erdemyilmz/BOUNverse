import * as T from 'three';
/** Area-weighted accumulation must never target normalized integer storage. */
export function recomputeShadingNormals(geometry:T.BufferGeometry){
 geometry.setAttribute('normal',new T.Float32BufferAttribute(new Float32Array(geometry.attributes.position.count*3),3));
 geometry.computeVertexNormals();geometry.userData.floatShadingNormals=true;
}
