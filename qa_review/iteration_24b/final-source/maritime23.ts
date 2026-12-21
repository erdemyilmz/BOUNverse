import {rendering24} from './rendering24';
import {Wake24} from './wake24';
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {MeshoptDecoder} from 'three/addons/libs/meshopt_decoder.module.js';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import type {BosphorusWater} from './bosphorus-water';
import type {Quality} from './environment-lighting';

type Kind='passenger-ferry'|'small-boat'|'cargo';
type File={url:string;sha256:string;bytes:number};
export type MaritimeManifest={schema:'bounverse.maritime.v1';origin:{lat:number;lon:number;elevation:number};seaY:number;assets:{id:string;kind:Kind;file:File;lengthM:number;beamM:number;scale:number;waterlineOffsetM:number;forward?:'+z'|'-z'|'+x'|'-x'}[];routes:File};
type Routes={schema:'bounverse.maritime-routes.v1';routes:{id:string;kind:Kind;points:[number,number][];speedMps:number;count:number;status:string}[]};
export function validateMaritime(m:MaritimeManifest,origin:MaritimeManifest['origin']){
 const file=(f:File)=>f&&/^\/campus\/production\/maritime\/v23\/[\w./-]+$/.test(f.url)&&!f.url.includes('..')&&/^[a-f0-9]{64}$/.test(f.sha256)&&f.bytes>0&&f.bytes<24e6;
 if(m?.schema!=='bounverse.maritime.v1'||!m.origin||!Object.keys(origin).every(k=>Math.abs(origin[k as keyof typeof origin]-m.origin[k as keyof typeof origin])<1e-7)||Math.abs(m.seaY+origin.elevation)>.02||!Array.isArray(m.assets)||m.assets.length>12||!file(m.routes)||m.assets.some(a=>!file(a.file)||!['passenger-ferry','small-boat','cargo'].includes(a.kind)||!(a.scale>0&&a.scale<100)||!(a.lengthM>0&&a.lengthM<250)||!(a.beamM>0&&a.beamM<50)||!Number.isFinite(a.waterlineOffsetM)))throw Error('Invalid maritime publication');return m;
}
export function validateRoutes(r:Routes){if(r?.schema!=='bounverse.maritime-routes.v1'||!Array.isArray(r.routes)||r.routes.length>8||r.routes.some(v=>!['passenger-ferry','small-boat','cargo'].includes(v.kind)||!Array.isArray(v.points)||v.points.length<2||v.points.length>128||v.points.some(p=>p.length!==2||!p.every(Number.isFinite))||!(v.speedMps>0&&v.speedMps<=12)||!Number.isInteger(v.count)||v.count<1||v.count>4))throw Error('Invalid maritime routes');return r;}

/** Fast visual-water containment only; never a Rapier/navigation surface. */
export function waterQuery(mesh:T.Mesh){
 mesh.updateMatrixWorld(true);const p=mesh.geometry.attributes.position,index=mesh.geometry.index,triangles:number[][]=[],cells=new Map<string,number[]>(),v=new T.Vector3(),size=256;
 for(let i=0;i<(index?.count??p.count);i+=3){const t:number[]=[];for(let k=0;k<3;k++){v.fromBufferAttribute(p,index?index.getX(i+k):i+k).applyMatrix4(mesh.matrixWorld);t.push(v.x,v.z);}if(Math.abs((t[2]-t[0])*(t[5]-t[1])-(t[4]-t[0])*(t[3]-t[1]))<1e-6)continue;const n=triangles.push(t)-1;for(let x=Math.floor(Math.min(t[0],t[2],t[4])/size);x<=Math.floor(Math.max(t[0],t[2],t[4])/size);x++)for(let z=Math.floor(Math.min(t[1],t[3],t[5])/size);z<=Math.floor(Math.max(t[1],t[3],t[5])/size);z++){const key=x+','+z,a=cells.get(key)??[];a.push(n);cells.set(key,a);}}
 return (x:number,z:number)=>{for(const i of cells.get(Math.floor(x/size)+','+Math.floor(z/size))??[]){const t=triangles[i],cross=(ax:number,az:number,bx:number,bz:number)=>(x-bx)*(az-bz)-(ax-bx)*(z-bz),a=cross(t[0],t[1],t[2],t[3]),b=cross(t[2],t[3],t[4],t[5]),c=cross(t[4],t[5],t[0],t[1]);if(!((a<-.001||b<-.001||c<-.001)&&(a>.001||b>.001||c>.001)))return true;}return false;};
}

