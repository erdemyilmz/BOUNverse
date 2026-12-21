import { chromium } from "@playwright/test";
import assert from "node:assert/strict";
import { mkdir, readFile, writeFile, readdir } from "node:fs/promises";
import { createHash } from "node:crypto";
import path from "node:path";
import {campusTestRoot,serveCampusSnapshot} from './campus-snapshot.mjs';
async function hashes() {
  const root = campusTestRoot;
  const hash = createHash("sha256");
  for (const entry of (
    await readdir(root, { recursive: true, withFileTypes: true })
  )
    .filter((e) => e.isFile())
    .sort((a, b) =>
      path
        .join(a.parentPath, a.name)
        .localeCompare(path.join(b.parentPath, b.name)),
    )) {
    hash.update(entry.name);
    hash.update(await readFile(path.join(entry.parentPath, entry.name)));
  }
  return hash.digest("hex");
}
const before = await hashes();
const browser = await chromium.launch({
  ...(process.env.BOUNVERSE_CHROMIUM ? {executablePath: process.env.BOUNVERSE_CHROMIUM} : {channel: "msedge"}),
  headless: true,
  args: ["--enable-unsafe-swiftshader"],
});
const page = await browser.newPage({
  viewport: { width: 1440, height: 1000 },
  deviceScaleFactor: 1,
});
const errors = [];
await serveCampusSnapshot(page);
page.on("pageerror", (e) => errors.push(e.message));
page.on("console", (m) => {
  if (m.type() === "error") console.log("BROWSER:", m.text().slice(0, 600));
});
const state = () => page.evaluate(() => window.bounverse.getState());
try {
  await page.goto(process.env.BOUNVERSE_URL || "http://127.0.0.1:5173/?dev=1", {
    waitUntil: "domcontentloaded",
  });
  await page.waitForFunction(
    () => window.bounverse?.getState().grounded,
    null,
    { timeout: 120000 },
  );
  assert.equal((await state()).reconstruction.splatVisible,false,"spawn outside captured viewing region");
  assert.equal((await state()).reconstruction.damagedMeshVisible,false,"damaged mesh cannot obscure spawn");
  // Physics can be grounded while the visual preparation cover is still active.
  await page.waitForFunction(
    () => !window.bounverse.getState().transition?.busy,
    null,
    { timeout: 180000 },
  );
  await page.click("#settings-open");
  await page.selectOption("#reconstruction-mode", "mesh");
  await page.click("#visit-passage");
  await page.click("#explore");
  await page.waitForFunction(() => window.bounverse.getState().grounded, null, {
    timeout: 20000,
  });
  await page.waitForTimeout(1500);
  await page.evaluate(() => window.bounverse.holdComparison(true));
  await mkdir("test-results/splats", { recursive: true });
  const results = {
    environment: await page.evaluate(() => {
      const gl = document.querySelector("#world").getContext("webgl2");
      const ext = gl.getExtension("WEBGL_debug_renderer_info");
      return {
        userAgent: navigator.userAgent,
        renderer: ext
          ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)
          : gl.getParameter(gl.RENDERER),
        viewport: [innerWidth, innerHeight],
        pixelRatio: devicePixelRatio,
      };
    }),
    modes: {},
  };
  for (const mode of ["mesh", "splat"]) {
    await page.evaluate(
      (mode) => window.bounverse.setReconstructionMode(mode),
      mode,
    );
    if(mode==='splat')await page.waitForFunction(()=>window.bounverse.getState().reconstruction.state==='ready',null,{timeout:120000});
    await page.waitForTimeout(1800);
    await page.evaluate(() => window.bounverse.resetPerformance());
    await page.waitForTimeout(6000);
    const result = await state();
    results.modes[mode] = result;
    await page.screenshot({ path: `test-results/splats/${mode}.png` });
    assert.equal(result.reconstruction.splatVisible, mode === "splat");
    assert.equal(result.reconstruction.meshVisible, mode === "mesh");
  }
  assert.deepEqual(
    results.modes.mesh.camera,
    results.modes.splat.camera,
    "identical camera for A/B screenshots",
  );
  assert.equal(
    results.modes.mesh.colliders,
    results.modes.splat.colliders,
    "switching visuals preserves physics colliders",
  );
  assert.equal(results.modes.splat.reconstruction.splats, 524288);
  assert.deepEqual(errors, []);
  assert.equal(await hashes(), before, "original campus files unchanged");
  await writeFile(
    "test-results/splats/comparison.json",
    JSON.stringify(results, null, 2),
  );
  console.log(JSON.stringify(results, null, 2));
  await page.route("**/*.spz", (route) =>
    route.fulfill({ status: 404, body: "Unavailable test asset" }),
  );
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.waitForFunction(()=>window.bounverse?.getState().grounded,null,{timeout:60000});
  await page.evaluate(()=>{window.bounverse.setReconstructionMode('splat');window.bounverse.visitPassage();});
  await page.waitForFunction(
    () =>
      window.bounverse?.getState().reconstruction.state === "error" &&
      window.bounverse.getState().reconstruction.cleanFallbackVisible,
    null,
    { timeout: 60000 },
  );
  assert.equal(
    (await state()).reconstruction.splatVisible,
    false,
    "missing SPZ retains clean geometry",
  );
  assert.equal((await state()).reconstruction.damagedMeshVisible,false);
  assert.equal(
    await hashes(),
    before,
    "fallback test did not change source assets",
  );
  console.log(
    "PASS: native decoding, same-camera comparison, exclusive visuals, unchanged colliders, SPZ failure fallback, original asset hashes",
  );
} finally {
  await browser.close();
}

