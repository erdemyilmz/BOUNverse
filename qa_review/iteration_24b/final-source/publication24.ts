/** Optional publisher inspection. Activation requires the actual handoff, not directory existence. */
export type PublicationFile24={url:string;sha256:string;bytes:number};
export function validatePublicationFile24(file:PublicationFile24){
 if(!file||!/^\/campus\/production\/(distant|env)\/v24\/[\w./-]+\.json$/.test(file.url)||file.url.includes('..')||!Number.isSafeInteger(file.bytes)||file.bytes<=0||file.bytes>2e6||!/^[a-f0-9]{64}$/.test(file.sha256))throw Error('Invalid 24A publication pin');return file;
}
export type Impostor24={file:PublicationFile24;azimuthViews:number;elevationViews:number;sizeM:[number,number];pivot:[number,number];alpha:'straight'|'premultiplied';colorSpace:'srgb'};
export function validateImpostor24(value:Impostor24){
 if(!value?.file||!/^\/campus\/production\/(distant|env)\/v24\/[\w./-]+\.(png|webp|ktx2)$/.test(value.file.url)||value.file.url.includes('..')||!Number.isSafeInteger(value.file.bytes)||value.file.bytes<=0||value.file.bytes>32e6||!/^([a-f0-9]{64})$/.test(value.file.sha256)||!Number.isInteger(value.azimuthViews)||value.azimuthViews<4||value.azimuthViews>32||!Number.isInteger(value.elevationViews)||value.elevationViews<1||value.elevationViews>8||value.sizeM.length!==2||!value.sizeM.every(v=>Number.isFinite(v)&&v>0&&v<100)||value.pivot.length!==2||!value.pivot.every(Number.isFinite)||!['straight','premultiplied'].includes(value.alpha)||value.colorSpace!=='srgb')throw Error('Incomplete impostor frame/alpha contract');return value;
}
export async function inspectPublication24(){
 const response=await fetch('/environment/24/registry.json');if(!response.ok)throw Error('24B registry unavailable');const registry=await response.json();if(!registry.publication)return {state:'unpublished',activation:false,root:registry.provisionalRoot};
 const file=validatePublicationFile24(registry.publication),r=await fetch(file.url),buffer=await r.arrayBuffer(),hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',buffer)),v=>v.toString(16).padStart(2,'0')).join('');
 if(!r.ok||buffer.byteLength!==file.bytes||hash!==file.sha256)throw Error('24A publication integrity mismatch');const metadata=JSON.parse(new TextDecoder().decode(buffer));return {state:'verified-metadata-runtime-registration',activation:!!registry.activation,schema:metadata.schema,file};
}

