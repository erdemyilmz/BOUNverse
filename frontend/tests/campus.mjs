import { chromium } from "@playwright/test";
import assert from "node:assert/strict";
import { readFile, readdir, mkdir } from "node:fs/promises";
import { createHash } from "node:crypto";
import path from "node:path";
import {campusTestRoot,serveCampusSnapshot} from './campus-snapshot.mjs';

// Read the actual pipeline output. Never replace, rename, or write its files.
const campusRoot = campusTestRoot;
async function fingerprint() {
  const entries = (
    await readdir(campusRoot, { recursive: true, withFileTypes: true })
  )
    .filter((entry) => entry.isFile())
    .map((entry) => path.join(entry.parentPath, entry.name))
    .sort();
  const hash = createHash("sha256");
  for (const file of entries) {
    hash.update(path.relative(campusRoot, file));
    hash.update(await readFile(file));
  }
  return hash.digest("hex");
}
const before = await fingerprint();
const campus = JSON.parse(
  await readFile(path.join(campusRoot, "campus.json"), "utf8"),
);
const browser = await chromium.launch({
  ...(process.env.BOUNVERSE_CHROMIUM ? {executablePath: process.env.BOUNVERSE_CHROMIUM} : {channel: "msedge"}),
  headless: true,
  args: ["--enable-unsafe-swiftshader"],
});
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
await serveCampusSnapshot(page);
const errors = [],
  failed = [],
  loaded = new Set();
page.on("pageerror", (error) => errors.push(error.message));
page.on("response", (response) => {
  if (!response.url().includes("/campus/")) return;
  if (response.status() >= 400)
    failed.push({ url: response.url(), status: response.status() });
  else if (response.url().endsWith(".glb")) loaded.add(response.url());
});
const state = () => page.evaluate(() => window.bounverse.getState());
try {
  await page.goto(process.env.BOUNVERSE_URL || "http://127.0.0.1:5173", {
    waitUntil: "domcontentloaded",
  });
  await page.waitForFunction(
    () =>
      window.bounverse &&
      !window.bounverse.getState().isDemo &&
      window.bounverse.getState().grounded,
    null,
    { timeout: 60000 },
  );
  // This regression checks the original Architectural pipeline and its status.
  // Production-default loading/visuals have their own real-campus acceptance run.
  await page.evaluate(() => window.bounverse.setVisualMode('architectural'));
  await page.waitForTimeout(2000);
  const initial = await state();
  assert.deepEqual(
    initial.origin,
    campus.origin,
    "loaded origin matches the current export",
  );
  assert.deepEqual(
    initial.spawn,
    campus.spawn,
    "loaded spawn matches the current export",
  );
  assert.ok(
    Math.abs(initial.position.y - campus.spawn.y) < 3,
    "player settles onto supplied terrain at spawn",
  );
  assert.ok(
    initial.colliders > campus.vegetation.length + 2,
    "terrain and nearby model colliders are loaded",
  );
  assert.equal(
    await page.locator("#source").innerText(),
    "CAMPUS DATA CONNECTED",
  );
  assert.equal(await page.locator("#demo-note").isVisible(), false);
  assert.ok(
    initial.respawnBelow < -campus.origin.elevation - 20,
    "fall reset is below the supplied sea and terrain elevations",
  );
  await page.waitForSelector("#credits:not([hidden])");
  assert.equal(await page.locator("#osm-credit").isVisible(), true);
  await mkdir("test-results", { recursive: true });
  await page.screenshot({ path: "test-results/generated-campus.png" });
  await page.click("#explore");
  await page.waitForFunction(() => !!document.pointerLockElement);
  await page.keyboard.down("KeyW");
  await page.waitForTimeout(1300);
  await page.keyboard.up("KeyW");
  await page.waitForTimeout(200);
  const walked = await state();
  assert.ok(
    Math.hypot(
      walked.position.x - initial.position.x,
      walked.position.z - initial.position.z,
    ) > 0.5,
    "continuous movement works on supplied terrain",
  );
  assert.ok(walked.position.y > -95, "player stays on the campus");
  await page.keyboard.press("Space");
  await page.waitForTimeout(220);
  const jumped = await state();
  assert.ok(
    jumped.position.y > walked.position.y + 0.3,
    "jump rises on real terrain",
  );
  await page.waitForTimeout(1500);
  assert.ok((await state()).grounded, "jump lands on real terrain");
  await page.keyboard.press("KeyR");
  await page.waitForTimeout(500);
  assert.ok(
    Math.abs((await state()).position.x - campus.spawn.x) < 1,
    "respawn uses supplied coordinates",
  );
  assert.ok(loaded.size > 5, "actual campus GLBs are fetched");
  assert.deepEqual(failed, []);
  assert.deepEqual(errors, []);
  console.log(
    JSON.stringify(
      {
        result: "PASS",
        initial,
        walked,
        jumped,
        loadedModels: loaded.size,
        location: await page.locator("#location").innerText(),
      },
      null,
      2,
    ),
  );
  // Test fallback through a browser-only response override; physical files remain intact.
  await page.route("**/campus/campus.json", (route) =>
    route.fulfill({ status: 404, body: "{}" }),
  );
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.waitForFunction(
    () =>
      window.bounverse?.getState().isDemo &&
      window.bounverse.getState().grounded,
    null,
    { timeout: 60000 },
  );
  assert.equal(await page.locator("#source").innerText(), "SYNTHETIC CAMPUS");
  assert.equal(await page.locator("#credits").isVisible(), false);
  assert.equal(
    await fingerprint(),
    before,
    "every pipeline campus file remains byte-for-byte unchanged",
  );
  console.log(
    "PASS: synthetic fallback preserved; all campus file hashes unchanged",
  );
} finally {
  await browser.close();
}

