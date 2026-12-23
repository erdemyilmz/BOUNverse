import {performance245} from './rendering245';
import {visibleCompilationRoot} from './visible-compilation';
import {CharacterVisualBridge,type CharacterVisualAdapter} from './character-bridge';
import {estimateResources24} from './render-diagnostics24';
import {rendering24} from './rendering24';
import {publicSite,siteAsset,recommend,siteFetch} from "./site";
import {SceneTransition,waitForScene,type Progress} from './scene-transition';
import {CampusAudio} from './campus-audio';
import "./style.css";
import * as T from "three";
import R from "@dimforge/rapier3d-compat";
import {EnvironmentLighting,type Quality} from "./environment-lighting";
import { CampusWorld } from "./world";
import { demo } from "./fixtures/demo";
import { fetchCampus } from "./data";
import type { Campus } from "./types";
import { registration } from "./native-splats";
import {CollisionDebug,type PlayerContact} from "./collision-debug";
import {buildingDestination,WireframeInspection} from './developer-inspection';
import type {RepresentationMode} from './representation-policy';
import {EnvironmentPost} from './environment-post';

document.querySelector<HTMLDivElement>("#app")!.innerHTML = `
 <canvas id="world" aria-label="First-person 3D campus"></canvas>
 <header><a class="brand" href="/" aria-label="BOUNverse home"><span class="brand-icon">B<span>↗</span></span><span>BOUN<span class="light">verse</span><small>CAMPUS EXPLORER</small></span></a><div class="top-right"><span id="source" class="pill">INITIALIZING</span><select id="visual-mode" aria-label="Visual mode" hidden><option value="architectural">Architectural</option><option value="nextgen">NextGen · Step 16B</option><option value="production" selected>Production · daylight</option><option value="production-reference">Production · reference light</option><option value="production-night">Production · Anderson evening (experimental)</option><option value="production-baked">Production · baked indirect (experimental)</option><option value="preview">Photorealistic Preview · experimental</option><option value="comparison">Reconstruction Comparison</option></select><select id="comparison-candidate" aria-label="Comparison candidate" hidden><option value="brush-local-compact">Local Brush compact</option><option value="atlas-final-hybrid_conformed">Atlas hybrid · conformed</option><option value="atlas-final-hybrid">Atlas hybrid · original geometry</option></select><button id="preview-visit" hidden>Visit photographic walk ↗</button><button id="settings-open" aria-label="Open settings">⚙</button></div></header>
 <div id="loading" popover="manual" role="status" aria-live="polite">
 <svg viewBox="0 0 420 116" fill="none" stroke="currentColor" stroke-width="1.45" aria-hidden="true">
 <path d="M8 88Q54 70 86 78V53l12-3 10-19 11 19 13 3v22h22V45l14-4 8-18h68l8 18 14 4v30h22V53l13-3 11-19 10 19 12 3v25Q370 69 412 88M86 53h46m22-8h112m22 8h46M90 83h240M194 83V64a16 16 0 0132 0v19M176 57v14m68-14v14M101 61v11m14-11v11m190-11v11m14-11v11"/>
 <path class="ripple" d="M49 94h322m-292 7h262m-219 7h176"/>
 </svg><strong>BOUN<span>verse</span></strong><p>Opening the campus</p><small>Initializing physics</small><button hidden>Cancel</button></div>
 <main id="welcome" hidden><div class="eyebrow"><span></span> A WORLD TO WANDER</div><h1>A little curiosity.<br>A whole campus.</h1><p id="intro">Explore a synthetic campus built for BOUNverse.<br>Walk the paths. Find your own way.</p><button id="explore" class="primary">Start exploring <span>↗</span></button><button id="explore-preview" hidden>Visit photographic preview · experimental ↗</button><div class="intro-controls"><span><kbd>W</kbd><kbd>A</kbd><kbd>S</kbd><kbd>D</kbd> Move</span><span><kbd>↔</kbd> Look around</span></div><div class="demo-note" id="demo-note">SYNTHETIC DEMONSTRATION · NOT THE REAL UNIVERSITY</div></main>
 <div id="crosshair" hidden></div>
 <div class="bottom-left"><div class="map-card"><div class="map-title"><span>AREA MAP</span><span>N ↑</span></div><canvas id="minimap" width="220" height="180" aria-label="Campus minimap showing player position"></canvas><div class="map-footer"><i></i><span id="location">Demonstration quadrangle</span></div></div><div class="coordinates" id="coordinates">LOCAL COORDINATES · METERS</div></div>
 <div class="bottom-right"><span id="fps" hidden></span><div class="controls"><span><kbd>Shift</kbd> Sprint</span><span><kbd>Space</kbd> Jump</span><span><kbd>Esc</kbd> Pause</span></div><span class="edition">BOUNVERSE <span> / </span> EXPLORATION PROTOTYPE 01</span></div>
 <div id="credits" hidden><a id="osm-credit" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer" hidden>© OpenStreetMap contributors</a><a href="/campus/ATTRIBUTION.txt" target="_blank" rel="noopener noreferrer">Campus data credits</a></div>
 <div id="notice" role="status" hidden></div>
 <div id="reconstruction-panel" hidden><span id="reconstruction-status"></span></div>
 <dialog id="settings"><div class="dialog-head"><div><div class="eyebrow">MAKE YOURSELF AT HOME</div><h2>Exploration settings</h2></div><button id="settings-close" aria-label="Close settings">×</button></div><label>Graphics<select id="quality"><option value="low">Low · battery friendly</option><option value="medium" selected>Balanced</option><option value="high">High · detailed shadows</option><option value="ultra">Ultra · RTX / QHD</option></select></label><label>Walking speed <output id="speed-label">4.5 m/s</output><input id="speed" type="range" min="2" max="9" step="0.5" value="4.5"/></label><label>Mouse sensitivity<input id="sensitivity" type="range" min="0.5" max="3" step="0.1" value="1"/></label><label class="check">Show FPS<input id="show-fps" type="checkbox"/></label><label class="check">Debug coordinates<input id="debug" type="checkbox"/></label><p class="settings-help">WASD / arrows to move · mouse to look<br>Shift to sprint · Space to jump · R to respawn<br>Esc to release the mouse · F to toggle FPS</p><button id="reset">↺ Reset position</button><button id="resume" class="primary">Return to campus ↗</button></dialog>`;
const $ = <T extends HTMLElement = HTMLElement>(id: string) =>
  document.getElementById(id) as T;
const canvas = $<HTMLCanvasElement>("world"),
  welcome = $("welcome"),
  dialog = $<HTMLDialogElement>("settings");
