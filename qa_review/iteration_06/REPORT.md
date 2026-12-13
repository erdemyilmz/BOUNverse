# BOUNverse iteration 06 — environmental rendering

2026-12-13, Europe/Istanbul. Existing development server: http://127.0.0.1:5173/.

## Result

**Procedural grounds now have real PBR surfaces; primitive/cone vegetation has been replaced with instanced branching tree models and multi-view canopy LOD. HDR daylight, material/contact AO and consistent shadow presets improve the environment without changing geography or the Gaussian Splat pipeline.**

[Open the matched before/after viewer](index.html) · [asset source URLs and licenses](../../frontend/public/environment/ATTRIBUTION.md) · [rendering configuration](../../contracts/ENVIRONMENT_RENDERING.md) · [PBR material calibration](materials.png).

No paid APIs, AI image generation, new photographic reconstructions or building geometry redesign were used. Rendering assets live separately under frontend/public/environment/. Native decoding, accepted transforms, region-aware containment, outlier filtering, ground masking and independent colliders remain active.

## What changed

| Area | Final implementation |
| --- | --- |
| Grass | ambientCG Grass004 color, OpenGL normal, roughness and AO at **1.4 m** repeat; 15 m macro texture and gentle tint variation break up uniform fields. Dry roughness remapping retains map variation while removing excessive HDR sun glints. |
| Paving | Poly Haven cobblestone at **1.5 m**, slate/stone pavement at **2 m**, asphalt at **3 m**, concrete at **2 m**. World-metre projection handles the source's stretched/zero UVs. Existing path types select finishes; concrete is supported for explicit pedestrian/concrete types and was separately GPU-tested, rather than inferred as a surveyed campus finish. |
| Vegetation assets | Six reusable GLBs: two broadleaf, two flattened umbrella-pine-like needle-canopy and two conifer appearances. EZ-Tree 1.1.0 MIT geometry/foliage, plus CC0 PBR bark. Detailed models contain **9,760–15,532 triangles**. All **1242** supplied plant anchors are retained. Unknown records receive seeded appearance variation, not botanical identification. |
| Vegetation LOD | Instanced branches/alpha foliage near the camera; branch skeleton and canopy-boundary/tip cards retained at mid distance while interior leaves thin; **eight directional plus one canopy view** from the same model at distance. Complementary screen-door bands smooth LOD changes. No cone or empty 190 m level remains. Far visibility fades between 620 and 760 m. |
| Lighting and atmosphere | CC0 partly cloudy HDR sky plus PMREM image-based light, warm directional sunlight, restrained hemisphere fill and longer atmospheric perspective. Forward rendering remains in use; no depth-override/post-processing pass is imposed on Gaussian Splats. |
| Shadows and AO | 2048 Balanced / 4096 High PCF shadow maps with a tighter local frustum and texel-sized target steps. Real nearby foliage casts alpha-tested contact shadows. Source AO maps plus localized footprint/trunk indirect-light occlusion strengthen contacts. Low disables cast shadows/contact AO. |
| QA-13 | One qualitySettings/setQuality policy drives startup and reselecting presets. **Initial Balanced exactly matches reselected Balanced**, including map size, frustum and enabled state. |
| Resource lifecycle | Shared texture/material caches and instanced vegetation batches are released with the world. Cached paving materials survive individual streamed stair unloads. Campuses with no vegetation skip tree asset downloads entirely. |

Color maps use sRGB; normal/roughness/AO maps use linear data. Grass roughness is calibrated to 0.82–1.0, asphalt/concrete to 0.8–1.0 and stone/cobble to 0.68–1.0, preserving the source maps' relative variation. No terrain displacement was introduced.

## Matched original QA cameras

The nine cameras come directly from the independent original [QA audit](../QA_REPORT.md), including Güney Meydan, Anderson Hall, western hillside, the passage, the transition and aerial views. The **before** baseline is the containment-fixed prototype captured at the start of this iteration; **after** is the final environmental renderer. Position, yaw, pitch, FOV and reconstruction parent transform deep-match in all nine pairs.

Screenshots are unedited **2560×1440 PNGs**, DPR 1. The inspection/ JPEGs are resized review conveniences and are not the authoritative matched images. Camera holds/CDP positioning are QA-only; normal gameplay controls are preserved. Aerial captures force regular mesh chunks resident in that QA browser for coverage.

Claude independently changed published geography during the task. Both paired runs route campus reads to the same archived bytes under inputs/campus/. That archive isolates rendering changes without overwriting the live dataset or changing production routing. Existing regression suites also ran against the current live published campus.

### Balanced performance

Chromium 160 / Playwright 1.66, ANGLE D3D11, NVIDIA RTX 4080 Laptop GPU. Each camera warms for 4 s, then an independent requestAnimationFrame sampler measures 4 s. The in-game overlay uses a different rolling window. Values below are observed local samples, not hardware-independent guarantees or statistically isolated speedups. Concurrent pipeline/system load and GPU warmup differed between sessions; compare the raw samples as well as FPS.

