import * as T from 'three';
import type {PlacedLibrary} from './production-library';

/** Stable uniforms: distance/LOD ownership must never compile a new clipping shader. */
export class ProductionPropMask {
 readonly bounds:T.Vector4[];readonly heights:T.Vector2[];readonly records:PlacedLibrary[];
 constructor(candidates:PlacedLibrary[],private kind:'plant'|'furniture'){
  const kinds=kind==='plant'?['weeping_tree','cypress','shrub_ball','hedge','juniper_bed']:['bench','cafe_set','picnic_table','bin','globe_lamp'];
  this.records=candidates.filter(p=>kinds.includes(p.kind));this.bounds=this.records.map(()=>new T.Vector4());this.heights=this.records.map(()=>new T.Vector2());
 }
 update(active:Set<string>){this.records.forEach((p,i)=>{const radius=p.kind==='weeping_tree'?p.radius+1:p.kind==='bench'?1.35:p.kind==='cafe_set'||p.kind==='picnic_table'?1.15:p.kind==='hedge'?p.radius+.12:p.kind==='globe_lamp'?.3:p.radius+.12;this.bounds[i].set(p.position.x,p.position.z,radius,Number(active.has(p.id)));this.heights[i].set(this.kind==='plant'?-10000:p.position.y-.15,this.kind==='plant'?10000:p.position.y+p.height+1);});}
 get count(){return this.records.length;}
 patch(shader:Parameters<T.Material['onBeforeCompile']>[0]){if(!this.count)return;shader.uniforms.productionPropBounds={value:this.bounds};shader.uniforms.productionPropHeights={value:this.heights};shader.fragmentShader=`uniform vec4 productionPropBounds[${this.count}];\nuniform vec2 productionPropHeights[${this.count}];\n`+shader.fragmentShader;}
 get fragment(){return this.count?`for(int productionI=0;productionI<${this.count};productionI++){vec4 productionB=productionPropBounds[productionI];vec2 productionH=productionPropHeights[productionI];if(productionB.w>.5&&distance(productionWorld.xz,productionB.xy)<productionB.z&&productionWorld.y>productionH.x&&productionWorld.y<productionH.y)discard;}`:'';}
}
