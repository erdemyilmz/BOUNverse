# Step 24B — rendering and 24A environment integration

21 December 2026. Local development application only; no public deployment.

**Result:** the court/terrace shading defect is fixed, the actual 24A package is integrated, and continuous pedestrian traversal and representation/preset collider parity pass. The environment is visibly more detailed, but **near-photorealism and uniformly stable 60 FPS have not been achieved**. Night illumination remains local rather than complete campus coverage.

Final media decoding/audio checks, source preservation and injected-outage fallback all pass. See the final audit sections below.

[Matched QHD images and footage](index.html) · [Detailed implementation audit](IMPLEMENTATION.md) · [Reproduction instructions](README.md) · [Raw final capture](final24.json) · [Modes/presets/duplicates/memory](mode-final24.json) · [Unrecorded traversal](walk-final24/walking-interactive.json)

## What changed and what the evidence supports

- **Court and terrace:** the largest angular dark patches were reversed normals caused by accumulating `computeVertexNormals()` into normalized Int8 storage after runtime ground adaptation. Allocating float normals fixes them without moving a vertex or collider. Shadow-disabled, neutral-material and normal-material controls distinguish this from shadow-map filtering. [Isolated correction](normal-correction.jpg), [baseline audit](before.json), [unit regressions](unit-final24.log).
- **Lighting:** retained Production's sun-suppressed HDR environment, Neutral/exposure 1, daylight IBL 1.15, direct sun 2.8 and hemisphere 0. Retained compatible baked-diffuse/AO guards and Production GTAO bypass. Added bounded practical lighting, a matching illustrative moon key/disc, lit court markings and actual published fixture-emission origins. The same-position default/off/half/restored night controls show the local contribution without changing exposure. Lamp powers and lunar illumination are illustrative, not calibrated photometry.
- **Atmosphere:** a shared height-integrated Rayleigh/aerosol approximation separates campus, wooded slopes, opposite bank and far hills. Its 140 m near exemption preserves local materials. It replaces, rather than adds to, uniform fog on the adapted materials. No global colour/saturation filter was introduced. A material-clone regression prevents near-building batches silently losing the atmospheric hook.
- **Water:** retained the non-repeating multi-direction normal spectrum, footprint filtering, Fresnel/glints, coastal tint and throttled context-only reflection. Added world-anchored, spreading, decaying wake history and small foam-crest displacement, plus hull/bow response. Actual published vessels are captured in [wake start](mode-final24/actual-vessel-wake-start.png) and [wake end](mode-final24/actual-vessel-wake-end.png). This is not a fluid simulation or a tessellated displaced ocean.
- **Vegetation and assets:** the actual package replaces nearby primitive crowns with the published branch/card/impostor library, adds near-shore facade relief, controlled PBR terrain coats and detailed campus props. Native campus trees and the five priority architectural models remain. Wind, per-instance LOD coverage, near caster falloff and ordinary frustum culling preserve unrestricted camera rotation. No heading-dependent scene switching was introduced.
- **Performance infrastructure:** verified 23A material batching was already active; added a 27-cell coarse hierarchy with reflection visibility, staged texture uploads, shared 24A texture Sources, bounded downloads/cache, precomputed instance matrices and partial instance-buffer updates. Fast paths skip unnecessary near haze and stable-LOD noise. These do not establish a universal FPS improvement: the final richer scene is slower than the baseline.

## Actual 24A publication and coverage

The final source is **`frontend/public/campus/production/env/v24/env24.json`**, not the provisional distant/v24 path. SHA-256: `732b64a3d7cfbd1f81a603a98fce83d139c3c656ae63181adc75203ca215f7fc`.

All **676 files** were registered and all **414 explicit publisher pins** verified. See [publication integrity](publication24-integrity.json). Registration is renderer-owned; geographical validation remains false. The publication and source-generation files were not edited.

| Layer | Integrated runtime behavior |
|---|---|
| Woodland | 102,169 published stride-8 instances, 18 variants. LOD1/2/3 resident fallbacks; LOD0 loaded only on approach. Single-sided foliage with authored duplicated back faces. Roots/pivots preserved after dequantization. |
| Previous vegetation | Primitive crowns within 5 km removed from active instance buffers only after readiness, originals retained. Canopy surface cleared within 1.6 km according to the publisher's actual reference implementation; retained beyond it. |
| Buildings | 59 bounded cells / 11,605 buildings replace exactly the 16 named 23A chunks. One LOD per cell, material batches, ready-before-swap. Actual COLOR_0 presence controls vertex colours. |
| Props | All 35 supplied poses and the absolute stair railing. Old furniture, hoops and matching railing batches are hidden only after readiness. Published emitter centres align the light pool. Source collider definitions are not instantiated again. |
| Terrain | Four licensed PBR layers, 46 distant control coats within 3 km and one outer-campus coat using existing vertices. A conservative playable rectangle retains existing campus materials, avoiding the published forest-floor patch and the grass sampler ceiling. |

