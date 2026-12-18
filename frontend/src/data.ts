import {publicSite,siteFetch} from "./site";
import Ajv from "ajv";
import schema from "../../contracts/campus.schema.json";
import type { Campus } from "./types";
import {ringArea,nearestPolyline} from './pedestrian-geometry';
export const validateCampus = new Ajv({ strict: false }).compile<Campus>(
  schema,
);
export function parseCampus(value: unknown): Campus {
  if (!validateCampus(value))
    throw new Error("Campus schema validation failed");
  const h = value.terrain.heightfield;
  if (h && h.heights.length !== h.rows * h.columns)
    throw new Error("Heightfield dimensions do not match");
  for(const a of value.areas??[])if(ringArea(a.polygon)<.01)throw Error('Surface polygon has no area');
  for(const c of value.connections??[]){const total=nearestPolyline(c.points[0][0],c.points[0][2],c.points).total;if(total<.05)throw Error('Connection has no length');for(const [a,b]of c.landings??[])if(b<=a||b>total+.01)throw Error('Invalid staircase landing interval');}
  for(const s of value.structures??[]){if(!s.height&&!s.topLine)throw Error('Structure requires explicit height or topLine');if(s.topLine&&s.topLine.length!==s.line.length)throw Error('Wall top/base vertices differ');}
  return value;
}
export function assetUrl(path: string) {
  if (!/^(?!\/)(?!.*(?:\.\.|:|\\)).+/.test(path))
    throw new Error("Asset URL must be relative to /campus/");
  return `/campus/${path}`;
}
async function fetchCampusData(): Promise<Campus> {
  const response = await siteFetch("/campus/campus.json", {
    cache: "no-store",
    signal: AbortSignal.timeout(8000),
  });
  if (!response.ok) throw new Error("Campus data unavailable");
  const campus=parseCampus(await response.json());
  // Optional future published bundle; existing manifests remain valid.
  if(campus.topographyUrl){const r=await siteFetch(assetUrl(campus.topographyUrl),{cache:'no-store'});if(!r.ok)throw Error('Topography bundle unavailable');const b=await r.json();return parseCampus({...campus,areas:b.areas,connections:b.connections,structures:b.structures,representations:b.representations??campus.representations,playableBoundary:b.playableBoundary??campus.playableBoundary});}
  if(campus.areas||campus.connections||campus.structures)return campus;
  try{
    const r=await siteFetch('/infrastructure/topography.json',{cache:'no-store'});if(!r.ok)return campus;
    const bundle=await r.json(),binding=bundle.binding;
    if(!binding||binding.terrainUrl!==campus.terrain.modelUrl||['lat','lon','elevation'].some(k=>Math.abs(binding.origin[k]-campus.origin[k as keyof typeof campus.origin])>1e-7))return campus;
    return parseCampus({...campus,areas:bundle.areas,connections:bundle.connections,structures:bundle.structures,playableBoundary:bundle.playableBoundary,topographyBinding:binding,topographyDeferred:bundle.deferred});
  }catch{return campus;}
}

/** Optional renderer contract; invalid metadata cannot replace a working campus. */
export async function fetchCampus():Promise<Campus>{
 const campus=await fetchCampusData();
 if(publicSite)return campus;
 try{const response=await siteFetch('/reconstruction-zones.json',{cache:'no-store',signal:AbortSignal.timeout(3000)});if(response.ok){const {validatePhotographicRegistry}=await import('./photographic-contract');const registry=validatePhotographicRegistry(await response.json());if(['lat','lon','elevation'].every(k=>Math.abs(registry.origin[k as keyof typeof registry.origin]-campus.origin[k as keyof typeof campus.origin])<1e-7))campus.photographicRegistry=registry;else console.warn('Photographic registry origin mismatch; retaining architecture.');}}
 catch(error){console.warn('Optional photographic registry rejected; preserving campus.',error);}return campus;
}
