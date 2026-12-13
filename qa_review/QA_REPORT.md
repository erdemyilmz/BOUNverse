# BOUNverse — independent Chromium QA audit

Date: 2026-12-13 (Europe/Istanbul). Target: **http://127.0.0.1:5173/**, the existing development server.

## Result

**Functional exploration works in sampled areas, but visual quality is not ready for a convincing campus demonstration.** The highest-priority issues are the native capture’s invalid peripheral imagery at the normal spawn and the torn triangle-mesh fallback. A conditional stair-route wall snag was reproduced and deserves separate gameplay investigation.

This audit produced **33 unedited 2560×1440 PNG screenshots**, raw browser evidence, a severity register, and an offline gallery. **No application code, contract, asset, pipeline file, or API configuration was changed. No fixes were implemented and no paid API calls were submitted.** Hashes of **285 application/contracts/campus/configuration files match before and after**; changed files: 0.

Open [the visual gallery](index.html), [machine-readable findings](findings.json), or [all screenshot files](screenshots/). Severity means: **P0** unusable/blocker; **P1** major defect in core experience/demo; **P2** localized functional or substantial fidelity issue; **P3** minor quality, diagnostic or budget concern. No P0 failure was observed. Risks and unverified geographic accuracy are explicitly labeled; they are not claims of confirmed misplacement.

## Severity-ranked register

| ID | Severity | Primary area | Problem | Evidence status |
| --- | --- | --- | --- | --- |
| QA-01 | **P1** | Rendering / reconstruction integration | Native capture periphery obscures the default campus view | Confirmed |
| QA-02 | **P1** | Reconstruction assets | Mesh fallback contains torn facades and suspended ribbons | Confirmed |
| QA-03 | **P2** | Physics / path and building geometry | Uphill stair route can drift into an adjacent building collider | Confirmed conditional snag |
| QA-04 | **P2** | Rendering / reconstruction integration | Opaque procedural ground cuts across photographic splat ground | Confirmed |
| QA-05 | **P2** | Rendering / streaming | Hard native/mesh visibility switch near 220 m | Confirmed |
| QA-06 | **P2** | Rendering / minimap UI | Minimap compresses north–south distances | Confirmed |
| QA-07 | **P2** | Geographical accuracy / vertical scale | Most building heights and all roof shapes remain unvalidated estimates | Documented uncertainty |
| QA-08 | **P2** | Reconstruction assets / materials | Procedural architecture and terrain materials remain extremely generic | Confirmed fidelity limitation |
| QA-09 | **P2** | Geographical accuracy / terrain | Coarse terrain cannot resolve campus terraces and small level changes | Accuracy risk; not survey-certified |
| QA-10 | **P2** | Physics / world boundaries | Sea surface is walkable and the tile edge permits falling | Confirmed prototype limitation |
| QA-11 | **P3** | Rendering / vegetation LoD | Broadleaf trees become cones and disappear abruptly with distance | Confirmed |
| QA-12 | **P3** | Performance budget | Heavy object/draw budget and duplicated reconstruction downloads | Risk, not a reproduced slow-frame failure |
| QA-13 | **P3** | Graphics settings / reproducibility | Initial Balanced shadows differ from reselecting Balanced | Confirmed |
| QA-14 | **P3** | Diagnostics | Rapier initialization and shader compilation emit warnings | Confirmed nonfatal warnings |

## Required coverage and functional results

