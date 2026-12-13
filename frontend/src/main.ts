import "./style.css";
import * as T from "three";
import R from "@dimforge/rapier3d-compat";
import {EnvironmentLighting,type Quality} from "./environment-lighting";
import { CampusWorld } from "./world";
import { demo } from "./fixtures/demo";
import { fetchCampus } from "./data";
import type { Campus } from "./types";
import { registration } from "./native-splats";

document.querySelector<HTMLDivElement>("#app")!.innerHTML = `
 <canvas id="world" aria-label="First-person 3D campus"></canvas>
 <header><a class="brand" href="/" aria-label="BOUNverse home"><span class="brand-icon">B<span>↗</span></span><span>BOUN<span class="light">verse</span><small>CAMPUS EXPLORER</small></span></a><div class="top-right"><span id="source" class="pill">INITIALIZING</span><button id="settings-open" aria-label="Open settings">⚙</button></div></header>
 <div id="loading"><div class="loader"></div><p>Opening the campus</p><small>Preparing the world & physics</small></div>
 <main id="welcome" hidden><div class="eyebrow"><span></span> A WORLD TO WANDER</div><h1>A little curiosity.<br>A whole campus.</h1><p id="intro">Explore a synthetic campus built for BOUNverse.<br>Walk the paths. Find your own way.</p><button id="explore" class="primary">Start exploring <span>↗</span></button><div class="intro-controls"><span><kbd>W</kbd><kbd>A</kbd><kbd>S</kbd><kbd>D</kbd> Move</span><span><kbd>↔</kbd> Look around</span></div><div class="demo-note" id="demo-note">SYNTHETIC DEMONSTRATION · NOT THE REAL UNIVERSITY</div></main>
 <div id="crosshair" hidden></div>
 <div class="bottom-left"><div class="map-card"><div class="map-title"><span>AREA MAP</span><span>N ↑</span></div><canvas id="minimap" width="220" height="180" aria-label="Campus minimap showing player position"></canvas><div class="map-footer"><i></i><span id="location">Demonstration quadrangle</span></div></div><div class="coordinates" id="coordinates">LOCAL COORDINATES · METERS</div></div>
 <div class="bottom-right"><span id="fps" hidden></span><div class="controls"><span><kbd>Shift</kbd> Sprint</span><span><kbd>Space</kbd> Jump</span><span><kbd>Esc</kbd> Pause</span></div><span class="edition">BOUNVERSE <span> / </span> EXPLORATION PROTOTYPE 01</span></div>
 <div id="credits" hidden><a id="osm-credit" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer" hidden>© OpenStreetMap contributors</a><a href="/campus/ATTRIBUTION.txt" target="_blank" rel="noopener noreferrer">Campus data credits</a></div>
 <div id="notice" role="status" hidden></div>
 <div id="reconstruction-panel" hidden><span id="reconstruction-status"></span></div>
 <dialog id="settings"><div class="dialog-head"><div><div class="eyebrow">MAKE YOURSELF AT HOME</div><h2>Exploration settings</h2></div><button id="settings-close" aria-label="Close settings">×</button></div><label>Graphics<select id="quality"><option value="low">Low · battery friendly</option><option value="medium" selected>Balanced</option><option value="high">High · detailed shadows</option></select></label><label>Walking speed <output id="speed-label">4.5 m/s</output><input id="speed" type="range" min="2" max="9" step="0.5" value="4.5"/></label><label>Mouse sensitivity<input id="sensitivity" type="range" min="0.5" max="3" step="0.1" value="1"/></label><label class="check">Show FPS<input id="show-fps" type="checkbox"/></label><label class="check">Debug coordinates<input id="debug" type="checkbox"/></label><p class="settings-help">WASD / arrows to move · mouse to look<br>Shift to sprint · Space to jump · R to respawn<br>Esc to release the mouse · F to toggle FPS</p><button id="reset">↺ Reset position</button><button id="resume" class="primary">Return to campus ↗</button></dialog>`;