The first complete probe transferred about **38.2 MB** of the approximately 85 MB collection, rather than preloading all LODs/control maps. The final mixed-view run can request additional LODs on approach. All four layers expose independent readiness/error/fallback state. See `environment24*.ts` and [shared handoff](../../NEXTGEN_RENDERING_HANDOFF.md).

Source licences/provenance are recorded in [24A performance and provenance](../../PERFORMANCE_ASSETS_24A.md), [environment contract](../../ENVIRONMENT_HANDOFF_24A.md), [vegetation contract](../../VEGETATION_HANDOFF_24A.md) and [geographic evidence](../../GEOGRAPHIC_EVIDENCE_24A.md). Scans are CC0; generated kit geometry is publisher project work; mapping derivatives retain their OSM/Overture/Copernicus attribution requirements. No replacement assets, reconstruction jobs or paid services were generated/requested by this integration.

## Actual gameplay and physics

Final Chromium / ANGLE D3D11 on NVIDIA RTX 4080 Laptop GPU, 2560×1440, DPR 1, High, 62° FOV. All stills use the original camera positions/pitches. UI is intentionally hidden in matched stills; this is not evidence of a blank minimap. Recordings retain the actual gameplay UI.

The full continuous route passes lawn, passage, stair/terrace connections, court and café in both directions. It uses actual W/A/D and mouse input after one initial placement, including lateral movement and repeated full rotations. No destination-to-destination teleports are used in the recording. All **617/617** unrecorded route samples were grounded/in bounds; the court detour also passed. Endpoint errors were 0.13 m / 0.17 m.

Ten visual modes and five preset selections passed with **1,796 colliders** and identical within-session static collider serialization. Native Gaussian decoding/comparison, missing-SPZ fallback, building/terrain collisions, movement, streaming and synthetic fallback suites pass. Allocator ordering differs across separate sessions, so raw collider hashes are compared within a session, not across independent runs.

The explicit overlap audit confirms the original furniture root is hidden, no old hoops remain visible, the old matching railing batch is hidden and all eligible old near-building batches are hidden. [Audit and preset budgets](mode-final24.json). Low/Balanced/High/Ultra maritime wake budgets are now correctly forwarded: 48/96/192/288; a unit test covers the prior missing forwarding.

## Performance and loading

Frame times are actual uncaptured RAF samples collected during traversal, excluding still-capture/bookend delays. They are not instantaneous HUD readings, video cadence or GPU-only timings. These are individual paired runs on a shared laptop, not repeated statistical benchmarks.

| QHD High continuous route | Mean FPS | p95 ms | p99 ms | Worst ms |
|---|---:|---:|---:|---:|
| Before / forward | 112.2 | 16.7 | 33.3 | 255.4 |
| Before / return | 96.2 | 19.5 | 36.2 | 116.7 |
| Final 24B + 24A / forward | **74.6** | **27.7** | 47.2 | 180.6 |
| Final 24B + 24A / return | **62.2** | **30.5** | 47.3 | 136.1 |

Final 12-second terrace holds: daylight 75.9 FPS / p95 30.6 ms; sunset 75.4 / 27.9 ms; night 75.8 / 33.3 ms. Main-frame counters were about **598–619 draws / 4.76 M triangles**, versus baseline 352–370 / approximately 4.46 M. The extra detail and per-cell/material submission cost are material. Existing first-visibility/LOD uploads and shader/GC stalls persist; stable 60 FPS is not an acceptance claim.

Local required gameplay readiness was **30.2 s** in the matched capture; all background/24A coverage was ready at **70.3 s**. A separate CDP network run measured local 29.2 s / full 64.1 s and **374.7 MB** encoded transfers by full readiness, including development JS, all existing campus/environment data and new assets. Gameplay is revealed before the background upgrade; these times are not additive. Older ResourceTiming subtotals had a finite entry buffer and are lower bounds; the final CDP ledger captures all requests.

Peak sampled walking JS heap: **1.28 GB** (decimal). End-of-mode CDP heap after GC was 295 MB plus 903 MB backing storage. Own-browser process accounting: approximately **6.18 GiB summed working set / 8.02 GiB private commit**, not unique physical RAM. Scene resource estimate: **3.94 GB**, including 450 MB buffers and 3.49 GB texture-storage variants; this includes resident/hidden scene resources and excludes targets, driver padding and dormant caches. It is not VRAM telemetry. NVIDIA's point sample was **4,731 / 12,282 MiB globally used/total**, including other desktop allocations. [Raw memory/network/device measurements](mode-final24.json).

Low/Balanced/High/Ultra functional checks pass; weaker-device FPS was not measured. Low shortens vegetation coverage, uses coarser initial assets, lower initial terrain arrays, fewer practical lights and no water reflection. Existing 23A city LOD selection remains initially campus-centred; it is not general offshore adaptive streaming.

## Remaining limitations ranked

