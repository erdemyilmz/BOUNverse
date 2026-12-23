import {MeshoptDecoder} from 'three/addons/libs/meshopt_decoder.module.js';
import {performance245} from './rendering245';
let configured=false;const state={workers:0,error:'',policy:'shared bounded meshopt worker pool; unchanged decoded attributes'};
/** The loader already calls decodeGltfBufferAsync; enable its existing worker path once.
 * KTX workers remain separately bounded at two. Never create a pool per model/cell.
 */
export function configureMeshopt245(){if(configured||!performance245||typeof Worker==='undefined')return;configured=true;try{const count=Math.min(2,Math.max(1,Math.floor((navigator.hardwareConcurrency||4)/4)));MeshoptDecoder.useWorkers(count);state.workers=count;}catch(e){state.error=String(e);MeshoptDecoder.useWorkers(0);}}
export function meshopt245State(){return {...state};}
