import {siteFetch,publicSite} from './site';
import * as T from 'three';
import {productionPath,disposeProductionObject,type ProductionStore,type ProductionAsset,type ProductionFile,type ProductionLod} from './production-assets';
import {foliageLighting,isFoliageMaterial} from './environment-wind';

type Placement={id:string;asset:string;xz:[number,number];yaw:number;height_m:number;status:string};
type Cover=Pick<Placement,'asset'|'xz'|'yaw'>&{scale:number};
type MeshSpec={id:string;position:number[];lods:{lod0:ProductionFile;lod1?:ProductionFile}};
type Plan={schema:string;placements:Placement[];groundcover:Cover[];meshes:MeshSpec[]};
export type LandscapeIndex={placements:ProductionFile;library:Record<string,ProductionAsset>};
const centres:Record<string,[number,number]>={'anderson-garden':[67,51],'anderson-banks':[68,49],'court-fence':[227,78],'washburn-climber':[196,81]};
function safe(f:ProductionFile,ext:string){
 return productionPath(f.url)&&f.url.endsWith(ext)&&Number.isSafeInteger(f.bytes)&&f.bytes>0&&/^[a-f0-9]{64}$/.test(f.sha256);
}
export async function readLandscape(index:LandscapeIndex,existing:ProductionAsset[]){
 const file=index.placements;
 if(!safe(file,'.json'))throw Error('Invalid landscape plan');
 const r=await siteFetch('/campus/'+file.url,{signal:AbortSignal.timeout(publicSite?180000:12000)});
 const bytes=await r.arrayBuffer();
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),n=>n.toString(16).padStart(2,'0')).join('');
 if(!r.ok||bytes.byteLength!==file.bytes||hash!==file.sha256)throw Error('Landscape integrity mismatch');
 const plan:Plan=JSON.parse(new TextDecoder().decode(bytes));
 if(plan.schema!=='bounverse.landscape.v1')throw Error('Invalid landscape schema');
 const assets=new Set(existing.map(a=>a.id));
 for(const [id,a] of Object.entries(index.library)){
  if(id!==a.id||assets.has(id)||!safe(a.lods.lod0,'.glb')||!safe(a.lods.lod1,'.glb'))throw Error('Invalid plant '+id);
  assets.add(id);
 }
 for(const p of [...plan.placements,...plan.groundcover]){
  const size='scale' in p?p.scale:p.height_m;
  if(!assets.has(p.asset)||p.xz.length!==2||![...p.xz,p.yaw,size].every(Number.isFinite)||size<=0||size>40)throw Error('Invalid planting '+p.asset);
 }
 for(const m of plan.meshes)if(!Object.hasOwn(centres,m.id)||m.position.length!==3||m.position.some(n=>n!==0)||!safe(m.lods.lod0,'.glb')||m.lods.lod1&&!safe(m.lods.lod1,'.glb'))throw Error('Invalid garden mesh');
 return plan;
}
export class LandscapeMeshes{
 private slots:{spec:MeshSpec;root?:T.Group;lod?:ProductionLod;pending?:boolean;error?:string}[]=[];
 private disposed=false;
 error='';private externalProps24=false;setExternalProps24(value:boolean){this.externalProps24=value;for(const s of this.slots)if(s.spec.id==='court-fence')s.root?.traverse(o=>{if(o instanceof T.Mesh&&/^hoop_/.test(o.material.name))o.visible=!value;});}
 constructor(private store:ProductionStore,private group:T.Group,private changed:()=>void){}
 register(plan:Plan){this.slots=plan.meshes.map(spec=>({spec}));}
 get garden(){return this.slots.some(s=>s.spec.id==='anderson-garden'&&s.root);}
 snapshot(){return {error:this.error,meshes:this.slots.map(s=>({id:s.spec.id,lod:s.lod,pending:s.pending,error:s.error}))};}
 update(pos:T.Vector3,renderer:T.WebGLRenderer,camera:T.Camera,scene:T.Scene){
  for(const s of this.slots){
   const [x,z]=centres[s.spec.id],distance=Math.hypot(pos.x-x,pos.z-z);
   if(distance>175&&s.root){disposeProductionObject(s.root);s.root=undefined;s.lod=undefined;this.changed();}
   const lod=s.spec.lods.lod1&&distance>(s.lod==='lod0'?66:54)?'lod1':'lod0';
   if(distance>150||s.error||s.pending||s.lod===lod)continue;
   s.pending=true;
   void this.store.load(s.spec.lods[lod]!).then(async root=>{
    try{
     let count=0;
     root.traverse(o=>{
      if(!(o instanceof T.Mesh))return;
      // Published perimeter is closed. Preserve the playable entrance and use only the hoops.
      if(s.spec.id==='court-fence'&&!/^hoop_/.test(o.material.name)){o.visible=false;return;}
      count++;if(s.spec.id==='court-fence'&&this.externalProps24)o.visible=false;o.receiveShadow=true;o.castShadow=s.spec.id!=='anderson-banks';
      for(const m of Array.isArray(o.material)?o.material:[o.material]){
       if(s.spec.id==='anderson-banks'){m.polygonOffset=true;m.polygonOffsetFactor=-1;m.polygonOffsetUnits=-1;}
       if(s.spec.id==='washburn-climber'&&isFoliageMaterial(m))foliageLighting(m);
      }
     });
     if(!count)throw Error('Empty landscape '+s.spec.id);
     await this.store.prepare(root,renderer,camera,scene);
     if(this.disposed){disposeProductionObject(root);return;}
     if(s.root)disposeProductionObject(s.root);
     this.group.add(root);s.root=root;s.lod=lod;this.changed();
    }catch(e){disposeProductionObject(root);throw e;}
   }).catch(e=>s.error=String(e)).finally(()=>s.pending=false);
  }
 }
 dispose(){this.disposed=true;for(const s of this.slots)if(s.root)disposeProductionObject(s.root);}
}

