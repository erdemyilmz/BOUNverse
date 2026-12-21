import {rendering24} from './rendering24';
import * as T from 'three';
import {gradeAt,gradeTerrain,gradeWeight} from './square-grade';
import R from '@dimforge/rapier3d-compat';
import type {Campus,PedestrianConnection,SurfaceArea,Structure,Vec2,Vec3} from './types';
import {EnvironmentMaterials} from './environment-materials';
import {TerrainSampler,insidePolygon,nearestPolyline,samplePolyline,connectionProfile} from './pedestrian-geometry';
export type CollisionKind='walkable'|'building'|'staircase'|'wall'|'boundary'|'obstacle';
export interface CollisionRecord {collider:R.Collider;kind:CollisionKind;id:string}
type Floor={id:string;priority:number;kind:CollisionKind;bounds:T.Box2;contains:(x:number,z:number,padding?:number)=>boolean;height:(x:number,z:number)=>number;geometry:T.BufferGeometry;visible:boolean;collidable:boolean;material:'grass'|'stone'|'court'|'cobblestone'|'asphalt'|'concrete';probes:Vec3[]};
function geometry(vertices:number[],indices:number[]){const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(vertices,3));g.setAttribute('uv',new T.Float32BufferAttribute(new Float32Array(vertices.length/3*2),2));g.setIndex(indices);g.computeVertexNormals();return g;}
function rectangle(points:Vec3[],width:number){return new T.Box2().setFromPoints(points.map(p=>new T.Vector2(p[0],p[2]))).expandByScalar(width);}