| Check | Result | Evidence / interpretation |
| --- | --- | --- |
| WASD | Pass | W/S/A/D traveled 4.55 / 4.49 / 4.48 / 4.55 m in approximately 1 s plus deceleration; continuous movement, no panorama teleporting. |
| Mouse and pointer lock | Pass | Start exploring captured the pointer; mouse input changed yaw and pitch. Supplementary cardinal movement confirmed N-up axes. |
| Sprint and jump | Pass | Sprint covered 8.19 m in the 1 s sample; jump rose about 1.06 m at the 220 ms sample and landed grounded. |
| Building collision | Pass at sampled walls | Anderson extra 1.8 s push advanced only 0.008 m after contact. Explicit native-mode passage push stayed blocked with about 0.156 m of along-wall movement. |
| Terrain / hills | Pass in sampled region | Western hill traversal advanced about 17.6 m and climbed about 4.0 m; sampled grounded fraction 100%. This is not a proof that every terrain triangle is hole-free. |
| Stair descent | Pass | The selected 42.79 m route was descended, with all sampled states grounded. |
| Stair ascent | Conditional failure | Initial full trial stalled after 24.45 m. A repeated full trial stalled after 27.10 m with W held and building contact; another full trial traveled 50.06 m including overrun and passed. A shorter approach also passed. See QA-03. |
| Native reconstruction | Pass for decoding / visual switch | 524,288 Gaussians loaded. Mesh and splat were exclusive in matched-camera passage captures; separate collision remained functional. Periphery and blending remain severe visual issues. |
| Reconstruction/procedural transition | Functional continuity, visual failure | Continuous walking crossed the native range boundary, without physical teleportation; representation and photographic context pop abruptly. |
| Building placement / scale | Internal placement consistent; external scale unverified | 214 procedural building meshes match their published XZ footprint bounding boxes within 0.001 m. This checks coordinate application, not real-world survey accuracy. |
| Minimap | Axes pass; proportions fail | North/east/south/west input matched expected world directions. Display scaling compresses north–south geometry by 15.34%. Labels use nearest POIs, so the passage may say COFFEE 1863. |
| Water and edge recovery | Recovery pass; realism limitation | Standing/walking on sea is possible. After leaving the tile, the player fell and reset to spawn instead of being permanently lost. |
| Loading | Pass locally | Fresh-context DOMContentLoaded observation 157 ms, grounded player 1.253 s, native ready flag 1.951 s. Existing Vite server was already warm. |
| Browser errors | No uncaught failure | No page exceptions or failed HTTP responses in the primary run. Two nonfatal warnings were logged. |

**Audit correction:** the primary raw test named “Hamlin-Washburn separate collision in native mode” actually retained mesh mode. Its saved state makes that visible. It is used only as mesh-mode collision evidence. The explicit native-mode confirmation in [followup_results.json](followup_results.json) is the valid native collision check. Likewise, image 24’s initial filename says “confirmed” but its shorter stair retry passed; the actual conditional stall is image 29 and its contact log. These raw attempts are retained rather than silently rewritten.

## Rendering, geography and reconstruction are different problems

- **Rendering/integration:** native activation outside useful captured views, opaque ground occlusion, hard representation changes, minimap aspect ratio, foliage LoD and preset consistency. Do not infer that all of these come from the reconstruction asset.
- **Reconstruction assets:** incomplete/torn mesh facades, detached strips, native floaters/soft silhouettes and unseen surfaces, generic procedural facades and materials. A correct geographic transform does not repair these.
- **Geographic data/accuracy:** estimated height/roof profiles and coarse terrain remain uncertain. The audit found consistent application of the published horizontal positions; it did **not** establish that the OSM footprints, heights, vegetation positions or DEM match an as-built survey.
- **Physics/layout interaction:** the stair snag has direct contact with building **osm-way-162852678**, not a demonstrated native-splat collision or a universal Rapier stair-climbing failure. Clearance, drift and collider layout need isolation before assigning a precise root cause.

Anderson’s nominal height is 12 m while its complete mesh bounding height is 15.25 m. That includes its below-grade foundation/roof geometry; it is **not** by itself a 3.25 m scale error. The Hamlin–Washburn asset parent is still [200.052, -19.031, 80.545], and the native child uses the accepted recorded registration.

## Measured FPS and loading

Environment: **Chromium 160.0.8195.19 / Playwright 1.66.0**, headless Windows, ANGLE/D3D11 on **NVIDIA RTX 4080 Laptop GPU**. Viewport and WebGL canvas **2560×1440**, DPR 1. The untouched Balanced startup had shadows enabled at 2048². No CPU/network throttling or forced software rendering was used; the browser reported the hardware NVIDIA renderer.

FPS was measured independently with requestAnimationFrame timestamps after settling, over approximately 4 s per ground view; these are local high-end-machine observations, not ordinary-laptop or headed-browser guarantees. Primary performance samples were taken **before** diagnostic all-asset residency. Screenshot HUD values can differ because they use a different rolling sample window.

| Ground view / mode | FPS | P95 frame interval | Frames >50 ms |
| --- | ---: | ---: | ---: |
| spawn-native-ground | 74.3 | 16.6 ms | 0 |
| guney-meydan-mesh-ground | 102.9 | 11.3 ms | 0 |
| guney-meydan-native-ground | 98.9 | 11.3 ms | 0 |
| anderson-hall-ground | 70.6 | 16.7 ms | 0 |
| hamlin-washburn-mesh-ground | 168.4 | 8.4 ms | 0 |
| hamlin-washburn-native-ground | 144.2 | 8.4 ms | 0 |
| reconstruction-procedural-transition | 87.4 | 14.0 ms | 0 |
| northwest-hill-vegetation | 95.6 | 13.8 ms | 0 |

