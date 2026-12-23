import * as T from 'three';
/** Three.compile traverses invisible descendants. This facade warms only the active world,
 * while the real scene still supplies lighting/environment. No scene reparenting/cloning.
 */
export function visibleCompilationRoot(scene:T.Scene,camera:T.Camera){
 const root=new T.Group();root.traverse=callback=>scene.traverseVisible(o=>{if(o.layers.test(camera.layers))callback(o);});return root;
}
