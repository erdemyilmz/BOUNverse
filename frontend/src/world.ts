import {publicSite,siteAsset,siteFetch} from "./site";
import * as T from "three";
import R from "@dimforge/rapier3d-compat";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import type { Campus, Vec3 } from "./types";
import { assetUrl } from "./data";
import { registration } from "./native-splats";
import {PhotographicWorld} from "./photographic-world";
import {EnvironmentMaterials,pathSurface} from "./environment-materials";
import {EnvironmentVegetation} from "./environment-vegetation";
import {qualitySettings,type Quality} from "./environment-lighting";
import {PedestrianInfrastructure,type CollisionRecord,type CollisionKind} from "./infrastructure";
import {isWaterMesh} from "./pedestrian-geometry";
import {ArchitecturalMaterials} from './architectural-materials';
import {HedgeDetail} from './hedge-detail';
import {AlignedMeshWorld} from './aligned-meshes';
import {NextGenWorld} from './nextgen-world';
import {ProductionWorld} from './production-world';
import {batchArchitecture} from './architecture-batching';

// Adapters own scene resources and physics. Future splat/zone renderers implement this interface.
export interface WorldRenderer {
  update(position: T.Vector3, dt: number): void;
  dispose(): void;
}
export class CampusWorld implements WorldRenderer {
  group = new T.Group();
  private pathVisuals=new T.Group();
  colliders: R.Collider[] = [];
  active = true;
  ready = true;
  respawnBelow: number;
  native?: PhotographicWorld;private alignedMeshes?:AlignedMeshWorld;private hedgeDetail?:HedgeDetail;readonly nextgen?:NextGenWorld;production?:ProductionWorld;
  readonly infrastructure:PedestrianInfrastructure;
  readonly collisionRecords:CollisionRecord[]=[];
  readonly environment:EnvironmentMaterials;
  readonly vegetation:EnvironmentVegetation;
  readonly architecture=new ArchitecturalMaterials();
  private safety?: T.Mesh;
  private safetyCollider?: R.Collider;
  private manager = new T.LoadingManager();
  private loader = new GLTFLoader(this.manager);
  private streamed: {
    position: T.Vector3;
    root?: T.Object3D;
    loading: boolean;
    retry: number;
    load: () => Promise<T.Object3D>;
    colliders: R.Collider[];
    persistent: boolean;
  }[] = [];
  private vegetationRegistered=false;
  private water?: T.Mesh;
  private textureLoader = new T.TextureLoader(this.manager);
  constructor(
    public data: Campus,
    private scene: T.Scene,
    private physics: R.World,
    private warn: (s: string) => void,
    private synthetic = false,
    renderer?: T.WebGLRenderer,
  ) {
    this.respawnBelow = Math.min(-100, data.spawn.y - 100);
    // Pipeline exports replace files in place. Refresh dependent textures and
    // buffers per scene while sharing their URLs within the same scene.
    const revision = Date.now().toString(36);
    this.manager.setURLModifier((url) => {
      if (url.startsWith("data:") || url.startsWith("blob:")) return url;
      if(publicSite)return siteAsset(url);
      const resolved = new URL(url, location.href);
      if (
        resolved.origin === location.origin &&
        resolved.pathname.startsWith("/campus/")
      ) {
        resolved.searchParams.set("bounverseRevision", revision);
        return resolved.href;
      }
      return url;
    });
    scene.add(this.group);
    this.environment=new EnvironmentMaterials(data,renderer?.capabilities.getMaxAnisotropy()??8);
    this.infrastructure=new PedestrianInfrastructure(data,physics,this.environment);
    this.group.add(this.infrastructure.group);
    this.pathVisuals.name='static-path-visuals';this.group.add(this.pathVisuals);
    this.build();
    if(!data.terrain.modelUrl)this.infrastructure.activate(undefined,undefined,(x,z)=>this.height(x,z));
    this.vegetation=new EnvironmentVegetation(data);
    this.group.add(this.vegetation.group);
    if (renderer&&!publicSite){this.native=new PhotographicWorld(data,scene,renderer,warn);this.alignedMeshes=new AlignedMeshWorld(scene,renderer,data.origin);}if(renderer&&!new URLSearchParams(location.search).has('legacyPhoto')){this.hedgeDetail=new HedgeDetail();}
    if(renderer&&!publicSite){this.nextgen=new NextGenWorld(data,scene,renderer,(x,z)=>this.sampleWalkableHeight(x,z));this.nextgen.register(this.group);}if(renderer&&!this.synthetic){this.production=new ProductionWorld(data,scene,renderer,(x,z)=>this.infrastructure.supportHeight(x,z),()=>this.vegetation.invalidateVisuals());this.production.register(this.group);}
    this.native?.registerGround(this.group);
    this.native?.registerVisuals(this.group);
  }
  height(x: number, z: number) {
    const h = this.data.terrain.heightfield;
    if (!h) return 0;
    const u = T.MathUtils.clamp(
        (x / h.width + 0.5) * (h.columns - 1),
        0,
        h.columns - 1,
      ),
      v = T.MathUtils.clamp((z / h.depth + 0.5) * (h.rows - 1), 0, h.rows - 1);
    const a = Math.min(Math.floor(u), h.columns - 2),
      b = Math.min(Math.floor(v), h.rows - 2),
      fx = u - a,
      fz = v - b;
    const at = (i: number, j: number) => h.heights[j * h.columns + i];
    return T.MathUtils.lerp(
      T.MathUtils.lerp(at(a, b), at(a + 1, b), fx),
      T.MathUtils.lerp(at(a, b + 1), at(a + 1, b + 1), fx),
      fz,
    );
  }
  private mesh(geometry: T.BufferGeometry, color: number) {
    const mesh = new T.Mesh(
      geometry,
      new T.MeshStandardMaterial({ color, roughness: 0.85 }),
    );
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    this.group.add(mesh);
    return mesh;
  }
  private collide(root: T.Object3D, list = this.colliders,kind:CollisionKind='walkable',id='terrain') {
    root.updateWorldMatrix(true, true);
    root.traverse((o) => {
      if (!(o instanceof T.Mesh)||isWaterMesh(o)) return;
      const g = o.geometry.clone().applyMatrix4(o.matrixWorld);
      const p = g.getAttribute("position");
      const indices =
        g.index?.array ?? Uint32Array.from({ length: p.count }, (_, i) => i);
      const c = this.physics.createCollider(
        R.ColliderDesc.trimesh(
          new Float32Array(p.array),
          new Uint32Array(indices),
        ),
      );
      list.push(c);
      this.collisionRecords.push({collider:c,kind,id});
      g.dispose();
    });
  }
  private async glb(url: string) {
    const path = assetUrl(url);
    const response = await siteFetch(path, {
      cache: "no-cache",
      signal: AbortSignal.timeout(publicSite?75000:12000),
    });
    if (!response.ok) throw new Error(`Missing asset: ${url}`);
    const bytes=await response.arrayBuffer();
    const result = await this.loader.parseAsync(
      bytes,
      new URL(".", new URL(path, location.href)).href,
    );
    result.scene.traverse((o) => {
      if (o instanceof T.Mesh) {
        o.castShadow = true;
        o.receiveShadow = true;
      }
    });
    if(url===this.data.terrain.modelUrl)result.scene.userData.sha256=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))).map(n=>n.toString(16).padStart(2,'0')).join('');
    return result.scene;
  }
  private stream(
    position: Vec3,
    load: () => Promise<T.Object3D>,
    persistent = false,
  ) {
    this.streamed.push({
      position: new T.Vector3(...position),
      loading: false,
      retry: 0,
      load,
      colliders: [],
      persistent,
    });
  }
  private build() {
    const h = this.data.terrain.heightfield;
    if (h) {
      const g = new T.PlaneGeometry(
        h.width,
        h.depth,
        h.columns - 1,
        h.rows - 1,
      );
      g.rotateX(-Math.PI / 2);
      const p = g.getAttribute("position");
      for (let i = 0; i < p.count; i++) p.setY(i, h.heights[i]);
      g.computeVertexNormals();
      const ground = this.mesh(g, 0x71875b);
      ground.userData.reconstructionGround=true;
      ground.material=this.environment.surface('grass');
      ground.castShadow=false;
      this.collide(ground);
      if (this.data.terrain.textureUrl)
        this.textureLoader.load(
          assetUrl(this.data.terrain.textureUrl),
          (texture) => {
            if (!this.active) {
              texture.dispose();
              return;
            }
            texture.colorSpace = T.SRGBColorSpace;
            this.native?.releaseRoot(ground);
            ground.material=this.environment.surface('grass',texture);
            this.native?.registerGround(ground);
          },
          undefined,
          () => this.warn("Terrain texture unavailable; using grass material."),
        );
    } else if (!this.data.terrain.modelUrl) {
      const ground = this.mesh(new T.BoxGeometry(600, 1, 600), 0x71875b);
      ground.userData.reconstructionGround=true;
      ground.material=this.environment.surface('grass');
      ground.castShadow=false;
      ground.position.y = -0.5;
      this.collide(ground);
    }
    if (this.data.terrain.modelUrl) {
      this.ready = !!h;
      const url = this.data.terrain.modelUrl;
      this.stream(
        [this.data.spawn.x, this.data.spawn.y, this.data.spawn.z],
        async () => this.glb(url),
        true,
      );
    }
    this.data.buildings.forEach((b, i) => {
      const startChild=this.group.children.length;
      if (b.render === false) return;
      const cx = b.footprint.reduce((s, p) => s + p[0], 0) / b.footprint.length,
        cz = b.footprint.reduce((s, p) => s + p[1], 0) / b.footprint.length;
      if (b.modelUrl) {
        this.stream([cx, 0, cz], () => this.glb(b.modelUrl!));
        return;
      }
      const shape = new T.Shape(
        b.footprint.map((p) => new T.Vector2(p[0], -p[1])),
      );
      const g = new T.ExtrudeGeometry(shape, {
        depth: b.height,
        bevelEnabled: false,
      });
      g.rotateX(-Math.PI / 2);
      const base = Math.min(...b.footprint.map((p) => this.height(...p)));
      const building = this.mesh(g, [0xd7cbb5, 0xd4bca1, 0xded8c9][i % 3]);
      building.position.y = base;
      this.collide(building,this.colliders,'building',b.id);
      const box = new T.Box3().setFromObject(building),
        size = box.getSize(new T.Vector3()),
        center = box.getCenter(new T.Vector3());
      const roof = this.mesh(
        new T.BoxGeometry(size.x + 1, 0.6, size.z + 1),
        0x745b4e,
      );
      roof.position.set(center.x, base + b.height + 0.3, center.z);
      for (let y = base + 2.5; y < base + b.height - 1; y += 3.2)
        for (let x = box.min.x + 2; x < box.max.x - 1; x += 3.5) {
          for (const z of [box.min.z - 0.02, box.max.z + 0.02]) {
            const window = this.mesh(
              new T.BoxGeometry(1.4, 1.7, 0.06),
              0x365866,
            );
            window.position.set(x, y, z);
          }
        }
      this.group.children.slice(startChild).forEach(o=>o.userData.photographicFallback=true);
    });
    this.data.paths.forEach((path) => {
      if(path.type==='steps'&&this.data.assets.some(a=>a.id==='stairs-'+path.id))return;
      for (let n = 1; n < path.points.length; n++) {
        const a = new T.Vector3(...path.points[n - 1]),
          b = new T.Vector3(...path.points[n]);
        const steps = Math.max(1, Math.ceil(a.distanceTo(b) / 2));
        const vertices: number[] = [],
          indices: number[] = [];
        const side = new T.Vector3(b.z - a.z, 0, a.x - b.x)
          .normalize()
          .multiplyScalar(path.width / 2);
        for (let j = 0; j <= steps; j++) {
          const p = a.clone().lerp(b, j / steps);
          for (const sign of [-1, 1]) {
            const x = p.x + sign * side.x,
              z = p.z + sign * side.z;
            vertices.push(x, h ? this.height(x, z) + 0.045 : p.y + 0.045, z);
          }
          if (j < steps) {
            const k = j * 2;
            indices.push(k, k + 2, k + 1, k + 1, k + 2, k + 3);
          }
        }
        const g = new T.BufferGeometry();
        g.setAttribute("position", new T.Float32BufferAttribute(vertices, 3));
        g.setAttribute('uv',new T.Float32BufferAttribute(Array.from({length:(steps+1)*2},(_,i)=>[i%2,path.width]).flat(),2));
        g.setIndex(indices);
        g.computeVertexNormals();
        const pathMesh=this.mesh(g, 0xc4bba4);
        pathMesh.userData.reconstructionGround=true;
        pathMesh.material=this.environment.surface(pathSurface(path.type),undefined,true);
        pathMesh.castShadow=false;
        this.pathVisuals.add(pathMesh);
      }
    });
    batchArchitecture(this.pathVisuals);
    this.data.vegetation.forEach((v) => {
      // Trunks are physical obstacles; foliage remains passable.
      this.colliders.push(
        this.physics.createCollider(
          R.ColliderDesc.cylinder(1.5, 0.28).setTranslation(
            v.position[0],
            v.position[1] + 1.5,
            v.position[2],
          ),
        ),
      );
    });
    this.data.assets.forEach((a) =>
      this.stream(a.position, async () => {
        const start = performance.now();
        const root = await this.glb(a.url);
        root.userData.assetId = a.id;
        root.userData.assetType = a.type;
        if(a.type==='building')this.architecture.apply(root);
        if(a.colliderUrl&&a.url.startsWith('models/architecture/'))batchArchitecture(root);
        this.environment.apply(root,a.type);
        root.userData.loadMs = performance.now() - start;
        root.position.set(...a.position);
        root.rotation.set(...a.rotation);
        root.scale.set(...a.scale);
        if (a.colliderUrl) {
          try {
            const collider = await this.glb(a.colliderUrl);
            collider.position.copy(root.position);
            collider.rotation.copy(root.rotation);
            collider.scale.copy(root.scale);
            root.userData.collider = collider;
          } catch {
            this.warn(`Collider missing for ${a.id}; using visible mesh.`);
          }
        }
        return root;
      }),
    );
    if (h) {
      const halfX = h.width / 2,
        halfZ = h.depth / 2;
      for (const [x, z, w, d] of [
        [-halfX, 0, 1, h.depth],
        [halfX, 0, 1, h.depth],
        [0, -halfZ, h.width, 1],
        [0, halfZ, h.width, 1],
      ])
        this.colliders.push(
          this.physics.createCollider(
            R.ColliderDesc.cuboid(w / 2, 40, d / 2).setTranslation(x, 15, z),
          ),
        );
    }
    // Water is a scenic backdrop for the synthetic fixture only, never inferred for supplied geography.
    if (h && this.synthetic) {
      this.water = this.mesh(new T.PlaneGeometry(1500, 1500), 0x568c9a);
      this.water.rotation.x = -Math.PI / 2;
      this.water.position.set(0, -8, 0);
      (this.water.material as T.MeshStandardMaterial).roughness = 0.28;
    }
  }
  localProgress(position:T.Vector3){
    const near=this.streamed.filter(item=>item.persistent||item.position.distanceTo(position)<105);
    const pending=near.filter(item=>!item.root&&!item.retry).length;
    return {pending,total:near.length,failed:near.filter(item=>!item.root&&item.retry).length};
  }
  update(position: T.Vector3, dt: number) {
    const now = performance.now();
    this.vegetation.update(position,dt);
    for (const item of this.streamed) {
      const terrain = item.persistent;
      const distance = item.position.distanceTo(position);
      if (
        (terrain || distance < 220) &&
        !item.root &&
        !item.loading &&
        now > item.retry
      ) {
        item.loading = true;
        item
          .load()
          .then((root) => {
            if (!this.active) {
              this.release(root);
              return;
            }
            item.root = root;
            this.group.add(root);
            if(terrain){
              this.infrastructure.activate(root,root.userData.sha256);this.production?.register(this.infrastructure.group);
              this.native?.setPhysicalGround(root.userData.sha256,(x,z)=>this.sampleWalkableHeight(x,z));
              root.updateWorldMatrix(true,true);
              root.traverse(o=>{if(o instanceof T.Mesh&&!isWaterMesh(o)){const old=o.geometry,cut=this.infrastructure.cutTerrain(old,o.matrixWorld);if(cut!==old){o.geometry=cut;old.dispose();}}});
              for(const old of this.streamed)if(old.root&&this.infrastructure.replacesAsset(old.root.userData.assetId)){old.colliders.forEach(c=>this.physics.removeCollider(c,true));old.colliders=[];}
              this.native?.registerGround(this.infrastructure.group);
              this.native?.registerVisuals(this.infrastructure.group);
            }
            const id=root.userData.assetId??'terrain',kind:CollisionKind=(root.userData.assetType==='building'||root.userData.assetType==='reconstruction')?'building':root.userData.assetType==='stairs'?'staircase':'walkable';
            if(!this.infrastructure.replacesAsset(id))this.collide(root.userData.collider??root,item.colliders,kind,id);
            if(kind==='staircase'){batchArchitecture(root);root.traverse(o=>{if(o instanceof T.Mesh)o.userData.reconstructionGround=true;});this.native?.registerGround(root);}
            if (terrain) {
              this.environment.apply(root,'terrain');
              root.traverse(o=>{if(o instanceof T.Mesh&&o.name!=='sea')o.userData.reconstructionGround=true;});
              this.native?.registerGround(root);
              this.respawnBelow = Math.min(
                this.respawnBelow,
                new T.Box3().setFromObject(root).min.y - 30,
              );
              this.ready = true;
              if (this.safety) {
                this.safety.removeFromParent();
                this.release(this.safety);
                this.safety = undefined;
              }
              if (this.safetyCollider) {
                this.physics.removeCollider(this.safetyCollider, true);
                this.colliders = this.colliders.filter(
                  (c) => c !== this.safetyCollider,
                );
                this.safetyCollider = undefined;
              }
            }
            this.hedgeDetail?.register(root);this.native?.registerVisuals(root);this.alignedMeshes?.register(root);this.nextgen?.register(root);this.production?.register(root);
          })
          .catch(() => {
            if (!this.active) return;
            item.retry = performance.now() + 30000;
            this.warn(
              "Some campus assets are unavailable. Retrying automatically.",
            );
            if (terrain && !this.ready) {
              this.safety = this.mesh(new T.BoxGeometry(600, 1, 600), 0x71875b);
              this.safety.position.y = this.data.spawn.y - 0.5;
              const before = this.colliders.length;
              this.collide(this.safety);
              this.safetyCollider = this.colliders[before];
              this.ready = true;
            }
          })
          .finally(() => {
            item.loading = false;
          });
      }
      if (!terrain && distance > 300 && item.root) {
        this.production?.release(item.root);this.nextgen?.release(item.root);this.alignedMeshes?.release(item.root);this.native?.releaseRoot(item.root);this.hedgeDetail?.release(item.root);
        this.release(item.root);
        item.root.removeFromParent();
        item.root = undefined;
        item.colliders.forEach((c) => this.physics.removeCollider(c, true));
        item.colliders = [];
      }
    }
    if(this.vegetation.ready&&!this.vegetationRegistered){this.native?.registerVisuals(this.vegetation.group);this.vegetationRegistered=true;}
    if(this.infrastructure.needsSeamRepair)this.infrastructure.repairPhysicalSeam(this.collisionDebugRecords());
    this.hedgeDetail?.update();this.alignedMeshes?.update(position);this.native?.setMeshExclusions(this.alignedMeshes?.exclusions??[]);
    this.native?.update(position,this.streamed.flatMap(item=>item.root?[item.root]:[]),dt);
    this.production?.update(position,dt);if(this.production?.enabled){this.vegetation.group.visible=true;this.vegetation.update(position,0);}this.nextgen?.update(position,dt);if(this.nextgen?.enabled)this.vegetation.group.visible=!this.nextgen.replacesTrees;
    if (this.water)
      (this.water.material as T.MeshStandardMaterial).color.setHSL(
        0.53,
        0.3,
        0.43 + Math.sin(now / 2000) * 0.015,
      );
  }
  private release(root: T.Object3D) {
    this.architecture.releaseRoot(root);
    if (root.userData.collider) {
      this.release(root.userData.collider);
      delete root.userData.collider;
    }
    root.traverse((o) => {
      if (o instanceof T.Mesh) {
        o.geometry.dispose();
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        mats.forEach((m) => {
          if(this.environment.owns(m))return;
          for (const v of Object.values(m))
            if (v instanceof T.Texture) v.dispose();
          m.dispose();
        });
      }
    });
  }
  private groundHandles=new Set<number>();private groundHandlesAt=-10000;
  sampleWalkableHeight(x:number,z:number){if(performance.now()-this.groundHandlesAt>1000){this.groundHandles=new Set(this.collisionDebugRecords().filter(r=>r.kind==='walkable'||r.kind==='staircase').map(r=>r.collider.handle));this.groundHandlesAt=performance.now();}const hit=this.physics.castRay(new R.Ray({x,y:200,z},{x:0,y:-1,z:0}),500,true,undefined,undefined,undefined,undefined,c=>this.groundHandles.has(c.handle));return hit?200-hit.timeOfImpact:undefined;}
  guardMovement(from:{x:number;y:number;z:number},move:{x:number;y:number;z:number}){return this.infrastructure.guard(from,move);}
  collisionDebugRecords(){return [...this.collisionRecords,...this.infrastructure.records].filter(r=>r.collider.isValid());}
  setNextGen(enabled:boolean){this.native?.setSurfacePaletteEnabled(!enabled);this.nextgen?.setEnabled(enabled);this.environment.nextGen.value=Number(enabled);if(!enabled)this.vegetation.group.visible=true;}
  // Keep Rapier, navigation, streamed base models and the player alive during a format change.
  rebuildProduction(renderer:T.WebGLRenderer,compressed:boolean,quality:Quality){
    this.production?.setEnabled(false);
    this.production?.dispose();
    const p=new ProductionWorld(this.data,this.scene,renderer,(x,z)=>this.infrastructure.supportHeight(x,z),()=>this.vegetation.invalidateVisuals());
    this.production=p;
    p.store.compression!.enabled=compressed;
    p.register(this.group);
    if(this.infrastructure.active)p.register(this.infrastructure.group);
    for(const item of this.streamed)if(item.root)p.register(item.root);
    p.setQuality(quality);
  }
  setProduction(enabled:boolean){this.environment.lawn.setEnabled(enabled&&!this.synthetic);if(this.production)this.production.wind.lawn=this.environment.lawn;this.native?.setSurfacePaletteEnabled(!enabled);this.production?.setEnabled(enabled);this.alignedMeshes?.setEnabled(!enabled);this.environment.nextGen.value=Number(enabled);this.vegetation.setVisualReplacement(enabled?(position)=>!!this.production?.library.replacesPosition(position):undefined);}
  setQuality(q:Quality){this.production?.setQuality(q);this.nextgen?.setQuality(q);this.hedgeDetail?.setQuality(q);const s=qualitySettings[q];this.environment.setQuality(s.anisotropy,s.contact);this.architecture.setQuality(s.anisotropy);this.vegetation.setQuality(s.nearTrees,s.farTrees,s.shadows,s.anisotropy);}
  environmentState(){return {production:this.production?.snapshot(),nextgen:this.nextgen?.snapshot(),hedgeDetail:this.hedgeDetail?.snapshot(),photogrammetry:this.alignedMeshes?.snapshot(),terrainVisuals:this.streamed.filter(i=>i.persistent&&!i.root?.userData.assetId).map(i=>({loaded:!!i.root,visible:i.root?.visible??false})),materials:this.environment.snapshot(),architecture:this.architecture.snapshot(),vegetation:this.vegetation.snapshot()};}
  reconstructionState() {
    const item = this.streamed.find(
      (i) => i.root?.userData.assetId === registration.assetId,
    );
    return {
      ...this.native?.snapshot(),
      meshVisible: item?.root?.visible ?? false,
      meshLoadMs: item?.root?.userData.loadMs ?? 0,
    };
  }
  dispose() {
    this.active = false;
    this.production?.dispose();this.nextgen?.dispose();this.alignedMeshes?.dispose();this.native?.dispose();this.hedgeDetail?.dispose();
    this.infrastructure.dispose();
    this.vegetation.dispose();
    this.colliders.forEach((c) => this.physics.removeCollider(c, true));
    this.streamed.forEach((i) =>
      i.colliders.forEach((c) => this.physics.removeCollider(c, true)),
    );
    this.release(this.group);
    this.group.removeFromParent();
    this.environment.dispose();
  }
}
