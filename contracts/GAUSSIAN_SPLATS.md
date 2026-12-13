# Hamlin–Washburn native Gaussian Splat integration

Initial native integration implemented and tested on 2026-12-13. **Iteration 05 supersedes the original visibility/fallback/ground policy below:** see [current region implementation](RECONSTRUCTION_REGIONS.md) and [matched QA evidence](../qa_review/iteration_05/REPORT.md). Historical initial-comparison measurements below are retained as context. No reconstruction assets, pipeline files, geographic transforms, or paid service state were modified.

## Actual source formats

| Source                                                                               | Inspection                                                                                                                                                                               |
| ------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `splats/seg_TMsyf4WBJ9Q_385-500s/atlas-seg_TMsyf4WBJ9Q_385-500s-20261213T122029.spz` | 8,798,369 bytes. Gzip stream; decompressed magic `NGSP`, SPZ version 2, 524,288 Gaussians, SH degree 0, 12 fractional position bits. This is the original native visual source.          |
| `models/reconstructions/seg_TMsyf4WBJ9Q_385-500s.glb`                                | 5,607,024 bytes, glTF 2.0 binary triangle mesh. Contains a texture-baked `atlas_facades` mesh (20,517 vertices) plus two procedural core meshes. This is the comparison/fallback visual. |
| `models/reconstructions/seg_TMsyf4WBJ9Q_385-500s_collider.glb`                       | 2,288 bytes, glTF 2.0 binary. Two extruded building footprint colliders. Always used for reconstruction physics regardless of visual mode.                                               |

The inspected file is not PLY, KSPLAT, or a point-cloud GLB. Its SH degree 0 means the source contains base color rather than higher-order directional harmonics. The renderer preserves the original SPZ; it neither converts nor writes it.

## Renderer evaluation