/** Temporary self-authored development geometry; replaced by verified publisher GLBs. */
export function developmentVessel(kind:Kind){
 const length=kind==='cargo'?86:kind==='passenger-ferry'?34:8,beam=kind==='cargo'?14:kind==='passenger-ferry'?9:2.7,draft=kind==='cargo'?4:kind==='passenger-ferry'?2:.75,root=new T.Group();
 const pos:number[]=[],ix:number[]=[];for(let i=0;i<=32;i++){const t=i/32,z=(t-.5)*length,w=beam*.5*(.22+.78*Math.pow(Math.sin(Math.PI*Math.min(.999,t+.04)),.48))*(1-Math.pow(t,12));for(const [x,y]of [[-1,0],[-.95,-.55],[-.6,-1],[0,-1.06],[.6,-1],[.95,-.55],[1,0],[0,0]])pos.push(x*w,y*draft,z);if(i<32)for(let j=0;j<8;j++){const a=i*8+j,b=i*8+(j+1)%8;ix.push(a,b,a+8,b,b+8,a+8);}}
 const hull=new T.BufferGeometry();hull.setAttribute('position',new T.Float32BufferAttribute(pos,3));hull.setIndex(ix);hull.computeVertexNormals();
 root.add(new T.Mesh(hull,new T.MeshStandardMaterial({color:kind==='cargo'?0x263d44:0xe0e1d8,roughness:.42,metalness:.1})));
 const boxes:T.BufferGeometry[]=[],windows:T.BufferGeometry[]=[],up=kind==='cargo'?4.5:kind==='passenger-ferry'?2.7:1.1;
 const box=(x:number,y:number,z:number,w:number,h:number,l:number,list=boxes)=>list.push(new T.BoxGeometry(w,h,l).translate(x,y,z));
 box(0,.18,0,beam*.91,.35,length*.83);box(0,up,-length*.12,beam*.76,up*1.5,length*(kind==='cargo'?.18:.54));
 if(kind==='passenger-ferry'){box(0,up*1.9,-length*.14,beam*.70,.24,length*.49);box(0,up*1.65,-length*.14,beam*.65,.85,length*.44);}
 for(const side of [-1,1])for(let i=0;i<(kind==='small-boat'?3:9);i++)box(side*beam*.385,up+.25,(i/(kind==='small-boat'?2:8)-.5)*length*.43-length*.12,.06,up*.42,length*.035,windows);
 const white=new T.MeshStandardMaterial({color:0xe8e5db,roughness:.65}),glass=new T.MeshPhysicalMaterial({color:0x152f3d,roughness:.22,metalness:0,ior:1.5,envMapIntensity:1});
 root.add(new T.Mesh(mergeGeometries(boxes)!,white),new T.Mesh(mergeGeometries(windows)!,glass));boxes.forEach(g=>g.dispose());windows.forEach(g=>g.dispose());
 if(kind==='cargo'){const g=new T.BoxGeometry(beam*.27,2.8,10),m=new T.MeshStandardMaterial({roughness:.85}),containers=new T.InstancedMesh(g,m,12);for(let i=0;i<12;i++){containers.setMatrixAt(i,new T.Matrix4().makeTranslation(((i%3)-1)*beam*.29,1.65,Math.floor(i/3)*11-length*.03));containers.setColorAt(i,new T.Color([0x6d3830,0x687d83,0xc2b89b,0x3c6065][i%4]));}root.add(containers);}
 root.name='DEVELOPMENT '+kind;root.userData.development=true;return {root,length,beam,waterline:kind==='cargo'?2:kind==='passenger-ferry'?1:.35};
}
type SourceAsset={id:string;kind:string;length_m:number;beam_m:number;waterline:{y:number};lods:Record<string,File>};
export type SourceManifest={schema:string;frame:{vessel:string};routes:File;vessels:SourceAsset[]};
export type SourceRoutes={schema:string;sea_y:number;transit_lanes:{id:string;polyline:[number,number][];speed_kn:number[]}[];ferry_lines:{id:string;polyline:[number,number][];vessel:string[];speed_kn:number[]}[];crossings:{id:string;polyline:[number,number][];vessel:string[];speed_kn:number[]}[]};
export function publicationFile(f:File):File{
 const url=f.url.startsWith('maritime/v23/')?'/campus/production/'+f.url:f.url;
 if(!/^\/campus\/production\/maritime\/v23\/[\w./-]+$/.test(url)||url.includes('..')||!/^([a-f0-9]{64})$/.test(f.sha256)||!(f.bytes>0&&f.bytes<24e6))throw Error('Invalid maritime file');return {...f,url};
}
export function sourceContract(m:SourceManifest,r:SourceRoutes,seaY:number){
 if(m.schema!=='bounverse.maritime.v1'||!m.frame?.vessel.includes('+X bow')||!Array.isArray(m.vessels)||m.vessels.length>24||r.schema!=='bounverse.maritime-routes.v1'||(!Number.isFinite(r.sea_y)||Math.abs(r.sea_y-seaY)>.02))throw Error('Invalid maritime frame');
 publicationFile(m.routes);for(const a of m.vessels){if(!(a.length_m>0&&a.length_m<250&&a.beam_m>0&&a.beam_m<50)||a.waterline.y!==0)throw Error('Invalid vessel dimensions');for(const l of ['lod0','lod1','lod2'])publicationFile(a.lods[l]);}
 for(const routes of [r.transit_lanes,r.ferry_lines,r.crossings]){if(!Array.isArray(routes)||routes.length>24)throw Error('Invalid routes');for(const a of routes)if(!Array.isArray(a.polyline)||a.polyline.length<2||a.polyline.length>1024||a.polyline.some(p=>p.length!==2||!p.every(Number.isFinite))||!a.speed_kn?.every(v=>v>0&&v<30))throw Error('Invalid route points');}
 return {manifest:m,routes:r};
}
/** Retain the longest source-polyline section safe on the installed sea mask. Never invent a land shortcut. */
export function safeRoute(points:[number,number][],contains:(x:number,z:number)=>boolean,clearance:number){
 const runs:[number,number][][]=[];let run:[number,number][]=[];
 const flush=()=>{if(run.length>1)runs.push(run);run=[];};
 for(let i=0;i<points.length;i++){const p=points[i],next=points[Math.min(i+1,points.length-1)],prior=points[Math.max(0,i-1)],dx=next[0]-prior[0],dz=next[1]-prior[1],d=Math.hypot(dx,dz)||1;
  const safe=Math.hypot(p[0],p[1])<6500&&[-1,0,1].every(k=>contains(p[0]+dz/d*clearance*k,p[1]-dx/d*clearance*k));if(safe)run.push(p);else flush();}
 flush();const length=(a:[number,number][])=>a.reduce((n,p,i)=>n+(i?Math.hypot(p[0]-a[i-1][0],p[1]-a[i-1][1]):0),0);runs.sort((a,b)=>length(b)-length(a));return runs[0]??[];
}
type Vessel={root:T.Group;curve:T.CatmullRomCurve3;length:number;beam:number;speed:number;phase:number;routeLength:number;waterline:number;lights:T.Points[];kind:Kind;owned:boolean;source?:SourceAsset;lod?:string;pending?:string;model?:T.Group;lastSimulation?:number};
export class Maritime23{
 readonly group=new T.Group();private trail=rendering24?new Wake24():undefined;private vessels:Vessel[]=[];private clock=0;private active=true;private started=false;private quality:Quality='medium';private error='';private publication='temporary-development';private rejected=0;private sourceBytes=0;private visible=0;private buffers=new Map<string,Promise<ArrayBuffer>>();private loader=new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);private routeAudit:{id:string;sourcePoints:number;retainedPoints:number}[]=[];
 constructor(private origin:MaritimeManifest['origin'],private water:BosphorusWater){this.group.name='Simulated civilian maritime traffic — not live AIS';if(this.trail)this.group.add(this.trail.mesh);}
 setQuality(q:Quality){this.quality=q;this.trail?.setQuality(q);}
 async initialize(mesh:T.Mesh){if(this.started)return;this.started=true;const contains=waterQuery(mesh);
  try{const registry=await (await fetch('/environment/maritime23/registry.json')).json();if(registry.publication){await this.loadPublication(registry.publication,contains);return;}
   // Inferred central water corridor, derived from the actual water polygons.
   const points:[number,number][]=[];let previous=1350;
   for(let z=-2500;z<=2500;z+=250){const runs:[number,number][]=[];let start:number|undefined;for(let x=550;x<=3000;x+=25){if(contains(x,z)&&contains(x-30,z)&&contains(x+30,z)){start??=x;}else if(start!==undefined){if(x-start>180)runs.push([start,x-25]);start=undefined;}}if(start!==undefined)runs.push([start,3000]);if(runs.length){runs.sort((a,b)=>Math.abs((a[0]+a[1])/2-previous)-Math.abs((b[0]+b[1])/2-previous));const run=runs[0];previous=(run[0]+run[1])/2;points.push([previous,z]);}await new Promise<void>(r=>setTimeout(r,0));}
   if(points.length<5)throw Error('No safe development water corridor');
   for(const [kind,count,speed]of [['passenger-ferry',2,6.1],['small-boat',1,4.2],['cargo',1,4.8]] as const){const shifted=points.map(([x,z])=>[x+(kind==='cargo'?45:kind==='small-boat'?-55:0),z] as [number,number]);const curve=new T.CatmullRomCurve3(shifted.map(([x,z])=>new T.Vector3(x,-this.origin.elevation,z)),false,'centripetal');if(!this.validCurve(curve,contains,kind==='cargo'?24:12)){this.rejected++;continue;}for(let i=0;i<count;i++){const d=developmentVessel(kind);this.add(d.root,curve,kind,d.length,d.beam,speed,(i*.47+(kind==='cargo'?.82:kind==='small-boat'?.37:.14))%1,d.waterline,true);}}
  }catch(e){this.error=String(e);}
 }
 private validCurve(curve:T.CatmullRomCurve3,contains:(x:number,z:number)=>boolean,clearance:number){const n=Math.ceil(curve.getLength()/25);for(let i=0;i<=n;i++){const p=curve.getPointAt(i/n),t=curve.getTangentAt(i/n);for(const s of [-1,0,1])if(!contains(p.x+t.z*clearance*s,p.z-t.x*clearance*s))return false;}return true;}
 private add(root:T.Group,curve:T.CatmullRomCurve3,kind:Kind,length:number,beam:number,speed:number,phase:number,waterline:number,owned:boolean){if(!this.active){this.disposeRoot(root);return;}const lights:T.Points[]=[];for(const [x,y,z,colour]of [[beam*.47,2.5,length*.25,0xff3333],[-beam*.47,2.5,length*.25,0x33ff88],[0,kind==='cargo'?10:6,-length*.1,0xffedcf],[0,2,-length*.46,0xffffff]]){const g=new T.BufferGeometry().setAttribute('position',new T.Float32BufferAttribute([x,y,z],3)),m=new T.PointsMaterial({color:colour,size:2.1,transparent:true,depthWrite:false,toneMapped:false});const p=new T.Points(g,m);root.add(p);lights.push(p);}
  root.traverse(o=>{o.layers.enable(2);if(o instanceof T.Mesh){o.castShadow=false;o.receiveShadow=false;}});root.position.copy(curve.getPointAt(phase));root.position.y+=waterline;root.visible=false;this.group.add(root);this.vessels.push({root,curve,kind,length,beam,speed,phase,routeLength:curve.getLength(),waterline,lights,owned});}
 private async verified(input:File){const f=publicationFile(input);let work=this.buffers.get(f.url);if(!work){work=(async()=>{const r=await fetch(f.url),b=await r.arrayBuffer(),hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),n=>n.toString(16).padStart(2,'0')).join('');if(!r.ok||b.byteLength!==f.bytes||hash!==f.sha256)throw Error('Maritime asset integrity mismatch: '+f.url);this.sourceBytes+=b.byteLength;return b;})();this.buffers.set(f.url,work);}return work;}
 private async loadPublication(file:File,contains:(x:number,z:number)=>boolean){
  const m=JSON.parse(new TextDecoder().decode(await this.verified(file))) as SourceManifest,r=JSON.parse(new TextDecoder().decode(await this.verified(m.routes))) as SourceRoutes;sourceContract(m,r,-this.origin.elevation);
  const selected=[...r.crossings.filter(a=>a.id==='motor_rumelihisari_anadoluhisari'),...r.ferry_lines.filter(a=>a.id==='ferry_upper_shuttle'),...r.transit_lanes];
  for(const route of selected){if(!this.active)return;const id='vessel' in route?(route.vessel as string[])[0]:route.id.includes('north')?'cargo_container':'cargo_general',asset=m.vessels.find(a=>a.id===id);if(!asset)continue;
   const points=safeRoute(route.polyline,contains,asset.beam_m*.5+15);this.routeAudit.push({id:route.id,sourcePoints:route.polyline.length,retainedPoints:points.length});if(points.length<3){this.rejected++;continue;}
   let curve=new T.CatmullRomCurve3(points.map(([x,z])=>new T.Vector3(x,r.sea_y,z)),false,'centripetal');if(!this.validCurve(curve,contains,asset.beam_m*.5+8)){curve=new T.CatmullRomCurve3(curve.points,false,'catmullrom',0);if(!this.validCurve(curve,contains,asset.beam_m*.5+8)){this.rejected++;continue;}}
   const wrapper=new T.Group();wrapper.name='Simulated '+id+' on '+route.id;let nearest=.5,best=Infinity;for(let n=8;n<93;n++){const u=n/100,p=curve.getPointAt(u),d=Math.hypot(p.x-210,p.z-85);if(d<best){best=d;nearest=u;}}
   this.add(wrapper,curve,asset.kind==='motor'?'small-boat':['ferry','cat'].includes(asset.kind)?'passenger-ferry':'cargo',asset.length_m,asset.beam_m,route.speed_kn[0]*.514444,nearest,0,true);
   const v=this.vessels.at(-1)!;v.source=asset;v.lod=undefined;
   // Publisher bow +X -> wrapper +Z. All source transforms and waterline are retained.
   v.lights.forEach(l=>{l.removeFromParent();l.geometry.dispose();(l.material as T.Material).dispose();});v.lights=[];
   await this.prepareLod(v,'lod1');
  }
  this.publication=file.sha256;
 }
 private async prepareLod(v:Vessel,lod:string){if(v.pending||!v.source)return;v.pending=lod;try{const file=publicationFile(v.source.lods[lod]),bytes=await this.verified(file),model=(await this.loader.parseAsync(bytes,file.url.slice(0,file.url.lastIndexOf('/')+1))).scene;
   if(!this.active||!this.vessels.includes(v)){this.disposeRoot(model);return;}
   model.rotation.y=-Math.PI/2;model.traverse(o=>{o.layers.enable(2);if(o instanceof T.Mesh){o.castShadow=false;o.receiveShadow=false;}});
   if(v.model)this.disposeRoot(v.model);v.lights=[];v.model=model;v.root.add(model);v.lod=lod;
   const nodes:T.Object3D[]=[];model.traverse(o=>{if(o.name.startsWith('nav_')&&!o.name.includes('anchor')&&['masthead','sidelight','sternlight'].includes(o.userData.type))nodes.push(o);});
   for(const node of nodes){const colour=node.userData.color==='red'?0xff5544:node.userData.color==='green'?0x55ffaa:0xffedcd,g=new T.BufferGeometry().setAttribute('position',new T.Float32BufferAttribute([0,0,0],3)),m=new T.PointsMaterial({color:colour,size:2.6,transparent:true,depthWrite:false,toneMapped:false}),point=new T.Points(g,m);point.layers.enable(2);point.userData.navigation=node.userData;node.add(point);v.lights.push(point);}

  }catch(e){this.error=String(e);}finally{v.pending=undefined;}}
 update(dt:number,camera:T.Camera|undefined,night:number,enabled:boolean){this.clock+=Math.min(.1,dt);this.trail?.advance(dt);this.visible=0;const max=this.quality==='low'?1800:this.quality==='medium'?3500:6500,limit=this.quality==='low'?2:this.quality==='medium'?3:8;const p=new T.Vector3(),t=new T.Vector3();
  this.water.wakes.value.forEach(v=>v.w=0);for(let i=0;i<this.vessels.length;i++){const v=this.vessels[i],priorDistance=camera?camera.position.distanceTo(v.root.position):Infinity,interval=priorDistance>4000?1:priorDistance>2000?.25:0;
   if(v.lastSimulation!==undefined&&this.clock-v.lastSimulation<interval){v.root.visible=v.root.visible&&enabled&&i<limit&&priorDistance<max;if(v.root.visible){this.visible++;if(priorDistance<4000)this.water.wakes.value[i].set(v.root.position.x,v.root.position.z,Math.min(320,v.length*4),.12*Math.min(1,v.speed/7));}continue;}v.lastSimulation=this.clock;
   const u=(v.phase+this.clock*v.speed/v.routeLength)%1;v.curve.getPointAt(u,p);v.curve.getTangentAt(u,t);v.root.position.copy(p);v.root.position.y+=v.waterline+.07*Math.sin(this.clock*.7+i);v.root.rotation.set(.004*Math.sin(this.clock*.8+i),Math.atan2(t.x,t.z),.007*Math.sin(this.clock*.63+i));const distance=camera?camera.position.distanceTo(p):Infinity,edge=Math.min(u,1-u)*v.routeLength;v.root.visible=enabled&&i<limit&&distance<max&&edge>90;if(v.root.visible)this.visible++;v.root.updateMatrixWorld(true);const local=camera?v.root.worldToLocal(camera.position.clone()):new T.Vector3(),bearing=Math.atan2(local.x,local.z)*180/Math.PI;
   v.lights.forEach(l=>{const n=l.userData.navigation;let arc=true;if(n){arc=n.type==='masthead'?Math.abs(bearing)<=112.5:n.type==='sternlight'?Math.abs(bearing)>=112.5:n.color==='red'?bearing>=0&&bearing<=112.5:bearing<=0&&bearing>=-112.5;}l.visible=night>.2&&v.root.visible&&arc;});
   if(v.source&&v.root.visible){const lod=distance<400&&this.quality!=='low'?'lod0':distance<2000?'lod1':'lod2';if(lod!==v.lod)void this.prepareLod(v,lod);
    v.model?.traverse(o=>{if(o instanceof T.Mesh){for(const material of Array.isArray(o.material)?o.material:[o.material]){const m=material as T.MeshStandardMaterial,extras=m.userData;if(m.emissive&&extras.night_emissive){m.emissive.fromArray(extras.night_emissive);m.emissiveIntensity=(extras.night_emissive_strength??1)*night;}}}});
   }
   if(v.root.visible&&distance<4000){this.water.wakes.value[i].set(p.x,p.z,Math.min(320,v.length*4),.12*Math.min(1,v.speed/7));this.water.wakeShape.value[i].set(t.x,t.z,v.beam,rendering24?v.length:0);if(this.trail)this.trail.emit(i,p,t,v.beam,v.length,v.speed);}
  }
  this.trail?.update(enabled);
 }
 snapshot(){return {quality:this.quality,trail24:this.trail?.snapshot(),source:this.publication,development:this.publication==='temporary-development',simulated:true,liveTraffic:false,ready:this.started&&this.vessels.length>0&&!this.error,count:this.vessels.length,visible:this.visible,rejectedRoutes:this.rejected,routes:this.routeAudit,lods:this.vessels.map(v=>({id:v.source?.id,lod:v.lod,pending:v.pending,position:v.root.position.toArray()})),bytes:this.sourceBytes,error:this.error,physics:false,simulationHz:{near:'per frame',beyond2km:4,beyond4km:1},policy:'sparse visual civilian traffic; geographic-water clearance checks; bounded presets; no AIS or physical colliders'};}
 private disposeRoot(root:T.Object3D){const g=new Set<T.BufferGeometry>(),m=new Set<T.Material>(),textures=new Set<T.Texture>();root.traverse(o=>{if(o instanceof T.Mesh||o instanceof T.Points){if(o instanceof T.InstancedMesh)o.dispose();g.add(o.geometry);for(const mat of Array.isArray(o.material)?o.material:[o.material]){m.add(mat);Object.values(mat).forEach(v=>{if(v instanceof T.Texture)textures.add(v);});}}});g.forEach(v=>v.dispose());m.forEach(v=>v.dispose());textures.forEach(v=>v.dispose());root.removeFromParent();}
 dispose(){this.trail?.dispose();this.active=false;this.vessels.forEach(v=>this.disposeRoot(v.root));this.vessels=[];this.buffers.clear();this.group.removeFromParent();}
}


