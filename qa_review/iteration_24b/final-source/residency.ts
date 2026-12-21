import * as T from 'three';

// Conservative estimates for resident render resources. This excludes driver
// overhead and counts shared textures once per entry, so eviction is local.
export function renderBytes(root:T.Object3D){
 const seen=new Set<object>();
 let total=0;
 function count(a:ArrayBufferLike){if(!seen.has(a)){seen.add(a);total+=a.byteLength;}}
 root.traverse(o=>{
  if(!(o instanceof T.Mesh))return;
  const g:T.BufferGeometry=o.geometry;
  if(g.index)count(g.index.array.buffer);
  for(const a of Object.values(g.attributes))count(a.array.buffer);
  for(const m of Array.isArray(o.material)?o.material:[o.material]){
   for(const t of [...Object.values(m),m.userData.livingTransmissionMap]){
    if(!(t instanceof T.Texture)||seen.has(t.source)||!t.image)continue;
    seen.add(t.source);
    const levels=t.mipmaps??[];
    const packed=levels.reduce((n:number,l:any)=>n+(l.data?.byteLength??0),0);
    total+=packed||Math.ceil(t.image.width*t.image.height*(t.type===T.FloatType?16:t.type===T.HalfFloatType?8:4)*4/3);
   }
  }
 });
 return total;
}
export class Residency<V>{
 private items=new Map<string,{value:V;bytes:number}>();
 bytes=0;hits=0;evictions=0;
 constructor(public budget:number,private release:(value:V)=>void){}
 take(key:string){
  const item=this.items.get(key);if(!item)return;
  this.bytes-=item.bytes;this.items.delete(key);this.hits++;return item.value;
 }
 put(key:string,value:V,bytes:number){
  if(!Number.isFinite(bytes)||bytes<=0||bytes>this.budget){this.release(value);return;}
  const old=this.items.get(key);
  if(old){this.bytes-=old.bytes;this.items.delete(key);this.release(old.value);}
  this.items.set(key,{value,bytes});this.bytes+=bytes;this.trim(this.budget);
 }
 trim(budget:number){
  this.budget=budget;
  for(const [key,item] of this.items){
   if(this.bytes<=budget)break;
   this.items.delete(key);this.bytes-=item.bytes;this.evictions++;this.release(item.value);
  }
 }
 snapshot(){return {bytes:this.bytes,budget:this.budget,hits:this.hits,evictions:this.evictions,count:this.items.size};}
}
