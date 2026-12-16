import * as T from 'three';
import R from '@dimforge/rapier3d-compat';
import type {CampusWorld} from './world';
import type {CollisionKind} from './infrastructure';
export interface PlayerContact {point:{x:number;y:number;z:number};normal:{x:number;y:number;z:number};collider:number}
const colors:Record<CollisionKind,number>={walkable:0x35df79,building:0xff5c62,staircase:0x30b7ff,wall:0xff913d,boundary:0xffc53d,obstacle:0xa4a7af};
/** Developer-only view of actual Rapier shapes, not the photographic mesh. */
export class CollisionDebug {
  readonly group=new T.Group();enabled=false;missing=0;samples=0;
  private contacts:PlayerContact[]=[];private timer=0;private last=new T.Vector3(Infinity,0,0);private recordCount=0;
  private legend:HTMLElement;
  constructor(private scene:T.Scene,private physics:R.World,private getWorld:()=>CampusWorld){
    this.group.name='developer-collision-overlay';this.group.renderOrder=10000;scene.add(this.group);
    this.legend=document.createElement('aside');this.legend.id='collision-debug-legend';this.legend.hidden=true;this.legend.style.cssText='position:fixed;right:20px;bottom:90px;max-width:340px;padding:14px;background:#0a1622e8;color:white;font:12px monospace;z-index:100;pointer-events:none';document.body.appendChild(this.legend);
  }
  set(enabled:boolean){this.enabled=enabled;this.group.visible=enabled;this.legend.hidden=!enabled;this.timer=2;if(!enabled)this.clear();return enabled;}
  setContacts(contacts:PlayerContact[]){this.contacts=contacts;}
  private clear(){this.group.traverse(o=>{if(o instanceof T.Mesh||o instanceof T.LineSegments){o.geometry.dispose();(Array.isArray(o.material)?o.material:[o.material]).forEach(m=>m.dispose());}});this.group.clear();}
  update(position:T.Vector3,dt:number){
    if(!this.enabled)return;this.timer+=dt;const world=this.getWorld(),records=world.collisionDebugRecords();
    if(this.timer<.35)return;this.timer=0;this.clear();this.last.copy(position);this.recordCount=records.length;
    for(const record of records){
      const shape=record.collider.shape;let g:T.BufferGeometry|undefined;
      if(shape.type===R.ShapeType.TriMesh){const mesh=shape as R.TriMesh;g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(mesh.vertices,3));const keep:number[]=[];for(let i=0;i<mesh.indices.length;i+=3){const a=mesh.indices[i],b=mesh.indices[i+1],c=mesh.indices[i+2],x=(mesh.vertices[a*3]+mesh.vertices[b*3]+mesh.vertices[c*3])/3,z=(mesh.vertices[a*3+2]+mesh.vertices[b*3+2]+mesh.vertices[c*3+2])/3;if(Math.hypot(x-position.x,z-position.z)<55)keep.push(a,b,c);}if(!keep.length){g.dispose();continue;}g.setIndex(keep);}
      else if(shape.type===R.ShapeType.Cuboid){const s=shape as R.Cuboid;g=new T.BoxGeometry(s.halfExtents.x*2,s.halfExtents.y*2,s.halfExtents.z*2);}
      else if(shape.type===R.ShapeType.Cylinder){const s=shape as R.Cylinder;g=new T.CylinderGeometry(s.radius,s.radius,s.halfHeight*2,8);}
      if(!g)continue;
      const p=record.collider.translation(),q=record.collider.rotation();g.applyMatrix4(new T.Matrix4().compose(new T.Vector3(p.x,p.y,p.z),new T.Quaternion(q.x,q.y,q.z,q.w),new T.Vector3(1,1,1)));
      const color=colors[record.kind],edges=new T.LineSegments(new T.EdgesGeometry(g,15),new T.LineBasicMaterial({color,transparent:true,opacity:.8,depthTest:false}));edges.renderOrder=10001;this.group.add(edges);
      if(record.kind!=='boundary'){const fill=new T.Mesh(g,new T.MeshBasicMaterial({color,transparent:true,opacity:record.kind==='building'?.08:.17,side:T.DoubleSide,depthTest:false,depthWrite:false}));fill.renderOrder=10000;this.group.add(fill);}else g.dispose();
    }
    this.missing=0;this.samples=0;
    const allowed=new Set(records.filter(r=>r.kind==='walkable'||r.kind==='staircase').map(r=>r.collider.handle));
    for(const p of world.infrastructure.probes){if(Math.hypot(p[0]-position.x,p[2]-position.z)>45)continue;const y=world.infrastructure.supportHeight(p[0],p[2]);if(y===undefined)continue;this.samples++;
      // Trimmed priority seams can retain a tread above the analytic terrain estimate.
      // Search the interval between the authored probe and the replacement support.
      const top=Math.max(y,p[1])+.25,bottom=Math.min(y,p[1])-.4;
      const hit=this.physics.castRay(new R.Ray({x:p[0],y:top,z:p[2]},{x:0,y:-1,z:0}),top-bottom,true,undefined,undefined,undefined,undefined,c=>allowed.has(c.handle));
      if(!hit){this.missing++;this.point(new T.Vector3(p[0],y+.08,p[2]),0xff36b0,.12);}
    }
    for(const c of this.contacts){const p=new T.Vector3(c.point.x,c.point.y,c.point.z);this.point(p,0xffed44,.065);const g=new T.BufferGeometry().setFromPoints([p,p.clone().add(new T.Vector3(c.normal.x,c.normal.y,c.normal.z).multiplyScalar(.5))]);this.group.add(new T.LineSegments(g,new T.LineBasicMaterial({color:0xffed44,depthTest:false})));}
    const ring=world.infrastructure.boundaryRing(),line=ring.map(p=>new T.Vector3(p[0],world.infrastructure.supportHeight(p[0],p[1])??position.y,p[1]));line.push(line[0]);this.group.add(new T.LineSegments(new T.BufferGeometry().setFromPoints(line.flatMap((p,i)=>i?[line[i-1],p]:[])),new T.LineBasicMaterial({color:0xffc53d,depthTest:false})));
    this.legend.innerHTML='<b>DEVELOPER COLLISIONS · F8</b><br><span style="color:#35df79">■ Walkable surfaces</span><br><span style="color:#ff5c62">■ Building colliders</span><br><span style="color:#30b7ff">■ Stair collision ramps</span><br><span style="color:#ff913d">■ Walls</span><br><span style="color:#ffc53d">■ Navigation boundaries</span><br><span style="color:#ff36b0">● Missing physical ground: '+this.missing+'/'+this.samples+'</span><br><span style="color:#ffed44">● Contact points: '+this.contacts.length+'</span>';
  }
  private point(p:T.Vector3,color:number,radius:number){const m=new T.Mesh(new T.SphereGeometry(radius,6,4),new T.MeshBasicMaterial({color,depthTest:false}));m.position.copy(p);m.renderOrder=10002;this.group.add(m);}
  snapshot(){return {enabled:this.enabled,missingGround:this.missing,groundSamples:this.samples,contacts:this.contacts};}
  dispose(){this.clear();this.group.removeFromParent();this.legend.remove();}
}