| Camera | Before FPS | After FPS | p95 frame ms before / after | Matched PNGs |
| --- | ---: | ---: | ---: | --- |
| Normal spawn | 41.0 | 73.5 | 33.3 / 19.5 | [before](before/01-spawn-native-ground.png) · [after](after/01-spawn-native-ground.png) |
| Güney Meydan — ground | 60.4 | 118.8 | 25.0 / 13.7 | [before](before/03-guney-meydan-native-ground.png) · [after](after/03-guney-meydan-native-ground.png) |
| Anderson Hall — ground | 38.2 | 62.5 | 38.8 / 22.1 | [before](before/05-anderson-hall-ground.png) · [after](after/05-anderson-hall-ground.png) |
| Hamlin–Washburn passage | 73.1 | 203.9 | 19.5 / 8.4 | [before](before/07-hamlin-washburn-native-ground.png) · [after](after/07-hamlin-washburn-native-ground.png) |
| Reconstruction/procedural transition | 50.6 | 86.4 | 27.8 / 16.7 | [before](before/08-reconstruction-procedural-transition.png) · [after](after/08-reconstruction-procedural-transition.png) |
| Western hillside | 55.2 | 97.5 | 27.7 / 14.0 | [before](before/13-northwest-hill-vegetation.png) · [after](after/13-northwest-hill-vegetation.png) |
| Güney Meydan — above | 34.2 | 55.3 | 38.8 / 25.1 | [before](before/14-guney-meydan-above.png) · [after](after/14-guney-meydan-above.png) |
| Anderson Hall — above | 60.7 | 109.0 | 22.3 / 14.1 | [before](before/15-anderson-hall-above.png) · [after](after/15-anderson-hall-above.png) |
| Hamlin–Washburn — above | 71.3 | 131.6 | 19.6 / 11.2 | [before](before/17-hamlin-washburn-above-native.png) · [after](after/17-hamlin-washburn-above-native.png) |

### Graphics presets

Each number links to its QHD screenshot at the same original camera. Preset changes retain the camera and collider count.

| Camera | Low FPS | Balanced FPS | High FPS |
| --- | ---: | ---: | ---: |
| Güney Meydan — ground | [117.4](presets/low-03-guney-meydan-native-ground.png) | [108.4](presets/medium-03-guney-meydan-native-ground.png) | [103.4](presets/high-03-guney-meydan-native-ground.png) |
| Anderson Hall — ground | [55.3](presets/low-05-anderson-hall-ground.png) | [64.3](presets/medium-05-anderson-hall-ground.png) | [59.9](presets/high-05-anderson-hall-ground.png) |
| Hamlin–Washburn passage | [209.2](presets/low-07-hamlin-washburn-native-ground.png) | [199.6](presets/medium-07-hamlin-washburn-native-ground.png) | [207.6](presets/high-07-hamlin-washburn-native-ground.png) |
| Western hillside | [96.4](presets/low-13-northwest-hill-vegetation.png) | [98.5](presets/medium-13-northwest-hill-vegetation.png) | [88.5](presets/high-13-northwest-hill-vegetation.png) |

| Budget | Low | Balanced | High |
| --- | --- | --- | --- |
| DPR cap | 1 | 1.5 | 2 |
| Directional shadows | Off | 2048, 55 m half-width | 4096, 85 m half-width |
| Full / mid tree distance | 24 / 85 m | 42 / 130 m | 65 / 190 m |
| Anisotropy | 2 | 8 | 16 |
| Footprint/trunk contact AO | Off | On | On |

In the final paired run, tree model/texture setup measured **2.53 s** and HDR/PMREM setup **1.62 s**. Grounded startup was 2.08 s before / 3.62 s after. These are overlapping local asynchronous tasks, not additive durations; later GPU warmup and screenshot time are excluded. Rendering assets are local, and normal exploration does not trigger a loading screen or teleport. First-use shader/texture work can still cause startup stutter. Raw per-view draw, triangle and resource counters are included in the environment snapshots.

## Validation

