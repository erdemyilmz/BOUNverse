import * as T from 'three';
/** Resource accounting, not vendor VRAM telemetry. Includes custom terrain array samplers. */
export function estimateResources24(scene:T.Scene,renderer?:T.WebGLRenderer){
 const buffers=new Set<ArrayBufferLike>(),textures=new Set<string>();let bufferBytes=0,textureBytes=0,drawables=0;
 const buffer=(a:ArrayBufferLike)=>{if(!buffers.has(a)){buffers.add(a);bufferBytes+=a.byteLength;}};
 const texture=(t:T.Texture)=>{const key=[t.source.uuid,t.type,t.format,t.colorSpace,t.wrapS,t.wrapT,t.minFilter,t.magFilter,t.flipY,t.generateMipmaps,t.anisotropy].join(':');if(textures.has(key))return;textures.add(key);
  const packed=t.mipmaps?.reduce((n,l:any)=>n+(l.data?.byteLength??0),0)??0;if(packed){textureBytes+=packed;return;}
  for(const image of Array.isArray(t.image)?t.image:[t.image]){if(!image?.width||!image?.height)continue;const components=t.format===T.RedFormat?1:t.format===T.RGFormat?2:4,bytes=t.type===T.FloatType?4:t.type===T.HalfFloatType?2:1;textureBytes+=Math.ceil(image.width*image.height*(image.depth??1)*components*bytes*(t.generateMipmaps?4/3:1));}
 };
 scene.traverse(o=>{if(!(o instanceof T.Mesh))return;drawables++;if(o.geometry.index)buffer(o.geometry.index.array.buffer);Object.values(o.geometry.attributes).forEach(a=>buffer((a as T.BufferAttribute).array.buffer));if(o instanceof T.InstancedMesh)buffer(o.instanceMatrix.array.buffer);
  for(const m of Array.isArray(o.material)?o.material:[o.material]){Object.values(m).forEach(v=>{if(v instanceof T.Texture)texture(v);});if(m.userData.livingTransmissionMap instanceof T.Texture)texture(m.userData.livingTransmissionMap);
   if(renderer){const uniforms=(renderer.properties.get(m) as {uniforms?:Record<string,{value:unknown}>}).uniforms??{};for(const u of Object.values(uniforms)as {value:unknown}[]){if(u.value instanceof T.Texture)texture(u.value);else if(Array.isArray(u.value))u.value.forEach(v=>{if(v instanceof T.Texture)texture(v);});}}
  }
 });if(scene.environment)texture(scene.environment);if(scene.background instanceof T.Texture)texture(scene.background);
 return {bufferBytes,textureBytes,totalEstimatedBytes:bufferBytes+textureBytes,textureStorageVariants:textures.size,drawables,driverVramAvailable:false,scope:'resident scene geometry/instances and material/custom-uniform textures; excludes driver padding, dormant caches and render targets'};
}
