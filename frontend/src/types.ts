export type Vec3 = [number, number, number];
export interface Campus {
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
  };
  buildings: {
    id: string;
    name: string;
    footprint: [number, number][];
    height: number;
    modelUrl?: string;
    render?: boolean;
  }[];
  paths: { id: string; type: string; points: Vec3[]; width: number }[];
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