At the same passage camera, native mode was about **14.4% slower** than mesh in this run, while restoring substantially more photographic facade/context detail. Across the sampled ground views the range was **70.6–168.4 FPS**. No >50 ms frame occurred inside those short steady measurement windows; startup, streaming spikes, long-session stability and low-end GPUs were not exhaustively tested.

| Settings comparison at Anderson, same held camera | FPS | P95 | Shadows | Shadow map |
| --- | ---: | ---: | --- | --- |
| Anderson low | 78.3 | 16.5 ms | Off | 1024×1024 |
| Anderson medium | 68.1 | 16.8 ms | On | 1024×1024 |
| Anderson high | 69.9 | 16.7 ms | On | 2048×2048 |

All presets had the same 2560×1440 buffer at DPR 1. Medium/High FPS differences here are within normal run-to-run variation; do not conclude that High is faster.

The original SPZ transfer was **8,798,369 bytes**, local resource duration about **718 ms**. The fallback GLB was **5,607,024 bytes**, about **578 ms**, and its 2,288-byte collider about 12 ms. Native import/fetch/decode setup reported about **1.035 s**, versus about **0.794 s** for the mesh fetch/parse. Ready flags exclude later GPU shader warmup.

The ResourceTiming buffer reached its default **250 entries**. The recorded ~27.38 MB transfer sum is therefore a **partial full-tour lower bound**, not a startup total or a complete network budget. Native and fallback downloads were both observed, even with native visuals selected. No remote-deployment load-time conclusion is supported by a localhost run.

## Lighting, shadows and vegetation observations

Sunlight/hemisphere lights are present; mesh materials and terrain textures load. Procedural surfaces remain flat-looking relative to the captured stone and foliage. Native appearance is baked and does not match the surrounding relit PBR world.

A held-camera Low/High image comparison at Anderson found only **1 of 2,060,400 sampled world pixels** differing by more than 12 total RGB units. This establishes a negligible visible shadow change **at that view**, not a proven globally broken shadow renderer. A read-only runtime probe confirmed shadows enabled, a correctly updated **170×170 m** orthographic shadow projection, and cast/receive flags on Anderson’s MeshStandardMaterials. No shadow-camera “fix” was applied. More deliberately placed shadow-receiver cases would be needed to isolate the weak response. [Shadow evidence](shadow_probe_results.json), [Low](screenshots/30-shadow-low.png), [High](screenshots/30-shadow-high.png).

Western tree geometry is visibly repetitive: detailed round crowns become cones at 65 m and disappear at 190 m. Ground-level trunks/crowns and coarse terrain have a very different visual language from the native capture. Tree absence in full-campus aerials is influenced by camera-distance LoD; those images are not evidence of missing vegetation records.

## Finding details and reproduction

### QA-01 — P1: Native capture periphery obscures the default campus view

**Category:** Rendering / reconstruction integration. **Status:** Confirmed.

Fresh spawn and the central quadrangle show very large blurred semi-transparent splats, sky-colored shells and floating photographic fragments. The passage itself looks much better. This is a valid-range/containment and source-outlier problem, not evidence of a failed SPZ decoder or a newly incorrect geographic transform.

**Reproduce:** Load the normal URL, leave Original Gaussian Splat enabled, click Start exploring and look toward the reconstruction from the spawn. Compare mesh mode at the same location.

**Impact:** The initial view is dominated by invalid-looking imagery and the surrounding world is difficult to read.

**Evidence:** [00-cold-start-native](screenshots/00-cold-start-native.png), [01-spawn-native-ground](screenshots/01-spawn-native-ground.png), [03-guney-meydan-native-ground](screenshots/03-guney-meydan-native-ground.png), [08-reconstruction-procedural-transition](screenshots/08-reconstruction-procedural-transition.png), [21-unrealistic-native-outside-capture](screenshots/21-unrealistic-native-outside-capture.png)

### QA-02 — P1: Mesh fallback contains torn facades and suspended ribbons

**Category:** Reconstruction assets. **Status:** Confirmed.

The texture-baked facade geometry is stretched, faceted and incomplete. Detached-looking strips protrude into the sky and procedural surroundings. The core boxes fill only some unseen regions. These defects are visible in the existing triangle asset rather than being introduced by native Gaussian rendering.

**Reproduce:** Select Textured mesh; inspect the passage and look east from Güney Meydan. The aerial mesh view also exposes the cropped facade/core boundary.

**Impact:** The comparison and failure-fallback mode is visually unreliable, especially when the automatic range switch exposes it.