| Check | Result |
| --- | --- |
| npm test | PASS — 15 tests, including original registration checks and new material units, deterministic appearances, continuous LOD coverage and preset budgets |
| npm run build | PASS — TypeScript and Vite; existing large-bundle warning remains |
| npm run test:browser | PASS — WASD, mouse capture, sprint, jump, building collision, live scene replacement, GLTF streaming/unload/reload, safety terrain and perimeter collisions |
| npm run test:campus | PASS on current published data — terrain, walking/landing, minimap/source metadata, reset and synthetic fallback; campus hashes stable during final test |
| npm run test:splats | PASS — 524,288 native decoding, identical-camera comparison, independent colliders, contained visibility and missing-SPZ clean fallback; source hashes stable during final test |
| Five PBR types | PASS — color, normal, roughness and AO maps render without shader errors, including concrete in the calibration scene |
| QA-13: initial Balanced equals reselected Balanced shadow settings | PASS |
| Tree replacements retain every supplied plant position and use multiple appearances | PASS |
| low retains camera and physics: 03-guney-meydan-native-ground.png | PASS |
| medium retains camera and physics: 03-guney-meydan-native-ground.png | PASS |
| high retains camera and physics: 03-guney-meydan-native-ground.png | PASS |
| low retains camera and physics: 05-anderson-hall-ground.png | PASS |
| medium retains camera and physics: 05-anderson-hall-ground.png | PASS |
| high retains camera and physics: 05-anderson-hall-ground.png | PASS |
| low retains camera and physics: 07-hamlin-washburn-native-ground.png | PASS |
| low retains native photographic reconstruction | PASS |
| medium retains camera and physics: 07-hamlin-washburn-native-ground.png | PASS |
| medium retains native photographic reconstruction | PASS |
| high retains camera and physics: 07-hamlin-washburn-native-ground.png | PASS |
| high retains native photographic reconstruction | PASS |
| low retains camera and physics: 13-northwest-hill-vegetation.png | PASS |
| medium retains camera and physics: 13-northwest-hill-vegetation.png | PASS |
| high retains camera and physics: 13-northwest-hill-vegetation.png | PASS |
| Environment maps/models and shaders load without errors | PASS |
| Rendered terrain and stair positions/indices match original GLB bytes | PASS |

The sampled geometry test checked **19/19 terrain/stair meshes**: rendered position and index buffers match the original archived GLB bytes. Some source GLBs omit normals and rely on flat source materials; the renderer adds an in-memory normal attribute for PBR shading. No position/index, terrain elevation, staircase shape, footprint or collision mesh is rewritten.

The smoke/streaming harness now explicitly waits for Chromium pointer lock before sending movement keys, and waits for new asynchronous environmental assets before fixed-duration movement budgets. A previous zero-travel failure came from input arriving before pointer capture. Original movement thresholds and collision bounds were retained.

## Ownership and concurrent source updates

No renderer action writes into public/campus/, pipeline/ or data/. Original SPZ, reconstruction mesh and collider hashes still match the initial archive. Of 282 initially published files checked at completion, **24 changed externally** during the known concurrent geographical work. These are recorded individually in [source_integrity.json](source_integrity.json); do not attribute those geography/stair updates to this renderer. The final live-campus and native regression runs independently passed their own before/after source hash assertions.

No shared campus schema change was needed. Source URLs, original authors where provided, license files, source download checksums and derived asset hashes are in [sources.json](../../frontend/public/environment/sources.json). Poly Haven and ambientCG assets are CC0; EZ-Tree geometry/leaf imagery is MIT with its full notice retained.

## Remaining limitations

- Existing building shells, unvalidated roof forms and coarse terrain still limit overall architectural realism. Those data/geometry concerns were intentionally left to the separate geographical work.
- Photographic SH0 splats retain baked lighting and cannot receive the procedural sun/ambient relighting or cast equivalent dynamic building shadows. Existing capture floaters, incomplete surfaces and ground-mask seams remain; containment was not weakened.
- Distant trees are view-sampled impostors. They preserve the authored canopy outline better than cones, including overhead views, but approximate parallax and can change silhouette when selecting another view. Mid LOD thins interior foliage. Foliage is static, with no new wind or subsurface scattering simulation.
- PCF shadows can show texel structure at close range, especially on dense foliage. Contact AO is a local proximity approximation, not screen-space/global-illumination AO. Far tree impostors do not cast directional shadows.
- High can draw several million vegetation triangles and allocate a 4096 shadow map. Low reduces geometry/shadow cost but still uses the same locally stored 1K PBR textures. Startup/model setup is heavier than primitives; memory/slow-device performance needs separate hardware profiling.
- Finishes and unknown tree appearances are artistic defaults. They are not claims about surveyed path materials or exact campus species. Concrete support is not a license to silently reinterpret untyped geography.

## Evidence and reproduction

- [Before raw measurements](before.json), [after raw measurements](after.json), [preset/geometry checks](presets.json), [material check](materials-check.json), [verification](verification.json).
- [Movement/streaming log](regression-browser.log), [current campus log](regression-campus.log), [native splat log](regression-splats.log), [unit log](unit-tests.log), [build log](build.log).
- [Before PNGs](before/), [after PNGs](after/), [all preset PNGs](presets/), [asset calibration](materials.png).

From the project root, with the existing Vite server running, run node qa_review/iteration_06/replay.mjs after and node qa_review/iteration_06/presets.mjs presets. Those replay the fixed dataset and original camera poses. Do not overwrite the supplied before baseline by rerunning it on the new frontend. Asset authoring and configuration details are in the linked rendering guide.
