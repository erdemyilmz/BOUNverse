import * as T from 'three';

// Only these two exports have the reviewed short skirt beside stair 162852684.
// Add a vertical visual return from the lower boundary. No new walkable face or bake.
const reviewed=new Set([
 '1ffa828eaa5a94be4d76f9dca489663fa62175432207a42d6b6014fcbd41a0d0',
 'b10cce43015f8960005142f9658ebf269b6be11a49a71ec5f36cb847b697de73'
]);
export function closePassageEdge(root:T.Object3D){
 if(!reviewed.has(root.userData.productionLoadedSha256))return;
 const curb=root.getObjectByName('ground_curbs');
 if(!(curb instanceof T.Mesh)||!root.getObjectByName('stairs-osm-way-162852684'))return;
 const g=curb.geometry,p=g.attributes.position,positions:number[]=[],uv:number[]=[];
 const vertices=new Map<string,T.Vector3>(),edges=new Set<string>();
 const axis=new T.Vector2(13.638,11.671).normalize();
 const along=(v:T.Vector3)=>(v.x-186.727)*axis.x+(v.z-68.592)*axis.y;
 const lateral=(v:T.Vector3)=>(v.x-186.727)*axis.y-(v.z-68.592)*axis.x;
 const key=(v:T.Vector3)=>v.x+','+v.z;
 for(let i=0;i<p.count;i++){
   const v=new T.Vector3().fromBufferAttribute(p,i);
   if(Math.abs(lateral(v)-1.25)>.04||along(v)<2||along(v)>18.2)continue;
   if((vertices.get(key(v))?.y??Infinity)>v.y)vertices.set(key(v),v);
 }
 for(let i=0;i<(g.index?.count??p.count);i+=3){
   const face=[0,1,2].map(k=>vertices.get(key(new T.Vector3().fromBufferAttribute(p,g.index?g.index.getX(i+k):i+k))));
   if(face.some(v=>!v))continue;
   const [a,b]=[...new Set(face as T.Vector3[])].sort((a,b)=>along(a)-along(b));
   if(!b||along(b)-along(a)>2.5)continue;
   const edge=key(a)+'/'+key(b);
   if(edges.has(edge))continue;
   edges.add(edge);
   const low=(v:T.Vector3)=>new T.Vector3(v.x,Math.min(v.y-.05,-17.82),v.z);
   for(const v of [a,b,low(a),low(a),b,low(b)]){
     positions.push(v.x,v.y,v.z);uv.push(along(v)/2,v.y/2);
   }
 }
 if(!positions.length)return;
 const geometry=new T.BufferGeometry();
 geometry.setAttribute('position',new T.Float32BufferAttribute(positions,3));
 geometry.setAttribute('uv',new T.Float32BufferAttribute(uv,2));
 geometry.computeVertexNormals();
 const material=new T.MeshStandardMaterial({name:'passage-return-runtime',map:curb.material.map,roughness:.95,side:T.DoubleSide});
 const mesh=new T.Mesh(geometry,material);
 mesh.name='passage-162852684-return';mesh.receiveShadow=true;
 curb.add(mesh);
}