**Evidence:** [02-guney-meydan-mesh-ground](screenshots/02-guney-meydan-mesh-ground.png), [06-hamlin-washburn-mesh-ground](screenshots/06-hamlin-washburn-mesh-ground.png), [16-hamlin-washburn-above-mesh](screenshots/16-hamlin-washburn-above-mesh.png), [22-unrealistic-procedural-reference](screenshots/22-unrealistic-procedural-reference.png)

### QA-03 — P2: Uphill stair route can drift into an adjacent building collider

**Category:** Physics / path and building geometry. **Status:** Confirmed conditional snag.

Two of three complete bottom-to-top trials stalled after about 24.45 m and 27.10 m; another full trial and a shorter approach passed. In the instrumented stall, W remained held, pointer lock was active, the document was visible, and contacts included bldg-osm-way-162852678 with a nearly horizontal wall normal. This is not a universal inability to climb stairs. The exact split between path clearance, slope-induced lateral drift and collider extent remains unresolved.

**Reproduce:** At path osm-way-162767847, start near [58.138,154.829] in XZ, face toward [85.632,122.045] and hold W without steering. Watch near X=74–76, Z=134–137.

**Impact:** A visually navigable uphill route can stop the player unless they adjust their trajectory. Do not classify this as a globally misplaced building or a proven autostep-height defect.

**Evidence:** [12-staircase-upper-ground](screenshots/12-staircase-upper-ground.png), [29-stair-full-ascent-stall-1](screenshots/29-stair-full-ascent-stall-1.png)

### QA-04 — P2: Opaque procedural ground cuts across photographic splat ground

**Category:** Rendering / reconstruction integration. **Status:** Confirmed.

Beige path polygons and bright green terrain patches cover portions of the captured passage, court and ground. Hard depth/color seams remain even at the best capture viewpoint. The native and procedural lighting/material styles also differ markedly.

**Reproduce:** Visit the Hamlin–Washburn passage in native mode and inspect the lower half of the view and the court to the left.

**Impact:** Native facade detail improves, but the reconstructed scene does not blend convincingly into the walkable environment.

**Evidence:** [07-hamlin-washburn-native-ground](screenshots/07-hamlin-washburn-native-ground.png), [08-reconstruction-procedural-transition](screenshots/08-reconstruction-procedural-transition.png), [17-hamlin-washburn-above-native](screenshots/17-hamlin-washburn-above-native.png)

### QA-05 — P2: Hard native/mesh visibility switch near 220 m

**Category:** Rendering / streaming. **Status:** Confirmed.

At the west approach, native visibility changes between X≈-23 and X≈-17, Z≈80. A continuous walking test also records the switch. Mesh and splat visuals remain mutually exclusive, but the representation changes abruptly rather than blending. The 300 m asset-unload hysteresis does not provide a visual transition at the 220 m activation edge.

**Reproduce:** Approach eastward from [-24,80] in XZ with native mode selected. Observe the reconstruction as its visibility changes.

**Impact:** The scene changes appearance suddenly during otherwise continuous movement.

**Evidence:** [09-native-range-inside](screenshots/09-native-range-inside.png), [10-native-range-outside](screenshots/10-native-range-outside.png)

### QA-06 — P2: Minimap compresses north–south distances

**Category:** Rendering / minimap UI. **Status:** Confirmed.

The drawing buffer is 220×180 but the displayed canvas is 218×151. Vertical scaling is 0.8389 versus horizontal scaling 0.9909, compressing north–south distances by about 15.34% relative to east–west. Cardinal movement and N-up heading conventions passed; this is display distortion rather than an axis/projection reversal.

**Reproduce:** Compare the intrinsic and displayed minimap dimensions, or compare its building proportions with the overhead view.

**Impact:** Building shapes and relative directions/distances look skewed even though the underlying coordinates are consistent.

**Evidence:** [05-anderson-hall-ground](screenshots/05-anderson-hall-ground.png), [14-guney-meydan-above](screenshots/14-guney-meydan-above.png)

### QA-07 — P2: Most building heights and all roof shapes remain unvalidated estimates

**Category:** Geographical accuracy / vertical scale. **Status:** Documented uncertainty.

The supplied metadata records 210 default-derived heights, 4 OSM-tag-derived heights and 2 Atlas-based overrides among 216 buildings. All 216 roof shapes are flat/estimated. Browser geometry matches the published footprint coordinates; it does not establish the real buildings’ correct heights or roof profiles.

**Reproduce:** Inspect the massing around Anderson Hall and compare the geometry with metadata.buildings height/roof provenance.

**Impact:** Horizontal placement can be internally correct while the campus still has visibly generic and potentially inaccurate vertical proportions.

