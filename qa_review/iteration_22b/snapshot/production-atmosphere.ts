import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import type {Quality} from './environment-lighting';
import {EnvironmentWind,windFieldGLSL} from './environment-wind';

/** Low-altitude aerial perspective only on the approximate distant context. */
function distantAir(material:T.MeshStandardMaterial){
 if(material.userData.livingAir)return;material.userData.livingAir=true;
 const before=material.onBeforeCompile.bind(material),key=material.customProgramCacheKey();
 material.onBeforeCompile=(s,r)=>{before(s,r);s.vertexShader='varying vec3 livingAirWorld;\n'+s.vertexShader;s.vertexShader=s.vertexShader.replace('#include <worldpos_vertex>',`#include <worldpos_vertex>
 vec4 livingAirVertex=vec4(transformed,1.0);
 #ifdef USE_INSTANCING
 livingAirVertex=instanceMatrix*livingAirVertex;
 #endif
 livingAirWorld=(modelMatrix*livingAirVertex).xyz;`);
 s.fragmentShader='varying vec3 livingAirWorld;\n'+s.fragmentShader;
 s.fragmentShader=s.fragmentShader.replace('#include <fog_fragment>',`
 #ifdef USE_FOG
  float airDistance=distance(cameraPosition,livingAirWorld);
  float airHeight=exp(-max(livingAirWorld.y+60.0,0.0)/420.0);
  float airAmount=(1.0-exp(-airDistance*.00019*(.4+.6*airHeight)))*smoothstep(250.0,900.0,airDistance);
  gl_FragColor.rgb=mix(gl_FragColor.rgb,fogColor,clamp(airAmount,0.0,.75));
 #endif
 `);};material.customProgramCacheKey=()=>key+':distant-height-air-v1';material.needsUpdate=true;
}
/** Georeferenced visual context; inferred heights/roofs are deliberately not a digital twin. */
export class ProductionAtmosphere {
 readonly group=new T.Group();private enabled=false;private active=true;private started=false;private ready=false;private adapted=new Set<T.Object3D>();private textures:T.Texture[]=[];private quality:Quality='medium';private time={value:0};private micro={value:1};private error='';
 private water=new T.MeshPhysicalMaterial({color:0x367483,metalness:0,roughness:.22,ior:1.333,specularIntensity:1,envMapIntensity:1.1,clearcoat:.12,clearcoatRoughness:.18});
 constructor(private background:T.Object3D,private wind=new EnvironmentWind()){this.group.name='production-mapped-opposite-shore';this.group.visible=false;this.water.onBeforeCompile=shader=>{shader.uniforms.shoreTime=this.time;shader.uniforms.shoreMicro=this.micro;Object.assign(shader.uniforms,{livingTime:this.wind.time,livingDirection:this.wind.direction,livingStrength:this.wind.strength,livingGusts:this.wind.gusts,livingEnabled:this.wind.enabled});shader.vertexShader='varying vec3 shoreWorld;\n'+shader.vertexShader;shader.vertexShader=shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\nshoreWorld=(modelMatrix*vec4(transformed,1.0)).xyz;');shader.fragmentShader=windFieldGLSL+'varying vec3 shoreWorld;uniform float shoreTime;uniform float shoreMicro;\n'+shader.fragmentShader;shader.fragmentShader=shader.fragmentShader.replace('#include <normal_fragment_maps>',`#include <normal_fragment_maps>
 float shoreFootprint=max(length(dFdx(shoreWorld.xz)),length(dFdy(shoreWorld.xz)));
 float shoreDetail=1.0-smoothstep(.3,3.0,shoreFootprint);
 vec2 shoreSlope=vec2(.17,.11)*sin(dot(shoreWorld.xz,vec2(.17,.11))+shoreTime*.63)*.15+vec2(.27,-.19)*sin(dot(shoreWorld.xz,vec2(.27,-.19))+shoreTime*.83)*.1+vec2(-.083,.23)*sin(dot(shoreWorld.xz,vec2(-.083,.23))+shoreTime*.47)*.12;
 float shoreBreeze=.45+livingField(shoreWorld.xz);
 shoreSlope+=livingDirection*sin(dot(shoreWorld.xz,livingDirection)*1.9-shoreTime*1.5)*.018*shoreDetail*shoreMicro*shoreBreeze;
 shoreSlope+=vec2(sin(shoreWorld.x*2.1+shoreTime*1.6),cos(shoreWorld.z*1.7-shoreTime*1.3))*.008*shoreDetail*shoreMicro;
 normal=normalize(mat3(viewMatrix)*normalize(vec3(shoreSlope.x,1.0,shoreSlope.y)));`);};this.water.customProgramCacheKey=()=> 'production-water-fresnel-multiscale-v1';}
 setEnabled(value:boolean){this.enabled=value;this.group.visible=value;if(value&&!this.started)void this.load();}
 setQuality(value:Quality){this.quality=value;this.micro.value=value==='ultra'?1.5:value==='low'?.35:1;}
 private async load(){this.started=true;try{const root=(await new GLTFLoader().loadAsync('/environment/production/opposite-shore.glb')).scene;if(!this.active){root.traverse(o=>{if(o instanceof T.Mesh)o.geometry.dispose();});return;}root.traverse(o=>{if(o instanceof T.Mesh){o.castShadow=false;o.receiveShadow=false;if(o.material instanceof T.MeshStandardMaterial){o.material.roughness=.95;o.material.side=T.DoubleSide;distantAir(o.material);}}});this.group.add(root);
  const [data,texture]=await Promise.all([fetch('/environment/production/distant-woodland.json').then(r=>r.json()) as Promise<{points:number[][]}>,new T.TextureLoader().loadAsync('/environment/vegetation/broadleaf-0-atlas.png')]);if(!this.active){texture.dispose();return;}texture.colorSpace=T.SRGBColorSpace;this.textures.push(texture);const geometry=new T.PlaneGeometry(1,1);geometry.translate(0,.5,0);const uv=geometry.attributes.uv;for(let i=0;i<uv.count;i++)uv.setXY(i,uv.getX(i)/3,uv.getY(i)/3);const material=new T.MeshBasicMaterial({map:texture,alphaTest:.35,side:T.DoubleSide,color:0xb7c0a5,fog:true});material.onBeforeCompile=shader=>{shader.vertexShader=shader.vertexShader.replace('#include <project_vertex>',`vec4 shoreCentre=modelMatrix*instanceMatrix*vec4(0.0,0.0,0.0,1.0);
 vec4 mvPosition=viewMatrix*shoreCentre;
 mvPosition.xyz+=vec3(position.x*length(instanceMatrix[0].xyz),position.y*length(instanceMatrix[1].xyz),0.0);
 gl_Position=projectionMatrix*mvPosition;`);};material.customProgramCacheKey=()=> 'production-distant-woodland-billboard';const mesh=new T.InstancedMesh(geometry,material,data.points.length);for(let i=0;i<data.points.length;i++){const p=data.points[i],h=11+(i%7);mesh.setMatrixAt(i,new T.Matrix4().compose(new T.Vector3(...p as [number,number,number]),new T.Quaternion(),new T.Vector3(h*.85,h,1)));}mesh.computeBoundingSphere();mesh.name='OSM-woodland-boundaries-inferred-canopy-positions';this.group.add(mesh);this.ready=true;
 }catch(e){this.error=String(e);}}
 update(dt:number){this.time.value+=dt;if(!this.enabled)return;this.background.traverse(o=>{if(this.adapted.has(o))return;if(o instanceof T.Mesh&&(o.name.includes('Bosphorus-water')||o.name==='nextgen-sea-level-visual-only')){if(o.material instanceof T.Material)o.material.dispose();o.material=this.water;this.adapted.add(o);}else if(o instanceof T.InstancedMesh&&o.name==='approximate-distant-urban-mass-not-surveyed'&&this.ready){const matrix=new T.Matrix4();for(let i=0;i<o.count;i++){o.getMatrixAt(i,matrix);const x=matrix.elements[12],z=matrix.elements[14];if(x>1200&&x<4000&&z> -1950&&z<1350){matrix.scale(new T.Vector3(0,0,0));o.setMatrixAt(i,matrix);}}o.instanceMatrix.needsUpdate=true;this.adapted.add(o);}else if(o instanceof T.Mesh&&o.name==='distant-terrain'){o.geometry.computeVertexNormals();for(const m of Array.isArray(o.material)?o.material:[o.material])if(m instanceof T.MeshStandardMaterial)distantAir(m);this.adapted.add(o);}});}
 snapshot(){return {ready:this.ready,error:this.error,mappedBuildings:4287,forestParkCanopies:2526,water:'dielectric HDR/Fresnel reflection, analytic normal waves, derivative-limited microdetail',aerialPerspective:'distance and altitude dependent, distant context only; near campus unmodified',windLinkedWater:true,accuracy:'OSM footprints and park/wood polygons on existing DSM; most heights, roofs and canopy positions inferred; no physical geometry',quality:this.quality};}
 dispose(){this.active=false;this.group.traverse(o=>{if(o instanceof T.Mesh){if(o instanceof T.InstancedMesh)o.dispose();o.geometry.dispose();for(const m of Array.isArray(o.material)?o.material:[o.material])m.dispose();}});this.group.removeFromParent();this.water.dispose();this.textures.forEach(t=>t.dispose());}
}
