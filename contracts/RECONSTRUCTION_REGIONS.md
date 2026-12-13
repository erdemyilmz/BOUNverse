# Reconstruction regions

Iteration 05, 2026-12-13. This is a frontend-only configuration and rendering policy. No campus schema or Claude-owned file changes are required.

## Configuration and coordinate frame

`frontend/src/reconstructions/hamlin-washburn-region.json` is the current sidecar. `ReconstructionRegion` can be instantiated for other registered reconstructions; discovery/alignment of additional assets is outside this change.

- `referenceTransform` records the asset parent when the bounds and camera path were measured. Bounds, path points and clip volumes are expressed in that reference world's local campus meters (X east, Y up, Z south).
- At runtime `referenceTransform * inverse(currentAssetTransform)` maps world coordinates into the reference frame. Moving/rotating/scaling the published asset therefore carries its region with it. The accepted raw-SPZ child registration is unchanged.
- `bounds` supplies a feathered center mask. Optional `clippingVolumes` accept `box` or `ellipsoid`, `include` or `exclude`, min/max and feather. Multiple includes form a union; excludes subtract from it. These are visual masks, never physics volumes.
- `validViews.path` contains the existing 32 accepted Atlas camera positions. Horizontal distance to the closest path segment and interpolated camera height determine validity. Full opacity within 3 m horizontally / 3 m vertically, smooth taper to zero at 12 m / 6 m. These initial tolerances are conservative integration choices, not survey-certified capture coverage.
- `transition.seconds` is the exponential fade time constant (0.4 s). Clean core meshes use complementary screen-door fading; photographic content fades through Spark opacity. There is no distance-triggered automatic switch to damaged photographic mesh.
- Prefetch occurs within 28 m of the path; native resources release beyond 75 m after opacity reaches zero. Mesh chunks retain their existing independent streaming policy. No loading overlay, movement reset or teleport is invoked by region updates.

The Hamlin–Washburn reference bounds are `[164,-25,35]` through `[235,4,133]` with a 1.25 m feather. The upper bound removes the reconstructed sky shell while retaining the captured facades. A Gaussian's center determines spatial inclusion; its projected footprint can still cross a boundary. The outlier filter limits this leakage.

## Spark capabilities and chosen implementation

Spark 2.4.0 supports per-mesh `SplatEdit` with SDF boxes, ellipsoids, planes and opacity operations, including feathered boundaries ([editing](https://sparkjs.dev/docs/splat-editing/)). Its `objectModifier` / `worldModifier` hooks support custom GPU operations over Gaussian centers, scales, orientations and colors ([SplatMesh](https://sparkjs.dev/docs/splat-mesh/), [Dyno](https://sparkjs.dev/docs/dyno-overview/)).

This adapter uses a Dyno `worldModifier` to combine world-space bounds, optional volumes and size/shape filtering in one reversible GPU operation. It attenuates opacity and clears the active flag for fully rejected Gaussians. It does not modify decoded packed splat arrays or write the SPZ. This is center-based masking, not exact per-fragment clipping of Gaussian ellipses or semantic sky classification.

Largest reference-space standard-deviation axis fades from 1.0 to 1.4 m. Needle-shaped outliers with largest axis >0.6 m fade at largest/middle-axis ratios 20–36. Largest/smallest is deliberately avoided: flat facade surfels legitimately have a tiny third axis. These conservative defaults retain 410,565 Gaussians (including partial feather weights); 112,571 are spatially rejected and another 1,152 strongly rejected as outliers. The decoded total remains 524,288 and allocation is unchanged.

## Fallbacks, ground and physics

Outside valid views, during loading and on SPZ failure, only the current reconstruction GLB's clean `core_` meshes are shown. `atlas_facades` is available only through the explicit mesh comparison mode inside the valid viewing region, and is also spatially clipped. If a future exporter removes the cores, visual clones of the existing footprint collider provide a clean proxy without modifying the collider or its geometry.

The ground conflict is mitigated with a small runtime confidence/height texture derived from retained, sufficiently opaque, upward-facing ground Gaussians. Cells are 0.5 m, within 3 m of the camera path, and within 0.65 m of the recorded camera height minus the accepted 1.135 m camera offset. Only procedural terrain/path fragments close to the inferred ground height (0.85 m) are visually suppressed. Suppression fades with native visibility and is absent when native rendering is hidden. Terrain and path geometry, Rapier colliders and character controller remain unchanged. Coverage is incomplete; edge seams and some procedural patches remain.

Diagnostic reversibility, without UI additions:

```js
window.bounverse.setReconstructionOverrides({filtersEnabled: false, groundMaskEnabled: false});
window.bounverse.setReconstructionOverrides({filtersEnabled: true, groundMaskEnabled: true});
```

`getState().reconstruction` exposes region target/opacity, resource distance, filter counts, ground coverage and clean/damaged fallback visibility. Materials are cloned at runtime and restored/disposed on scene replacement or streaming release.

## Shared contract coordination

No shared contract changes were made. The existing manifest fields and strict registered asset/mesh/collider matching remain valid. A future approved registration update must also review the sidecar reference transform, bounds and recorded camera path together; `sync:reconstruction` currently updates only the raw registration descriptor. Proposed future exporter metadata (capture validity, semantic sky/ground masks, clean core identifiers) requires separate agreement with Claude, not an unannounced campus.json schema extension.

See [iteration 05 report and matched screenshots](../qa_review/iteration_05/REPORT.md) for measured results and precise source cleanup requirements.