**Evidence:** [05-anderson-hall-ground](screenshots/05-anderson-hall-ground.png), [15-anderson-hall-above](screenshots/15-anderson-hall-above.png), [27-entire-campus-wide-above](screenshots/27-entire-campus-wide-above.png)

### QA-08 — P2: Procedural architecture and terrain materials remain extremely generic

**Category:** Reconstruction assets / materials. **Status:** Confirmed fidelity limitation.

Most buildings are plain extrusions without readable facade, doorway, window or roof detail. Ground cover is broad raster color regions with coarse edges; paths and stairs resemble pale ribbons. Vegetation is repetitive and low-poly. This is primarily missing asset/material fidelity, not evidence that Three.js failed to load a texture.

**Reproduce:** Inspect Anderson Hall from ground level and above, then the western hillside and central lawn.

**Impact:** Outside the small reconstruction, the result reads as geographic blockout rather than a recognizable architectural recreation.

**Evidence:** [02-guney-meydan-mesh-ground](screenshots/02-guney-meydan-mesh-ground.png), [05-anderson-hall-ground](screenshots/05-anderson-hall-ground.png), [13-northwest-hill-vegetation](screenshots/13-northwest-hill-vegetation.png), [15-anderson-hall-above](screenshots/15-anderson-hall-above.png)

### QA-09 — P2: Coarse terrain cannot resolve campus terraces and small level changes

**Category:** Geographical accuracy / terrain. **Status:** Accuracy risk; not survey-certified.

GEDTM30 is a 30 m source resampled to a finer grid. Broad slopes render and collide, but lawns, path shoulders, building bases and stair surroundings show simplified grades and sharp-looking joins. No independent as-built terrain survey was available to certify which individual grades are wrong.

**Reproduce:** Inspect the Anderson slope and the stair route west of the quadrangle; distinguish the source DEM resolution from the density of rendered triangles.

**Impact:** Terrace/stair fidelity and architectural ground relationships remain uncertain even where terrain following works.

**Evidence:** [11-staircase-lower-ground](screenshots/11-staircase-lower-ground.png), [12-staircase-upper-ground](screenshots/12-staircase-upper-ground.png), [15-anderson-hall-above](screenshots/15-anderson-hall-above.png), [27-entire-campus-wide-above](screenshots/27-entire-campus-wide-above.png)

### QA-10 — P2: Sea surface is walkable and the tile edge permits falling

**Category:** Physics / world boundaries. **Status:** Confirmed prototype limitation.

The player remains grounded and walks across the sea plane near [550,400] XZ. Walking east beyond the terrain edge near X≈628 then causes a fall; automatic recovery returns the player to spawn after roughly 2.5 s. Recovery works, but there is no convincing water interaction or boundary cue.

**Reproduce:** Inspect the coastal/sea region, walk east across the water, then continue from [626,400] past the tile edge.

**Impact:** The world behaves unnaturally at water and boundaries, although the player is not permanently lost.

**Evidence:** [20-water-coastline-ground](screenshots/20-water-coastline-ground.png), [26-sea-surface-walking](screenshots/26-sea-surface-walking.png)

### QA-11 — P3: Broadleaf trees become cones and disappear abruptly with distance

**Category:** Rendering / vegetation LoD. **Status:** Confirmed.

Runtime inspection shows broadleaf Cylinder+Icosahedron detail switching to ConeGeometry at 65 m and an empty level at 190 m. The silhouette/species change is noticeable. Trees absent in high aerial screenshots are largely this existing distance LoD, not proof that vegetation data is missing.

**Reproduce:** Move between the detailed western trees and their mid-distance representations; inspect the tree LoD levels.

**Impact:** Foliage continuity and realism suffer, especially on long views and inspection flyovers.

**Evidence:** [13-northwest-hill-vegetation](screenshots/13-northwest-hill-vegetation.png), [15-anderson-hall-above](screenshots/15-anderson-hall-above.png), [27-entire-campus-wide-above](screenshots/27-entire-campus-wide-above.png)

### QA-12 — P3: Heavy object/draw budget and duplicated reconstruction downloads

**Category:** Performance budget. **Status:** Risk, not a reproduced slow-frame failure.

Reported ground-view draw counters reach about 2,226 at Anderson, with thousands of resident/uploaded geometries after touring. The 8.80 MB SPZ and 5.61 MB fallback GLB both download. All measured steady samples remained fast on the RTX 4080 Laptop GPU; ordinary-laptop and remote-network performance were not established.

**Reproduce:** Review capture runtime counters and local ResourceTiming entries for the SPZ and fallback GLB.

**Impact:** Current high-end local FPS should not be treated as evidence of adequate performance on weaker machines.