export class PedestrianInfrastructure {
  readonly group=new T.Group();active=false;bindingStatus='pending';sampler?:TerrainSampler;
  readonly records:CollisionRecord[]=[];readonly probes:Vec3[]=[];
  private floors:Floor[]=[];private physicsColliders:R.Collider[]=[];private ownedGeometries=new Set<T.BufferGeometry>();private ownedMaterials=new Set<T.Material>();
  private activeConnections:PedestrianConnection[]=[];
  private samplerHeight:(x:number,z:number)=>number|undefined=()=>undefined;
  private boundary?:Campus['playableBoundary'];private fallbackBounds=new T.Box2(new T.Vector2(-299.5,-299.5),new T.Vector2(299.5,299.5));
  constructor(private data:Campus,private physics:R.World,private materials:EnvironmentMaterials){this.group.name='pedestrian-infrastructure';this.boundary=data.playableBoundary;}
  activate(root?:T.Object3D,hash?:string,height?:(x:number,z:number)=>number){
    if(this.active||this.bindingStatus==='mismatch')return;
    if(root){this.sampler=new TerrainSampler(root);const b=this.sampler.bounds;this.fallbackBounds.set(new T.Vector2(b.min.x,b.min.z),new T.Vector2(b.max.x,b.max.z));this.samplerHeight=(x,z)=>this.sampler!.height(x,z);}
    else{this.samplerHeight=height??(()=>0);const h=this.data.terrain.heightfield;if(h)this.fallbackBounds.set(new T.Vector2(-h.width/2+.5,-h.depth/2+.5),new T.Vector2(h.width/2-.5,h.depth/2-.5));}
    if(this.data.topographyBinding&&hash!==this.data.topographyBinding.terrainSha256){this.bindingStatus='mismatch';this.buildBoundary();return;}
    this.bindingStatus=this.data.topographyBinding?'matched':'manifest';this.active=true;
    for(const a of this.data.areas??[])if(a.enabled!==false)this.addArea(a);
    const connections=[...(this.data.connections??[])];
    for(const p of this.data.paths)if((p.collisionMode||p.landings||p.stepCount||p.riserM)&&!connections.some(c=>c.sourcePathId===p.id))connections.push({...p,id:p.id,kind:p.type==='steps'?'staircase':'ramp',assetId:this.data.assets.find(a=>a.id==='stairs-'+p.id)?.id});
    this.activeConnections=connections;
    for(const c of connections)if(c.enabled!==false)this.addConnection(c);
    if(hash===gradeTerrain&&this.sampler&&new URLSearchParams(globalThis.location?.search).get('support')!=='legacy'){
      for(const f of this.floors){
        if(f.kind!=='walkable'||!f.collidable||f.priority===80)continue;
        const previous=f.height;
        const adjust=(x:number,z:number,y:number)=>{
          if(!gradeWeight(x,z))return y;
          const terrain=this.samplerHeight(x,z);
          return terrain===undefined?y:gradeAt(x,z,y,terrain);
        };
        f.height=(x,z)=>adjust(x,z,previous(x,z));
        const p=f.geometry.attributes.position;
        for(let i=0;i<p.count;i++)p.setY(i,adjust(p.getX(i),p.getZ(i),p.getY(i)));
        for(const v of f.probes)v[1]=adjust(v[0],v[2],v[1]);
        f.geometry.computeVertexNormals();
      }
    }
    this.floors.sort((a,b)=>b.priority-a.priority);
    for(let i=0;i<this.floors.length;i++){
      const f=this.floors[i],higher=this.floors.slice(0,i).filter(h=>h.collidable&&h.priority>f.priority);
      const p=f.geometry.attributes.position,index=f.geometry.index!.array,keep:number[]=[];
      for(let n=0;n<index.length;n+=3){const x=(p.getX(index[n])+p.getX(index[n+1])+p.getX(index[n+2]))/3,z=(p.getZ(index[n])+p.getZ(index[n+1])+p.getZ(index[n+2]))/3;if(higher.some(h=>h.bounds.containsPoint(new T.Vector2(x,z))&&h.contains(x,z,.35)))continue;keep.push(index[n],index[n+1],index[n+2]);}
      f.geometry.setIndex(keep);this.ownedGeometries.add(f.geometry);
      const mesh=new T.Mesh(f.geometry,this.materials.surface(f.material));mesh.name=f.id;mesh.visible=f.visible;mesh.receiveShadow=true;mesh.userData.reconstructionGround=true;this.group.add(mesh);
      if(f.collidable)this.collider(f.geometry,f.kind,f.id);this.probes.push(...f.probes);
    }
    for(const s of this.data.structures??[])if(s.enabled!==false)this.addStructure(s);
    for(const c of connections)for(const s of c.railings??[])this.addStructure(s);
    this.buildBoundary();
  }
  private seamRepaired=false;private seamAttemptAt=0;
  get needsSeamRepair(){return !this.seamRepaired&&this.active&&performance.now()-this.seamAttemptAt>=1000;}
  /** Local seam, sampled from actual loaded colliders; never derives support from photography. */
  repairPhysicalSeam(records:CollisionRecord[]){
    if(this.seamRepaired||!this.active||performance.now()-this.seamAttemptAt<1000)return;this.seamAttemptAt=performance.now();
    if(!this.data.paths.some(p=>p.id==='osm-way-162852667'))return;
    const connection=this.activeConnections.find(c=>c.sourcePathId==='osm-way-162852667'||c.id==='walk-osm-way-162852667');if(!connection)return;
    const nearest=nearestPolyline(169.9,66.4,connection.points);if(nearest.distance>connection.width/2+.5)return;
    const expected=nearest.y,allowed=new Set(records.filter(r=>r.kind==='walkable'||r.kind==='staircase').map(r=>r.collider.handle));
    const corners:Vec2[]=[[169.5,66.0],[170.35,66.0],[169.5,66.95],[170.35,66.95]];
    const heights=corners.map(([x,z])=>{const hit=this.physics.castRay(new R.Ray({x,y:expected+1,z},{x:0,y:-1,z:0}),2,true,undefined,undefined,undefined,undefined,c=>allowed.has(c.handle));return hit?expected+1-hit.timeOfImpact:undefined;});
    if(heights.some(h=>h===undefined||Math.abs(h-expected)>.3)||Math.max(...heights as number[])-Math.min(...heights as number[])>.3)return;
    const g=geometry(corners.flatMap(([x,z],i)=>[x,heights[i]!+.002,z]),[0,2,1,1,2,3]);this.ownedGeometries.add(g);this.collider(g,'walkable','runtime-passage-terrace-seam');this.probes.push([169.9,Math.max(...heights as number[]),66.4]);this.seamRepaired=true;
  }
  private collider(g:T.BufferGeometry,kind:CollisionKind,id:string){
    if(!g.index?.count)return;
    const c=this.physics.createCollider(R.ColliderDesc.trimesh(new Float32Array(g.attributes.position.array),new Uint32Array(g.index.array)));
    this.physicsColliders.push(c);this.records.push({collider:c,kind,id});
  }
  private addConnection(c:PedestrianConnection){
    const source=connectionProfile(c);if(source.length<2)return;
    const points=source.map(p=>[...p] as Vec3),a=points[0],b=points[1],end=points.at(-1)!,prev=points.at(-2)!;
    // Small overlaps join independent meshes; they do not alter source coordinates.
    let dx=b[0]-a[0],dz=b[2]-a[2],length=Math.hypot(dx,dz);a[0]-=.25*dx/length;a[2]-=.25*dz/length;
    dx=end[0]-prev[0];dz=end[2]-prev[2];length=Math.hypot(dx,dz);end[0]+=.25*dx/length;end[2]+=.25*dz/length;
    const total=nearestPolyline(a[0],a[2],points).total,rows=Math.max(1,Math.ceil(total/.35)),cols=Math.max(2,Math.ceil(c.width/.35)),vertices:number[]=[],indices:number[]=[],probes:Vec3[]=[];
    for(let i=0;i<=rows;i++){const s=total*i/rows,p=samplePolyline(points,s),q=samplePolyline(points,Math.min(total,s+.05)),r=samplePolyline(points,Math.max(0,s-.05)),dir=new T.Vector2(q[0]-r[0],q[2]-r[2]).normalize(),side=new T.Vector2(-dir.y,dir.x);
      for(let j=0;j<=cols;j++){const v=(j/cols-.5)*c.width;vertices.push(p[0]+side.x*v,p[1]+.025,p[2]+side.y*v);if(i<rows&&j<cols){const k=i*(cols+1)+j;indices.push(k,k+1,k+cols+1,k+1,k+cols+2,k+cols+1);}}
      if(i%3===0)probes.push([p[0],p[1]+.025,p[2]]);
    }
    const bounds=rectangle(points,c.width/2+.5),contains=(x:number,z:number,padding=0)=>{const n=nearestPolyline(x,z,points);const first=points[0],second=points[1],last=points.at(-1)!,before=points.at(-2)!;if(n.along<.0001&&(x-first[0])*(second[0]-first[0])+(z-first[2])*(second[2]-first[2])<0)return false;if(n.along>n.total-.0001&&(x-last[0])*(last[0]-before[0])+(z-last[2])*(last[2]-before[2])>0)return false;return n.distance<c.width/2+padding;};
    this.floors.push({id:c.id,priority:c.priority??(c.kind==='staircase'?50:20),kind:c.kind==='staircase'?'staircase':'walkable',bounds,contains,height:(x,z)=>nearestPolyline(x,z,points).y+.025,geometry:geometry(vertices,indices),visible:c.kind!=='staircase'&&c.visible!==false&&!c.assetId,collidable:!(c.kind==='staircase'&&c.collisionMode==='steps'),material:c.material??'stone',probes});
    if(c.kind==='staircase'&&!c.assetId)this.steps(c,source);
    if(c.kind==='staircase'&&!c.assetId)for(const [i,[a,b]]of (c.landings??[]).entries())this.addConnection({id:c.id+'/landing-'+i,kind:'walkway',points:[samplePolyline(source,a),samplePolyline(source,b)],width:c.width,material:c.material??'stone',priority:c.priority??50});
  }
  private steps(c:PedestrianConnection,points:Vec3[]){
    const total=nearestPolyline(points[0][0],points[0][2],points).total,count=c.stepCount??Math.max(1,Math.round(Math.abs(points.at(-1)![1]-points[0][1])/(c.riserM??.16)));
    for(let i=0;i<count;i++){const s0=total*i/count,s1=total*(i+1)/count,mid=(s0+s1)/2;if(c.landings?.some(([a,b])=>mid>=a&&mid<=b))continue;
      const p=samplePolyline(points,s0),q=samplePolyline(points,s1),height=Math.max(p[1],q[1]),depth=Math.hypot(q[0]-p[0],q[2]-p[2]);const g=new T.BoxGeometry(c.width,.18,depth+.01),mesh=new T.Mesh(g,this.materials.surface(c.material??'stone'));mesh.position.set((p[0]+q[0])/2,height-.09,(p[2]+q[2])/2);mesh.rotation.y=Math.atan2(q[0]-p[0],q[2]-p[2]);mesh.castShadow=mesh.receiveShadow=true;mesh.userData.reconstructionGround=true;this.group.add(mesh);this.ownedGeometries.add(g);
      if(c.collisionMode==='steps'){mesh.updateMatrixWorld(true);const collision=g.clone().applyMatrix4(mesh.matrixWorld);this.collider(collision,'staircase',c.id);collision.dispose();}
    }
  }
  private addArea(a:SurfaceArea){
    const contour=a.polygon.map(p=>new T.Vector2(...p)),holes=(a.holes??[]).map(h=>h.map(p=>new T.Vector2(...p))),flat=[...a.polygon,...(a.holes??[]).flat()],triangles=T.ShapeUtils.triangulateShape(contour,holes),vertices:number[]=[],indices:number[]=[],probes:Vec3[]=[];
    const height=(x:number,z:number)=>(a.levelY??this.samplerHeight(x,z)??this.data.spawn.y)+.035;
    const split=(p:Vec2,q:Vec2,r:Vec2,depth=0)=>{const max=Math.max(Math.hypot(p[0]-q[0],p[1]-q[1]),Math.hypot(q[0]-r[0],q[1]-r[1]),Math.hypot(r[0]-p[0],r[1]-p[1]));if(max>1.4&&depth<9){const pq:Vec2=[(p[0]+q[0])/2,(p[1]+q[1])/2],qr:Vec2=[(q[0]+r[0])/2,(q[1]+r[1])/2],rp:Vec2=[(r[0]+p[0])/2,(r[1]+p[1])/2];split(p,pq,rp,depth+1);split(pq,q,qr,depth+1);split(rp,qr,r,depth+1);split(pq,qr,rp,depth+1);return;}
      const k=vertices.length/3;for(const v of [p,q,r])vertices.push(v[0],height(...v),v[1]);indices.push(k,k+2,k+1);};
    for(const t of triangles)split(flat[t[0]],flat[t[1]],flat[t[2]]);
    const bounds=new T.Box2().setFromPoints(contour);
    for(let x=bounds.min.x+.35;x<bounds.max.x;x+=2)for(let z=bounds.min.y+.35;z<bounds.max.y;z+=2)if(insidePolygon(x,z,a.polygon,a.holes))probes.push([x,height(x,z),z]);
    this.floors.push({id:a.id,priority:a.kind==='court'?80:10,kind:'walkable',bounds,contains:(x,z)=>insidePolygon(x,z,a.polygon,a.holes),height,geometry:geometry(vertices,indices),visible:true,collidable:a.collision!==false,material:a.material??(a.kind==='court'?'court':'stone'),probes});
    if(a.sport)this.markCourt(a,height);
  }
  private markCourt(a:SurfaceArea,height:(x:number,z:number)=>number){
    const center=a.polygon.reduce((v,p)=>v.add(new T.Vector2(...p)),new T.Vector2()).multiplyScalar(1/a.polygon.length);let longest=0,axis=new T.Vector2(1,0);
    for(let i=0;i<a.polygon.length;i++){const p=a.polygon[i],q=a.polygon[(i+1)%a.polygon.length],v=new T.Vector2(q[0]-p[0],q[1]-p[1]);if(v.length()>longest){longest=v.length();axis=v.normalize();}}
    const side=new T.Vector2(-axis.y,axis.x),local=a.polygon.map(p=>{const v=new T.Vector2(...p).sub(center);return new T.Vector2(v.dot(axis),v.dot(side));}),box=new T.Box2().setFromPoints(local),length=Math.min(a.sport==='tennis'?23.77:28,box.max.x-box.min.x-.8),width=Math.min(a.sport==='tennis'?10.97:15,box.max.y-box.min.y-.8),white=rendering24?new T.MeshStandardMaterial({color:0xe5e9dd,roughness:.9,metalness:0,side:T.DoubleSide}):new T.MeshBasicMaterial({color:0xe5e9dd,side:T.DoubleSide});this.ownedMaterials.add(white);
    const markingVertices:number[]=[],markingIndices:number[]=[];
    const line=(coords:Vec2[])=>{for(let i=1;i<coords.length;i++){const p=coords[i-1],q=coords[i],d=new T.Vector2(q[0]-p[0],q[1]-p[1]).normalize().multiplyScalar(.025),offset=markingVertices.length/3;for(const [v,sign]of [[p,-1],[p,1],[q,-1],[q,1]] as [Vec2,number][]){const x=center.x+axis.x*v[0]+side.x*v[1]-d.y*sign,z=center.y+axis.y*v[0]+side.y*v[1]+d.x*sign;markingVertices.push(x,height(x,z)+.014,z);}markingIndices.push(offset,offset+1,offset+2,offset+1,offset+3,offset+2);}};
    line([[-length/2,-width/2],[length/2,-width/2],[length/2,width/2],[-length/2,width/2],[-length/2,-width/2]]);line([[0,-width/2],[0,width/2]]);
    const circle=(x:number,y:number,r:number)=>line(Array.from({length:65},(_,i)=>[x+r*Math.cos(i/64*Math.PI*2),y+r*Math.sin(i/64*Math.PI*2)] as Vec2));circle(0,0,1.8);
    if(a.sport==='basketball'){for(const sign of [-1,1]){line([[sign*length/2,-2.45],[sign*(length/2-5.8),-2.45],[sign*(length/2-5.8),2.45],[sign*length/2,2.45]]);circle(sign*(length/2-5.8),0,1.8);}}else if(a.sport==='tennis'){line([[-6.4,-width/2],[6.4,-width/2],[6.4,width/2],[-6.4,width/2],[-6.4,-width/2]]);line([[-6.4,0],[6.4,0]]);}
    const g=geometry(markingVertices,markingIndices),mesh=new T.Mesh(g,white);mesh.name='court-markings-'+a.id;mesh.userData.productionKeep=true;mesh.userData.reconstructionGround=true;this.group.add(mesh);this.ownedGeometries.add(g);
  }
  private addStructure(s:Structure){
    if(!s.height&&!s.topLine)return;
    const mat=s.kind==='fence'||s.kind==='railing'?new T.MeshStandardMaterial({color:0x465454,metalness:.65,roughness:.5}):this.materials.surface(s.material??'stone');if(!this.materials.owns(mat))this.ownedMaterials.add(mat);
    let distance=0;
    for(let i=1;i<s.line.length;i++){const a=s.line[i-1],b=s.line[i],length=Math.hypot(b[0]-a[0],b[2]-a[2]);if(length<1e-6)continue;const parts=Math.max(1,Math.ceil(length/.4)),stations=[...new Set([...Array.from({length:parts+1},(_,i)=>length*i/parts),...(s.openings??[]).flat().map(v=>v-distance).filter(v=>v>0&&v<length)])].sort((a,b)=>a-b);
      for(let n=0;n<stations.length-1;n++){const t=stations[n]/length,u=stations[n+1]/length,mid=distance+length*(t+u)/2;if(s.openings?.some(([x,y])=>mid>=x&&mid<=y))continue;const p=a.map((v,k)=>T.MathUtils.lerp(v,b[k],t)) as Vec3,q=a.map((v,k)=>T.MathUtils.lerp(v,b[k],u)) as Vec3,pa=s.topLine?s.topLine[i-1].map((v,k)=>T.MathUtils.lerp(v,s.topLine![i][k],t)) as Vec3:[p[0],p[1]+s.height!,p[2]] as Vec3,qa=s.topLine?s.topLine[i-1].map((v,k)=>T.MathUtils.lerp(v,s.topLine![i][k],u)) as Vec3:[q[0],q[1]+s.height!,q[2]] as Vec3;
        const half=(s.thickness??(s.kind==='retaining_wall'?.35:s.kind==='wall'?.2:.06))/2,normal=new T.Vector3(-(q[2]-p[2]),0,q[0]-p[0]).normalize().multiplyScalar(half);
        const verts:number[]=[];for(const sign of [-1,1])for(const v of [p,q,pa,qa])verts.push(v[0]+normal.x*sign,v[1],v[2]+normal.z*sign);
        // Closed prism: physical thickness and both wall faces, including sloped tops.
        const g=geometry(verts,[0,2,1,1,2,3,4,5,6,5,7,6,0,4,2,2,4,6,1,3,5,3,7,5,2,6,3,3,6,7,0,1,4,1,5,4]);
        if(s.collision!==false)this.collider(g,s.kind==='fence'||s.kind==='railing'?'boundary':'wall',s.id);this.ownedGeometries.add(g);
        if(s.kind==='railing'||s.kind==='fence'){
          const postHeight=Math.max(.1,pa[1]-p[1]),post=new T.Mesh(new T.CylinderGeometry(.025,.025,postHeight,6),mat);post.position.set(p[0],p[1]+postHeight/2,p[2]);post.castShadow=true;
          if(s.id==='gm-court-fence'&&n%6!==0&&!(s.openings??[]).some(([,end])=>Math.abs(distance+stations[n]-end)<.001))post.userData.courtInfill=true;
          post.userData.featureId=s.id;this.group.add(post);this.ownedGeometries.add(post.geometry);
          const rail=new T.Mesh(new T.CylinderGeometry(.025,.025,new T.Vector3(...pa).distanceTo(new T.Vector3(...qa)),6),mat);rail.position.copy(new T.Vector3(...pa).add(new T.Vector3(...qa)).multiplyScalar(.5));rail.quaternion.setFromUnitVectors(T.Object3D.DEFAULT_UP,new T.Vector3(...qa).sub(new T.Vector3(...pa)).normalize());rail.userData.featureId=s.id;this.group.add(rail);this.ownedGeometries.add(rail.geometry);
          if(s.kind==='fence'){const wire=new T.Mesh(g,new T.MeshBasicMaterial({color:0x4f6965,wireframe:true,transparent:true,opacity:.55,side:T.DoubleSide}));if(s.id==='gm-court-fence'){
            wire.userData.courtInfill=true;
            wire.userData.courtPanel=[p,q,pa,qa,distance+stations[n],distance+stations[n+1]];
          }
          this.ownedMaterials.add(wire.material);this.group.add(wire);}
        }else{const face=new T.Mesh(g,mat);face.castShadow=face.receiveShadow=true;this.group.add(face);}
      }distance+=length;
    }
  }
  private buildBoundary(){if(!this.boundary)return;const ring=this.boundary.polygon;for(let i=0;i<ring.length;i++){const a=ring[i],b=ring[(i+1)%ring.length],length=Math.hypot(b[0]-a[0],b[1]-a[1]);if(length<.01)continue;const c=this.physics.createCollider(R.ColliderDesc.cuboid(.12,400,length/2).setTranslation((a[0]+b[0])/2,0,(a[1]+b[1])/2).setRotation(new T.Quaternion().setFromAxisAngle(T.Object3D.DEFAULT_UP,Math.atan2(b[0]-a[0],b[1]-a[1]))));this.physicsColliders.push(c);this.records.push({collider:c,kind:'boundary',id:'campus-boundary'});}}
  replacesAsset(id:string){return this.active&&this.activeConnections.some(c=>c.enabled!==false&&c.assetId===id&&c.kind==='staircase'&&c.collisionMode!=='steps');}
  supportHeight(x:number,z:number){return this.coverage(x,z)?.height(x,z)??this.samplerHeight(x,z);}
  private coverage(x:number,z:number){for(const f of this.floors){if(!f.collidable||!f.bounds.containsPoint(new T.Vector2(x,z))||!f.contains(x,z))continue;if(this.floors.some(h=>h.collidable&&h.priority>f.priority&&h.bounds.containsPoint(new T.Vector2(x,z))&&h.contains(x,z,.35)))continue;return f;}return undefined;}
  private visualHoleTriangles=0;
  cutTerrain(source:T.BufferGeometry,matrix:T.Matrix4){if(!this.active||!this.floors.length)return source;const g=source.clone(),p=g.attributes.position,index=g.index?.array??Uint32Array.from({length:p.count},(_,i)=>i),keep:number[]=[],restore:number[]=[],v=new T.Vector3();
    const holes=(this.data.areas??[]).filter(a=>a.enabled!==false).flatMap(a=>(a.holes??[]).map(r=>new T.Box2().setFromPoints(r.map(p=>new T.Vector2(...p)))));
    const points=[new T.Vector3(),new T.Vector3(),new T.Vector3()];
    for(let i=0;i<index.length;i+=3){let covered=true;for(let k=0;k<3;k++){v.fromBufferAttribute(p,index[i+k]).applyMatrix4(matrix);points[k].copy(v);if(!this.coverage(v.x,v.z)){covered=false;break;}}
      // Vertices alone miss narrow gaps between priority regions. Retain source
      // terrain across seams unless the edges and centre are supported as well.
      if(covered){for(const [a,b]of [[0,1],[1,2],[2,0]]){v.copy(points[a]).add(points[b]).multiplyScalar(.5);if(!this.coverage(v.x,v.z)){covered=false;break;}}if(covered){v.copy(points[0]).add(points[1]).add(points[2]).multiplyScalar(1/3);covered=!!this.coverage(v.x,v.z);}}
      if(!covered)keep.push(index[i],index[i+1],index[i+2]);else if(holes.some(b=>Math.min(...points.map(p=>p.x))<=b.max.x&&Math.max(...points.map(p=>p.x))>=b.min.x&&Math.min(...points.map(p=>p.z))<=b.max.y&&Math.max(...points.map(p=>p.z))>=b.min.y))restore.push(index[i],index[i+1],index[i+2]);}
    // Collision indices stay identical. Restore only a separate visual copy of
    // removed terrain triangles bordering holes; paving above still covers paths.
    if(restore.length){const copy=source.clone();copy.setIndex(restore);const visual=copy.toNonIndexed();copy.dispose();visual.applyMatrix4(matrix);visual.computeVertexNormals();const mesh=new T.Mesh(visual,this.materials.surface('grass'));mesh.name='terrain-cut-hole-repair';mesh.userData.reconstructionGround=true;mesh.receiveShadow=true;this.group.add(mesh);this.ownedGeometries.add(visual);this.visualHoleTriangles+=restore.length/3;}
    g.setIndex(keep);return g;}
  allows(x:number,z:number){const boundary=this.boundary;if(boundary?!insidePolygon(x,z,boundary.polygon,boundary.holes):!this.fallbackBounds.containsPoint(new T.Vector2(x,z)))return false;if(this.sampler?.water(x,z)){return !!(this.data.connections??[]).find(c=>c.waterCrossing&&nearestPolyline(x,z,c.points).distance<c.width/2);}return true;}
  guard(from:{x:number;y:number;z:number},move:{x:number;y:number;z:number}){if(this.allows(from.x+move.x,from.z+move.z))return move;const xOk=this.allows(from.x+move.x,from.z),zOk=this.allows(from.x,from.z+move.z);if(xOk&&zOk)return Math.abs(move.x)>=Math.abs(move.z)?{x:move.x,y:move.y,z:0}:{x:0,y:move.y,z:move.z};return {x:xOk?move.x:0,y:move.y,z:zOk?move.z:0};}
  boundaryRing(){return this.boundary?.polygon??[[this.fallbackBounds.min.x,this.fallbackBounds.min.y],[this.fallbackBounds.max.x,this.fallbackBounds.min.y],[this.fallbackBounds.max.x,this.fallbackBounds.max.y],[this.fallbackBounds.min.x,this.fallbackBounds.max.y]] as Vec2[];}
  snapshot(){return {active:this.active,binding:this.bindingStatus,visualHoleTriangles:this.visualHoleTriangles,areas:this.data.areas?.filter(a=>a.enabled!==false).length??0,connections:this.floors.filter(f=>f.kind==='staircase'||f.id.startsWith('walk')||f.id==='recorded-passage').length,structures:this.data.structures?.length??0,walkableColliders:this.records.filter(r=>r.kind==='walkable'||r.kind==='staircase').length,boundaryColliders:this.records.filter(r=>r.kind==='boundary').length,waterIsNonWalkable:true,deferred:this.data.topographyDeferred??[]};}
  dispose(){this.physicsColliders.forEach(c=>{if(c.isValid())this.physics.removeCollider(c,true);});this.ownedGeometries.forEach(g=>g.dispose());this.ownedMaterials.forEach(m=>m.dispose());this.group.removeFromParent();this.group.clear();}
}
