import { test } from "node:test";
import assert from "node:assert/strict";
import * as T from "three";
import registration from "./reconstructions/hamlin-washburn.json";
import { readFileSync, existsSync } from "node:fs";
test("raw SPZ transform matches Claude XZ rotation convention and asset anchor", () => {
  const parent = new T.Object3D();
  parent.position.fromArray(registration.assetAnchor);
  const child = new T.Object3D();
  child.position.fromArray(registration.rawToAsset.position);
  child.rotation.set(
    ...(registration.rawToAsset.rotation as [number, number, number]),
  );
  child.scale.fromArray(registration.rawToAsset.scale);
  parent.add(child);
  parent.updateMatrixWorld(true);
  const source = new T.Vector3(12.3, 4.5, -6.7),
    actual = source.clone().applyMatrix4(child.matrixWorld);
  const angle = -registration.rawToAsset.rotation[1],
    scale = registration.rawToAsset.scale[0];
  const translation = registration.rawToAsset.position.map(
    (v, i) => v + registration.assetAnchor[i],
  );
  const expected = new T.Vector3(
    scale * (Math.cos(angle) * source.x - Math.sin(angle) * source.z) +
      translation[0],
    scale * source.y + translation[1],
    scale * (Math.sin(angle) * source.x + Math.cos(angle) * source.z) +
      translation[2],
  );
  assert.ok(actual.distanceTo(expected) < 1e-10);
});
test("registration snapshot matches the accepted audit when source data is available", (t) => {
  const file = "../" + registration.registrationSource;
  if (!existsSync(file)) {
    t.skip("Pipeline data is optional");
    return;
  }
  const geo = JSON.parse(readFileSync(file, "utf8"));
  assert.equal(geo.accepted, true);
  assert.equal(registration.acceptedAt, geo.at);
  assert.equal(registration.rawToAsset.rotation[1], -geo.theta_rad);
  assert.equal(registration.rawToAsset.scale[0], geo.scale);
  const translation = registration.rawToAsset.position.map(
    (v, i) => v + registration.assetAnchor[i],
  );
  assert.deepEqual(translation, [
    geo.translation_xz[0],
    geo.ty,
    geo.translation_xz[1],
  ]);
});
