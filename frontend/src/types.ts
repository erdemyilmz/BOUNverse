export type Vec3 = [number, number, number];
export type Vec2 = [number, number];
export type FeatureMaterial = 'grass'|'stone'|'cobblestone'|'asphalt'|'concrete'|'court';
export interface FeatureProvenance {status?:string;source?:string;evidence?:string;enabled?:boolean}
export interface SurfaceArea extends FeatureProvenance {id:string;kind:'court'|'terrace'|'courtyard'|'plaza'|'surface';polygon:Vec2[];holes?:Vec2[][];levelY?:number;material?:FeatureMaterial;sport?:'basketball'|'tennis'|'multisport';collision?:boolean;thickness?:number}
export interface PedestrianConnection extends FeatureProvenance {id:string;kind:'walkway'|'staircase'|'ramp';points:Vec3[];width:number;material?:FeatureMaterial;assetId?:string;sourcePathId?:string;visible?:boolean;collisionMode?:'ramp'|'steps';stepCount?:number;riserM?:number;landings?:[number,number][];priority?:number;waterCrossing?:boolean;railings?:Structure[]}
export interface Structure extends FeatureProvenance {id:string;kind:'retaining_wall'|'wall'|'fence'|'railing';line:Vec3[];height?:number;topLine?:Vec3[];thickness?:number;material?:FeatureMaterial;collision?:boolean;openings?:[number,number][]}
export interface PlayableBoundary {polygon:Vec2[];holes?:Vec2[][];source?:string}
export interface TopographyBinding {origin:Campus['origin'];terrainUrl:string;terrainSha256:string}
export interface BuildingRepresentation {id:string;splatAssetId:string;assetIds:string[];validated:boolean;hybridValidated?:boolean}
export interface Campus {
  photographicRegistry?:import('./photographic-contract').PhotographicRegistry;
  schemaVersion: 1;
  origin: { lat: number; lon: number; elevation: number };
  spawn: { x: number; y: number; z: number };
  terrain: {
    modelUrl?: string;
    heightfield?: {
      rows: number;
      columns: number;
      width: number;
      depth: number;
      heights: number[];
    };
    textureUrl?: string;
    provenanceUrl?: string;
  };
  buildings: {
    id: string;
    name: string;
    footprint: [number, number][];
    height: number;
    modelUrl?: string;
    render?: boolean;
  }[];
  paths: { id: string; type: string; points: Vec3[]; width: number;stepCount?:number;riserM?:number;landings?:[number,number][];elevationStatus?:string;collisionMode?:'ramp'|'steps' }[];
  areas?: SurfaceArea[];
  structures?: Structure[];
  connections?: PedestrianConnection[];
  playableBoundary?:PlayableBoundary;
  topographyBinding?:TopographyBinding;
  topographyDeferred?:{id?:string;kind?:string;reason?:string;status?:string}[];
  topographyUrl?:string;
  representations?:BuildingRepresentation[];
  vegetation: { id: string; position: Vec3; type: string }[];
  landmarks: { id: string; name: string; position: Vec3 }[];
  assets: {
    id: string;
    type: string;
    url: string;
    position: Vec3;
    rotation: Vec3;
    scale: Vec3;
    colliderUrl?: string;
  }[];
}
