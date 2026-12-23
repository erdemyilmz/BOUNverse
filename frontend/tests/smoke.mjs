import { chromium } from "@playwright/test";
import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
const browser = await chromium.launch({
  ...(process.env.BOUNVERSE_CHROMIUM ? {executablePath: process.env.BOUNVERSE_CHROMIUM} : {channel: "msedge"}),
  headless: true,
  args: ["--enable-unsafe-swiftshader"],
});
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
let external = null,
  glbRequests = 0;
await page.route("**/campus/**", (route) => {
  const url = route.request().url();
  if (url.endsWith("campus.json"))
    return route.fulfill({
      status: external ? 200 : 404,
      contentType: "application/json",
      body: external ? JSON.stringify(external) : "{}",
    });
  if (url.endsWith("marker.gltf")) {
    glbRequests++;
    return route.fulfill({
      contentType: "model/gltf+json",
      body: JSON.stringify({
        asset: { version: "2.0" },
        scene: 0,
        scenes: [{ nodes: [0] }],
        nodes: [{ name: "Streamed test asset" }],
      }),
    });
  }
  return route.fulfill({ status: 404, body: "missing" });
});
const state = () => page.evaluate(() => window.bounverse.getState());
async function move(key, ms) {
  await page.keyboard.down(key);
  await page.waitForTimeout(ms);
  await page.keyboard.up(key);
  await page.waitForTimeout(180);
}
try {
  await page.goto("http://127.0.0.1:5173/?dev=1");
  await page.waitForFunction(() => window.bounverse, { timeout: 60000 });
  await page.waitForTimeout(800);
  await page.waitForFunction(()=>{const e=window.bounverse.getState().environment;return !e||(e.materials.pending===0&&e.lighting.hdrReady&&e.vegetation.ready);});
  assert.equal((await state()).isDemo, true);
  assert.equal((await state()).grounded, true);
  await mkdir("test-results", { recursive: true });
  await page.screenshot({ path: "test-results/demo.png" });
  await page.bringToFront();
  // pointerLockElement updates before pointerlockchange dispatch in Chromium.
  // The application clears stale keys on that event; await it before injecting WASD.
  await page.evaluate(()=>{window.__testLockEvent=new Promise(resolve=>document.addEventListener('pointerlockchange',resolve,{once:true}));});
  await page.click("#explore");
  await page.evaluate(()=>window.__testLockEvent);
  await page.waitForFunction(() => !!document.pointerLockElement);
  await page.waitForFunction(() => !!document.pointerLockElement);
  const before = await state();
  await move("KeyW", 1000);
  const walked = await state();
  assert.ok(
    before.position.z - walked.position.z > 2,
    "W moves continuously forward",
  );
  await page.keyboard.press("Space");
  await page.waitForTimeout(220);
  const jumped = await state();
  assert.ok(jumped.position.y > walked.position.y + 0.4, "jump rises");
  await page.waitForTimeout(1200);
  assert.ok((await state()).grounded, "jump lands");
  await page.keyboard.press("KeyR");
  await page.waitForTimeout(400);
  const sprintStart = await state();
  await page.keyboard.down("ShiftLeft");
  await move("KeyW", 1000);
  await page.keyboard.up("ShiftLeft");
  const sprinted = await state();
  assert.ok(
    sprintStart.position.z - sprinted.position.z > 5,
    "sprint is faster",
  );
  await page.mouse.move(800, 450);
  await page.mouse.move(920, 480);
  await page.keyboard.press("KeyF");
  await page.waitForTimeout(200);
  assert.equal(await page.locator("#fps").isVisible(), true);
  await page.evaluate(() => document.exitPointerLock());
  await page.click("#settings-open");
  await page.selectOption("#quality", "low");
  await page.locator("#speed").evaluate((el) => {
    el.value = "6";
    el.dispatchEvent(new Event("input", { bubbles: true }));
  });
  await page.check("#debug");
  await page.click("#reset");
  await page.click("#settings-close");
  // A campus arriving later replaces the fixture without writing pipeline files.
  external = {
    schemaVersion: 1,
    origin: { lat: 41, lon: 29, elevation: 0 },
    spawn: { x: 0, y: 0.1, z: 35 },
    terrain: {},
    buildings: [
      {
        id: "wall",
        name: "Collision test hall",
        height: 12,
        footprint: [
          [-20, 10],
          [20, 10],
          [20, 20],
          [-20, 20],
        ],
      },
    ],
    paths: [],
    vegetation: [],
    landmarks: [
      {
        id: "integration",
        name: "Integration test campus",
        position: [0, 0, 35],
      },
    ],
    assets: [
      {
        id: "marker",
        type: "mesh",
        url: "marker.gltf",
        position: [10, 0, 35],
        rotation: [0, 0, 0],
        scale: [1, 1, 1],
      },
      {
        id: "missing",
        type: "mesh",
        url: "missing.glb",
        position: [15, 0, 35],
        rotation: [0, 0, 0],
        scale: [1, 1, 1],
      },
    ],
  };
  await page.waitForFunction(
    () => window.bounverse && !window.bounverse.getState().isDemo,
    { timeout: 22000 },
  );
  await page.waitForTimeout(800);
  assert.ok(glbRequests > 0, "GLTF requested automatically");
  assert.equal((await state()).grounded, true);
  await page.bringToFront();
  // pointerLockElement updates before pointerlockchange dispatch in Chromium.
  // The application clears stale keys on that event; await it before injecting WASD.
  await page.evaluate(()=>{window.__testLockEvent=new Promise(resolve=>document.addEventListener('pointerlockchange',resolve,{once:true}));});
  await page.click("#explore");
  await page.evaluate(()=>window.__testLockEvent);
  await page.waitForFunction(() => !!document.pointerLockElement);
  await page.keyboard.down("KeyW");
  await page.waitForTimeout(4500);
  await page.keyboard.up("KeyW");
  const stopped = await state();
  assert.ok(
    stopped.position.z >= 20.25 && stopped.position.z < 22,
    "building stops capsule: "+JSON.stringify(stopped.position),
  );
  await page.keyboard.press("KeyR");
  await page.waitForTimeout(300);
  assert.ok((await state()).position.z > 34, "reset returns to spawn");
  external = { schemaVersion: 99 };
  await page.waitForTimeout(15500);
  assert.equal(
    (await state()).isDemo,
    false,
    "invalid updates preserve working campus",
  );
  assert.deepEqual(errors, []);
  console.log(
    "PASS: fallback, grounding, WASD, sprint, jump/landing, mouse capture, settings, reset, FPS, live campus replacement, GLTF loading, missing assets, building collision, invalid-update retention",
  );
} finally {
  await browser.close();
}