**Evidence:** [01-spawn-native-ground](screenshots/01-spawn-native-ground.png), [05-anderson-hall-ground](screenshots/05-anderson-hall-ground.png)

### QA-13 — P3: Initial Balanced shadows differ from reselecting Balanced

**Category:** Graphics settings / reproducibility. **Status:** Confirmed.

The untouched Balanced startup uses a 2048×2048 shadow map. Selecting Balanced through settings uses 1024×1024; High uses 2048×2048. This makes the same visible preset label represent different shadow configurations.

**Reproduce:** Inspect the startup shadow map, then select Low followed by Balanced and compare the map dimensions.

**Impact:** Quality and benchmark comparisons are less reproducible unless the actual shadow size is recorded.

**Evidence:** [25-anderson-high-shadows](screenshots/25-anderson-high-shadows.png)

### QA-14 — P3: Rapier initialization and shader compilation emit warnings

**Category:** Diagnostics. **Status:** Confirmed nonfatal warnings.

The browser logs a deprecated initialization-parameter warning and an X3203 signed/unsigned shader warning. There were no uncaught page errors and no failed HTTP responses in the primary audit.

**Reproduce:** Inspect the browser console on a fresh load.

**Impact:** Diagnostic noise; no demonstrated gameplay or rendering failure was caused by these warnings.

**Evidence:** [Browser warnings](audit_results.json)


## Requested screenshot coverage

| Requested subject | Ground-level images | Above / overview images |
| --- | --- | --- |
| Güney Meydan / central quadrangle | [Mesh](screenshots/02-guney-meydan-mesh-ground.png), [Native](screenshots/03-guney-meydan-native-ground.png) | [Quadrangle above](screenshots/14-guney-meydan-above.png) |
| Hamlin–Washburn passage | [Mesh](screenshots/06-hamlin-washburn-mesh-ground.png), [Native, identical pose](screenshots/07-hamlin-washburn-native-ground.png) | [Mesh above](screenshots/16-hamlin-washburn-above-mesh.png), [Native above](screenshots/17-hamlin-washburn-above-native.png) |
| Anderson Hall and terrain | [Ground](screenshots/05-anderson-hall-ground.png), [High graphics](screenshots/25-anderson-high-shadows.png) | [Above](screenshots/15-anderson-hall-above.png) |
| Entire South Campus | — | **[Complete campus overview](screenshots/31-entire-campus-complete-boundary.png)**, [closer overview](screenshots/27-entire-campus-wide-above.png), [alternate](screenshots/28-entire-campus-alternate-above.png), [oblique](screenshots/19-campus-oblique-above.png) |
| Reconstructed/procedural transition | [Ground seam](screenshots/08-reconstruction-procedural-transition.png), [inside range](screenshots/09-native-range-inside.png), [outside range](screenshots/10-native-range-outside.png) | [Native capture from above](screenshots/17-hamlin-washburn-above-native.png) |
| Most unrealistic areas | [Spawn floaters](screenshots/01-spawn-native-ground.png), [mesh strips](screenshots/02-guney-meydan-mesh-ground.png), [water walking](screenshots/26-sea-surface-walking.png) | [Generic massing](screenshots/15-anderson-hall-above.png), [capture artifacts](screenshots/17-hamlin-washburn-above-native.png) |

Güney Meydan is identified here as the central lawn/quadrangle around the recorded inspection point [114,79] XZ, using the current campus layout. Its exact named boundary is not supplied as a landmark polygon in campus.json.

## Method, limitations and integrity

Normal WASD, mouse, sprint/jump and settings interactions were driven by Playwright. Test-only CDP debugger access positioned the player/camera for coverage and queried runtime diagnostics; no function bodies, application source, transforms on disk, or asset files were patched. Temporary camera hold was used for repeatable shots.

For aerial coverage only, all **244 streamed items** were marked resident in the isolated QA tab; normal distance streaming would otherwise omit remote buildings when the player/camera is high above them. This residency override was **not used** in the reported primary ground FPS windows. Aerial camera FOV was widened for the complete-campus frame; existing fog was not changed. Image 18 at Y=1080 is a retained fog-obscured attempt, not a valid placement overview; image 31 at Y=300/FOV 120° is the final complete overview. All 79 published campus boundary vertices were verified inside its frame, even assuming a conservative maximum terrain elevation of 28.3 m; all 244 streamed items were resident. Image 27 is a closer overview. No product fly mode is implied. All test browsers were closed, discarding these temporary inspection states.

The normal map, terrain, buildings and reconstruction were loaded from the existing local server. Primary HTTP failures: **0**; uncaught page errors: **0**. Nonfatal warnings: deprecated initialization arguments and an X3203 shader signedness warning. No paid endpoints, reconstruction jobs, asset generation, source-code fixes, or new application servers were invoked.

