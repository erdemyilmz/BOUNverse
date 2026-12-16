# BOUNverse Step 17B — production integration and rendering QA

15 December 2026, Europe/Istanbul. **Implemented and tested in playable BOUNverse.** The original 187 MB collection is integrated, and Claude’s later 17A publication is also supported: seven building replacements, 30 registered library assets and genuine building indirect lightmaps. Production daylight remains the default; baked indirect is an optional experimental comparison.

[Open Production daylight](http://127.0.0.1:5173/?production=1&v=17b) · [Open baked building lighting](http://127.0.0.1:5173/?production=baked&v=17b). Start exploring with WASD/mouse. Ultra is optional in the existing settings; Balanced remains default. Architectural, NextGen, Photorealistic Preview and Reconstruction Comparison remain available.

## Actual evidence

- [Matched A–E gameplay comparison](comparison.html): 156 QHD screenshots, 26 matched viewpoints, including full rotations, sunny/shaded façades, close stonework/windows, grass, stairs, court/café and Bosphorus. [Camera parity](camera-parity.json) proves matching positions/angles and 68° vertical FOV.
- [Latest continuous QHD walking recording](publication17/walking-recorded/continuous-two-way-walk.webm): actual two-way keyboard traversal, turns, lawn and lateral movement, wall approach, passage/stairs, court/café and leaving/returning to coverage. No teleportation between route waypoints. Initial test setup and screenshot pauses remain in the unedited recording. Video encoding at 25 FPS is separate from renderer FPS.
- [Visual assessment](VISUAL_REVIEW.md), [implementation details](IMPLEMENTATION.md), [current asset hash audit](publication17/asset-audit.json), [source preservation](source-preservation-final.json).

## Comparison versions

A = original Architectural. B = preserved Step 16B NextGen. C = actual full 16A production collection under prior engine lighting. D16 = the same collection with improved daylight. Claude then published 17A during the interruption; **D17 and E17 use identical new seven-building geometry**, isolating the building bake. No D image is relabelled as E, and differences between the two asset publications are explicitly separated.

REPORT16’s neutral images use studio RoomEnvironment without outdoor sun, so they are not an outdoor exposure reference. Runtime calibration preserves sRGB albedo/linear normal, roughness and AO maps, source vertex colours and authored UV scale; it uses Neutral tone mapping at exposure 1, sun-suppressed HDR IBL, matched directional sunlight and restrained fog. Dry ground roughness avoids broad wet-looking highlights. Explicit glass receives dielectric reflections; dark openings are not indiscriminately converted to mirrors.

## What is integrated

The first phase verified all 60 original GLBs / 186,539,508 bytes, including four complete buildings, ground, 14 staircase visuals and all 25 original library entries. These are complete production models, not earlier masonry overlays. Geographic transforms apply exactly once; absolute-campus ground stays at the origin. Gates and unrelated legacy buildings remain available.

The later publication verifies **76 GLBs / 220.88 MB, 16 HDR maps, 7 building replacements and 30 library entries**. It adds inferred/partly observed neighbouring buildings, weathering and generic interior atlases. `alsoReplaces` hides the nested Dodge placeholder. New plane/umbrella-pine appearance variants reuse existing tree positions; no exact botanical identification or observed interiors are claimed.

Only evidenced placements request assets. Fifteen original library types were placed initially; the five later tree variants expand appearance support. Unsuited composite/display-row props and objects without position evidence are not scattered. Near/far vegetation is instanced, culled, wind animated and configurable. Grass excludes pedestrian/sports polygons. Library display rows use reversible module selection.

Fetch/decode concurrency is two, LODs have hysteresis, and inactive geometry releases after a grace period. Original visuals disappear only after verified replacements are ready. Infrastructure batching combines 848 small structure meshes into 11 batches. No heading-dependent scene replacement or overlapping photographic hybrid is introduced.

## Genuine indirect lighting and ground limits

The supplied UV2 RGBE lightmaps bind by exact GLB/texture hash, LOD and material. All declared building bindings for each active LOD are verified. Baked diffuse replaces ambient/hemisphere/IBL diffuse; dynamic direct sun and IBL specular remain. Baked occlusion disables the separate AO multiplier, and Production bypasses GTAO to avoid duplicate contact darkening. Async LOD replacements wait for their bake and shader compilation. Stable cache keys avoid program growth on comparison toggles.

**Ground is deliberately runtime-lit:** floor alignment changes source vertices by up to about 1.066 m against existing physical support, so `guney-ground` is excluded from the bake rather than falsely validating pre-deformation geometry. Building wall-foot bounce is also provisional where the bake’s ground differs. REPORT17 uses sky 0.95 / bounce sun 3, while runtime daylight calibration uses environment 1.15 / sun 2.8 with hemisphere fill on unmapped surfaces; exact whole-environment photometric agreement is not claimed. Required rebake/export corrections are appended to NEXTGEN_RENDERING_HANDOFF.md.

The cyan opening near (120.9, 55.5) lay inside a supplied paving-polygon hole. Coarse cuts had removed its visible terrain. Copies of only removed visual terrain triangles bordering holes now restore landscape appearance; the collision index cut is unchanged. Normals are generated for those source triangles. This does not pave over holes or create a route/collider. A focused browser probe and regression test verify the repair. Source floor winding is also repaired on resident copies, without rewriting GLBs.

## Sustained performance

Hardware: `ANGLE (NVIDIA, NVIDIA GeForce RTX 4080 Laptop GPU (0x000027A0) Direct3D11 vs_5_0 ps_5_0, D3D11)`. QHD 2560 × 1440, hardware WebGL2, headless Chromium with uncapped RAF cadence. Fifteen-second stationary windows follow settling, without video encoding; their vertical FOV is 62°. Matched screenshots and route traversal use 68°. These are renderer timings, not monitor-presented FPS.

| View | Mode | Preset | Mean FPS | Mean ms | p95 ms | p99 ms | >50 ms |
|---|---|---|---:|---:|---:|---:|---:|
| guney-meydan | production | medium | 262.7 | 3.81 | 5.60 | 8.40 | 7 |
| guney-meydan | production-baked | medium | 268.9 | 3.72 | 5.60 | 8.40 | 0 |
| guney-meydan | production-baked | ultra | 150.2 | 6.66 | 8.40 | 11.20 | 9 |
| passage | production | medium | 344.8 | 2.90 | 2.90 | 5.60 | 1 |
| passage | production-baked | medium | 342.2 | 2.92 | 3.00 | 5.60 | 0 |
| passage | production-baked | ultra | 220.8 | 4.53 | 8.20 | 8.40 | 0 |

### Continuous recorded exploration

| Direction | Sample seconds | Mean FPS | p95 ms | p99 ms | Worst ms | >50 / >500 ms |
|---|---:|---:|---:|---:|---:|---|
| forward | 60.3 | 95.0 | 16.60 | 41.70 | 541.6 | 45 / 1 |
| reverse | 37.6 | 78.1 | 19.50 | 58.20 | 310.9 | 42 / 0 |

The recording includes encoder overhead. Known screenshot pauses are excluded from RAF collection; real streaming/decode/compilation stalls are retained, including frames over 500 ms. No tail censoring is used. First-use uploads and LOD arrival can still hitch; the data does not claim a locked 60 FPS at every instant.

Initial unrecorded D16 traversal improved after replacing mask-material rebuilding with stable uniforms: forward 171.1 FPS / p99 16.6 ms; reverse 143.3 FPS / p99 22.2 ms, with no >500 ms frames. Before that fix the same route had p99 113.7 / 244.4 ms and 10 / 24 frames over 500 ms. Those traces remain under attempts/material-rebuild-hitches; they are separately labelled, not substituted for current E results.

## Loading, presets and memory

Fresh local-server run: player physically ready in **7.08 s**, current production geometry/grass/queued GLBs ready in **20.41 s**. The loader requested **91.94 MB in 30 unique GLBs**, not the complete collection. This is local-server timing with a fresh browser context and potentially warm OS disk cache, not an Internet download estimate.

Verified active bake bindings across the benchmark reference 107.36 MB across 14 distinct HDR files on disk (a binding-verified file budget, not a network-transfer measurement). Default daylight does not request those HDR lightmaps. Ultra alone adds the 20.7 MB 4K version of the same CC0 sky. Low/Balanced/High/Ultra use 1024-disabled / 2048 / 4096 / 8192 shadow maps where supported, anisotropy 2 / 8 / 16 / 16, different vegetation distances/density and building LOD distances. Return to Balanced releases the larger sky. [Preset evidence](presets.json) and [loading state](publication17/loading.json) include resource counts and heap diagnostics; WebGL object counts/JS heap are not claimed as VRAM byte measurements.

## Physics and regression

All 1,794 colliders retain identical shape arrays, positions, rotations, enabled/sensor flags and collision/solver groups across eight visual-mode samples in the final run: [full parity proof](publication17/geometry-proof.json). New model collider URLs are not activated; existing gameplay colliders remain independent. The final two-way route and court excursion pass. Six separate stair tests cover three routes up/down, and horizontal wall contacts stop forward motion. Existing browser smoke/streaming, full campus and Gaussian Splat regressions pass: [final checks](publication17/checks.json). Build and all **57 unit tests** pass.

Initial harness failures are retained: a null guard was missing for unloaded source roots in the fallback check; the campus test assumed the old Architectural status label; an initial smoke run got no movement after dataset replacement and passed on rerun. The tests now select Architectural explicitly for that pipeline assertion and restore page focus before keyboard input. Core collision/movement assertions were not relaxed. The final corrupted-GLB response is rejected while original building/colliders remain available: [fallback proof](publication17/fallback.json).

Read-only browser fixtures match current referenced campus models/colliders: [fixture parity](fixture-parity.json). The original 60 production GLBs, campus.json and topography remain byte-identical. Claude republished only the two original metadata files (manifest/LICENSES) and retained manifest.v16.json; those publisher changes are distinguished from engine writes. All files in the current publication remain unchanged across integration/testing.

## Remaining visual limits

The environment improves substantially but does not yet meet high-end contemporary-game realism in every view. Source material/stone repetition, simplified inferred interiors, alpha-card tree canopies and coarse distant terrain remain visible. Glass uses HDR reflections rather than live captures of nearby architecture. Some unrelated buildings remain simpler. Ground/bake agreement and numeric lighting calibration need the exporter follow-up above before bake mode becomes the default. See [ranked visual review](VISUAL_REVIEW.md).

The opposite-shore backdrop follows 4,287 OSM building footprints and mapped woodland areas fitted to the existing Copernicus terrain; heights/roofs/canopy locations are inferred. It is approximate scenery, not a digital twin. Water has dielectric Fresnel and wave normals, with no planar scene reflections. Source data, ODbL attribution and CC0/MIT credits are retained in frontend/public/environment/production/SOURCES.md and the unchanged publisher LICENSES.md. No paid APIs, paid assets or cloud GPU services were used.

## Final live-server check

The direct experimental baked URL passed in a fresh Chromium context against the running application, without campus fixtures: all 30 active building material bindings had UV2, linear encoding, intensity 1 and separate AO disabled. Four daylight/baked cycles held shader programs at 79 / 79 / 79 / 79, with no page errors. At this spawn/LOD selection, seven HDR responses transferred 41.70 MB of declared content; this is distinct from the 14-file multi-view benchmark budget above. See [live canary](publication17/live-canary.json).

The [read-only physical support reference](publication17/physical-support-reference.json) supplies existing floor triangles and a campus-height grid for the exporter follow-up. It is an engine reference, not a survey or authorization to change collisions; invisible collision ramps must not become visible staircase geometry.
