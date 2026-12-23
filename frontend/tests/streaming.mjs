import { chromium } from "@playwright/test";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  ...(process.env.BOUNVERSE_CHROMIUM ? {executablePath: process.env.BOUNVERSE_CHROMIUM} : {channel: "msedge"}),
  headless: true,
  args: ["--enable-unsafe-swiftshader"],
});
const page = await browser.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
const campus = {
  schemaVersion: 1,
  origin: { lat: 0, lon: 0, elevation: 0 },
  spawn: { x: 0, y: 0.1, z: 0 },
  terrain: {},
  buildings: [],
  paths: [],
  vegetation: [],
  landmarks: [],
  assets: [
    {
      id: "triangle",
      type: "mesh",
      url: "triangle.gltf",
      position: [0, 0, 210],
      rotation: [0, 0, 0],
      scale: [1, 1, 1],
    },
  ],
};
const positions = new Float32Array([-1, 0, -1, 0, 0, 1, 1, 0, -1]);
const gltf = {
  asset: { version: "2.0" },
  scene: 0,
  scenes: [{ nodes: [0] }],
  nodes: [{ mesh: 0 }],
  meshes: [{ primitives: [{ attributes: { POSITION: 0 } }] }],
  buffers: [
    {
      uri: `data:application/octet-stream;base64,${Buffer.from(positions.buffer).toString("base64")}`,
      byteLength: 36,
    },
  ],
  bufferViews: [{ buffer: 0, byteLength: 36 }],
  accessors: [
    {
      bufferView: 0,
      componentType: 5126,
      count: 3,
      type: "VEC3",
      min: [-1, 0, -1],
      max: [1, 0, 1],
    },
  ],
};
let requests = 0;
await page.route("**/campus/**", (route) => {
  if (route.request().url().endsWith("campus.json"))
    return route.fulfill({
      contentType: "application/json",
      body: JSON.stringify(campus),
    });
  if (route.request().url().endsWith("triangle.gltf")) {
    requests++;
    return route.fulfill({
      contentType: "model/gltf+json",
      body: JSON.stringify(gltf),
    });
  }
  return route.fulfill({ status: 404, body: "Missing terrain" });
});
try {
  await page.goto("http://127.0.0.1:5173");
  await page.waitForFunction(
    () => window.bounverse?.getState().colliders === 3,
  );
  await page.click("#settings-open");
  await page.locator("#speed").evaluate((el) => {
    el.value = "9";
    el.dispatchEvent(new Event("input", { bubbles: true }));
  });
  await page.click("#settings-close");
  // Await the event that clears stale keys before injecting continuous WASD.
  await page.evaluate(()=>{window.__testLockEvent=new Promise(resolve=>document.addEventListener('pointerlockchange',resolve,{once:true}));});
  await page.click("#explore");
  await page.evaluate(()=>window.__testLockEvent);
  await page.waitForFunction(() => !!document.pointerLockElement);
  await page.keyboard.down("ShiftLeft");
  await page.keyboard.down("KeyW");
  await page.waitForFunction(
    () => window.bounverse.getState().position.z < -94,
    { timeout: 15000 },
  );
  await page.keyboard.up("KeyW");
  await page.keyboard.up("ShiftLeft");
  await page.waitForFunction(() => window.bounverse.getState().colliders === 2);
  await page.keyboard.down("ShiftLeft");
  await page.keyboard.down("KeyS");
  await page.waitForFunction(
    () => window.bounverse.getState().position.z > -4,
    { timeout: 15000 },
  );
  await page.keyboard.up("KeyS");
  await page.keyboard.up("ShiftLeft");
  await page.waitForFunction(() => window.bounverse.getState().colliders === 3);
  assert.ok(requests >= 2, "GLTF mesh reloads after distance unload");
  // Missing terrain creates a playable safety ground at the supplied spawn elevation.
  campus.terrain = { modelUrl: "missing.glb" };
  campus.spawn.y = 10;
  campus.assets = [];
  await page.reload();
  await page.waitForFunction(() => window.bounverse?.getState().grounded);
  // Movement budgets start after asynchronous environment shader/texture setup.
  await page.waitForFunction(()=>{const e=window.bounverse.getState().environment;return !e||(e.materials.pending===0&&e.lighting.hdrReady);});
  const recovered = await page.evaluate(() => window.bounverse.getState());
  assert.ok(recovered.position.y > 10 && recovered.position.y < 12);
  assert.equal(recovered.isDemo, false);
  // A tiny heightfield encloses the controller with physical perimeter walls.
  campus.terrain = {
    heightfield: {
      rows: 2,
      columns: 2,
      width: 8,
      depth: 8,
      heights: [0, 0, 0, 0],
    },
  };
  campus.spawn.y = 0.1;
  await page.reload();
  await page.waitForFunction(() => window.bounverse?.getState().grounded);
  await page.waitForFunction(()=>{const e=window.bounverse.getState().environment;return !e||(e.materials.pending===0&&e.lighting.hdrReady);});
  // Await the event that clears stale keys before injecting continuous WASD.
  await page.evaluate(()=>{window.__testLockEvent=new Promise(resolve=>document.addEventListener('pointerlockchange',resolve,{once:true}));});
  await page.click("#explore");
  await page.evaluate(()=>window.__testLockEvent);
  await page.waitForFunction(() => !!document.pointerLockElement);
  await page.keyboard.down("KeyW");
  await page.waitForTimeout(2200);
  await page.keyboard.up("KeyW");
  const bounded = await page.evaluate(() => window.bounverse.getState());
  assert.ok(
    bounded.position.z > -3.3 && bounded.position.z < -2.5,
    "heightfield boundary blocks movement: "+JSON.stringify(bounded.position),
  );
  assert.ok(bounded.grounded);
  assert.deepEqual(errors, []);
  console.log(
    "PASS: real GLTF triangle collision creation, distance unload/reload, missing terrain safety ground, heightfield boundary collision",
  );
} finally {
  await browser.close();
}


