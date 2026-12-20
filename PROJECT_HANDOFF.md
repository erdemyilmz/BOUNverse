# Current continuation · Step 23B local Bosphorus integration · 20 December 2026

[QA and limitations](qa_review/iteration_23b/QA_REPORT.md) · [Matched screenshots / continuous footage](qa_review/iteration_23b/index.html) · [Final mode/preset parity](qa_review/iteration_23b/mode-regression-final.json) · [Walking measurements](qa_review/iteration_23b/walking-metrics.json) · [Publisher coordination](NEXTGEN_RENDERING_HANDOFF.md)

The near-photorealistic browser-campus objective remains open. Local Production daylight now includes the actual 23A shore meshes/canopy/bridges/waterfront, improved water and sparse civilian maritime traffic. The public deployment and release inputs were preserved; nothing was pushed or deployed. **Do not deploy ordinary dist or QA media.** The 22D public 1 GB guard and rights decisions below still apply.

Play the existing local server at http://127.0.0.1:5173/?production=1. Add dev=1 for inspection. The existing listener was PID 29124 when checked during this task; verify its current identity rather than killing/restarting it. Existing visual modes remain. Experimental clear morning, sunset, blue hour and separate Bosphorus night are in the existing selector. ?production=morning/sunset/bluehour opens those profiles; ?production=night retains original Anderson evening. ?legacyScenery23=1 keeps 22A scenery with new water, while ?legacyEnvironment23=1 restores the pre-23B environment for comparison.

## Current runtime additions

- `bosphorus-water.ts`: non-tiled multi-frequency world-space normal spectrum, footprint filtering, dielectric BRDF/glints, roughness, coastal tint, wakes and a throttled half-float planar reflection. The pass includes sky/geographic scenery/boats, excluding local campus/grass. Low off; Balanced 384×216/3 Hz; High 640×360/5 Hz; Ultra 960×540/8 Hz. Waves are normal-only, not a tessellated displaced ocean or measured bathymetry. Independent physical water/navigation remain untouched.
- `atmosphere23.ts`: optional Rayleigh/Mie sky, sparse clouds, sun-free cached PMREM and geographically plausible illustrative solar directions. Four entries are bounded; no continuous IBL recapture. Original daylight remains Neutral/exposure 1, IBL 1.15, sun 2.8, hemisphere 0. Original evening is retained. Experimental twilight/night disable daytime bakes. HDR rotation is restored when returning from a custom profile.
- `distant23.ts`: renderer-owned immutable registration over the exact 22A base digest. It loads one available LOD/chunk after local readiness, expands normalized quantized attributes before node matrices, bakes compatible texture transforms into runtime UV copies, shares 28 materials/22 texture clones, and merges material/4 km cells (1 km canopy). Incompatible map transforms stay separate. Canonical texture images survive staging; unused decoded ImageBitmaps are closed. The old box/crown/bridge visuals stay until replacements are prepared. Existing sea/terrain/non-bridge landmarks remain. No new colliders.
- `maritime23.ts`: actual `vessels[]`/+X-bow/waterline/knots contract, verified byte/hash loading, safe source-polyline sections, curve/beam checks, on-demand LODs, bounded visibility/simulation, heave/roll, night emissive extras/approximate navigation arcs and shader wakes. Near simulation per-frame, 4 Hz beyond 2 km, 1 Hz beyond 4 km. Cached wakes stay present between simulation ticks. Current fleet: motor_passenger, ferry_bosphorus, cargo_general. Northbound transit rejected by clearance; no invented shortcut. This is simulated scenery, not live AIS or physical shipping.
- Orchestration remains in production-atmosphere.ts, environment-lighting.ts, production-world.ts and main.ts. Three.js WebGL2 + Spark 2.4.0, scene-transition.ts, Rapier support/ramps/boundaries, native splat containment, minimap and controls are preserved. No heading-based whole-world representation switching.

## Actual publications and ownership

Read ENVIRONMENT_HANDOFF_23A.md, GEOGRAPHIC_EVIDENCE_23A.md, PERFORMANCE_ASSETS_23A.md, MARITIME_HANDOFF_23A.md, the actual source metadata and the final shared handoff. The publisher did not change production/manifest.json. Codex registrations at frontend/public/environment/distant23/index.json and maritime23/registry.json select optional new visuals without writing publisher data. The distant registration pins 755 files over base descriptor ebcabadb94b68de73269d340b8ca72420d9a8e8f8e8616216a35bd39a50f3d82. The final maritime manifest is **a483b2a0c9d182141737910a78c185620de8121fd00c58dcfd7456a3db95e936**. It supersedes initial 8e034a08. Claude republished while QA ran; the guard rejected the changed bytes, the next GPU run was paused, all 33 GLBs/routes were checked and the final revision was repinned/tested.