const $ = <T extends HTMLElement = HTMLElement>(id: string) =>
  document.getElementById(id) as T;
const canvas = $<HTMLCanvasElement>("world"),
  welcome = $("welcome"),
  dialog = $<HTMLDialogElement>("settings");
dialog.insertAdjacentHTML(
  "beforeend",
  `<section id="reconstruction-controls" hidden><h3>Hamlin–Washburn reconstruction</h3><label>Visual representation<select id="reconstruction-mode"><option value="splat">Original Gaussian Splat</option><option value="mesh">Textured mesh</option></select></label><button id="visit-passage">Visit Hamlin–Washburn passage ↗</button><label class="check">Hold camera for comparison<input id="hold-comparison" type="checkbox"/></label><p class="settings-help">The same separate collider stays active in both modes. Moving releases the camera hold.</p></section>`,
);
let noticeTimer: number;
function notify(message: string) {
  $("notice").textContent = message;
  $("notice").hidden = false;
  clearTimeout(noticeTimer);
  noticeTimer = window.setTimeout(() => ($("notice").hidden = true), 6000);
}
async function start() {
  await R.init();
  const renderer = new T.WebGLRenderer({
    canvas,
    antialias: false,
    powerPreference: "high-performance",
  });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  renderer.setSize(innerWidth, innerHeight);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  const scene = new T.Scene();
  scene.background = new T.Color(0xb8d2dc);
  scene.fog = new T.FogExp2(0xb8d2dc, 0.0028);
  const camera = new T.PerspectiveCamera(
    70,
    innerWidth / innerHeight,
    0.1,
    1600,
  );
  camera.rotation.order = "YXZ";
  const lighting=new EnvironmentLighting(renderer,scene);
  const sun=lighting.sun;
  let currentQuality:Quality='medium';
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
  const frameTimes: number[] = [];
  const keys = new Set<string>(),
    horizontal = new T.Vector3(),
    current = new T.Vector3(),
    previous = new T.Vector3();
  function respawn() {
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
    $("reconstruction-controls").hidden = !world.native?.available;
    $("reconstruction-panel").hidden = !world.native?.available;
    respawn();
    $("source").textContent = isDemo
      ? "SYNTHETIC CAMPUS"
      : "CAMPUS DATA CONNECTED";
    $("demo-note").hidden = !isDemo;
    $("credits").hidden = true;
    if (!synthetic) {
      fetch("/campus/ATTRIBUTION.txt", {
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
    world.native?.setMode(
      (e.target as HTMLSelectElement).value as "mesh" | "splat",
    );
  $<HTMLInputElement>("hold-comparison").onchange = (e) =>
    holdComparison((e.target as HTMLInputElement).checked);
  // Poll without touching the pipeline-owned directory. Validate fully before replacing the scene.
  let polling = false,
    lastData = isDemo ? "" : JSON.stringify(campus);
  window.setInterval(async () => {
    if (polling) return;
    polling = true;
    try {
      const incoming = await fetchCampus(),
        signature = JSON.stringify(incoming);
      if (signature !== lastData) {
        install(incoming, false);
        lastData = signature;
        notify("Campus data connected. Position reset to the new spawn.");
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
    dialog.close();
    canvas
      .requestPointerLock()
      ?.catch(() => notify("Click Start exploring to capture the mouse."));
  }
  $("explore").onclick = lock;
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
    if (locked() && !comparisonHeld) {
      yaw -= e.movementX * 0.002 * sensitivity;
      pitch = T.MathUtils.clamp(
        pitch - e.movementY * 0.002 * sensitivity,
        -1.5,
        1.5,
      );
    }
  });
  document.addEventListener("keydown", (e) => {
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
    if (e.code === "KeyR") respawn();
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
  $<HTMLSelectElement>("quality").onchange = (e) => {
    currentQuality=(e.target as HTMLSelectElement).value as Quality;
    lighting.setQuality(currentQuality);
    world.setQuality(currentQuality);
  };
  window.addEventListener("resize", () => {
    camera.aspect = innerWidth / innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(innerWidth, innerHeight);
  });
  const minimap = $<HTMLCanvasElement>("minimap"),
    ctx = minimap.getContext("2d")!;
  function map() {
    const w = minimap.width,
      h = minimap.height,
      scale = 0.72;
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
      if (comparisonHeld) {
        accumulator -= 1 / 60;
        continue;
      }
      const active = locked() && !document.hidden;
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
      const move = controller.computedMovement(),
        p = body.translation();
      body.setNextKinematicTranslation({
        x: p.x + move.x,
        y: p.y + move.y,
        z: p.z + move.z,
      });
      grounded = controller.computedGrounded();
      if (grounded && velocityY < 0) velocityY = 0;
      physics.step();
      current.copy(body.translation());
      if (current.y < world.respawnBelow) respawn();
      accumulator -= 1 / 60;
    }
    camera.position.copy(previous).lerp(current, accumulator * 60);
    camera.position.y += 0.72;
    camera.rotation.set(pitch, yaw, 0);
    lighting.update(camera);
    world.update(current, dt);
    renderer.render(scene, camera);
    elapsed += realDt;
    frames++;
    uiTimer += dt;
    if (uiTimer > 0.15) {
      const reconstruction = world.reconstructionState();
      $("reconstruction-status").textContent = reconstruction.available
        ? `${reconstruction.splatVisible ? "GAUSSIAN SPLAT" : reconstruction.damagedMeshVisible ? "TEXTURED MESH" : "CLEAN BUILDING GEOMETRY"} · ${reconstruction.state === "loading" ? "LOADING SPZ" : reconstruction.state === "error" ? "SPZ FAILED · CLEAN FALLBACK" : reconstruction.state === "ready" ? `${reconstruction.splats?.toLocaleString()} SPLATS` : "READY"}${comparisonHeld ? " · CAMERA HELD" : ""}`
        : "";
      map();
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
  $("loading").hidden = true;
  welcome.hidden = false;
  requestAnimationFrame(frame);
  // Small read-only diagnostics surface for integration checks and browser smoke tests.
  Object.assign(window, {
    bounverse: {
      getState: () => ({
        position: { ...body.translation() },
        grounded,
        isDemo,
        colliders: physics.colliders.len(),
        source: campus.schemaVersion,
        origin: { ...campus.origin },
        spawn: { ...campus.spawn },
        respawnBelow: world.respawnBelow,
        reconstruction: world.reconstructionState(),
        environment:{...world.environmentState(),lighting:lighting.snapshot(),render:{calls:renderer.info.render.calls,triangles:renderer.info.render.triangles,textures:renderer.info.memory.textures,geometries:renderer.info.memory.geometries}},
        camera: {
          position: camera.position.toArray(),
          rotation: [pitch, yaw, 0],
          fov: camera.fov,
        },
        performance: {
          fps:
            frameTimes.length / (frameTimes.reduce((a, b) => a + b, 0) / 1000),
          samples: frameTimes.length,
        },
      }),
      respawn,
      visitPassage,
      holdComparison,
      setReconstructionMode: (mode: "mesh" | "splat") => {
        world.native?.setMode(mode);
        $<HTMLSelectElement>("reconstruction-mode").value = mode;
      },
      resetPerformance: () => {
        frameTimes.length = 0;
      },
      setReconstructionOverrides:(options:{filtersEnabled?:boolean;groundMaskEnabled?:boolean})=>world.native?.setOverrides(options),
    },
  });
}
start().catch((error) => {
  console.error(error);
  $("loading").innerHTML =
    "<p>Unable to initialize the 3D engine.</p><small>Check WebGL support and reload the page.</small>";
});