This was a sampled desktop Chromium audit, not an exhaustive route proof, cross-browser certification, GPU compatibility matrix, external survey, photogrammetric accuracy certification, or long-duration memory-leak test. Geometry/draw counters are diagnostic snapshots and can include shadow passes/internal Spark renders; they are not normalized cross-mode GPU cost measurements.

**Integrity:** [before hashes](source_hashes_before.json), [after hashes](source_hashes_after.json), final check in [findings.json](findings.json): 285 checked files, 0 differences. The browser cache and all QA scripts/results reside under qa_review only. Playwright was already installed; its Chromium binary was downloaded into qa_review/.browser-cache.

## Complete capture manifest

Every PNG below is 2560×1440. Coordinates are camera XYZ in local meters; all original images are unedited.

| Screenshot | Purpose / caveat | Camera XYZ | FOV |
| --- | --- | --- | --- |
| [00-cold-start-native](screenshots/00-cold-start-native.png) | Default spawn, native mode, untouched welcome overlay. | 142.69, -12.57, 111.60 | 70° |
| [01-spawn-native-ground](screenshots/01-spawn-native-ground.png) | Default spawn in native mode after mouse capture. | 142.69, -12.57, 111.60 | 70° |
| [04-anderson-wall-collision](screenshots/04-anderson-wall-collision.png) | Player held against Anderson Hall east facade; verifies solid wall. | 57.55, -8.43, 49.77 | 70° |
| [02-guney-meydan-mesh-ground](screenshots/02-guney-meydan-mesh-ground.png) | Güney Meydan central lawn, procedural/mesh reference. | 114.00, -17.53, 79.00 | 70° |
| [03-guney-meydan-native-ground](screenshots/03-guney-meydan-native-ground.png) | Same central quadrangle camera, native reconstruction extending into procedural surroundings. | 114.00, -17.53, 79.00 | 70° |
| [05-anderson-hall-ground](screenshots/05-anderson-hall-ground.png) | Anderson Hall and its east-facing slope/paths. | 75.00, -12.38, 49.00 | 70° |
| [06-hamlin-washburn-mesh-ground](screenshots/06-hamlin-washburn-mesh-ground.png) | Passage textured mesh reference, fixed camera. | 197.88, -13.61, 79.93 | 70° |
| [07-hamlin-washburn-native-ground](screenshots/07-hamlin-washburn-native-ground.png) | Identical passage camera, native 524,288-Gaussian SPZ. | 197.88, -13.61, 79.93 | 70° |
| [08-reconstruction-procedural-transition](screenshots/08-reconstruction-procedural-transition.png) | Ground-level join between native capture and procedural terrain/materials. | 165.00, -12.68, 140.00 | 70° |
| [09-native-range-inside](screenshots/09-native-range-inside.png) | West approach on opposite sides of native visibility radius; no source edits. | -17.00, -3.21, 80.00 | 70° |
| [10-native-range-outside](screenshots/10-native-range-outside.png) | West approach on opposite sides of native visibility radius; no source edits. | -23.00, -2.91, 80.00 | 70° |
| [11-staircase-lower-ground](screenshots/11-staircase-lower-ground.png) | Foot of the long stair route west of the quadrangle. | 54.32, -23.32, 159.47 | 70° |
| [12-staircase-upper-ground](screenshots/12-staircase-upper-ground.png) | Upper end after climbing the same stair route. | 74.37, -16.85, 136.55 | 70° |
| [13-northwest-hill-vegetation](screenshots/13-northwest-hill-vegetation.png) | Hillside and procedural vegetation, looking toward the western high ground. | -110.00, 15.86, -50.00 | 70° |
| [14-guney-meydan-above](screenshots/14-guney-meydan-above.png) | Central quadrangle from above. All assets made resident for inspection only. | 115.00, 180.72, 75.00 | 70° |
| [15-anderson-hall-above](screenshots/15-anderson-hall-above.png) | Anderson footprint, building mass and surrounding terrain from above. | 50.00, 95.72, 45.00 | 70° |
| [16-hamlin-washburn-above-mesh](screenshots/16-hamlin-washburn-above-mesh.png) | Hamlin–Washburn geometry and passage layout from above. | 200.00, 65.72, 80.00 | 70° |
| [17-hamlin-washburn-above-native](screenshots/17-hamlin-washburn-above-native.png) | Same aerial reconstruction view, untrimmed native SPZ. | 200.00, 65.72, 80.00 | 70° |
| [18-entire-campus-above](screenshots/18-entire-campus-above.png) | High-altitude inspection attempt at Y=1080: fog/sky obscures almost all geometry. Not used to judge placement. Use image 31 for the complete South Campus overview. | 15.00, 1080.72, 85.00 | 70° |
| [19-campus-oblique-above](screenshots/19-campus-oblique-above.png) | Oblique overview of campus relief and building height relationships. | 15.00, 430.72, 460.00 | 70° |
| [20-water-coastline-ground](screenshots/20-water-coastline-ground.png) | Sea/coastline ground inspection, no swimming mechanics assumed. | 550.00, -99.52, 400.00 | 70° |
| [21-unrealistic-native-outside-capture](screenshots/21-unrealistic-native-outside-capture.png) | Default approach outside the best capture corridor: large splat artifacts and transition quality. | 142.69, -12.57, 111.60 | 70° |
| [22-unrealistic-procedural-reference](screenshots/22-unrealistic-procedural-reference.png) | Same spawn view in mesh mode: baseline flat architecture/materials. | 142.69, -12.57, 111.60 | 70° |
| [23-native-mode-wall-contact](screenshots/23-native-mode-wall-contact.png) | Native mode explicitly verified while pressing against the Hamlin–Washburn footprint collider. | 196.33, -13.78, 82.28 | 70° |
| [24-confirmed-stair-ascent-obstruction](screenshots/24-confirmed-stair-ascent-obstruction.png) | Shorter uphill retry near the staircase. Despite the initial filename, this retry did NOT reproduce the stall; see image 29 and collision diagnostics for the confirmed conditional snag. | 83.56, -15.07, 125.29 | 70° |
| [25-anderson-high-shadows](screenshots/25-anderson-high-shadows.png) | High graphics at Anderson: material, sunlight and shadow inspection at a fixed ground camera. | 75.00, -12.38, 49.00 | 70° |
| [26-sea-surface-walking](screenshots/26-sea-surface-walking.png) | Player standing and walking on the imported sea surface with normal collision. | 555.40, -99.52, 400.00 | 70° |
| [27-entire-campus-wide-above](screenshots/27-entire-campus-wide-above.png) | Full South Campus boundary from above, 115-degree inspection camera at Y=250 m. Existing fog unchanged; all asset chunks resident only in this QA browser. | 15.00, 250.72, 85.00 | 115° |
| [28-entire-campus-alternate-above](screenshots/28-entire-campus-alternate-above.png) | Alternate full-campus overhead at Y=350 m/FOV 95, existing fog unchanged. | 15.00, 350.72, 85.00 | 95° |
| [31-entire-campus-complete-boundary](screenshots/31-entire-campus-complete-boundary.png) | Complete South Campus overview with verified boundary coverage. Test camera at Y=300 m/FOV 120 degrees; fog unchanged; all assets resident for inspection only. | 15.00, 300.72, 85.00 | 120° |
| [29-stair-full-ascent-stall-1](screenshots/29-stair-full-ascent-stall-1.png) | Full-route ascent stall with input/collision diagnostics. | 76.17, -16.38, 134.52 | 70° |
| [30-shadow-low](screenshots/30-shadow-low.png) | Identical held ground camera at Anderson, low graphics; comparison of actual shadow output. | 75.00, -12.38, 49.00 | 70° |
| [30-shadow-high](screenshots/30-shadow-high.png) | Identical held ground camera at Anderson, high graphics; comparison of actual shadow output. | 75.00, -12.38, 49.00 | 70° |

## Reproduction artifacts

- [audit.mjs](audit.mjs): primary controls, route tests, performance and 23 captures.
- [followup.mjs](followup.mjs): explicit native collision, range crossing, graphics presets, water/boundary recovery, complete-campus recaptures.
- [stair-repro.mjs](stair-repro.mjs): two complete ascent trials, held-input contacts, Low/High visual comparison.
- [shadow-probe.mjs](shadow-probe.mjs): read-only shadow projection verification.
- [overview.mjs](overview.mjs): final overview and 79-vertex campus-boundary coverage check.
- [audit_results.json](audit_results.json), [followup_results.json](followup_results.json), [stair_repro_results.json](stair_repro_results.json), [shadow_probe_results.json](shadow_probe_results.json): raw evidence, including failed and non-reproduced attempts.
- [Preliminary runtime-probe screenshot](diagnostics/initial-runtime-probe-1920x1080.png): an additional Full HD diagnostic image retained separately from the 33 QHD audit captures.

Run the scripts from the project root with the existing server on port 5173. They use the Chromium executable in qa_review/.browser-cache. These scripts are QA artifacts, not application changes.
