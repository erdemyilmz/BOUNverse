import * as T from 'three';
import type {Campus} from './types';
import type {EvidenceItem} from './production-library';
import type {Quality} from './environment-lighting';
type Fixture={id:string;position:T.Vector3;target:T.Vector3;source:string;power:number;range?:number;cone?:number;marker?:boolean};
/** Bounded practical lighting at mapped lamps and explicitly inferred facade attachments. */
export class Night24{
 readonly group=new T.Group();private lightGroup=new T.Group();private fixtures:Fixture[]=[];
 private slots:{light:T.SpotLight;id?:string;gain:number}[]=[];private heads:T.MeshStandardMaterial[]=[];
 private active=false;private quality:Quality='medium';private initialized=false;private items:EvidenceItem[]=[];private campus?:Campus;private time=0;
 constructor(private ground:(x:number,z:number)=>number|undefined){
  this.group.name='24B practical lighting — visual only';this.group.add(this.lightGroup);
  for(let i=0;i<4;i++){const light=new T.SpotLight(0xffdfb1,0,22,1.02,.85,2);light.shadow.mapSize.set(512,512);light.shadow.normalBias=.018;light.shadow.bias=-.00015;light.shadow.camera.near=.25;light.shadow.camera.far=25;this.lightGroup.add(light,light.target);this.slots.push({light,gain:0});}
 }
 configure(items:EvidenceItem[],campus:Campus){this.items=items;this.campus=campus;}
 setEnabled(value:boolean){this.active=value;this.group.visible=value;}
 private publishedSignature='';
 setPublishedFixtures(origins:Map<string,T.Vector3>){const signature=[...origins].map(([id,p])=>id+':'+p.toArray().join(',')).join('|');if(signature===this.publishedSignature)return;this.publishedSignature=signature;
  for(const f of this.fixtures){const origin=origins.get(f.id.replace(/^practical-/,''));if(!origin)continue;f.position.copy(origin);f.target.set(origin.x,this.ground(origin.x,origin.z)??f.target.y,origin.z);for(const slot of this.slots)if(slot.id===f.id){slot.light.position.copy(f.position);slot.light.target.position.copy(f.target);}}
  for(const child of this.group.children)if(child.name.startsWith('practical-'))child.visible=false;
 }
 setQuality(value:Quality){this.quality=value;const size=value==='ultra'?1024:512;for(const s of this.slots)if(s.light.shadow.mapSize.x!==size){s.light.shadow.map?.dispose();s.light.shadow.map=null;s.light.shadow.mapSize.set(size,size);}}
 private add(f:Fixture){
  this.fixtures.push(f);if(f.marker===false)return;const metal=new T.MeshStandardMaterial({color:0x293335,roughness:.65,metalness:.55}),head=new T.MeshStandardMaterial({color:0xffe6be,roughness:.4,emissive:0xffd4a0,emissiveIntensity:0});
  const g=new T.Group();g.name=f.id+' · '+f.source;g.position.copy(f.position);g.add(new T.Mesh(new T.BoxGeometry(.22,.12,.18),metal));const lens=new T.Mesh(new T.SphereGeometry(.065,8,6),head);lens.position.y=-.08;g.add(lens);this.group.add(g);this.heads.push(head);
 }
 private initialize(){
  if(!this.campus||this.ground(140,65)===undefined)return;
  for(const item of this.items.filter(p=>['globe_lamp','lamp_banner','bollard_light'].includes(p.kind))){const [x,z]=item.xz,y=this.ground(x,z);if(y===undefined)continue;const bollard=item.kind==='bollard_light';this.add({id:'practical-'+item.id,position:new T.Vector3(x,y+(bollard?.8:3),z),target:new T.Vector3(x,y,z),source:item.source,power:bollard?18:280,range:bollard?8:22,cone:bollard?1.42:1.02,marker:!bollard});}
  // Light mounts are inferred from existing facades and verified pedestrian anchors;
  // no footprint, terrain, door, collider or original asset is moved.
  for(const [i,[x,z]]of [[140,65],[164,66],[181,66],[193,76],[204,86],[218,97],[98,54],[79,42]].entries()){
   const y=this.ground(x,z);if(y===undefined)continue;let best=Infinity,edge=new T.Vector2();
   for(const b of this.campus.buildings.filter(b=>/Hamlin|Washburn|Anderson|Albert Long/.test(b.name??'')))for(let j=0;j<b.footprint.length;j++){
    const a=new T.Vector2(...b.footprint[j]),q=new T.Vector2(...b.footprint[(j+1)%b.footprint.length]),v=q.clone().sub(a),t=T.MathUtils.clamp(new T.Vector2(x,z).sub(a).dot(v)/v.lengthSq(),0,1),p=a.addScaledVector(v,t),d=p.distanceTo(new T.Vector2(x,z));if(d<best){best=d;edge=p;}
   }
   if(best>15||best<.15)continue;const normal=new T.Vector2(x,z).sub(edge).normalize();
   this.add({id:'inferred-entry-'+i,position:new T.Vector3(edge.x+normal.x*.22,y+3.2,edge.y+normal.y*.22),target:new T.Vector3(x,y+.1,z),source:'24B inferred facade light for existing pedestrian anchor; replace with publisher fixture metadata',power:450});
  }
  this.initialized=true;
 }
 update(dt:number,camera:T.Camera,night:number){
  this.time+=dt;if(!this.initialized)this.initialize();this.lightGroup.visible=this.active&&night>.015;this.heads.forEach(m=>m.emissiveIntensity=night*1.8);
  const limit=this.quality==='low'?2:4,assigned=new Set(this.slots.map(s=>s.id));
  const desired=[...this.fixtures].sort((a,b)=>a.position.distanceToSquared(camera.position)*(assigned.has(a.id)?.80:1)-b.position.distanceToSquared(camera.position)*(assigned.has(b.id)?.80:1)).slice(0,limit);
  const ids=new Set(desired.map(f=>f.id)),used=new Set(this.slots.filter(s=>s.id&&ids.has(s.id)).map(s=>s.id));
  for(const [i,s]of this.slots.entries()){
   const keep=s.id&&ids.has(s.id)&&i<limit;
   s.gain=T.MathUtils.damp(s.gain,keep?1:0,10,dt);
   if(!keep&&s.gain<.025){const next=desired.find(f=>!used.has(f.id));s.id=next?.id;if(next){used.add(next.id);s.light.position.copy(next.position);s.light.target.position.copy(next.target);s.light.distance=next.range??22;s.light.angle=next.cone??1.02;}}
   const f=this.fixtures.find(f=>f.id===s.id);s.light.intensity=(f?.power??0)*s.gain*night;
   s.light.castShadow=this.active&&night>.5&&i===0&&['high','ultra'].includes(this.quality);
  }
 }
 snapshot(){return {initialized:this.initialized,fixtures:this.fixtures.map(f=>({id:f.id,position:f.position.toArray(),source:f.source})),slots:this.slots.map(s=>({id:s.id,gain:s.gain,candela:s.light.intensity,shadow:s.light.castShadow})),exposureCompensation:0,physics:false,policy:'2 Low / 4 other local spots; hysteresis and fade before reassignment; one High/Ultra shadow; inferred mounts explicitly labelled'};}
 dispose(){for(const s of this.slots)s.light.shadow.dispose();this.group.traverse(o=>{if(o instanceof T.Mesh){o.geometry.dispose();(o.material as T.Material).dispose();}});this.group.removeFromParent();}
}