| Severity | Category | Limitation / next action |
|---|---|---|
| High | Rendering/performance | Frame pacing and occasional Anderson/foliage-heavy dips remain. Profile submission and first uploads; consider larger but still bounded near-building batches and terrain-control array batching. Do not conceal this with capped/short FPS samples. |
| High | Rendering / missing lighting evidence | Night pools make the passage, terrace and mapped paths readable, but lawn and unlit facades remain dark. Obtain verified fixture photometry/coverage instead of raising exposure. |
| Medium | Source rendering assets | Cross-card/impostor aliasing, bright/grainy foliage edges at night, summer foliage versus winter reference photographs, repetitive facades, shallow/opaque windows and some near-bank CG character remain. Native campus trees retain the existing library; the optional species remap was not promoted. |
| Medium | Source geometry / geography uncertainty | Tall plinths, ref_b877 view-corridor occlusion and folded paving/seams need publisher review. No terrain or geographic positions were altered to hide them. Individual landscape trees and much urban detail are inferred, not surveyed. |
| Medium | Rendering approximation | Air/solar/lunar parameters are illustrative; no volumetric multiple scattering, measured weather, fluid wakes or complete water-surface displacement. Reflection excludes local campus/grass for cost. |
| Medium | Memory/streaming | 24A uses PNG/JPG rather than KTX2. Keep the present streaming/caches bounded; request publisher compressed variants before expanding residency. Initial 23A geographic LOD snapshot remains a limitation. |

## Retained unsuccessful experiments

`lighting-air-wake` failed a missing GLSL newline; `shader-fixed` exceeded the 16-fragment-sampler grass budget; runtime AO.R/roughness.G packing fixed it without changing source maps. `after` retained a repeated shared-material shader-hook failure; idempotence is now tested. `mode-accepted` omitted the PointLight reference required by Three's distance-material harness; the corrected colour/depth/distance harness passes, without generating or activating a replacement atlas. `complete` is the pre-final material-clone atmosphere run; `final24` is authoritative.

Intermediate timing regressions are retained in accepted/optimized ledgers. Two planned queues stopped at explicit PAUSE markers before starting another capture; active GPU captures were not edited or interrupted. The source stayed frozen during final capture/measurement. Do not rerun archived patch/publisher scripts as setup.

## Local use and rollback

Use the existing server: `http://127.0.0.1:5173/?production=1` (`dev=1` adds inspection). `legacyAssets24=1` retains v23 assets under new rendering. `legacyRendering24=1` restores old rendering paths. Physics, geography and source publications are unchanged by these flags. Public pages builds do not activate Step 24; deployment inputs were preserved and no publish action was taken. Ordinary private `dist` contains source/QA-inappropriate assets and must not be deployed as a public release.

## Final preservation and failure-path audit

[Source preservation audit](integrity.json) passes: seven protected campus/manifest/licence/deployment/old-registration digests, 755 v23 scenery files, 34 maritime files and all 676 v24 files match their pins. No Claude-owned source/publication was edited. [Frozen runtime hashes](final-source-hashes.json) and final-source/ preserve the exact tested frontend. The branch is codex/initial-import at e309b48c32cb29c81b8509215df617dcbbd839d5; it advanced externally from the original 873d863 between work sessions. This continuation created no commit, staging, reset, stash, cleanup or deployment.

The injected 24A manifest HTTP 503 passes: 54 old near-building batches remain visible, new incomplete layers stay hidden, and the player walks **7.85 m grounded/in bounds**. [Failure ledger](fallback-final.json), [actual fallback image](fallback-final/old-23-visuals-retained.png). The expected HTTP error is retained in the ledger rather than reported as an unexplained application failure. Collider counts during movement vary with the existing distance streamer (1,800–1,814 in the measured route); the 1,796 figure above is the fixed-pose mode/preset parity check.


## Verified media and visual review

All three QHD H.264/AAC files decode end to end, contain non-silent captured game audio and have no capture-write errors. Media are actual gameplay frames with timestamp resampling, not an offline reconstruction viewer or synthesized camera path. [Decode/audio/cadence ledger](media-verification.json).

| Recording | Duration | Distinct capture rate | Contact sheet |
|---|---:|---:|---|
| [Day: lawn, passage, stairs, court and return](video-day-final/walk.mp4) | 142.2 s | 10.36 frames/s | [Review](video-day-final/video-review.jpg) |
| [Night: passage/terrace/stairs/court, both ways](video-night-final/walk.mp4) | 98.6 s | 10.82 frames/s | [Review](video-night-final/video-review.jpg) |
| [Sunset: passage/terrace/stairs/court, both ways](video-sunset-final/walk.mp4) | 101.1 s | 10.26 frames/s | [Review](video-sunset-final/video-review.jpg) |

The encoded timeline is 15 FPS. Capture cadence is separate from renderer FPS. Original JPEG frames, recorded Opus master and route/rotation ledgers remain beside each video. The full-turn ledgers record approximately 6.282–6.284 radians per completed rotation.

Visual review of the matched sheets and all three chronological video sheets confirms: the large false ground-darkening patterns are removed, the detailed furniture/railings/hoops replace old versions, the passage and stair surfaces remain traversable, local night pools reveal surfaces without exposure changes, and the minimap is populated in actual gameplay. The strongest visual gains are court/terrace shading and prop detail; far skyline improvement is more modest, and native campus vegetation remains the existing library. Visible paving creases, opaque openings, night foliage grain and black unlit areas remain. Do not describe these results as finished photorealism.
