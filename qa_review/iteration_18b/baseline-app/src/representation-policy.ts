import type {BuildingRepresentation} from './types';
export type RepresentationMode='architecture'|'splat'|'hybrid'|'mesh';
export function representationPolicy(mode:RepresentationMode,group:BuildingRepresentation|undefined,loaded:Set<string>){
  const architectureReady=!!group?.validated&&group.assetIds.length>0&&group.assetIds.every(id=>loaded.has(id));
  const hybridReady=architectureReady&&group?.hybridValidated===true;
  return {architectureReady,hybridReady,splatRequested:mode==='splat'||(mode==='hybrid'&&hybridReady),architectureVisible:architectureReady&&mode!=='mesh'};
}