const developerMode=import.meta.env.DEV&&new URLSearchParams(location.search).has('dev');
dialog.insertAdjacentHTML('beforeend',`<section id="developer-tools" hidden><h3>Developer inspection</h3><label class="check">Collision surfaces and contacts (F8)<input id="developer-collisions" type="checkbox"/></label><label class="check">Mesh wireframe<input id="developer-wireframe" type="checkbox"/></label><label class="check">Fly · Space up / C down<input id="developer-fly" type="checkbox"/></label><label>Registered building<select id="developer-building"></select></label><button id="developer-teleport">Visit exterior pedestrian path ↗</button><output id="developer-position"></output><p class="settings-help">Exiting fly restores your last walking position. Teleports use mapped exterior paths.</p></section>`);
$("developer-tools").insertAdjacentHTML('beforeend',`<h3>Environmental wind</h3><label>Direction (campus degrees)<input id="wind-direction" type="range" min="0" max="360" value="31"/></label><label>Strength<input id="wind-strength" type="range" min="0" max="2" step="0.05" value="0.65"/></label><label>Travelling gusts<input id="wind-gusts" type="range" min="0" max="2" step="0.05" value="0.65"/></label><button id="wind-calm">Zero wind</button><button id="wind-breeze">Natural breeze</button><button id="wind-strong">Stronger gusts</button>`);
$("developer-tools").hidden=!developerMode;
$("developer-tools").appendChild($("debug").parentElement!);
dialog.insertAdjacentHTML(
  "beforeend",
  `<section id="reconstruction-controls" hidden><h3>Reconstruction zones</h3><label>Visual representation<select id="reconstruction-mode"><option value="architecture">Architectural · normal</option><option value="splat">Comparison · photographic candidate</option><option value="preview">Experimental Photorealistic Preview</option><option value="photorealistic">Photorealistic · validated coverage</option><option value="hybrid" hidden>Validated hybrid</option><option value="mesh" hidden>Legacy captured mesh · comparison</option></select></label><button id="visit-passage">Visit Hamlin–Washburn passage ↗</button><label class="check">Hold camera for comparison<input id="hold-comparison" type="checkbox"/></label><p id="representation-help" class="settings-help">Photorealistic uses validated coverage only. Comparison permits experimental captures. Physics stays unchanged; unaligned representations never blend.</p></section>`,
);
$("developer-tools").appendChild($("reconstruction-controls"));
dialog.insertAdjacentHTML('afterbegin',`<label>Photographic preview variant<select id="preview-variant"><option value="auto">Recommended · Local Brush</option><option value="brush-local-compact">Local Brush compact · experimental</option><option value="atlas-final-hybrid_conformed">Final hybrid · terrain-conformed (initial)</option><option value="atlas-final-hybrid">Final hybrid · true geometry (needs aligned terrain)</option></select></label>`);
$('reconstruction-controls').insertAdjacentHTML('beforeend',`<label>Zone candidate<select id="photo-candidate"></select></label><button id="photo-preload">Preload selected candidate</button><button id="photo-compare">Switch architectural / comparison</button><label class="check">Reconstruction bounds and viewing path<input id="photo-bounds" type="checkbox"/></label><label class="check">Alignment control points · green target / pink capture<input id="photo-points" type="checkbox"/></label><button id="anderson-view" type="button">Anderson photo viewpoint</button><label>Vertical FOV °<input id="vertical-fov" type="number" step="any" min="20" max="95" value="62"/></label><label>Eye height m<input id="eye-m" type="number" step=".01" min="1" max="2.1" value="1.62"/></label><output id="horizontal-fov"></output><label>Camera name<input id="camera-name" type="text" maxlength="80" value="Inspection view"/></label><button id="camera-save">Save current camera</button><label>Saved camera<select id="camera-saved"></select></label><button id="camera-restore">Restore saved camera</button><output id="photo-diagnostics"></output>`);

