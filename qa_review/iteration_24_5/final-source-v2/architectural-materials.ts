import * as T from 'three';

export type ArchitecturalSurface='glass'|'stone'|'trim'|'recess'|'other';
/** Explicit semantics only: a dark opening, frame or photograph is not glazing. */
export function architecturalSurface(name:string):ArchitecturalSurface {
  if(/(?:^|_)(glass|glazing)(?:_|$)/i.test(name))return 'glass';
  if(/(?:^|_)(recess|opening)(?:_|$)/i.test(name))return 'recess';
  if(/(?:^|_)(stone|masonry)(?:_|$)/i.test(name))return 'stone';
  if(/(?:^|_)(trim|cornice)(?:_|$)/i.test(name))return 'trim';
  return 'other';
}
export function configureTexture(texture:T.Texture,color:boolean,anisotropy:number){
  texture.colorSpace=color?T.SRGBColorSpace:T.NoColorSpace;
  texture.anisotropy=anisotropy;texture.magFilter=T.LinearFilter;
  texture.minFilter=T.LinearMipmapLinearFilter;texture.generateMipmaps=true;texture.needsUpdate=true;
}

/** Runtime adaptations retain every authored texture and UV, and never edit the GLB. */
export class ArchitecturalMaterials {
  private materials=new Set<T.MeshStandardMaterial>();private textures=new Set<T.Texture>();
  private cache=new Map<T.Material,T.Material>();private glass=0;private stone=0;private recess=0;
  private roots=new WeakMap<T.Object3D,Set<T.Material>>();
  constructor(private anisotropy=8){}
  apply(root:T.Object3D){const originals=new Set<T.Material>();root.traverse(o=>{if(!(o instanceof T.Mesh))return;const source=Array.isArray(o.material)?o.material:[o.material];source.forEach(m=>originals.add(m));const result=source.map(m=>this.adapt(m));o.material=Array.isArray(o.material)?result:result[0];});this.roots.set(root,originals);}
  private adapt(source:T.Material){
    const cached=this.cache.get(source);if(cached)return cached;
    if(!(source instanceof T.MeshStandardMaterial))return source;
    const kind=architecturalSurface(source.name);
    let m:T.MeshStandardMaterial;
    if(kind==='glass'){
      const glass=new T.MeshPhysicalMaterial();T.MeshStandardMaterial.prototype.copy.call(glass,source);
      glass.defines={STANDARD:'',PHYSICAL:''};
      glass.ior=1.52;glass.transmission=0;glass.thickness=0;glass.specularIntensity=1;
      glass.metalness=0;glass.envMapIntensity=1.15;glass.roughness=source.roughnessMap?1:.09;
      // Opaque interior-backed glazing avoids fabricated interiors and a second scene render.
      m=glass;this.glass++;
    }else{m=source.clone();if(kind==='recess'){m.metalness=0;m.roughness=1;m.envMapIntensity=.25;this.recess++;}
      if(kind==='stone'||kind==='trim'){
        m.metalness=0;m.envMapIntensity=1;m.aoMapIntensity=.8;
        m.normalScale.copy(source.normalScale).multiplyScalar(kind==='stone'?1.15:.9);this.stone++;
        const previous=source.onBeforeCompile.bind(m),key=source.customProgramCacheKey();
        m.onBeforeCompile=(shader,renderer)=>{
          previous(shader,renderer);
          shader.vertexShader='varying vec3 architectureWorld;\n'+shader.vertexShader;
          shader.vertexShader=shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\narchitectureWorld=(modelMatrix*vec4(transformed,1.0)).xyz;');
          shader.fragmentShader='varying vec3 architectureWorld;\n'+shader.fragmentShader;
          shader.fragmentShader=shader.fragmentShader.replace('#include <color_fragment>',`#include <color_fragment>
            float architectureVariation=sin(architectureWorld.x*.37+sin(architectureWorld.z*.43))*sin(architectureWorld.y*.61);
            diffuseColor.rgb*=1.0+architectureVariation*0.025;`);
          shader.fragmentShader=shader.fragmentShader.replace('#include <roughnessmap_fragment>',`#include <roughnessmap_fragment>
            roughnessFactor=clamp(roughnessFactor+architectureVariation*.025,0.5,1.0);`);
        };
        m.customProgramCacheKey=()=>key+':architectural-weathering-v1';
      }
    }
    for(const key of ['map','emissiveMap','normalMap','roughnessMap','metalnessMap','aoMap'] as const){const t=m[key];if(t){configureTexture(t,key==='map'||key==='emissiveMap',this.anisotropy);this.textures.add(t);}}
    m.userData.architecturalSurface=kind;this.cache.set(source,m);this.materials.add(m);return m;
  }
  setQuality(anisotropy:number){if(anisotropy===this.anisotropy)return;this.anisotropy=anisotropy;for(const t of this.textures){t.anisotropy=anisotropy;t.needsUpdate=true;}}
  releaseRoot(root:T.Object3D){for(const original of this.roots.get(root)??[]){const adapted=this.cache.get(original);if(adapted)this.materials.delete(adapted as T.MeshStandardMaterial);this.cache.delete(original);original.dispose();}this.roots.delete(root);this.textures.clear();for(const m of this.materials)for(const key of ['map','emissiveMap','normalMap','roughnessMap','metalnessMap','aoMap'] as const)if(m[key])this.textures.add(m[key]!);}
  snapshot(){const count=(kind:string)=>[...this.materials].filter(m=>m.userData.architecturalSurface===kind).length;return {materials:this.materials.size,textures:this.textures.size,glass:count('glass'),stone:count('stone')+count('trim'),recess:count('recess'),anisotropy:this.anisotropy,authoredMapsPreserved:true};}
}
