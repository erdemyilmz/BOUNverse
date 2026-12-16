# BOUNverse Step 18B — living environment and natural realism

Implemented and tested in the actual WebGL2 game. Production now has coherent GPU wind, authored branch weights, matching animated shadow materials, shadow-aware thin-leaf transmission, denser curved grass with spatial LOD and localized lawn microdetail. The reliable daylight mode remains default. This is an environmental rendering improvement; it does not claim that the remaining source assets are uniformly photorealistic.

[Open the live environment](http://127.0.0.1:5173/?production=1&v=18b) · [Developer wind controls](http://127.0.0.1:5173/?production=1&dev=1&v=18b). Open settings for zero wind, natural breeze, stronger gusts, direction and strength. All existing visual modes remain available.

## Actual visual evidence

[Matched comparison gallery](comparison.html): 16 before/after QHD viewpoints, including grass, trunk/canopy, front-lit/backlit leaves, Güney Meydan, passage, stairs, Rectorate, café, court and Bosphorus. The before app uses preserved Step 17B frontend code on an isolated local server with the same asset/geography publication. [Camera parity](camera-parity.json) verifies eyes, angles, 68° vertical FOV and quality. The two preset images show the Rectorate at Balanced and Ultra.

[Continuous Ultra QHD walking video](after/walking-recorded/continuous-two-way-walk.webm) includes stationary wind-off/on observation, repeated rotations, lawn/lateral exploration, passage, stairs, wall approach, court/café and a complete return. Setup/loading and inspection-camera relocations precede the route; there is no teleport between route waypoints or between forward and return traversal. The unedited video encodes 25 FPS; that is distinct from renderer FPS.

The held canopy crop has **zero changed pixels** with wind disabled. Breeze changes 312,637 of 1,665,000 crop pixels by more than 3 channel levels between samples; stronger gusts change 327,823. These image differences prove animation, not its subjective realism. Browser inspection finds 46 resident animated plant parts, 16 with authored `_wind`, each with matching custom depth/distance materials. [Wind image differences](wind-image-difference.json), [shader audit and states](after.json).

## Visual review and controls

[Visual assessment](VISUAL_REVIEW.md) ranks remaining defects and links the recording review sheets. [Wind settings UI check](wind-controls.json) verifies calm, breeze, stronger gusts and direction through actual input events; release mouse capture before opening settings.

## Animated shadow inspection

[Ground shadow comparison](shadow-review.jpg) and [compiled shadow audit](shadow-check.json) capture a held Ultra lawn view with wind off/on. The same world-space deformation reaches colour, directional-depth and distance materials; root anchoring remains unchanged. Individual fine lawn ribbons do not cast shadow maps.

## Continuous movement performance

Same actual route, Ultra, 2560×1440 and 68° vertical FOV. Keyboard/mouse steering and real collision response determine the trajectory; route-end positions are not imposed. Screenshot pauses are excluded from RAF collection; genuine long frames remain. Before/after unrecorded runs are the fair comparison; the encoder run is separately labelled. Single-run measurements have scheduling/cache variance.

| Run | Direction | Sample seconds | Mean FPS | p95 ms | p99 ms | Worst ms | >50 / >500 ms |
|---|---|---:|---:|---:|---:|---:|---|
| before walking-interactive | forward | 53.3 | 159.0 | 8.4 | 16.7 | 422.2 | 22 / 0 |
| before walking-interactive | return | 33.6 | 133.9 | 11.1 | 19.4 | 225.0 | 15 / 0 |
| after walking-interactive | forward | 53.6 | 162.8 | 8.5 | 13.8 | 136.1 | 4 / 0 |
| after walking-interactive | return | 33.3 | 144.8 | 11.1 | 16.7 | 77.7 | 2 / 0 |
| after walking-recorded | forward | 55.0 | 82.1 | 19.6 | 33.3 | 175.0 | 15 / 0 |
| after walking-recorded | return | 37.3 | 73.6 | 22.2 | 38.9 | 105.5 | 11 / 0 |

The current unrecorded route reduces the long-frame tail while carrying denser grass and animated foliage. It is not locked 60 FPS at every instant. Streaming speculation recorded 13 cache hits, 14 files fetched cumulatively (135.95 MB), with 5.52 MB still resident under a 48 MB compressed-buffer budget. These bytes are cumulative prefetch traffic, not startup size or GPU memory.

## Warm stationary performance

Each sample lasts 15 seconds after the selected assets settle; the figures are kept separate from walking. Actual renderer: `ANGLE (NVIDIA, NVIDIA GeForce RTX 4080 Laptop GPU (0x000027A0) Direct3D11 vs_5_0 ps_5_0, D3D11)`. All views are QHD, FOV 68. These high warm FPS values alone are not an environmental-quality verdict.

| View | Preset | FPS | p95 ms | p99 ms | >50 ms |
|---|---|---:|---:|---:|---:|
| guney-meydan | medium | 228.2 | 5.70 | 8.40 | 0 |
| guney-meydan | ultra | 147.0 | 8.50 | 11.20 | 0 |
| passage | medium | 350.4 | 2.90 | 5.60 | 0 |
| passage | ultra | 212.6 | 8.20 | 8.50 | 1 |
| tree-backlit | medium | 244.2 | 5.70 | 8.40 | 0 |
| tree-backlit | ultra | 230.2 | 5.80 | 8.40 | 0 |
| grass-close | medium | 198.5 | 8.40 | 11.00 | 0 |
| grass-close | ultra | 169.0 | 8.40 | 11.20 | 0 |

## Loading and scalability

Fresh-browser selected visual readiness gate: before **17.16 s**, after **22.54 s**. Physical walking was available after **7.21 s** in the after run. Both readiness gates require production buildings, ground and grass; these are local-server runs with a potentially warm OS/driver cache, not Internet download estimates. Added grass/preparation increases initial readiness time; this regression is reported instead of hiding it behind improved warm FPS.

One shared queue schedules new texture uploads across frames and precompiles colour/shadow programs before ownership changes. Library LODs gain hysteresis; upcoming building LODs can be prefetched from player motion. No collection-wide startup download is added. Current lawn: 72,068 resident clumps, 2,019 micro instances in 528 near/far tiles. Low/Balanced/High/Ultra retain configurable density, draw distance, filtering and shadows. Individual sub-shadow-texel lawn blades receive tree/building shadows but do not cast their own shadow maps.

[Implementation and limitations](IMPLEMENTATION.md) describe preparation, the 48 MB speculative budget and existing disposal. GPU texture compression was investigated but no KTX2 publication is present; existing embedded image/LOD assets remain unchanged. Texture/object counts and JS heap in JSON are not exact VRAM byte measurements.

## Physics, modes and source integrity

All 1,794 colliders have identical complete serialized shapes, vertices/indices/heights, transforms and collision settings across visual modes and wind-off/gust samples: [full collider proof](geometry-proof.json). Continuous traversal and court excursions pass for baseline, updated and recorded runs. All 62 unit tests, build, smoke/streaming, campus and Gaussian Splat regressions pass: [checks](checks.json). The final cancellation cleanup also passed a focused build, 62-test run and browser reload/streaming recheck: [final focused checks](final-focus.json). Unit tests verify contracts/shader invariants; actual screenshots/video evaluate appearance.

All 108 protected source files are byte-identical: [source preservation](source-preservation.json). Campus/topography, original GLBs, SPZs and published metadata were not overwritten. No new paid API, asset or cloud GPU job was used. Existing CC0/MIT/ODbL sources remain attributed in the unchanged asset licenses and renderer-owned sources file.

## What remains

- **Source trees and small plants:** source alpha cards, simple bark branches and repeated variants remain recognizable up close. Wind/shading improve them but cannot supply missing scanned branch structure. Clover/weeds are modest renderer-authored geometry, not botanical scans; some lawn views still read as a textured base beneath ribbons. Tree LOD silhouette changes remain possible; grass uses a gradual stochastic band rather than whole-tile switching.
- **Ground/lighting:** folded paving, stair/landing seams and small floor-edge openings from Step 17 remain. No corrected Step 18 ground/irradiance publication is available. Ground bake remains excluded; building bake remains experimental. Exact floor geometry and numeric sky/sun calibration must agree before promotion.
- **Microdetail publication:** existing soil/fallen-leaf assets and new seeded needle/weed detail are used. No newly published Step 18 moss/decal scan or replacement tree collection is claimed. The shared handoff specifies the needed metadata and licensing.
- **Atmosphere/reflections:** distant altitude haze and wind-linked dielectric water improve depth without obscuring the near campus. The backdrop is approximate mapped scenery with inferred heights. Unrelated buildings outside the detailed collection still appear as simple white fallback masses. Reflections are HDR-based, not planar reflections of nearby objects. Static HDR clouds remain; inconsistent moving cloud-shadow filters were not added.
- **Performance:** first-use uploads/decodes and video capture can still hitch. More elaborate grass costs fill/vertices; initial visual readiness is slower. The target is smooth exploration, not a claim of universally stable 60 FPS or uniformly high-end-game realism.

See [shared Claude handoff](../../NEXTGEN_RENDERING_HANDOFF.md) for wind attributes, source/LOD requirements and corrected indirect-light metadata.