| Candidate                  | Compatibility and decision                                                                                                                                                                                                                                                                                                                                                                                                                    |
| -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Spark 2.4.0 — selected** | MIT; direct SPZ decode, typed `SplatMesh` as a Three.js scene object, WebGL2, ordinary `renderer.render(scene, camera)` integration. Installed peer requirement is Three.js >=0.180.0; this app uses 0.182.0. Its lifecycle fits the existing game loop and resource ownership. [Overview](https://sparkjs.dev/docs/overview/), [SplatMesh](https://sparkjs.dev/docs/splat-mesh/), [SparkRenderer](https://sparkjs.dev/docs/spark-renderer/). |
| GaussianSplats3D           | Three.js-based renderer; release 0.4.7 added SPZ compression support. A viable alternative with viewer/drop-in integration, but Spark's scene-object API was the more direct fit here. [Project](https://github.com/mkkellogg/GaussianSplats3D), [SPZ release](https://github.com/mkkellogg/GaussianSplats3D/releases).                                                                                                                       |
| Gaussian Splat Lite        | Maintained Three.js alternative with WebGL2/WebGPU, SPZ and streaming support. Viable, but a second rendering backend or renderer migration adds no benefit to this single existing capture. [Project](https://github.com/WilliamLiu-1997/Gaussian-Splat-Lite).                                                                                                                                                                               |

Spark is dynamically imported only when the registered reconstruction is needed. WebGL MSAA is disabled for both comparison modes, following Spark's performance guidance. All original Gaussians were rendered in the initial baseline; iteration 05 adds reversible GPU masks and outlier filtering; generated LoD and splat raycasting are disabled. Existing Rapier physics, terrain, lights, minimap, camera, movement controls and graphics settings remain in use.

## Exact geographic transform

Claude's GLB already has the accepted registration baked into its vertices, minus its published asset anchor. The original SPZ is still in the Atlas RUB / Y-up frame. Reusing only the GLB's identity rotation and scale on the raw SPZ would put it in the wrong place.

The frontend descriptor is generated read-only from `data/reconstructions/seg_TMsyf4WBJ9Q_385-500s/georef.json` and the published asset. It reproduces `pipeline/reconstruction/integrate.py::to_local`:

```
world XZ = 0.856524110862381 * Rot2D(-2.6627281907601756) * raw XZ
           + [202.95105114859183, 83.46061523748887]
world Y  = 0.856524110862381 * raw Y - 13.348837993376652
```

Three.js Y rotation has the opposite XZ sign, so the child SplatMesh uses Y rotation **+2.6627281907601756 radians**, uniform scale **0.856524110862381**, and translation **[2.8990511485918375, 5.682162006623347, 2.915615237488865]** relative to the unchanged asset parent **[200.052, -19.031, 80.545]**. Parent position, rotation, and scale are read directly from the runtime manifest. Unit tests verify this convention against the accepted source registration.

After a future approved registration change, run `npm run sync:reconstruction`. This rewrites only `frontend/src/reconstructions/hamlin-washburn.json`. It does not run alignment, regeneration, or any API request. A separately published matching collider is required for native mode to be offered.

## Initial controls and lifecycle (historical baseline)

Settings → **Hamlin–Washburn reconstruction**:

1. **Visit Hamlin–Washburn passage** uses a point and heading derived from the middle of Claude's recorded Atlas camera path, transformed by the accepted registration. Physics settles the player onto the existing ground.
2. **Visual representation** switches between original Gaussian Splat (default) and textured mesh without moving the camera or rebuilding collision.
3. **Hold camera for comparison** suspends physical drift and mouse look for repeatable captures. Movement or jumping releases the hold; reset also clears it.

The native SPZ loads near the registered asset (<220 m). Both splat and Spark GPU resources are released beyond 300 m or when the campus scene is replaced. The comparison GLB retains the existing streaming lifecycle. When the splat becomes ready, the entire lower-fidelity GLB visual, including its cores, is hidden. Its separate Rapier colliders remain. On decode/download failure the mesh remains visible, with a toast and a settings toggle to retry. No second reconstruction is added to the manifest.

## Initial matched-camera results (historical baseline)

Captured with Edge 159, ANGLE/D3D11 on an **NVIDIA RTX 4080 Laptop GPU**, 1440×1000 CSS pixels, device pixel ratio 1, Balanced graphics. Each mode warmed up for 1.8 seconds, then ran for 6 seconds; FPS is the final rolling 300 rendered frames measured with unclamped wall-clock frame times. These are local test observations, not a fixed hardware-independent performance claim.

| Mode         |  FPS | Asset initialization | Screenshot                                                  |
| ------------ | ---: | -------------------: | ----------------------------------------------------------- |
| Textured GLB | 59.7 |               1.16 s | [Mesh](../frontend/test-results/splats/mesh.png)            |
| Original SPZ | 56.3 |               1.43 s | [Gaussian Splat](../frontend/test-results/splats/splat.png) |

The exact camera position was **[197.8776092529297, -13.611547737121581, 79.9312515258789]**, yaw **-2.27422822559605 radians**, pitch **0**, vertical FOV **70°** in both captures. The test deep-compares both camera states and verifies mutually exclusive visuals. Both modes reported **1,361 Rapier colliders**.

Initialization is local fetch/parse time for the mesh and dynamic module import + local fetch + decode/setup for the splat. It excludes later GPU shader warmup. An earlier repeat measured 82.7/72.2 FPS and 1.24/1.31 s respectively; system/browser timing varies, so compare the raw recorded environment and samples. [Current iteration metrics](../qa_review/iteration_05/after.json).

The splat restores readable stone courses, arched windows, railings, trees and distant scenery. The texture-baked mesh shows stretched, faceted walls and omits much of that photographic context. Native rendering materially improves the view from the captured passage.

## Initial limitations (historical; see iteration 05 for current status)

- The original draft capture has floaters, soft silhouettes, incomplete/unseen surfaces, and artifacts away from the recorded walk. It is rendered intact rather than cropped or reconstructed again.
- Performance is view-dependent. A separate fresh-load spawn regression reported about 17–26 rolling FPS while startup frames were still in its sample history; the settled passage comparison above is not a campus-wide FPS guarantee. Large source splats viewed from outside the walk can add substantial overdraw.
- Existing opaque terrain and path ribbons respect normal depth testing and cover some captured ground, producing visible seams. Terrain/collider geometry was preserved as requested.
- Splat appearance is baked; it is not relit by campus sunlight and does not cast dynamic building shadows. Higher-order directional detail cannot be recovered from an SH0 source.
- The full SPZ stays resident near the passage. There is no newly generated streaming LoD; slower GPUs can use the mesh toggle or Low graphics.
- Geographic registration uncertainty and the footprint-based collider approximation remain those of Claude's audit. Switching visual representation does not improve their accuracy.
- The adapter is scoped to this audited capture. It does not automatically discover, place, or align unrelated splat files.

## Initial verification (historical baseline)

`npm test` passes six tests, including exact transform/anchor handling and agreement with Claude's accepted registration. `npm run build` passes. The normal movement/live-update and GLTF streaming/perimeter recovery browser suites pass. `npm run test:splats` verifies native 524,288-splat decoding, same-camera screenshots, mesh/splat exclusivity, identical collision counts, missing-SPZ fallback, and a byte-for-byte hash check of every source campus file. No paid API calls or new reconstruction jobs were made.