Preserve pipeline/, data/, campus/** and publisher experiments. Renderer source, environment/** and QA are Codex-owned. Shared contracts/handoffs are coordination surfaces. Do not change campus.json, terrain positions, physical support or original GLBs/UVs/textures. Future publications should use immutable revision URLs or atomic file/manifest publication. A changed digest needs deliberate verification/registration, not bypassing the guard. Optional v23 campus masonry/roof assets remain candidates pending their exact LOD/material/bake review.

## Verification and current limits

94 unit tests, final private build and standard browser/streaming, campus and splat suites pass. Final ten-mode and five-preset checks pass with the actual fleet, 1,796 colliders and identical within-session static collider serialization. Allocation order differs between sessions, so do not compare raw unordered collider hashes across independent runs. Both actual continuous routes/court visits pass in each direction; all 1,321 matched unrecorded samples were grounded/in bounds. Final stills, daylight and blue-hour recordings pass. The injected new-scenery HTTP 503 retains old scenery; the player still walks 5.24 m grounded/in bounds. Far wake retention passes its actual browser check. Read the raw ledgers; an earlier mode run rejected the interim maritime update and is historical, not the final acceptance result.

RTX 4080 Laptop, Chromium ANGLE/D3D11, actual 2560×1440/DPR 1, High: matched uncaptured walking means **115.4/94.8 FPS**, p95 **16.7/19.5 ms**, worst **155.5 ms**. New city detail costs performance versus legacy 136.9/110.4 FPS. This is not uniformly stable 60 FPS and not a claim about monitor VSync. Peak sampled page heap was 1.12 GB, not VRAM. Local readiness measured 27.8 s; additional distant preparation 27.6 s from its own start. Rendering and capture cadence differ: the QHD videos retain about 11 distinct frames/s on a 15 FPS timeline. Do not quote capture FPS as engine FPS. Ultra's brief cold post-switch sample was slow; High is the tested exploration target.

The far LOD snapshot remains campus-centred, not general offshore dynamic LOD/occlusion streaming. Most heights/facade types/crowns are inferred. Coarse near-bank trees/canopy, folded paving seams, opaque window/interior depth, foliage/fence aliasing and dark evening persist. Blue hour exposes shadows embedded in ground albedo and unlit bright court lines. Disabling explicit bakes cannot remove shadows embedded in photographs. Full bridge LED programmes, berth dwell schedules and the rejected lane remain follow-ups. New profiles are experimental. No global brightness/saturation fix was promoted.

## Next work and experiments to avoid

Prioritize first-visibility buffer/texture uploads and local LOD stalls; measure sustained walks before raising residency budgets. Review per-cell occlusion/canopy cost and adaptive geographic LOD without hiding uncovered visuals. Coordinate shadow-free ground albedo and exact geometry/UV/bake hashes with Claude; do not alter physics to conceal folded paving or lighting. Review court-line lighting separately. Resolve northbound clearance against the actual water mesh digest before activation. Compare optional v23 campus materials independently and preserve old bake guards.

The six-face local glass probe cost 8.54 s cold and remains QA-only. Explicit glass roughness, stone roughness, contact bias and a limited foliage-caster comparison did not justify global promotion. Do not fake interior depth by making all dark openings reflective, use haze to hide geometry, restore the old water's repeating sine bands, or revive the failed WebGPU/Spark migration. The first GLSL probe failed on reserved word `patch`; fixed evidence is separate. The first v23 loader retained per-chunk texture variants; UV normalization/sharing is essential, not optional cleanup. Do not rerun archived QA implementation patch scripts as setup.

## Git and continuation commands

Branch **codex/initial-import**, HEAD **873d863491b675546178569228fa15ebddb34ad3**, unchanged by this task. No commit, staging, reset, stash, cleanup or branch switch. See qa_review/iteration_23b/status-final.txt. Runtime modules, registries and QA include important untracked work. Claude's concurrently modified atlas viewer, new data/pipeline/experiments and source publications are his work; preserve them. Do not bulk-stage or discard the shared tree.

From frontend run npm test, npm run build, then test:browser, test:campus and test:splats with the existing server. BOUNVERSE_CHROMIUM can point to qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe. See the new QA README for PowerShell phase/environment commands. Use NEW output phases/directories; the scripts overwrite matching evidence. GPU runs must be sequential, and app/public sources must stay unchanged while capturing. Encode media after timing. Original full-quality media and source frames are retained alongside compressed review copies. Update this handoff after substantive work.

---

# BOUNverse continuation handoff

## Current state | Step 22D public Production parity | 18 December 2026

[Public site](https://bounverse.github.io/) · [Audit](qa_review/iteration_22d/AUDIT.md) · [Matched screenshots](qa_review/iteration_22d/index.html). The separate organization repository deployed 2388a83 with Production daylight default, original architecture and the Step 22A dependency set. PAGES_RELEASE_ENABLED was reset to false. The development remote was untouched. Use DEPLOYMENT.md and the current review manifest. Do not deploy the legacy preview or the full private dist.

Seven matched Chromium comparisons passed visual inspection after streaming. Verified 801 hosted resources across the two releases, 84 unit tests and hosted movement and day/evening checks. Cold public transition took 60.7 s on High. Near-detail upgrades can lag after camera relocation. The final package has 11.18 MB left inside the decimal 1 GB guard. Plan object storage for expansion. Preserve the masonry attribution, independent physics and current exclusion of the ground bake. No claim of complete terrain alignment or identical cache residency.

## Prior state | Live organization Pages | 18 December 2026

[Public site](https://bounverse.github.io/) · [Site source](https://github.com/bounverse/bounverse.github.io) · [Release evidence](qa_review/iteration_22c/LIVE.md). The owner created the organization and authorized deployment. The architectural preview is live under HTTPS. Both hosted checks and live Chromium passed. All 341 served resources matched the approved committed build. Release flag reset to false. Preserve the development origin. The isolated site repository contains a runner-only smoke adjustment. Keep future releases separate and recheck redistribution rights before adding new content.

## Previous state | Step 22C deployment preparation | 18 December 2026

Read [deployment gates and steps](DEPLOYMENT.md), [readiness and asset audit](qa_review/iteration_22c/QA_REPORT.md) and [static browser evidence](qa_review/iteration_22c/index.html). The development app and the 22A/22B tests below remain separate. Preserve the dirty working tree. The public release is disabled pending explicit approval and redistribution review. No repository or service was activated. GitHub's profile, organization and user endpoints returned 404 for bounverse on 18 December. Availability is provisional.

Use a separate bounverse/bounverse.github.io organization site at / if available. Fallback is erdemyilmz/BOUNverse at /BOUNverse/. The [clean source export](qa_review/iteration_22c/organization-review/) has its own SHA ledger. It avoids copying publisher and QA trees. The existing public repository's local remote-tracking branch contains SPZ paths requiring separate review. Do not transfer the project, rewrite history or push a working-tree snapshot.

Run npm run build:pages under frontend with PAGES_BASE set to the target path. This creates site-root or site-project from hash-locked pages-input. Never deploy ordinary dist (2.74 GB). The 63.82 MB public preview uses procedural architectural geometry without photographic materials, supports daylight and evening, and excludes full Production, reconstruction assets and distant skyline. Keep Step 22B in the normal build. The asset version is d260c55b9348575a3423. The deployment workflow requires manual dispatch, matching digest, default branch and repository enable flag. No real Actions or CDN execution was authorized.

All 84 development tests passed. Plain HTTP Chromium, Edge and Firefox checks covered actual gameplay, project subpaths, settings and lighting. Additional Chromium checks covered throttling, unavailable data, unsupported WebGL and cross-origin assets. Recheck after changes, and never run the local curator in CI. Use new QA directories for future evidence.

## Previous state | Step 22B on 22A | 17 December 2026

Read [22B QA](qa_review/iteration_22b/QA_REPORT.md), [gallery](qa_review/iteration_22b/index.html), [rendering investigation](qa_review/iteration_22b/RENDERING.md), [22A publication](ENVIRONMENT_ASSETS_HANDOFF_22A.md) and the final 22A binding in [renderer coordination](NEXTGEN_RENDERING_HANDOFF.md). Use a new output directory for further tests. The working tree includes concurrent publisher changes. Preserve untracked files.

Open http://127.0.0.1:5173/?production=1 for daylight. The loader in frontend/src/scene-transition.ts gates local readiness, applies settings under cover and restores the last committed configuration on failure. Movement pauses. Compression changes rebuild visual resources independently of Rapier. Rapid requests supersede earlier work. Local startup on the live Chromium run took 29.33 s cold and 17.77 s warm. First evening took 30.78 s, then around 1.1 s. The long first switch and intermittent upload stalls are open issues.

22A Hamlin and its lightmap contract are live. The fragmented reference was Washburn with an obsolete lightmap in an offline comparison. No systemic PBR changes were justified. The candidate ground.step22 remains inactive. Retain v18 correction, bake exclusion and review flag until both candidate LODs and paired bakes are verified. Do not alter pavement, navigation or colliders to conceal a mismatch.

The geographic layer in strait22.ts uses the published distant22 digest to select the derivative under frontend/public/environment/strait22. The verified pack 568cb137 is 19.67 MB, loads after local priority, uses fixed campus-centred terrain bands and excludes nearby crowns. It never supplies collision. Append &legacyHorizon=1 to retain the earlier context. Keep the packet, its index and sources together. The draft snapshot in qa_review/iteration_22b/draft22 is historical. Daylight remains the benchmark. Simplified near slopes, wave repetition, evening darkness and limited window depth remain visible.

All 82 unit tests, the build and the browser, campus and splat suites passed. All 944 walk samples across six legs stayed grounded and in bounds. Worst walking frame improved from 313.9 to 141.6 ms, but p95 increased on all legs. Measured p95 was 19.5 to 30.5 ms, p99 was 33.4 to 58.4 ms and peak sampled JS heap was 1,166 MB. Do not promote higher cache budgets based on the smaller maximum. Dormant LOD budgets total 0/56/88/120 MiB from Low to Ultra. Keep shared texture sources and bounded prefetch. Instrument the first evening and high-latency uploads next.

For rollback compare only affected renderer files with qa_review/iteration_22b/snapshot and start.txt. That snapshot is a selective pre-change copy, not a clean checkout. Do not restore the entire tree or overwrite publisher files. Read the earlier implementation history below.

## Previous state | Step 21B on 21A | 17 December 2026

Read [21B QA](qa_review/iteration_21b/QA_REPORT.md), [matched gallery](qa_review/iteration_21b/index.html), [support analysis](qa_review/iteration_21b/SUPPORT.md), [21A contract](ENVIRONMENT_ASSETS_HANDOFF_21A.md) and the latest [publisher coordination](NEXTGEN_RENDERING_HANDOFF.md). Preserve the independent working tree and start future captures in a new directory.

- [Production daylight](http://127.0.0.1:5173/?production=1) keeps the Step 20B physical world and 62° gameplay camera. The current publication uses v21 compression, Theodorus and lightmaps. Optional landscape21.ts and production-library.ts load 36 plantings, 900 cover records and the four world-space mesh entries. Retain the functional court gate and only show the 21A hoops until the new perimeter has an opening. Existing stairs and tier colliders remain. Garden walls and handrails are visual only.
- Keep both v21 candidate ground LODs inactive. [Raw samples](qa_review/iteration_21b/support21.json) show 647 and 394 over 2 cm. Runtime priority support and Rapier sometimes disagree. Neither legacy grading nor the passage return runs on the diagnostic masters. Do not suppress the gate or bind the v21 bake to adapted v18 geometry.
- Canopy shading and profile motion share the existing WebGL2 pipeline. Evening uses the sun shadow slot for a stair lamp. An additional sampler failed on the grass material. Preserve the ground coverage shader's texture budget. Campus binaries revalidate with weak ETags on Vite. Reload gains depended on a disk cache.
- Final 21A evidence uses landscape, current, hall21, south21 and square21 in iteration_21b. Earlier unnumbered walks used the prior publication. All six directions passed. All p95 values regressed versus 20B. The worst frame was 314 ms. Measure repeated LOD decoding and texture uploads before increasing residency. [North video](qa_review/iteration_21b/hall21/walk.mp4) and [square video](qa_review/iteration_21b/square21/walk.mp4) are separate from timing. 78 unit tests, the production build and all three browser suites passed.

## Previous state | Step 20B on 20A | 17 December 2026

Start with [QA](qa_review/iteration_20b/QA_REPORT.md), [gallery](qa_review/iteration_20b/index.html), [support changes](qa_review/iteration_20b/SUPPORT.md), [camera and architectural findings](qa_review/iteration_20b/PRESENTATION.md), [recorded ascent](qa_review/iteration_20b/hall20/walk.mp4), [20A handoff](ENVIRONMENT_ASSETS_HANDOFF_20A.md), [publisher report](experiments/nextgen/REPORT20.md) and the latest [coordination entry](NEXTGEN_RENDERING_HANDOFF.md). Earlier reports and the preliminary 19A captures in the 20B directory are historical. Use a fresh QA directory for future work.

- The [20A manifest](frontend/public/campus/production/manifest.json) supplies new Anderson and Washburn LODs, textures and maps. Keep the existing registered transforms and building colliders. The 20B startup snapshot stores the earlier manifest. Do not restore that over the publisher's work. Currently select the v20 compression index by versioned URL. The step19 slot still advertises v19. Optional per-LOD presentation fields are described in the shared handoff. The browser exposes loaded bounds and material names through production.revisions.
- [Ordinary play](http://127.0.0.1:5173/?production=1) keeps Production daylight and normal spawning. [Evening comparison](http://127.0.0.1:5173/?production=night&dev=1&view=anderson) selects the fitted pose in development. Use a portrait viewport matching the owner image. The photography controls live with the existing developer camera tools. Normal 62 degree FOV and nominal 1.62 m eye height remain. Evening is an optional local experiment without daytime bakes. WebGL2 and Spark are unchanged.
- The owner explicitly authorized a bounded physical correction in 20B. In infrastructure.ts and square-grade.ts the embedded topography with terrain hash f04abf23 receives nine walkable collider edits. The ramps and retaining structures remain. [Original vertices](qa_review/iteration_20b/before/floors.json), [all changes](qa_review/iteration_20b/final-colliders.json) and [current publisher reference](qa_review/iteration_20b/support20.json) are retained. Use support=legacy only for comparison. The earlier physical-support-reference.json is obsolete. The renderer adapts the two old ground masters and excludes changed ground from bakes. New masters must be revalidated and rebaked. There are still unresolved grade and bank issues. No further physical changes are implicit.
- The 20A north and south stair walks and recorded-passage route passed in both directions. Balanced QHD reached the selected gate in 24.07 s fresh and 10.67 s on repeat navigation. The worst sampled Ultra frame took 233.4 ms. [Timing and collider evidence](qa_review/iteration_20b/final-audit.json) and [clip checks](qa_review/iteration_20b/verification.json) are separate.
- Next priorities are a fresh ground publication, remaining off-route lips and folded banks, better evidence for the garden and eastern silhouette, and reducing frame stalls. Current terrace placements are inferred. Preserve the source files and existing working tree. No commits or staging were performed by the 20B task.

Validation on 20A passed 74 frontend tests, six focused regression checks, production build, browser, campus and splat suites. See [QA](qa_review/iteration_20b/QA_REPORT.md) for the failed intermediate checks and remaining gaps.

## Previous handoff | Step 19B


### 16 December 2026 · Step 19B with published 19A

Start with [current QA](qa_review/iteration_19b/PUBLISHED_QA.md), [priorities](qa_review/iteration_19b/PUBLISHED_REVIEW.md), [photo and QHD comparisons](qa_review/iteration_19b/published.html), [walk with audio](qa_review/iteration_19b/published/walk.mp4), [19A publication](ENVIRONMENT_ASSETS_HANDOFF_19A.md) and the latest [coordination notes](NEXTGEN_RENDERING_HANDOFF.md). The older 18B and preliminary 19B sections are historical. The app remains Three.js WebGL2 with Spark 2.4.0. [Production daylight](http://127.0.0.1:5173/?production=1) remains the best playable mode. No engine, lighting-default or geography switch.

The shared working tree changed independently during this task. HEAD advanced to 0cf2918 before the final integration. Inspect Git status, including untracked runtime modules, renderer derivatives and publisher assets. No staging, commits, resets or cleanup by this task. Retain the publisher's 19A manifest beginning 0b27722c7e5f, its campus files, experiments and the separate renderer-owned copies. Use a new QA iteration for subsequent work. Do not rerun old evidence writers in place.

- **Runtime** — photographic-lawn.ts, environment-materials.ts and living-meadow.ts share world controls between terrain, short patches and blades. environment-wind.ts retains branch deformation and coverage. The legacy SHA leaf table is for 18A only. The 19A masters have their own color and specular response. See production-library.ts for the new cedar and weeping choices. Do not recenter the roots or change v1-final pivot decoding.
- **Streaming** — production-compression.ts and production-assets.ts use shared-trees.json and environment/production/trees19 only for matched compact sources. The 40 derivatives preserve meshopt and externalize repeated images. Retain KTX2 clone ownership, native fallback, bounded preparation and prescheduling. Revalidate derivatives if source hashes change. Never generate into campus. The current first visual gate measured 22.75 s fresh and 10.45 s on reload. Ultra QHD sustained 115.9 and 90.6 mean FPS on the outward and return legs. A 233 ms hitch remains.
- **Ground** — production-ground-v18.ts corrects shared mask seams. passage-return.ts covers the exposed curb below the rail only on matching GLBs. court-mesh.ts uses station data tagged on visual objects in infrastructure.ts. Setts and fence infill are visual. No collision shape or physical support changes. All 126 bake keys passed. Do not treat the 136 masked high terrain hits as full alignment. Paving still needs exporter review.
- **Audio** — campus-audio.ts and main.ts provide gesture activation, stored mix controls and surface footsteps. [Audio credits](frontend/public/environment/audio/SOURCES.md). Current footage is in published, with working copies from earlier passes retained. GPU runs are sequential and offline encoding follows timing.
- **Next priorities** — resolve the first reference camera inside gm-001 with the publisher, repair folded paving and entrance support at source, investigate long frames, then improve the distant skyline, path hedges, bench silhouette and thin foliage and fence motion. Never conceal these issues with camera restrictions or whole-terrain suppression.

**Final validation** — 74/74 unit tests, build (large chunk advisory), browser, campus, splats, four presets and two bidirectional runs passed. The 1,794 colliders matched across 11 checks. [Video verification](qa_review/iteration_19b/published-verification.json) passed for all three clips. The recording uses about 11.2 distinct frames/s on a 15 Hz timeline. See the interactive ledger for renderer performance.

## Previous handoff · 18B


Prepared **16 December 2026, Europe/Istanbul**, after Step 18B. This handoff task changes documentation only. No application functionality, source assets, Git history or existing work is changed.

## Start here

Project: `C:\Users\serha\Documents\ChatGPT\bogazici openworld`.

Primary objective: **near-photorealistic browser-based campus exploration with continuous, reliable movement in every direction**. Current results are richer and more alive, but not uniformly photographic or finished. Prioritize actual environmental quality over visibility counters, benchmark PSNR or tiny-scene FPS.

- [Play Production daylight](http://127.0.0.1:5173/?production=1&v=18b)
- [Developer inspection/wind controls](http://127.0.0.1:5173/?production=1&dev=1&v=18b)
- [Final 18B QA](qa_review/iteration_18b/QA_REPORT.md) and [visual limitations](qa_review/iteration_18b/VISUAL_REVIEW.md)
- [16 matched QHD comparisons](qa_review/iteration_18b/comparison.html)
- [Continuous 4:35 QHD recording](qa_review/iteration_18b/after/walking-recorded/continuous-two-way-walk.webm)
- [18B implementation notes](qa_review/iteration_18b/IMPLEMENTATION.md)

The last verified dev-server process was PID 29124 on port 5173; this is historical process information, not an instruction to kill/reuse that PID. Verify the current listener. No backend/API key is needed for normal local gameplay.

## Architecture and module map

The frontend is a TypeScript/Vite application using Three.js 0.182.x, Rapier `@dimforge/rapier3d-compat` 0.19.x, Spark 2.4.0, Ajv and Playwright. It is not a React application. `frontend/package-lock.json` pins installed dependencies; inspect it before upgrading.

| Area | Main files | Responsibility |
|---|---|---|
| App/controller/UI | `frontend/src/main.ts` | Renderer lifecycle, fixed-step first-person capsule simulation, mouse/WASD, sprint/jump, HUD/minimap, settings, polling, mode selection and developer API. |
| Data validation | `frontend/src/data.ts`, `types.ts`, `contracts/campus.schema.json` | Safe campus/asset loading, backwards-compatible optional datasets, origin validation, synthetic fallback and retention of the last valid world. |
| Physical world/base visuals | `world.ts`, `infrastructure.ts`, `pedestrian-geometry.ts` | Terrain/building colliders, streaming, walkable areas, stairs/ramps, terraces/courts, walls/fences, support queries and navigation boundaries. |
| Original architecture | `architectural-materials.ts`, `architecture-batching.ts`, `environment-*` | Existing detailed campus meshes, reusable PBR materials, lighting and optimized base vegetation. |
| Photographic systems | `photographic-world.ts`, `native-splats.ts`, `photographic-preview.ts`, `photo-surfaces.ts`, `reconstruction-region.ts`, `reconstruction-effects.ts` | Multiple candidate/zone registry, Spark lifecycle, clipping/filtering, experimental previews, localized surface composition and comparison. |
| Generic aligned mesh loader | `aligned-meshes.ts` | Optional independently registered GLB LODs; separate from physics and the current production publication. |
| Historical NextGen | `nextgen-world.ts`, `nextgen-masonry.ts`, `nextgen-detail.ts`, `nextgen-vegetation.ts` | Isolated Step 16B mode; reusable environment components also support Production. Do not confuse its masonry derivatives with full Production integration. |
| Production orchestration | `production-world.ts` | Reads the actual production manifest, checks transforms, loads replacement buildings/ground/decals, controls visual ownership/fallback and binds optional bakes. |
| Assets/streaming | `production-assets.ts`, `production-compression.ts`, `production-variants.ts` | Integrity checks, bounded queues, GLTF/Meshopt/KTX2 loading, preparation, shared Sources, compact variants, prefetch/disposal and display-row cropping. |
| Production dressing | `production-library.ts`, `living-meadow.ts`, `grass-exclusions.ts`, `environment-wind.ts` | Evidenced prop/tree placements, instancing/LOD, lawn eligibility, native grass/microdetail and unified GPU wind/foliage lighting. |
| Ground/ownership | `production-ground.ts`, `production-ground-v18.ts`, `production-masks.ts`, `production-batching.ts` | Legacy winding/conform support, non-destructive v18 validation, triangle-derived coverage, local visual suppression and railing/fence batching. |
| Lighting/context | `environment-lighting.ts`, `daylight-analysis.ts`, `environment-post.ts`, `production-lightmaps.ts`, `production-atmosphere.ts` | HDR/sun calibration, optional AO, strict indirect maps and approximate distant terrain/urban/water context. |
| Inspection | `developer-inspection.ts`, `collision-debug.ts`, inspection code in `main.ts` | Contacts/walkability/boundaries, wireframe, fly, building teleports, saved cameras, coordinates, bounds/alignment and diagnostics. |

Data flow: startup validates `/campus/campus.json`, merges compatible optional infrastructure/photographic metadata, creates the independent physical world, then attaches visual representations. Missing/invalid initial geography uses `frontend/src/fixtures/demo.ts`; invalid later updates retain a working world. Campus polling is approximately 15 seconds; a valid geographical replacement can reset spawn. Registry-only photographic changes are excluded from the geographical signature and require deliberate activation/reload.

`frontend/vite.config.ts` serves current `/campus/` and `/reconstruction-assets/` files dynamically with no-store headers while ignoring publisher writes for HMR. App source/rendering-owned public changes can still reload the app. This matters during QA.

Coordinate frame: local metres, **X east, Y up, Z south**, relative to the published origin/elevation. Preserve positions, rotation, scale and original asset hashes. Do not assume a new publisher file has the same registration as an older similarly named candidate.

## Development history and current status

These are implementation milestones, not blanket acceptance of all visual targets. The history has overlapping A/publisher and B/frontend stages; use the reports for precise evidence.

| Stage | Implemented / current disposition |
|---|---|
| Foundation and initial campus integration | Synthetic fallback, real campus validation/streaming, first-person Rapier movement, terrain/building collisions, minimap and controls. Real data is partly inferred and not an accurate digital twin. |
| Initial QA and iterations 05–06 | Native Spark SPZ rendering; clean mesh/collider separation; region containment, sky/floaters/outlier filtering; PBR grounds, instanced vegetation, HDR sky and consistent Balanced shadow policy. |
| Iterations 07–08 / resumed pedestrian work | Polygon areas, courts/terraces, retaining structures/fences, detailed visible stairs with independent smooth collision ramps, Hamlin–Washburn support improvements, world/water boundaries and developer tools. Minimap aspect correction is retained. See pedestrian contracts and QA. |
| Iterations 09–11 / Step 13B | Reusable photographic zones; Atlas final hybrid variants; local Brush compact candidate; direction/position coverage experiments; control-point/camera tools, physical parity and continuous walking. Experimental candidates were not promoted merely because loading or held-out metrics improved. |
| Step 15B | Removed whole-scene heading switches in localized photographic preview, added bounded facade/ground partitions and photo-colour fallback; isolated WebGPU study. Independent review found **zero coherent predominantly photographic samples out of 42**. Local detail could help, but source gaps/warping remained. |
| Step 16B | Isolated conventional NextGen mode, reusable materials/vegetation and distant context. Preserved other modes. Photorealistic target remained incomplete; earlier dark materials/masonry derivatives are not the final production collection. |
| Step 17B | Direct full production-manifest integration, 7 building replacements, evidenced environmental props, grounds/steps, ownership/batching, calibrated daylight, optional genuine UV2 indirect maps, Ultra and contextual Bosphorus scenery. Later publisher updates were integrated without editing masters. |
| **Step 18B — current** | Actual 18A publication integrated: 49 registered library entries including 14 new tree appearances and 11 ground plants, 823 contextual decals, v18 support-conformed paving/embedded steps, compressed runtime variants and optional corrected lightmaps. Shared GPU branch wind, foliage calibration, near native grass/distant curved geometry, loading/LOD improvements and comprehensive actual-game QA are complete. Remaining visual defects below are explicit. |

Current visual selector/API values: `architectural`, `nextgen`, `production`, `production-reference`, `production-baked`, `preview`, `comparison`. Use `production` as the reliable current visual baseline. `production-baked` remains labelled experimental. Architectural and synthetic fallback remain available; Gaussian comparison/preview are research modes. Existing hybrid support does not authorize unvalidated overlapping representations.

## Rendering and critical decisions

**Conventional photo-textured meshes are the coherent primary world.** Splats retain useful localized photographic detail and diagnostic value, but source coverage, registration and reverse/oblique defects prevented unrestricted replacement. Do not restore the old 220 m priority rule or swap the whole scene when the player turns.

Keep **WebGL2**. Spark failed in the isolated WebGPU experiment with `getContext(...).getExtension is not a function`; existing `onBeforeCompile`, ShaderMaterial and mask/wind paths also do not transfer directly. The tiny two-model WebGPU FPS result is not a full-campus performance comparison. See [experiment](qa_review/iteration_15b/RENDERER_EXPERIMENT.md).

Production daylight: Neutral tone mapping, exposure 1, HDR rotation 0.35, sun-suppressed IBL intensity 1.15, directional sun `fff3df` intensity 2.8. Hemisphere is **0 once HDR is ready**, avoiding duplicate sky diffuse. Older documents' 0.8 hemisphere describes a superseded profile. Legacy/reference modes keep their own comparison settings. Production bypasses global GTAO to avoid layering it over supplied AO. No cinematic bloom/blur is used to conceal asset defects.

Optional irradiance matches exact GLB SHA/material/LOD/UV2 and lightmap/master SHA. Baked diffuse replaces ambient/hemisphere/IBL diffuse, with baked AO applied once; real-time direct sun and IBL specular remain. Both production-ground LODs actually bind in preset QA. A bake is not valid for a resident mesh whose geometry/UVs were altered after export.

V18 ground declares `bounverse.runtime-support-reference.v1`, support +0.015 m. Its source vertices, curbs and stairs are **not flattened or rewritten**. Runtime checks slightly inset triangle-vertex probes to avoid float32 ownership ambiguity. `supportValidation.valid` accepts mostly usable visual coverage, not survey/alignment approval: current `alignmentComplete=false`, `reviewRequired=true`. Generic legacy conforming remains for old exports. Actual ground/step triangles generate local visual terrain masking; physical terrain stays active.

### Wind/material contract traps

- Native `_WIND` / loader `_wind`: normalized u8 VEC4 = sway, phase cycles, flutter weight, branch weight. `_BRANCH` / `_branch`: float VEC4 = model-space pivot XYZ and stiffness. Roots/litter carry zero motion. Per-asset `layout: v1-final` and the 18A handoff override contradictory older top-level descriptions.
- Compact trees pack the same bytes in `COLOR_1` (`color_1`), with pivot index/stiffness in `TEXCOORD_1` (`uv1`). `windPivots` may be on a parent node. Pivots already use model metres after node position dequantization; restore them once.
- **Expand quantized integer position/normal/tangent storage before baking transforms.** Writing transformed negative/metre values back to integers caused enormous stretched trees in an actual probe. Tests now cover this.
- Preserve trunk-base origin on v18 trees. Bounding-box recentering moved irregular crowns/trunks up to ~2.9 m from registered positions.
- World-space gusts and per-root/branch phases drive GPU deformation. Colour/depth/distance share source and uniforms. Profile height/bend/frequency are uniforms: per-species shader literals caused a large compilation burst. Matching capture program count fell from 290 to 133; cache differences prevent a controlled elapsed-time claim.
- Installed GLTFLoader does **not** natively support `KHR_materials_diffuse_transmission`; the renderer adapter reads its linear alpha/colour contract and conserves frontal diffuse energy. Source tree transmission was near opaque, despite the handoff's nominal coefficient; reversible preview gain **0.35** limits it. This is provisional calibration, not measured botany.
- Ground plants expose translucency only as a human-readable extras hint, so they use conservative wrap lighting pending an indexed/typed binding. Geometry, colour alpha, normal and ORM maps are consumed.
- Explicit guards prevent `street` becoming a tree and `broadleaf_bark` becoming foliage. Do not regress these substring bugs. Reflective treatment is limited to explicitly identified glass/glazing, not arbitrary black openings.

### Vegetation, atmosphere and streaming

Tree appearances use existing registered/evidenced positions with instancing, near/far LOD and hysteresis; exact species are not inferred from generic source types. Grass eligibility uses landcover/path/building exclusions. Seeded 10 m lawn tiles use actual short-grass geometry near the eye and sparse curved silhouettes farther away, with stochastic density/LOD transitions. Clover, weeds, dry/edge grass, cover and litter are contextual dressing, not surveyed individual plants. Litter stays still. Fine lawn receives shadows but does not cast individual shadow maps. Authored regional decals replace the older overlapping detail layer after readiness.

| Preset | Grass near/far | Density | Other behavior |
|---|---|---|---|
| Low | 8 / 20 m | 0.30 | Shorter ranges, shadows off, ground LOD1 |
| Balanced (`medium`) | 14 / 35 m | 0.62 | Moderate range/shadows |
| High | 19 / 48 m | 0.83 | Longer range/higher detail |
| Ultra | 24 / 62 m | 1.00 | Highest nearby tree detail, 8K sun map, optional 4K sky |

The sky, water micro-normals and distant-only height haze share consistent lighting/wind. Opposite-shore footprint data are geographically grounded, but urban heights, silhouettes and terrain vegetation are approximate. No fake moving cloud shadow was imposed on a static HDR sky.

ProductionStore verifies GLB bytes/hashes, limits concurrent fetch/decode, serializes texture preparation across frames, precompiles colour/shadow programs, and predicts building LOD needs from motion. Compressed-buffer prefetch has a **48 MB budget**, not a total GPU-memory budget. Library/building LOD hysteresis and delayed disposal retain clean fallback during transitions. Compact variants use Meshopt and one shared KTX2 pool; decoded texture Sources are cached while GLTFs own correctly configured disposable clones. Native masters remain fallback. HDR half-float KTX2 lightmaps preserve the supplied dynamic range. No whole-collection preload is intentional; selected startup still costs ~88 MB in the measured scene.

Monolithic SPZ files still decode as whole assets. Do not claim true Gaussian network paging/LOD merely because prefetch/unload is implemented. Original candidates are preserved, including Atlas final `hybrid.spz`/`hybrid_conformed.spz`, Brush compact/multiview and legacy references. C1 clean is **not** the final Atlas hybrid. Brush anchor `[168,-13,75]` must not be applied twice. Candidate identity, transform, hash, viewing regions and physics references must form one coherent package.

## Physics, controls and diagnostics

Rapier controls walkable terrain/building/structure colliders independently of visuals. The controller uses fixed 60 Hz simulation, interpolation, gravity, snap/autostep and slope constraints. Visible step geometry and invisible smooth stair ramps are separate. Do not make inaccessible photographic surfaces walkable to hide alignment problems.

WASD/arrows move; mouse looks; Shift sprints; Space jumps; R resets; Esc releases pointer lock; F toggles FPS. Release pointer lock before interacting with settings. `?dev=1` in a Vite dev build enables collision/contact/boundary visualization, wireframe, fly (Space/C vertical), exterior-path building teleports, coordinates, saved cameras, reconstruction bounds/control points and wind controls. Normal representation switches must not teleport; explicit visits/inspection setup may.

`window.bounverse` exposes `getState()`, `setVisualMode()`, performance reset/diagnostics, camera save/restore, photographic selection/coverage and wind methods. Some mutations are developer-only. Use existing interfaces; several QA scripts also use CDP frame breakpoints for read-only/internal inspection and initial pose setup. Check the actual source before relying on an old helper.

Latest proof: **1,794 complete colliders** have identical serialized shapes/vertices/indices/heights/transforms/flags across 11 held visual/wind states. `world.ts` and `infrastructure.ts` also match the Step 17B baseline byte-for-byte. Counts can differ from older reports because of dataset/streaming context; compare full fixed-pose geometry, not a historic count alone.

## Known limitations and next priorities

1. **Ground/stair visual continuity — first priority.** Folded cobblestone/paving joins, abrupt stair/landing boundaries and cyan openings remain around the passage. Review [video sheet 2](qa_review/iteration_18b/video-review-2.jpg), especially samples 26–31. Of 95,553 paving vertex samples, p99 residual is 0.000262 m, but 180 exceed 0.02 m and maximum is 0.6073 m. Court residual is below a micrometre. Inspect source triangles, support-owner priority and terrain masking together; causal ownership is not fully isolated. Do not label it all a renderer bug or all a geographic bug without evidence. Ask Claude for owning support-region IDs, exact boundary policy and per-triangle residuals. Publisher flags stair `162852684` near (196.3,76.1) as up to ~0.8 m below visual terrain; actual continuous walking works, but visuals need review. The older seam near (169.9,66.4) had a narrow runtime repair; do not generalize it into broad new colliders.
2. **Foliage/grass close-up realism.** Some sunlit/backlit clusters remain pale; leaf cards, bark/branch junction topology and repeating lawn tufts remain evident. Improve calibrated source transmittance, indexed ground-plant transmission, crown normals and source detail in coordination with Claude. Keep front/back lighting comparisons and restrained wind. Avoid saturation/exposure tricks or arbitrary decoration.
3. **Movement stalls and startup.** Final Ultra unrecorded forward/return mean 142.3 / 109.7 FPS; p95 11.3 / 16.6 ms; p99 19.4 / 25.1 ms; worst 447.1 / 83.3 ms. No >500 ms frame in these route windows, but this is not locked 60 FPS. >50 ms events are less frequent than baseline, while the worst forward frame is slightly worse. Profile first-use geometry/texture upload, decoding, CPU lawn preparation and shader/LOD work rather than chasing warm stationary FPS. These are investigation targets, not proven attribution of every stall. Selected visual readiness rose from 17.16 to 25.11 s; physical walking starts around 7.81 s.
4. **Bake acceptance.** Ground/contact patches remain conspicuous and mapped/runtime-lit detail can disagree. Technical hash/UV/energy checks pass, including both ground LODs, but keep `production-baked` experimental until matched visual review and ground alignment improve. Do not solve it by multiplying ambient/AO again.
5. **Consistent coverage and context.** Keep improving the whole connected quad/passage/terrace/court in every heading. Tree LOD silhouette changes, sparse/repeated grass, white fallback buildings, simplified shoreline and inferred distant urban context still expose the prototype. Improve evidence-based assets/materials with configurable cost; do not move geography or promise an accurate digital twin.

Latest QHD warm Ultra samples (15 s each, RTX 4080 Laptop/Chromium/ANGLE D3D11): quad 93.2 FPS, passage 219.4, backlit tree 215.3, grass close-up 121.1. These are RAF throughput samples, not GPU timer or physical display guarantees. Recorded walking is slower due to capture: 82.6 / 69.1 FPS. Video is **15 FPS encoding, ~9.7 distinct captured frames/s**, 274.9 s, not the renderer FPS. Object counts/JS heap/device-wide nvidia-smi are not precise per-app VRAM measurements.

## Experiments and mistakes not to repeat

- Broad/220 m splat activation, sky shells, stretched peripheral points, damaged captured mesh outside coverage, and unvalidated hybrid overlays obscured the campus. Keep bounded filtering and clean architectural fallback; never bypass validation flags for appearance.
- Direction-dependent whole-scene swaps caused popping and did not create coherent photographic coverage. Step 15B removed them; do not restore them.
- C1/draft/refined assets and final Atlas hybrid were confused historically. Inspect actual filenames, hashes and metadata; file existence/held-out PSNR is not unrestricted geographic/visual validation.
- Early filmed/dark mesh albedo plus PBR lighting double-lit/darkened materials. Do not promote it by simply raising exposure or saturation. Original NextGen masonry derivatives are historical, not full production integration.
- WebGPU's tiny-scene speed did not make Spark or onBeforeCompile compatible. Keep the isolated experiment isolated unless a new compatible end-to-end experiment proves otherwise.
- Bounding-box tree recentering, integer geometry matrix baking, double-transformed packed pivots, per-profile shader literals and substring material/category matches caused real failures. Retain their fixes/tests.
- Flattening v18 source ground like legacy ground damages curbs/steps and invalidates its bake. Conversely, a geometry hash alone does not certify physical alignment. Respect the review flags.
- Double HDR sun, duplicate hemisphere sky, duplicated AO and reflective dark openings damage material consistency. Preserve current energy/color-space handling.
- Recording live VP9 became unresponsive once; cause was not proven. The successful path captures bounded/ACKed CDP JPEG frames and encodes offline after timing. Packaged ffmpeg has a limited feature set; the system `ffmpeg` wrapper was unsuitable. Use the working helpers, not repeated blind encoder retries.
- Source edits during live Playwright QA trigger Vite reloads and invalidate evidence. A quiet log is not proof of a hung browser: identify the active child task/process before killing anything.
- Publisher updates arrived during 18B QA. Initial v17 and partial drop-in results are archived separately. Never mix them with final full-18A acceptance evidence or silently overwrite previous comparisons.

## Evidence and contract index

| Resource | Purpose / caveat |
|---|---|
| [18B report](qa_review/iteration_18b/QA_REPORT.md), [visual review](qa_review/iteration_18b/VISUAL_REVIEW.md), [implementation](qa_review/iteration_18b/IMPLEMENTATION.md) | Current primary evidence and implementation. |
| `qa_review/iteration_18b/checks18.json`, `preset-check.json`, `geometry-proof.json`, `physical-source-parity.json` | Final checks, all four presets, both ground LOD bakes and complete physics parity. `checks.json`/`final-refresh.json` are older phases. |
| `implementation-final.json`, `source-preservation.json`, `publication18/source-before.json` | Frozen frontend hashes and protected 334-file publisher snapshot. Historical manifest/license were independently republished by Claude; old manifest.v17 matches its earlier hash. |
| `before/`, `after/`, `after.json`, `camera-parity.json`, `performance.json`, `walking-performance.json`, `quality-transition-performance.json` | Matched 16-camera QHD evidence, separate warm/transition/walking measurements. |
| `phases/initial-v17`, `phases/partial-dropin18A`, `phases/uncalibrated18A`, `attempts/` | Historical/intermediate or failed attempts, not final acceptance. Preserve them. |
| [17B report](qa_review/iteration_17b/QA_REPORT.md), [16B](qa_review/iteration_16b/QA_REPORT.md), [15B](qa_review/iteration_15b/QA_REPORT.md) | Production predecessor and rationale for the mesh-first direction. |
| [Photographic zones](PHOTOGRAPHIC_ZONES.md), [regions](contracts/RECONSTRUCTION_REGIONS.md), [Gaussian integration](contracts/GAUSSIAN_SPLATS.md), [building representations](contracts/BUILDING_REPRESENTATIONS.md) | Registry, transforms, bounds, fallback/validation and historical experiments. Chronological sections contain superseded defaults. |
| [Campus schema](contracts/campus.schema.json), [integration](contracts/INTEGRATION.md), [pedestrian contract](contracts/PEDESTRIAN_INFRASTRUCTURE.md), [topography handoff](contracts/TOPOGRAPHY_HANDOFF.md) | Shared, backwards-compatible geography/physical contracts. |
| [Physical rendering](contracts/PHYSICAL_RENDERING.md), [environment rendering](contracts/ENVIRONMENT_RENDERING.md) | Earlier reusable rendering decisions; latest code/18B overrides historical lighting numbers. |
| [18A publisher handoff](ENVIRONMENT_ASSETS_HANDOFF_18A.md), [shared rendering handoff](NEXTGEN_RENDERING_HANDOFF.md), [publisher REPORT18](experiments/nextgen/REPORT18.md) | Source export contract, publisher benchmarks and precise remaining Codex requests. Standalone author renders are not game QA. |
| `frontend/public/campus/production/manifest.json` | Actual `bounverse.production.v1`, step 18A: 7 buildings, ground, 49 library entries, decals, compression/lighting/lightmap references. Read it before new integration. |
| `production/compressed/v18/compressed.json` under `/campus/` | `bounverse.compressed.v1`: 26 compact asset variants with two LODs, 16 lightmap textures and exact master/hash references. |
| `production/lightmaps/v18/lightmaps.json`, `production/lighting/v18/lighting.json` under `/campus/` | `bounverse.indirect.v1` (70 material/LOD bindings) and numeric lighting profile. |
| `frontend/public/reconstruction-zones.json`, `frontend/src/reconstructions/*`, `frontend/public/reconstruction-assets/**` | Renderer-owned photographic registrations/pinned copies. No need to edit campus.json to add a candidate. |
| `frontend/public/infrastructure/topography.json` | Renderer adapter tied to terrain SHA/origin; stale source disables support rather than silently using wrong terrain. |
| [Production licenses](frontend/public/campus/production/LICENSES.md), [18A sources](frontend/public/campus/production/licenses18.json), [renderer credits](frontend/public/environment/production/SOURCES.md) | Preserve attribution. Do not relabel project building photography/geography as universally CC0. Basis/Three license copies are under renderer-owned `environment/production/basis/`. |

Read source publications as immutable inputs. Use append-only/versioned exporter coordination where practical, fresh hashes and explicit metadata when Claude publishes replacements. Never rerun `experiments/nextgen/scripts/publish*.py`, asset generators or old QA implementation patch scripts as a setup step.

## Running and testing

PowerShell from the project root (Node 20.19+ or 22.12+; installed Node 24 was used). Dependencies are already installed in this workspace. Use `npm ci --prefix frontend` only for a fresh checkout with the lockfile/dependencies missing; do not reinstall/uprev unnecessarily.

```powershell
Set-Location 'C:\Users\serha\Documents\ChatGPT\bogazici openworld'
# Check the existing server first; do not start a competing instance.
Test-NetConnection 127.0.0.1 -Port 5173 -InformationLevel Quiet
# Only if no project server is running:
npm run dev --prefix frontend -- --port 5173 --strictPort
```

The server command occupies its terminal. Prefer reusing the existing server. Open Production using the URL above; `?nextgen=1` is the older mode, `?preview=1` the experimental photographic walk, and `?production=baked` the optional bake. Developer controls require Vite dev plus `dev=1`; do not assume they are enabled by production `vite preview`.

Standard checks, with the server running for browser tests:

```powershell
npm test --prefix frontend
npm run build --prefix frontend
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $PWD 'qa_review/.browser-cache'
$env:BOUNVERSE_CHROMIUM = Join-Path $PWD 'qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'
npm run test:browser --prefix frontend
npm run test:campus --prefix frontend
npm run test:splats --prefix frontend
```

Existing tests use that explicit executable when configured; otherwise some default to Microsoft Edge. If the local Chromium cache is genuinely absent, install Playwright's matching Chromium using the existing package rather than replacing dependencies. Expected missing-asset/corrupt-SPZ test requests can log 404s; judge assertions and exit status, not one console line. Browser suites use request-intercepted fixtures for some failures; `test:campus` reads/hashes real data. Optional `BOUNVERSE_CAMPUS_ROOT` selects a read-only snapshot; label it explicitly and clear it when testing the current publication. Latest 18B matched/route QA uses actual campus data, not a synthetic replacement.

**Last application validation:** build and 70 unit tests passed; smoke/streaming, campus, native SPZ, wind UI/shadow, continuous unrecorded/recorded walking, physics parity, all presets and both ground-LOD lightmap bindings passed. These are the previous stage's results, not tests rerun for this documentation-only task.

For a new visual iteration, copy/adapt helpers into a new QA directory so 18B evidence is preserved. `qa_review/iteration_18b/README.md` identifies the final sequence: `capture.mjs` with phase after, then `final18.ps1`, plus `presets.mjs`; encode recording only after GPU timing. The runner records unit/build rows but does not execute those commands itself: run them first. Check for intentional `PAUSE_QA` guards and stale dataset/environment overrides. Do not use old `run-checks.ps1`, `refresh-final.ps1`, `finish.py`, or archived patch/generator scripts as current setup.

Final video path uses `walking-offline.mjs` plus `encode-recording.mjs` and the existing packaged `qa_review/.browser-cache/ffmpeg-1013/ffmpeg-win64.exe`. It preserves timestamps with prior-frame holds, no interpolation. Old baseline app copies, some with dependency junctions, exist only to reproduce older comparisons; do not delete or accidentally run them as the current app. Python helpers use `pipeline/.venv/Scripts/python.exe -X utf8`; avoid Windows default-encoding assumptions.

## File ownership and collaboration

| Owner / boundary | Scope |
|---|---|
| Claude / publisher | `pipeline/**`, `data/**`, `frontend/public/campus/**`, source assets/reference imagery and publishing scripts/reports under `experiments/nextgen/**`. Do not edit/reconstruct/overwrite them in routine frontend work. |
| Codex / integration | Frontend runtime/tests, rendering-owned `public/environment/**`, `public/reconstruction-assets/**`, reconstruction registry/descriptors, `public/infrastructure/**`, and QA artifacts. Keep provenance and original bytes when copying assets. |
| Shared coordination | `contracts/**`, `NEXTGEN_RENDERING_HANDOFF.md`, and this onboarding documentation. Backwards-compatible additions and exporter requirements must be explicit; use shared files rather than assuming an external message was sent. |

Some current Git modifications belong to Claude, some to Codex and some predate 18B. A dirty path is not authority to overwrite it. The new historical building publications for BSC-041/048/053 are present in the working tree; existence alone does not prove registration/integration. Inspect the current manifest and source coordination before touching them.

## Git and uncommitted work snapshot

At handoff preparation, before adding these two documentation files:

- Branch: **`codex/initial-import`**.
- HEAD: **`386b8c1` — `test(qa): archive iteration 15b and 16b rendering verification`**.
- **16 tracked files modified, unstaged; 9,992 untracked files.** Short status collapses many directories. Large QA/raw-frame archives account for most files. These counts describe this moment and will grow by the two handoff documents; inspect live Git state before continuing.
- Step 17B/18B runtime modules, assets and QA are substantially **uncommitted**. A new conversation must use this workspace, not assume HEAD reproduces the current app. No commit, staging, stash, reset, deletion or cleanup was performed by the handoff task.

Tracked modified paths:

```text
NEXTGEN_RENDERING_HANDOFF.md
data/processed/architecture_assets.json
experiments/nextgen/scripts/glb_writer.py
frontend/public/campus/atlas_pilot/render.html
frontend/public/campus/production/LICENSES.md
frontend/public/campus/production/manifest.json
frontend/src/environment-lighting.ts
frontend/src/environment-vegetation.ts
frontend/src/infrastructure.ts
frontend/src/main.ts
frontend/src/nextgen-detail.ts
frontend/src/nextgen-vegetation.ts
frontend/src/nextgen-world.ts
frontend/src/world.ts
frontend/tests/campus.mjs
frontend/tests/smoke.mjs
```

Important untracked groups:

- `ENVIRONMENT_ASSETS_HANDOFF_18A.md`; `data/architecture/` (29 files), `data/atlas_refined/` (50), `data/raw/` (20).
- `experiments/nextgen/` (491): REPORT17/18, eval images/metadata and publishing/material/ground/tree/compression scripts. These are not disposable frontend scratch.
- `frontend/public/campus/` (278): versioned production trees/ground/decals/bakes/compact variants/metadata and new historical model/collider assets.
- `frontend/public/environment/` (15): rendering-owned production resources, transcoder/licenses/context.
- **17 untracked runtime/test files in `frontend/src/`**: `environment-wind.ts`, `environment-wind.test.ts`, `grass-exclusions.ts`, `living-meadow.ts`, `production-assets.ts`, `production-atmosphere.ts`, `production-batching.ts`, `production-compression.ts`, `production-ground.ts`, `production-ground-v18.ts`, `production-library.ts`, `production-lightmaps.ts`, `production-masks.ts`, `production-variants.ts`, `production-world.ts`, `production.test.ts`, `production18.test.ts`.
- `pipeline/config/architecture/` (3); `qa_review/iteration_17b/` (567); `qa_review/iteration_18b/` (8,521).

**Concurrent publication work:** during this documentation task, 15 files under `experiments/nextgen/eval19/` and four additional asset-generation scripts appeared outside the handoff's edits. Thus the initial 9,992-file count is already historical (10,011 excluding these two new documents at the follow-up check). This work was not promoted, modified or integrated here. The production manifest and all 16 previously modified tracked files retained their initial hashes. Inspect the current experiments/publication/status before a subsequent stage; an eval19 directory alone is not evidence of a completed or validated runtime collection. Further concurrent writes may change these counts again.

Use `git status --short`, `git status --porcelain=v1 -uall`, `git diff --stat`, and targeted file diffs for review. Do not `git add .` or commit source-owner assets/huge recordings blindly. Decide any future commit/archive/LFS policy with the owner; **do not clean or relocate files as part of resuming work**.

## Suggested first actions in a new conversation

### Git publication checkpoint

The 16 December publication groups the current workspace snapshot into 18 commits on
`codex/initial-import`, following GitHub's README update `c522840`. The Git snapshot
above remains a historical record. This publication includes the Production runtime,
versioned publisher assets, coordination documents and selected 17B/18B/19B evidence;
including experimental work in Git does not promote it to visual or geographical
validation. Later concurrent edits remain outside the frozen commit snapshot.

Publication checks rerun successfully: 70 frontend unit tests, production build,
smoke/streaming, actual-campus and native-splat browser suites. The campus and splat
suites verified source asset preservation. Archived matched captures were reviewed;
their original capture scripts were not rerun or overwritten.

Videos, raw recording frames, downloaded audio archives, tools and previously excluded
research intermediates remain local. Selected screenshots, reports, provenance and
runtime audio assets are retained. Existing 18B visual limitations still apply; this
Git publication adds no new visual-realism or performance acceptance claim.

The 17 December Git publication organizes the subsequent 19A/20A and 19B/20B
snapshot into 27 commits after `0cf2918`. Fresh checks passed 74 frontend unit tests,
six isolated 20B regression tests and the production build. A concurrent 21B GPU
capture was active, so browser suites and archived capture scripts were not rerun
for this publication; the existing 20B browser results above remain historical
evidence. Iteration 21B and subsequent concurrent edits are outside this snapshot.
Videos, raw recording frames, tools, research intermediates and the local-only
Anderson owner reference photo remain excluded. This is a Git publication checkpoint,
not new visual or geographical acceptance.

The subsequent 24-commit Git publication follows `06d9bca` and records the 21A/22A
landscape/coast runtime, scene transitions, reviewed Pages inputs and 21B/22B/22C/22D
evidence. Fresh validation passed 84 frontend unit tests, the development build,
the Pages build and smoke/streaming, actual-campus and native-splat browser suites.
The Pages digest reproduced `4c88934257921edab3113fa31d561720606d4becba50fd97fe95060317c06ec2`
at 988,823,738 bytes. Source preservation assertions passed.

The development repository is currently public. The upload excludes generated build
and review workspaces, the nested site checkout, the unreviewed web package payload,
recordings/raw frames and local-only owner reference photographs and photo sheets.
Reviewed `frontend/pages-input` files remain pinned inputs. Ordinary workflow pushes
verify only; no manual Pages release is requested by this Git publication. Existing
release and visual QA records retain their original scope and limitations.

1. Read AGENTS and this handoff, then the final visual review and actual production manifest. Check Git status and the live server without altering them.
2. Inspect the actual current game at matched quad, passage/stair, grass and tree viewpoints, including rotations. Verify what is visible/loaded rather than relying on the mode label.
3. Agree the next bounded implementation objective from the priorities above. Ground continuity and calibrated foliage/source detail are higher-value than another whole-candidate splat experiment or post-processing pass.
4. Coordinate source corrections through the existing shared handoff and immutable/versioned metadata. Keep physics/source assets independent and preserve fallback.
5. Implement in rendering-owned code, then perform relevant functional, continuous-movement, matched-image and sustained-performance checks in a new QA iteration. Report unresolved visual defects honestly and update this handoff.
