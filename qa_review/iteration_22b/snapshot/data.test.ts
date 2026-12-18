import { test } from "node:test";
import assert from "node:assert/strict";
import { parseCampus, assetUrl } from "./data";
import { demo } from "./fixtures/demo";
test("fixture conforms to the integration contract", () =>
  assert.equal(parseCampus(demo), demo));
test("rejects incomplete and inconsistent terrain before scene replacement", () => {
  assert.throws(() => parseCampus({ schemaVersion: 1 }));
  const bad = structuredClone(demo);
  bad.terrain.heightfield!.heights.pop();
  assert.throws(() => parseCampus(bad));
});
test("asset paths stay under campus", () => {
  assert.equal(assetUrl("models/library.glb"), "/campus/models/library.glb");
  for (const path of [
    "../secret",
    "https://example.com/x",
    "/absolute",
    "a\\b",
  ])
    assert.throws(() => assetUrl(path));
});
test("optional rendering inputs may be absent", () => {
  const minimal = structuredClone(demo);
  minimal.terrain = {};
  minimal.buildings = [];
  minimal.paths = [];
  minimal.assets = [];
  assert.equal(parseCampus(minimal), minimal);
});