let noticeTimer: number;
function notify(message: string) {
  $("notice").textContent = message;
  $("notice").hidden = false;
  clearTimeout(noticeTimer);
  noticeTimer = window.setTimeout(() => ($("notice").hidden = true), 6000);
}
async function start() {
  if(publicSite){
    document.body.classList.add('public-campus');
    T.DefaultLoadingManager.setURLModifier(siteAsset);
    const context=canvas.getContext('webgl2',{antialias:true,powerPreference:'high-performance'});
    if(!context||!('showPopover' in HTMLElement.prototype)||!canvas.requestPointerLock||!window.isSecureContext){
      const app=$('app');
      app.innerHTML='<main class="unsupported"><h1>BOUNverse</h1><p>To explore this campus, use a desktop browser with a mouse and keyboard. Open the HTTPS site, enable hardware acceleration and update your browser for WebGL 2, pointer lock and popover support.</p><a href="https://github.com/erdemyilmz/BOUNverse">Project on GitHub</a></main>';
      return;
    }
    document.querySelector<HTMLAnchorElement>('.brand')!.href=import.meta.env.BASE_URL;
  }
  $('loading').showPopover();
  await R.init();
  $('loading').querySelector('small')!.textContent='Reading campus and terrain';
  const renderer = new T.WebGLRenderer({
    canvas,
    antialias: true,
    powerPreference: "high-performance",
  });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  renderer.setSize(innerWidth, innerHeight);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  const scene = new T.Scene();
  const characterVisual=new CharacterVisualBridge(scene);
  scene.background = new T.Color(0xb8d2dc);
  scene.fog = new T.FogExp2(0xb8d2dc, 0.0028);
  const camera = new T.PerspectiveCamera(
    62,
    innerWidth / innerHeight,
    0.1,
    1600,
  );
  camera.rotation.order = "YXZ";
  const lighting=new EnvironmentLighting(renderer,scene);
  if(rendering24)document.querySelector<HTMLOptionElement>('#visual-mode option[value="production-night"]')!.textContent='Production · moonlit night';
  if(!publicSite)for(const [value,label]of [['production-morning','Clear morning · experimental'],['production-sunset','Golden-hour sunset · experimental'],['production-bluehour','Bosphorus blue hour · experimental'],['production-bosphorus-night','Bosphorus night · experimental']])$<HTMLSelectElement>('visual-mode').add(new Option(label,value));
  const post=new EnvironmentPost(renderer,scene,camera);
  const campusAudio=new CampusAudio(dialog);
  dialog.insertAdjacentHTML('beforeend','<section><h3>Rendering effects</h3><label class="check">Compressed production assets<input id="compression" type="checkbox" checked/></label><label class="check">Screen-space contact occlusion<input id="contact-ao" type="checkbox"/></label><label class="check">Subtle foliage wind<input id="foliage-wind" type="checkbox" checked/></label><p class="settings-help">Contact occlusion defaults on for Balanced/High. Native reconstruction comparisons bypass it.</p></section>');
  const sun=lighting.sun;
  let currentQuality:Quality=publicSite?recommend((navigator as Navigator&{deviceMemory?:number}).deviceMemory??6,navigator.hardwareConcurrency||4,renderer.capabilities.maxTextureSize):'medium';
  if(publicSite){
    lighting.setQuality(currentQuality);
    const quality=$<HTMLSelectElement>('quality');
    quality.value=currentQuality;
    $('preview-variant').closest('label')!.hidden=true;
    $('visual-mode').innerHTML='<option value="production" selected>Production · daylight</option><option value="production-night">Production · evening</option><option value="production-baked">Production · baked indirect</option><option value="production-reference">Production · reference</option><option value="architectural">Architectural fallback</option>';
    const root=new URL('.',siteAsset('/campus/campus.json'));
    $('welcome').insertAdjacentHTML('beforeend',`<aside class="public-links">
     <div>Recommended graphics · <b>${quality.selectedOptions[0].text}</b> · Change in settings</div>
     <p>BOUNverse is an independent student project. It is not an official Boğaziçi University application.</p>
     <a target="_blank" rel="noopener" href="${root}ATTRIBUTION.txt">Credits</a>
     <a target="_blank" rel="noopener" href="${root}campus.json">Map data</a>
     <a target="_blank" rel="noopener" href="${root}../inventory.json">Assets</a>
     <a target="_blank" rel="noopener" href="${import.meta.env.BASE_URL}licenses.txt">Licences</a>
     <a target="_blank" rel="noopener" href="https://github.com/erdemyilmz/BOUNverse">GitHub ↗</a></aside>`);
    document.querySelector<HTMLAnchorElement>('#credits a:last-child')!.href=siteAsset('/campus/ATTRIBUTION.txt');
  }
  const physics = new R.World({ x: 0, y: -20, z: 0 });
  physics.timestep = 1 / 60;
  let campus: Campus = demo,
    isDemo = true,
    world: CampusWorld;
  try {
    campus = await fetchCampus();
    isDemo = false;
  } catch {
    /* Separate fixture is intentional when data is absent or invalid. */
  }
  const body = physics.createRigidBody(
    R.RigidBodyDesc.kinematicPositionBased(),
  );
  const collider = physics.createCollider(
    R.ColliderDesc.capsule(0.55, 0.3),
    body,
  );
  const controller = physics.createCharacterController(0.025);
  controller.enableAutostep(0.35, 0.2, true);
  controller.enableSnapToGround(0.3);
  controller.setMaxSlopeClimbAngle(Math.PI / 4);
  controller.setMinSlopeSlideAngle(Math.PI / 3);
  let velocityY = 0,
    grounded = false,
    yaw = 0,
    pitch = 0,
    accumulator = 0,
    speed = 4.5,
    sensitivity = 1,
    showFps = false,
    debug = false,
    started = false,
    jumpBuffer = 0;
  let comparisonHeld = false;
  let pendingAnderson=developerMode&&new URLSearchParams(location.search).get('view')==='anderson';
  let eyeHeight=1.62;
  const lens=$<HTMLInputElement>('vertical-fov'),eye=$<HTMLInputElement>('eye-m');
  function calibrate(){
    if(!developerMode)return;
    if(!lens.value||!eye.value||!lens.checkValidity()||!eye.checkValidity())return;
    camera.fov=lens.valueAsNumber;eyeHeight=eye.valueAsNumber;camera.updateProjectionMatrix();
    $('horizontal-fov').textContent='Horizontal '+(2*Math.atan(camera.aspect*Math.tan(camera.fov*Math.PI/360))*180/Math.PI).toFixed(1)+'°';
  }
  lens.onchange=eye.onchange=calibrate;
  if(developerMode)window.addEventListener('resize',()=>requestAnimationFrame(()=>{
    $('horizontal-fov').textContent='Horizontal '+T.MathUtils.radToDeg(2*Math.atan(camera.aspect*Math.tan(T.MathUtils.degToRad(camera.fov/2)))).toFixed(1)+'°';
  }));
  calibrate();
  let fly=false;
  const walkingAnchor={position:new T.Vector3(),yaw:0,pitch:0};
  const wireframe=new WireframeInspection();
  const frameTimes: number[] = [];
  const keys = new Set<string>(),
    horizontal = new T.Vector3(),
    current = new T.Vector3(),
    previous = new T.Vector3();
  function respawn() {
    fly=false;$<HTMLInputElement>('developer-fly').checked=false;
    comparisonHeld = false;
    $<HTMLInputElement>("hold-comparison").checked = false;
    body.setTranslation(
      { x: campus.spawn.x, y: campus.spawn.y + 0.9, z: campus.spawn.z },
      true,
    );
    body.setNextKinematicTranslation(body.translation());
    velocityY = 0;
    jumpBuffer = 0;
    yaw = 0;
    pitch = 0;
    horizontal.set(0, 0, 0);
    grounded = false;
    current.copy(body.translation());
    previous.copy(current);
    camera.position.copy(current).add(new T.Vector3(0, 0.72, 0));
  }
  function install(data: Campus, synthetic: boolean) {
    world?.dispose();
    campus = data;
    isDemo = synthetic;
    world = new CampusWorld(
      campus,
      scene,
      physics,
      notify,
      synthetic,
      renderer,
    );
    world.setQuality(currentQuality);
    if($<HTMLSelectElement>('visual-mode').value==='nextgen'||$<HTMLSelectElement>('visual-mode').value.startsWith('production'))applyVisual($<HTMLSelectElement>('visual-mode').value);
    post.setQuality(currentQuality);
    $<HTMLInputElement>('contact-ao').checked=post.enabled;world.vegetation.setWind($<HTMLInputElement>('foliage-wind').checked);world.production?.setWind($<HTMLInputElement>('foliage-wind').checked);world.nextgen?.vegetation.setWind($<HTMLInputElement>('foliage-wind').checked);
    $<HTMLSelectElement>('reconstruction-mode').value=world.native?.mode??'architecture';
    $("reconstruction-controls").hidden = !world.native?.available;
    $("reconstruction-panel").hidden = !world.native?.available;
    $("reconstruction-panel").hidden = !developerMode||!world.native?.available;
    const destinations=$<HTMLSelectElement>('developer-building');destinations.replaceChildren(...campus.buildings.filter(b=>b.name).sort((a,b)=>a.name.localeCompare(b.name)).map(b=>new Option(`${b.name} · ${b.id}`,b.id)));
    refreshCandidates();
    $('visual-mode').hidden=$('explore-preview').hidden=!world.native?.previewCandidate();
    respawn();
    $("source").textContent = isDemo
      ? "SYNTHETIC CAMPUS"
      : "CAMPUS DATA CONNECTED";
    $("demo-note").hidden = !isDemo;
    $("credits").hidden = true;
    if (!synthetic) {
      siteFetch("/campus/ATTRIBUTION.txt", {
        cache: "no-store",
        signal: AbortSignal.timeout(8000),
      })
        .then(async (response) => {
          if (!response.ok) return;
          const text = await response.text();
          if (
            campus !== data ||
            isDemo ||
            !text.trim() ||
            text.trim().startsWith("<")
          )
            return;
          $("osm-credit").hidden = !text.includes("OpenStreetMap");
          $("credits").hidden = false;
        })
        .catch(() => {
          /* Attribution is an optional companion file. */
        });
    }
    $("intro").innerHTML = isDemo
      ? "Explore a synthetic campus built for BOUNverse.<br>Walk the paths. Find your own way."
      : "Explore the connected campus environment.<br>Walk the paths. Find your own way.";
  }
  install(campus, isDemo);
  if(publicSite){
    $('visual-mode').hidden=false;
    $('welcome').querySelector('.eyebrow')!.textContent=isDemo?'OFFLINE DEMONSTRATION':'İSTANBUL  /  SOUTH CAMPUS';
    if(!isDemo){
      $('welcome').querySelector('h1')!.innerHTML='Explore Boğaziçi';
      $('intro').textContent='Walk the paths of Güney Kampüs.';
      $('credits').hidden=$('osm-credit').hidden=false;
    }else{
      $('intro').innerHTML='Campus data was unavailable. Explore a synthetic demo or <a href="">retry loading the campus</a>.';
    }
  }
  const collisionDebug=new CollisionDebug(scene,physics,()=>world);
  const playerContacts:PlayerContact[]=[];
  function placePlayer(p:T.Vector3){comparisonHeld=false;horizontal.set(0,0,0);velocityY=0;jumpBuffer=0;accumulator=0;body.setTranslation(p,true);body.setNextKinematicTranslation(p);current.copy(p);previous.copy(p);grounded=false;}
  function setFly(value:boolean){if(!developerMode)return false;if(value&&!fly){walkingAnchor.position.copy(current);walkingAnchor.yaw=yaw;walkingAnchor.pitch=pitch;}if(!value&&fly){placePlayer(walkingAnchor.position);yaw=walkingAnchor.yaw;pitch=walkingAnchor.pitch;}fly=value;$<HTMLInputElement>('developer-fly').checked=value;return value;}
  function teleportBuilding(id:string){if(!developerMode)return false;const p=buildingDestination(campus,id,(x,z)=>world.infrastructure.supportHeight(x,z),(x,z)=>world.infrastructure.allows(x,z));if(!p){notify('No verified exterior destination is available for this building.');return false;}if(fly)setFly(false);placePlayer(new T.Vector3(p[0],p[1]+.9,p[2]));notify('Moved to the building’s mapped exterior pedestrian path.');return true;}
  $<HTMLInputElement>('developer-collisions').onchange=e=>collisionDebug.set((e.target as HTMLInputElement).checked);
  $<HTMLInputElement>('developer-wireframe').onchange=e=>wireframe.set((e.target as HTMLInputElement).checked,world.group);
  $<HTMLInputElement>('developer-fly').onchange=e=>setFly((e.target as HTMLInputElement).checked);
  function configureWind(settings:Partial<import('./environment-wind').WindSettings>){if(!developerMode)return false;if(settings.enabled!==undefined){world.vegetation.setWind(settings.enabled);world.nextgen?.vegetation.setWind(settings.enabled);}world.production?.wind.configure(settings);const s=world.production?.wind.snapshot();if(s){$<HTMLInputElement>('foliage-wind').checked=s.enabled;for(const [id,value]of [['direction',s.direction],['strength',s.strength],['gusts',s.gusts]] as const)$<HTMLInputElement>('wind-'+id).value=String(value);}return true;}
  for(const id of ['direction','strength','gusts'])$<HTMLInputElement>('wind-'+id).oninput=e=>configureWind({[id]:Number((e.target as HTMLInputElement).value),enabled:true});
  $('wind-calm').onclick=()=>configureWind({enabled:false});$('wind-breeze').onclick=()=>configureWind({enabled:true,strength:.65,gusts:.65});$('wind-strong').onclick=()=>configureWind({enabled:true,strength:1.2,gusts:1.4});
  $('developer-teleport').onclick=()=>teleportBuilding($<HTMLSelectElement>('developer-building').value);
  function holdComparison(held: boolean) {
    comparisonHeld = held;
    previous.copy(current);
    accumulator = 0;
    $<HTMLInputElement>("hold-comparison").checked = held;
  }
  function visitPassage() {
    if (!world.native?.available) return;
    respawn();
    const [x, y, z] = registration.debugView.feet;
    body.setTranslation({ x, y: y + 0.9, z }, true);
    body.setNextKinematicTranslation(body.translation());
    current.copy(body.translation());
    previous.copy(current);
    yaw = registration.debugView.yaw;
    pitch = registration.debugView.pitch;
    notify(
      "Hamlin–Washburn passage. Switch the visual representation in settings.",
    );
  }
  $("visit-passage").onclick = () => {
    visitPassage();
    dialog.close();
    welcome.hidden = false;
  };
  $<HTMLSelectElement>("reconstruction-mode").onchange = (e) =>
    setPhotoMode((e.target as HTMLSelectElement).value);
  $<HTMLInputElement>("hold-comparison").onchange = (e) =>
    holdComparison((e.target as HTMLInputElement).checked);
  type SavedCamera={name:string;position:number[];rotation:number[];fov:number};
  const cameraStorage='bounverse.cameras.v1';let savedCameras:SavedCamera[]=[];
  const validCamera=(p:SavedCamera)=>p&&typeof p.name==='string'&&p.name.length<=80&&Array.isArray(p.position)&&p.position.length===3&&p.position.every(Number.isFinite)&&Array.isArray(p.rotation)&&p.rotation.length===3&&p.rotation.every(Number.isFinite)&&Number.isFinite(p.fov)&&p.fov>=30&&p.fov<=100;
  try{const stored=JSON.parse(localStorage.getItem(cameraStorage)??'[]');if(Array.isArray(stored))savedCameras=stored.filter(validCamera).slice(0,100);}catch{/* Optional developer preferences. */}
  const refreshCameras=()=>{$<HTMLSelectElement>('camera-saved').replaceChildren(...savedCameras.map(p=>new Option(p.name,p.name)));};refreshCameras();
  function saveCamera(name:string){if(!developerMode||!name.trim())return false;name=name.trim().slice(0,80);const p={name,position:camera.position.toArray(),rotation:[pitch,yaw,0],fov:camera.fov};savedCameras=savedCameras.filter(p=>p.name!==name).concat(p).slice(-100);try{localStorage.setItem(cameraStorage,JSON.stringify(savedCameras));}catch{notify('Camera saved for this session; browser storage unavailable.');}refreshCameras();return true;}
  function restoreCamera(name:string){if(!developerMode)return false;const p=savedCameras.find(p=>p.name===name);if(!p)return false;if(fly)setFly(false);placePlayer(new T.Vector3(p.position[0],p.position[1]-eyeHeight+.9,p.position[2]));yaw=p.rotation[1];pitch=p.rotation[0];lens.value=String(p.fov);camera.fov=p.fov;camera.updateProjectionMatrix();holdComparison(true);return true;}
  function applyPhoto(mode:string){lighting.setAtmosphere(undefined);lighting.evening.set(false);world.setProduction(false);lighting.setProduction('off');world.setNextGen(false);lighting.setNextGen(false);camera.far=1600;camera.updateProjectionMatrix();if(mode==='architectural'||mode==='photorealistic'||mode==='comparison'||mode==='preview')world.native?.setViewMode(mode);else if(['architecture','splat','mesh','hybrid'].includes(mode))world.native?.setMode(mode as RepresentationMode);$<HTMLSelectElement>('reconstruction-mode').value=['photorealistic','preview'].includes(world.native?.viewMode??'')?world.native!.viewMode:world.native?.mode??'architecture';}
  function refreshCandidates(){const zones=world.native?.snapshot().zones??[];$<HTMLSelectElement>('photo-candidate').replaceChildren(...zones.map(c=>new Option(`${c.zoneId} · ${c.label}${c.validated?' · validated':' · experimental'}`,JSON.stringify([c.zoneId,c.id]))));const previews=world.native?.entries.filter(e=>e.candidate.experimentalPreview?.enabled&&!e.candidate.surfacePatches)??[];for(const id of ['preview-variant','comparison-candidate']){const select=$<HTMLSelectElement>(id),previous=select.value;select.replaceChildren(...(id==='preview-variant'?[new Option('Recommended photographic candidate','auto')]:[]),...previews.map(e=>new Option(e.candidate.label,e.candidate.id)));select.value=Array.from(select.options).some(o=>o.value===previous)?previous:id==='preview-variant'?'auto':world.native?.recommendedPreviewId()??'';}}
  refreshCandidates();
  $<HTMLSelectElement>('photo-candidate').onchange=e=>{const [zone,id]=JSON.parse((e.target as HTMLSelectElement).value);world.native?.selectCandidate(zone,id);};
  $('photo-preload').onclick=async()=>{const value=$<HTMLSelectElement>('photo-candidate').value;if(!value)return;const [zone,id]=JSON.parse(value);await world.native?.preload(zone,id);notify('Candidate preload finished; see diagnostics for readiness.');};
  $('photo-compare').onclick=()=>setPhotoMode(world.native?.viewMode==='architectural'?'comparison':'architectural');
  const inspectZones=()=>world.native?.setInspection($<HTMLInputElement>('photo-bounds').checked,$<HTMLInputElement>('photo-points').checked);
  $<HTMLInputElement>('photo-bounds').onchange=inspectZones;$<HTMLInputElement>('photo-points').onchange=inspectZones;
  function andersonView(){
    if(!developerMode||isDemo)return;
    if(fly)setFly(false);
    eye.value='1.62';lens.value='41.415323';calibrate();
    placePlayer(new T.Vector3(135.470475,-12.45-.72,60.569167));
    yaw=T.MathUtils.degToRad(81.369141);pitch=T.MathUtils.degToRad(3.93859);
    holdComparison(true);
  }
  $('anderson-view').onclick=andersonView;
  $('camera-save').onclick=()=>saveCamera($<HTMLInputElement>('camera-name').value);
  $('camera-restore').onclick=()=>restoreCamera($<HTMLSelectElement>('camera-saved').value);
  function setPreview(enabled:boolean){if(enabled){const e=world.native?.entries.find(e=>e.candidate.id===($<HTMLSelectElement>('preview-variant').value==='auto'?world.native?.recommendedPreviewId():$<HTMLSelectElement>('preview-variant').value));if(!e)return false;world.native?.selectCandidate(e.zone.id,e.candidate.id);}applyPhoto(enabled?'preview':'architectural');$<HTMLSelectElement>('visual-mode').value=enabled?'preview':'architectural';$('comparison-candidate').hidden=true;$('preview-visit').hidden=!enabled;return true;}
  async function visitPhotographicWalk(){
    const comparisonMode=world.native?.viewMode==='comparison';
    if(!comparisonMode&&!world.native?.previewCandidate())return false;
    const preparing=setVisualMode(comparisonMode?'comparison':'preview');
    // This is an explicit visit action, never a side effect of changing representation.
    notify('Preparing experimental photographic walk. Existing physics remains active.');
    const start=performance.now();while(!world.infrastructure.active&&performance.now()-start<15000)await new Promise(r=>setTimeout(r,100));
    const e=world.native?.previewCandidate();if(!e)return false;
    const p=[...e.candidate.region.validViews.path].sort((a,b)=>Math.abs(a[0]-133)-Math.abs(b[0]-133)).find(p=>world.infrastructure.allows(p[0],p[2])&&world.sampleWalkableHeight(p[0],p[2])!==undefined);
    if(!p){notify('Mapped walking surface not ready; architectural fallback retained.');return false;}
    if(fly)setFly(false);placePlayer(new T.Vector3(p[0],world.sampleWalkableHeight(p[0],p[2])!+.9,p[2]));const h=e.candidate.experimentalPreview!.observedHeadings.reduce((a,b)=>Math.hypot(a.x-p[0],a.z-p[2])<Math.hypot(b.x-p[0],b.z-p[2])?a:b);yaw=-h.yaw_deg*Math.PI/180;pitch=0;camera.position.copy(current).add(new T.Vector3(0,.72,0));
    lock();void world.native?.preload();return preparing;
  }
  function paramsForHorizon(){return !new URLSearchParams(location.search).has('legacyHorizon');}
  function applyVisual(mode:string){

    const preset=mode==='production-morning'?'morning':mode==='production-sunset'?'sunset':mode==='production-bluehour'?'bluehour':(mode==='production-bosphorus-night'||rendering24&&mode==='production-night')?'night':undefined;lighting.setAtmosphere(!publicSite?preset:undefined);lighting.evening.set(!rendering24&&(mode==='production-night'||mode==='production-bosphorus-night'||mode==='production-bluehour')&&!isDemo);if(mode.startsWith('production')){if(isDemo){$<HTMLSelectElement>('visual-mode').value=mode;return;}world.setNextGen(false);world.native?.setViewMode('architectural');world.setProduction(true);world.production?.setCalibrated(mode!=='production-reference');world.production?.lightmaps.setEnabled(mode==='production-baked');if(mode==='production-baked')void world.production?.refreshLightmaps().catch(console.warn);lighting.setNextGen(false);lighting.setProduction(mode==='production-reference'?'reference':'daylight');camera.far=paramsForHorizon()?18000:8000;camera.updateProjectionMatrix();$<HTMLSelectElement>('visual-mode').value=mode;$('comparison-candidate').hidden=true;$('preview-visit').hidden=true;return;}world.setProduction(false);lighting.setProduction('off');if(mode==='nextgen'){world.native?.setViewMode('architectural');world.setNextGen(true);lighting.setNextGen(true);camera.far=8000;camera.updateProjectionMatrix();$<HTMLSelectElement>('visual-mode').value='nextgen';$('comparison-candidate').hidden=true;$('preview-visit').hidden=true;return;}if(mode==='comparison'){const id=$<HTMLSelectElement>('comparison-candidate').value;const e=world.native?.entries.find(e=>e.candidate.id===id);if(e)world.native?.selectCandidate(e.zone.id,id);applyPhoto('comparison');$<HTMLSelectElement>('visual-mode').value='comparison';$('comparison-candidate').hidden=false;$('preview-visit').hidden=false;}else setPreview(mode==='preview');}
  $<HTMLSelectElement>('visual-mode').onchange=e=>setVisualMode((e.target as HTMLSelectElement).value);
  $<HTMLSelectElement>('comparison-candidate').onchange=()=>setVisualMode('comparison');
  $('preview-visit').onclick=()=>void visitPhotographicWalk();
  $('explore-preview').onclick=()=>void visitPhotographicWalk();
  $<HTMLSelectElement>('preview-variant').onchange=()=>{if(world.native?.viewMode==='preview')void setVisualMode('preview');};
  if(new URLSearchParams(location.search).has('preview')){$('explore').textContent='Start photographic walk · experimental ↗';}
  // Poll without touching the pipeline-owned directory. Validate fully before replacing the scene.
  let polling = false,
    lastData = isDemo ? "" : JSON.stringify(campus,(key,value)=>key==='photographicRegistry'?undefined:value);
  if(!publicSite)window.setInterval(async () => {
    if (polling) return;
    polling = true;
    try {
      const incoming = await fetchCampus(),
        signature = JSON.stringify(incoming,(key,value)=>key==='photographicRegistry'?undefined:value);
      if (signature !== lastData) {
        lastData = signature;
        if(!isDemo&&started){notify('New campus geometry is published. Reload when ready; this walking session stays unchanged.');}
        else{install(incoming,false);notify('Campus data connected.');}
      }
    } catch {
      /* Keep the last working world on bad or partial writes. */
    } finally {
      polling = false;
    }
  }, 15000);
  function locked() {
    return document.pointerLockElement === canvas;
  }
  function lock() {
    campusAudio.start();
    dialog.close();
    canvas
      .requestPointerLock()
      ?.catch(() => notify("Click Start exploring to capture the mouse."));
  }
  $("explore").onclick = ()=>{if(new URLSearchParams(location.search).has('preview'))void visitPhotographicWalk();else lock();};
  $("resume").onclick = lock;
  canvas.onclick = () => {
    if (started && !locked() && !dialog.open) lock();
  };
  document.addEventListener("pointerlockchange", () => {
    const active = locked();
    keys.clear();
    horizontal.set(0, 0, 0);
    welcome.hidden = active || dialog.open;
    $("crosshair").hidden = !active;
    if (active) started = true;
  });
  document.addEventListener("pointerlockerror", () =>
    notify("Mouse capture unavailable. Try clicking Start exploring again."),
  );
  document.addEventListener("mousemove", (e) => {
    if (locked() && !comparisonHeld && !transition.busy) {
      yaw -= e.movementX * 0.002 * sensitivity;
      pitch = T.MathUtils.clamp(
        pitch - e.movementY * 0.002 * sensitivity,
        -1.5,
        1.5,
      );
    }
  });
  document.addEventListener("keydown", (e) => {
    if(transition.busy){if(e.code==="Escape")transition.cancel();return;}
    if ((e.target as HTMLElement).matches("input,select")) return;
    if (
      ["Space", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(
        e.code,
      ) &&
      locked()
    )
      e.preventDefault();
    if (!locked()) return;
    if (
      comparisonHeld &&
      [
        "KeyW",
        "KeyA",
        "KeyS",
        "KeyD",
        "ArrowUp",
        "ArrowDown",
        "ArrowLeft",
        "ArrowRight",
        "Space",
      ].includes(e.code)
    )
      holdComparison(false);
    keys.add(e.code);
    if (e.code === "Space" && !e.repeat) jumpBuffer = 0.15;
    if(!publicSite&&e.code==='KeyP'&&!e.repeat)void setVisualMode(world.native?.viewMode==='preview'?'architectural':'preview');
    if (e.code === "KeyR") respawn();
    if(developerMode&&e.code==='F8'&&!e.repeat){collisionDebug.set(!collisionDebug.enabled);$<HTMLInputElement>('developer-collisions').checked=collisionDebug.enabled;}
    if (e.code === "KeyF" && !e.repeat) {
      showFps = !showFps;
      $<HTMLInputElement>("show-fps").checked = showFps;
    }
  });
  document.addEventListener("keyup", (e) => keys.delete(e.code));
  window.addEventListener("blur", () => keys.clear());
  document.addEventListener("visibilitychange", () => {
    keys.clear();
    accumulator = 0;
  });
  $("settings-open").onclick = () => {
    if (locked()) document.exitPointerLock();
    dialog.showModal();
    welcome.hidden = true;
  };
  function closeSettings() {
    dialog.close();
    welcome.hidden = locked();
  }
  $("settings-close").onclick = closeSettings;
  dialog.addEventListener("cancel", () => {
    welcome.hidden = false;
  });
  $("reset").onclick = () => {
    respawn();
    notify("Returned to the campus entrance.");
  };
  $<HTMLInputElement>("speed").oninput = (e) => {
    speed = Number((e.target as HTMLInputElement).value);
    $("speed-label").textContent = `${speed.toFixed(1)} m/s`;
  };
  $<HTMLInputElement>("sensitivity").oninput = (e) =>
    (sensitivity = Number((e.target as HTMLInputElement).value));
  $<HTMLInputElement>("show-fps").onchange = (e) =>
    (showFps = (e.target as HTMLInputElement).checked);
  $<HTMLInputElement>("debug").onchange = (e) =>
    (debug = (e.target as HTMLInputElement).checked);
  $<HTMLSelectElement>("quality").onchange=e=>void transition.request({quality:(e.target as HTMLSelectElement).value as Quality});
  $<HTMLInputElement>('compression').onchange=e=>void transition.request({compressed:(e.target as HTMLInputElement).checked});
  function applyQuality(value:Quality){
    currentQuality=value;
    lighting.setQuality(currentQuality);
    world.setQuality(currentQuality);
    post.setQuality(currentQuality);$<HTMLInputElement>('contact-ao').checked=post.enabled;
  };
  $<HTMLInputElement>('contact-ao').onchange=e=>{const input=e.target as HTMLInputElement;input.dataset.custom='1';post.enabled=input.checked;};
  $<HTMLInputElement>('foliage-wind').onchange=e=>{const value=(e.target as HTMLInputElement).checked;world.vegetation.setWind(value);world.nextgen?.vegetation.setWind(value);world.production?.setWind(value);};
  window.addEventListener("resize", () => {
    camera.aspect = innerWidth / innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(innerWidth, innerHeight);
  });
  const minimap = $<HTMLCanvasElement>("minimap"),
    ctx = minimap.getContext("2d")!;
  const minimapDiagnostics={draws:0,lastDrawMs:0,width:0,height:0,paths:0,buildings:0};
  function map() {
    const rect=minimap.getBoundingClientRect(),ratio=Math.min(devicePixelRatio,2);
    if(rect.width<1||rect.height<1)return;
    const desiredW=Math.round(rect.width*ratio),desiredH=Math.round(rect.height*ratio);
    if(minimap.width!==desiredW||minimap.height!==desiredH){minimap.width=desiredW;minimap.height=desiredH;}
    const w = minimap.width,
      h = minimap.height,
      scale = 0.72*Math.min(devicePixelRatio,2);
    const mx = (x: number) => w / 2 + (x - current.x) * scale,
      mz = (z: number) => h / 2 + (z - current.z) * scale;
    ctx.fillStyle = "#e5e5d7";
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = "#d0d3c1";
    ctx.lineWidth = 1;
    for (let x = -300; x < 300; x += 25) {
      ctx.beginPath();
      ctx.moveTo(mx(x), 0);
      ctx.lineTo(mx(x), h);
      ctx.stroke();
    }
    for (let z = -300; z < 300; z += 25) {
      ctx.beginPath();
      ctx.moveTo(0, mz(z));
      ctx.lineTo(w, mz(z));
      ctx.stroke();
    }
    campus.paths.forEach((p) => {
      ctx.beginPath();
      p.points.forEach((v, i) =>
        i ? ctx.lineTo(mx(v[0]), mz(v[2])) : ctx.moveTo(mx(v[0]), mz(v[2])),
      );
      ctx.strokeStyle = "#fcfaf1";
      ctx.lineWidth = p.width * scale;
      ctx.stroke();
    });
    (campus.areas??[]).filter(a=>a.enabled!==false).forEach(a=>{ctx.beginPath();a.polygon.forEach((p,i)=>i?ctx.lineTo(mx(p[0]),mz(p[1])):ctx.moveTo(mx(p[0]),mz(p[1])));ctx.closePath();ctx.fillStyle=a.kind==='court'?'#74968a':'#b4ada0';ctx.fill();});
    campus.buildings.forEach((b) => {
      ctx.beginPath();
      b.footprint.forEach(([x, z], i) =>
        i ? ctx.lineTo(mx(x), mz(z)) : ctx.moveTo(mx(x), mz(z)),
      );
      ctx.closePath();
      ctx.fillStyle = "#a8ad9f";
      ctx.fill();
      ctx.strokeStyle = "#949d8b";
      ctx.lineWidth = 1;
      ctx.stroke();
    });
    ctx.fillStyle = "#93a284";
    campus.vegetation.forEach((v) => {
      ctx.beginPath();
      ctx.arc(mx(v.position[0]), mz(v.position[2]), 2, 0, Math.PI * 2);
      ctx.fill();
    });
    ctx.save();
    ctx.translate(w / 2, h / 2);
    ctx.rotate(-yaw);
    ctx.fillStyle = "#143d43";
    ctx.strokeStyle = "#fff";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(0, -9);
    ctx.lineTo(6, 6);
    ctx.lineTo(0, 3);
    ctx.lineTo(-6, 6);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.restore();
    Object.assign(minimapDiagnostics,{draws:minimapDiagnostics.draws+1,lastDrawMs:performance.now(),width:w,height:h,paths:campus.paths.length,buildings:campus.buildings.length});
    const nearest = campus.landmarks.reduce<{ name: string; distance: number }>(
      (best, l) => {
        const d = Math.hypot(
          l.position[0] - current.x,
          l.position[2] - current.z,
        );
        return d < best.distance ? { name: l.name, distance: d } : best;
      },
      { name: "Campus grounds", distance: 70 },
    );
    $("location").textContent = nearest.name;
  }
  let last = performance.now(),
    elapsed = 0,
    frames = 0,
    uiTimer = 0;
  function frame(now: number) {
    requestAnimationFrame(frame);
    const realDt = (now - last) / 1000;
    const dt = Math.min(realDt, 0.1);
    frameTimes.push(realDt * 1000);
    if (frameTimes.length > 300) frameTimes.shift();
    last = now;
    accumulator += dt;
    while (accumulator >= 1 / 60) {
      previous.copy(current);
      if (!world.ready) {
        accumulator -= 1 / 60;
        continue;
      }
      if (comparisonHeld || (transition.busy&&!transition.startup)) {
        accumulator -= 1 / 60;
        continue;
      }
      const active = locked() && !document.hidden;
      if(fly){const direction=new T.Vector3(Number(keys.has('KeyD'))-Number(keys.has('KeyA')),0,Number(keys.has('KeyS'))-Number(keys.has('KeyW')));direction.applyEuler(new T.Euler(pitch,yaw,0,'YXZ'));direction.y+=Number(keys.has('Space'))-Number(keys.has('KeyC'));if(direction.lengthSq())direction.normalize();direction.multiplyScalar(active?(keys.has('ShiftLeft')?24:12)/60:0);const p=body.translation();body.setNextKinematicTranslation({x:p.x+direction.x,y:p.y+direction.y,z:p.z+direction.z});physics.step();current.copy(body.translation());grounded=false;velocityY=0;collisionDebug.setContacts([]);accumulator-=1/60;continue;}
      const forward =
          Number(keys.has("KeyW") || keys.has("ArrowUp")) -
          Number(keys.has("KeyS") || keys.has("ArrowDown")),
        side =
          Number(keys.has("KeyD") || keys.has("ArrowRight")) -
          Number(keys.has("KeyA") || keys.has("ArrowLeft"));
      const wish = new T.Vector3(side, 0, -forward);
      if (wish.lengthSq()) wish.normalize();
      wish
        .applyAxisAngle(T.Object3D.DEFAULT_UP, yaw)
        .multiplyScalar(
          active
            ? speed *
                (keys.has("ShiftLeft") || keys.has("ShiftRight") ? 1.8 : 1)
            : 0,
        );
      horizontal.lerp(wish, 1 - Math.exp(-14 / 60));
      if (active && jumpBuffer > 0 && grounded) {
        velocityY = 7;
        grounded = false;
        jumpBuffer = 0;
      }
      jumpBuffer = Math.max(0, jumpBuffer - 1 / 60);
      velocityY = Math.max(velocityY - 20 / 60, -45);
      controller.computeColliderMovement(collider, {
        x: horizontal.x / 60,
        y: velocityY / 60,
        z: horizontal.z / 60,
      });
      const move = world.guardMovement(body.translation(),controller.computedMovement()),
        p = body.translation();
      body.setNextKinematicTranslation({
        x: p.x + move.x,
        y: p.y + move.y,
        z: p.z + move.z,
      });
      playerContacts.length=0;
      for(let i=0;i<controller.numComputedCollisions();i++){const c=controller.computedCollision(i);if(c)playerContacts.push({point:{...c.witness1},normal:{...c.normal1},collider:c.collider?.handle??-1});}
      collisionDebug.setContacts(playerContacts);
      grounded = controller.computedGrounded();
      if (grounded && velocityY < 0) velocityY = 0;
      physics.step();
      current.copy(body.translation());
      if (current.y < world.respawnBelow||!world.infrastructure.allows(current.x,current.z)) respawn();
      accumulator -= 1 / 60;
    }
    camera.position.copy(previous).lerp(current, accumulator * 60);
    camera.position.y += eyeHeight-.9;
    camera.rotation.set(pitch, yaw, 0);
    if(pendingAnderson&&world.infrastructure.active&&grounded){
      pendingAnderson=false;andersonView();
    }
    characterVisual.update(dt,{feet:[current.x,current.y-.9,current.z],velocity:[horizontal.x,velocityY,horizontal.z],heading:yaw,grounded,flying:fly});
    lighting.update(camera);
    if(world.production){
      world.production.evening.value=lighting.nightAmount;world.production.setAtmosphericAir(lighting.direction,(scene.fog as T.FogExp2).color,lighting.nightAmount);
      world.production.stoneDay.value=Number($<HTMLSelectElement>('visual-mode').value==='production');
    }
    world.vegetation.sunDirection.value.copy(lighting.direction);
    world.native?.setViewCamera(camera);
    world.nextgen?.setCamera(camera);world.production?.setCamera(camera);
    world.update(current, dt);
    campusAudio.update(world,camera.position.x,camera.position.z,yaw,grounded&&!fly&&!comparisonHeld,dt);
    wireframe.update(world.group);
    collisionDebug.update(current,dt);
    // A covered Production scene still streams and prepares textures every frame.
    // Draw once in the warm callback, then resume as the cover fades.
    if(publicSite&&world.production?.enabled&&transition.busy&&!$('loading').classList.contains('clear')){
      camera.updateMatrixWorld();
      return;
    }
    if(world.native?.renderPreview(renderer,camera)){post.active=false;const stats=world.native.snapshot().preview.compositor!;post.sceneCalls=stats.calls;post.sceneTriangles=stats.triangles;}else post.render(!!world.production?.enabled||!!world.native&&(world.native.visuallyActive||world.native.mode==='mesh'),[world.vegetation.group,...(world.nextgen?[world.nextgen.vegetation.group]:[]),collisionDebug.group]);
    elapsed += realDt;
    frames++;
    uiTimer += dt;
    if (uiTimer > 0.15) {
      const reconstruction = world.reconstructionState();
      $("reconstruction-status").textContent = reconstruction.available
        ? `${reconstruction.splatVisible ? "GAUSSIAN SPLAT" : reconstruction.damagedMeshVisible ? "TEXTURED MESH" : reconstruction.representation?.architectureReady ? "ARCHITECTURAL MODELS" : "CLEAN BUILDING GEOMETRY"} · ${reconstruction.mode==='architecture' ? 'READY' : reconstruction.state === "loading" ? "LOADING SPZ" : reconstruction.state === "error" ? "SPZ FAILED · CLEAN FALLBACK" : reconstruction.state === "ready" ? `${reconstruction.splats?.toLocaleString()} SPLATS` : "READY"}${comparisonHeld ? " · CAMERA HELD" : ""}`
        : "";
      if(world.production?.enabled){const p=world.production.snapshot();$('source').textContent=p.error?'PRODUCTION UNAVAILABLE · ARCHITECTURE':p.buildings.some(b=>b.error)||p.ground.error?'PRODUCTION · ARCHITECTURAL FALLBACK':p.lightmaps.state==='error'?'INDIRECT BAKE UNAVAILABLE · DAYLIGHT':$<HTMLSelectElement>('visual-mode').value==='production-morning'?'PRODUCTION · CLEAR MORNING · EXPERIMENTAL':$<HTMLSelectElement>('visual-mode').value==='production-sunset'?'PRODUCTION · SUNSET · EXPERIMENTAL':$<HTMLSelectElement>('visual-mode').value==='production-bluehour'?'PRODUCTION · BLUE HOUR · EXPERIMENTAL':lighting.evening.active.value?'PRODUCTION · EVENING':p.lightmaps.applied>0?'PRODUCTION · BAKED INDIRECT':$<HTMLSelectElement>('visual-mode').value==='production-baked'?'PRODUCTION · INDIRECT BAKE NOT PUBLISHED':p.ground.ready?'PRODUCTION · PHOTO-TEXTURED MESHES':'PRODUCTION LOADING · WALKING ACTIVE';}else if(world.nextgen?.enabled){$('source').textContent='NEXTGEN MESH WORLD · EXPERIMENTAL';}else if(world.native?.viewMode==='preview'){const s=world.native.snapshot();$('source').textContent=s.surfaceRendering.enabled&&s.surfaceRendering.activeIds.length?'LOCALIZED PHOTO SURFACES · EXPERIMENTAL':s.surfaceRendering.enabled&&s.surfaceRendering.loadingIds.length?'LOADING PHOTO SURFACES · WALKING ACTIVE':s.splatVisible?(s.preview.headingDifferenceDeg!==undefined&&s.preview.headingDifferenceDeg>60?'EXPERIMENTAL PHOTO · OBLIQUE / REVERSE':'EXPERIMENTAL PHOTO PREVIEW'):s.preview.groundGap!==undefined&&Math.abs(s.preview.groundGap)>1.75?'PREVIEW · GROUND MISMATCH · ARCHITECTURE':s.zones.find(z=>z.id===s.preview.candidateId)?.state==='loading'?'PREVIEW · LOADING · ARCHITECTURE':s.preview.direction&&!s.preview.direction.eligible?'PREVIEW · UNSUPPORTED DIRECTION · ARCHITECTURE':'PREVIEW · ARCHITECTURAL FALLBACK';}else $('source').textContent=isDemo?'SYNTHETIC CAMPUS':'CAMPUS DATA CONNECTED';
      map();
      const diagnostic=world.native?.snapshot();const sortedFrames=[...frameTimes].sort((a,b)=>a-b);$('photo-diagnostics').textContent=`${diagnostic?.viewMode??'architectural'} · ${diagnostic?.zones.filter(z=>z.validated).length??0} validated candidates · p95 ${sortedFrames[Math.floor(sortedFrames.length*.95)]?.toFixed(1)??'—'} ms · SPZ ${((diagnostic?.residentBytes??0)/1048576).toFixed(1)} MiB · ${renderer.info.memory.textures} textures / ${renderer.info.memory.geometries} geometries · ${diagnostic?.zones.reduce((n,z)=>n+z.alignment.controlPoints.length,0)??0} alignment points`;
      $('developer-position').textContent=`X ${current.x.toFixed(2)} · Z ${current.z.toFixed(2)} · feet Y ${(current.y-.85).toFixed(2)} m · elevation ${(campus.origin.elevation+current.y-.85).toFixed(2)} m${fly?' · FLY':''}`;
      const representation=world.native?.snapshot().representation;
      $('representation-help').textContent=representation?.architectureReady?'Validated standalone models are the normal representation. Gaussian comparison is exclusive; hybrid stays disabled until alignment is validated.':'Clean geometry remains until standalone models are validated. Collision geometry stays independent of the visual mode.';
      $<HTMLOptionElement>('reconstruction-mode').querySelector<HTMLOptionElement>('option[value="hybrid"]')!.disabled=!representation?.hybridReady;
      $("coordinates").textContent = debug
        ? `E ${current.x.toFixed(1)} · Y ${(current.y - 0.9).toFixed(1)} · S ${current.z.toFixed(1)} · ${grounded ? "GROUNDED" : "AIRBORNE"}`
        : "LOCAL COORDINATES · METERS";
      $("fps").hidden = !showFps;
      uiTimer = 0;
    }
    if (elapsed >= 0.5) {
      $("fps").textContent = `${Math.round(frames / elapsed)} FPS`;
      elapsed = 0;
      frames = 0;
    }
  }
  type Config={mode:string;quality:Quality;compressed:boolean;photo:string};
  const modeSelect=$<HTMLSelectElement>('visual-mode');
  const params=new URLSearchParams(location.search);
  const mode=isDemo?'architectural':!publicSite&&params.has('nextgen')?'nextgen':params.get('production')==='baked'?'production-baked':params.get('production')==='night'?'production-night':!publicSite&&['morning','sunset','bluehour'].includes(params.get('production')??'')?'production-'+params.get('production'):modeSelect.value;
  let compressed=true;
  const fallback:Config={mode:'architectural',quality:currentQuality,compressed:true,photo:''};
  const apply=(config:Config)=>{
    const failed=config.mode.startsWith('production')&&world.production?.readiness(current).error;
    if(compressed!==config.compressed||failed){
      compressed=config.compressed;
      world.rebuildProduction(renderer,compressed,config.quality);
      world.production?.setWind($<HTMLInputElement>('foliage-wind').checked);
    }
    $<HTMLInputElement>('compression').checked=compressed;
    $<HTMLSelectElement>('quality').value=config.quality;
    if(currentQuality!==config.quality){
     const ao=post.enabled;
     applyQuality(config.quality);
     if($<HTMLInputElement>('contact-ao').dataset.custom){post.enabled=ao;$<HTMLInputElement>('contact-ao').checked=ao;}
    }
    if(config.photo){applyPhoto(config.photo);modeSelect.value=config.mode;}
    else {
     if(config.mode==='preview'&&!world.native?.previewCandidate())throw Error('No photographic preview registered');
     applyVisual(config.mode);
    }
  };
  const probe=(config:Config):Progress=>{
    if(!world.ready||transition.startup&&!grounded&&!comparisonHeld)return {ready:false,stage:'Checking walking surfaces',detail:physics.colliders.len()+' colliders initialized'};
    if(publicSite&&!config.mode.startsWith('production')){
      const local=world.localProgress(current);
      const waiting=local.pending+world.environment.pending;
      const ready=!waiting&&(world.vegetation.ready||!!world.vegetation.error)&&(lighting.ready||!!lighting.error);
      if(ready&&(local.failed||world.vegetation.error||lighting.error||world.environment.failed.length)){
        $('intro').innerHTML='Some scenery could not load. Continue with limited detail or <a href="">retry the download</a>.';
      }
      return {ready,stage:ready?'Checking the scene':'Preparing campus models',detail:(local.total-local.pending-local.failed)+' of '+local.total+' nearby models loaded · '+world.environment.pending+' textures pending'+(local.failed?' · retrying missing assets':'')};
    }
    if(config.mode.startsWith('production')&&!isDemo&&world.production){
      const progress=world.production.readiness(current);
      if(!progress.ready||progress.error)return progress;
      const b=world.production.lightmaps.snapshot();
      if(config.mode==='production-baked'&&(b.state!=='ready'||b.pending))return {...progress,ready:false,error:b.error,stage:'Preparing indirect lighting'};
      const light=lighting.snapshot();if(!light.atmosphere.ready||light.atmosphere.error)return {...progress,ready:false,stage:'Preparing atmosphere',error:light.atmosphere.error};
      if(!light.hdrReady&&!light.error)return {...progress,ready:false,stage:'Preparing sky lighting'};
      if(config.quality==='ultra'&&light.ultraSky.loading)return {...progress,ready:false,stage:'Preparing high resolution sky'};
      return progress;
    }
    if(config.mode==='nextgen'&&world.nextgen){
     const n=world.nextgen.snapshot();
     return {ready:n.vegetation.ready&&n.context.loaded,stage:'Preparing terrain',detail:'Loading distant context',error:n.context.error};
    }
    const r=world.native?.snapshot();
    if(config.mode==='preview'&&!world.native?.previewCandidate())return {ready:false,stage:'Preparing preview',detail:'No registered view',error:'Photographic preview unavailable'};
    return {ready:!r||!['loading','fetching','decoding'].includes(r.state),stage:'Checking scene',detail:physics.colliders.len()+' colliders initialized'};
  };
  const transition:SceneTransition<Config>=new SceneTransition(fallback,$('loading'),apply,probe,
   async()=>{
    if(publicSite&&world.production?.enabled)post.render(true,[world.vegetation.group,collisionDebug.group]);
    // Precompile remaining variants without polling disposed material handles.
    renderer.compile(performance245?visibleCompilationRoot(scene,camera):scene,camera,scene);
    await waitForScene(renderer.getContext() as WebGL2RenderingContext);
   },()=>{keys.clear();horizontal.set(0,0,0);jumpBuffer=0;previous.copy(current);},
   e=>notify('Scene unavailable. '+e));
  function setVisualMode(mode:string){return transition.request({mode,photo:''});}
  function setPhotoMode(photo:string){return transition.request({photo,mode:['comparison','preview'].includes(photo)?photo:'architectural'});}
  if(!isDemo||publicSite)applyVisual(mode);
  welcome.hidden=false;
  void transition.request({mode});
  requestAnimationFrame(frame);
  // Small read-only diagnostics surface for integration checks and browser smoke tests.
  Object.assign(window, {
    bounverse: {
      getState: () => ({
        transition:transition.snapshot(),
        audio:campusAudio.snapshot(),
        position: { ...body.translation() },
        grounded,
        isDemo,
        colliders: physics.colliders.len(),
        source: campus.schemaVersion,
        origin: { ...campus.origin },
        spawn: { ...campus.spawn },
        respawnBelow: world.respawnBelow,
        reconstruction: world.reconstructionState(),
        infrastructure:world.infrastructure.snapshot(),
        collisionDebug:collisionDebug.snapshot(),
        navigation:{inside:world.infrastructure.allows(current.x,current.z)},
        minimap:{...minimapDiagnostics,ageMs:performance.now()-minimapDiagnostics.lastDrawMs},
        developer:{enabled:developerMode,fly,wireframe:wireframe.enabled,buildingDestinations:campus.buildings.length},
        environment:{...world.environmentState(),lighting:lighting.snapshot(),post:post.snapshot(),render:{calls:post.sceneCalls,triangles:post.sceneTriangles,textures:renderer.info.memory.textures,geometries:renderer.info.memory.geometries}},
        camera: {
          position: camera.position.toArray(),
          rotation: [pitch, yaw, 0],
          fov: camera.fov,
        },
        performance: {
          fps:
            frameTimes.length / (frameTimes.reduce((a, b) => a + b, 0) / 1000),
          samples: frameTimes.length,
          frameMs:(()=>{const sorted=[...frameTimes].sort((a,b)=>a-b);return {mean:frameTimes.reduce((a,b)=>a+b,0)/Math.max(1,frameTimes.length),p50:sorted[Math.floor(sorted.length*.5)],p95:sorted[Math.floor(sorted.length*.95)],p99:sorted[Math.floor(sorted.length*.99)]};})(),
          memory:{textures:renderer.info.memory.textures,geometries:renderer.info.memory.geometries,jsHeapBytes:(performance as Performance&{memory?:{usedJSHeapSize:number}}).memory?.usedJSHeapSize,compressedSplatBytes:world.native?.snapshot().residentBytes},
        },
      }),
      samplePhotographicCoverage:()=>world.native?.sampleCoverage(renderer),setPreview:(value:boolean)=>setVisualMode(value?"preview":"architectural"),setVisualMode,releaseUnusedPhotography:()=>world.native?.releaseUnusedCandidates(),visitPhotographicWalk,selectPreviewVariant:(id:string)=>{$<HTMLSelectElement>('preview-variant').value=id;return setPreview(true);},
      saveCamera,restoreCamera,listSavedCameras:()=>savedCameras.map(p=>({...p})),
      setPhotographicMode:(mode:string)=>{if(developerMode)setPhotoMode(mode);},
      getCharacterIntegration:()=>characterVisual.snapshot(),
      attachCharacterVisual:(adapter?:CharacterVisualAdapter)=>developerMode&&characterVisual.attach(adapter),
      getRenderDiagnostics:()=>developerMode?{estimate:estimateResources24(scene,renderer),calls:renderer.info.render.calls,triangles:renderer.info.render.triangles,programs:renderer.info.programs?.length??0,resources:{...renderer.info.memory},waterTarget:world.production?.snapshot().atmosphere.water23?.gpuTargetBytes}:undefined,
      setWaterReflections:(value:boolean)=>developerMode&&world.production?.setWaterReflections(value),setEnvironmentalWind:configureWind,loadProductionLightmaps:(url:string)=>world.production?.lightmaps.publish(url),setProductionWind:(enabled:boolean)=>world.production?.setWind(enabled),
      setNextGenMode:(enabled:boolean)=>setVisualMode(enabled?'nextgen':'architectural'),
      selectPhotoCandidate:(zone:string,id:string)=>developerMode&&world.native?.selectCandidate(zone,id),
      preloadPhotoCandidate:(zone?:string,id?:string)=>developerMode?world.native?.preload(zone,id):false,
      setReconstructionInspection:(bounds:boolean,points:boolean)=>developerMode&&world.native?.setInspection(bounds,points),
      respawn,
      visitPassage,
      holdComparison,
      setReconstructionMode: (mode: RepresentationMode) => {
        return setPhotoMode(mode);
      },
      resetPerformance: () => {
        frameTimes.length = 0;
      },
      setCollisionDebug:(enabled:boolean)=>developerMode?collisionDebug.set(enabled):false,
      setFly,
      setWireframe:(enabled:boolean)=>developerMode?wireframe.set(enabled,world.group):false,
      teleportBuilding,
      setReconstructionOverrides:(options:{filtersEnabled?:boolean;groundMaskEnabled?:boolean})=>world.native?.setOverrides(options),
    },
  });
}
start().catch((error) => {
  console.error(error);
  $("loading").removeAttribute("popover");
  $("loading").hidden=false;
  $("loading").innerHTML =
    "<p>Unable to initialize the 3D engine.</p><small>Check WebGL support and reload the page.</small>";
});
