# Step 24.5 — performance recovery and visual refinement

23 December 2026 · local development only · RTX 4080 Laptop / Chromium ANGLE D3D11.

**Result:** rendering submissions and background preparation are reduced, the mapped night-light distribution is improved, and gameplay/collision regressions pass. **Sustained 90 FPS and p95 below 20 ms are not achieved consistently.** A fresh paired walk improved substantially, but another final uncapped run regressed and stalled for 1.35 seconds. Both are retained below. Near-photorealism remains open.

[Matched full-resolution gallery and gameplay](index.html) · [Implementation / rejected experiments](IMPLEMENTATION.md) · [Machine-readable metrics](metrics.json) · [Walking CSV](walking-metrics.csv) · [Individual feature costs](feature-costs.csv) · [Camera parity](camera-parity.json) · [Reproduction](README.md)

## Changes that were actually selected

- Same near-building geometry/materials consolidated into bounded 1 km cohorts; three bounded cell-preparation jobs instead of serial preparation.
- The already-discarded interior canopy triangles are omitted reversibly. Boundary triangles retain the original shader clipping. No visible woodland is indiscriminately removed.
- Forty unique linear terrain-control tiles share a texture array/lookup and two terrain atlas-page draws, plus the existing outer-campus coat. Original positions, Float32 normals, indices/coverage and protected playable surfaces remain.
- Raw RGBA weight decoding preserves RGB at zero alpha. No Canvas premultiplication or source-asset edit.
- Shared bounded Meshopt workers; active-world compilation; closer woodland tiers loaded on demand; unchanged instance buffers retained in idle views; empty instanced draws hidden. A reproduced/proven late-LOD hysteresis edge was fixed, preserving ready detailed coverage rather than retaining a provisional card.
- Fixture-aware night lighting: mapped globe/bollard omni emitters, facade/banner spots, bounded sky/moon fill and gradual period adaptation. Four contributing slots on Balanced/High/Ultra, two on Low; one High/Ultra spot shadow and no point-light cube passes. No new fixture positions.
- Empty, first-person-safe character observer interface, compatible with the published +Z-forward / feet-origin contract. No stand-in or primitive avatar is loaded.

QHD resolution, High texture filtering, vegetation density, source LOD geometry and High shadow-map size were not silently reduced. Original architectural and photographic modes, water/atmosphere improvements, minimap, colliders and movement remain.

## Sustained actual walking

2560×1440, DPR 1, High, FOV 62°. Same original 144-waypoint route, actual W/A/D and mouse input, both directions, court/café detour, wall approach, lateral movement and full rotations. One placement precedes traversal; no route-waypoint teleports. Timing excludes screenshot/bookend pauses and recording overhead. Genuine render stalls remain. The two uncapped pairs use identical `--disable-frame-rate-limit --disable-gpu-vsync` arguments; those are diagnostic browser arguments, not a runtime resolution or quality change.

| Run / direction | Mean FPS | p95 ms | p99 ms | Worst ms |
|---|---:|---:|---:|---:|
| Legacy 24, first uncapped / forward | 70.2 | 33.0 | 52.2 | 202.2 |
| Final 24.5, first uncapped / forward | **54.3** | **44.4** | **77.4** | **1,355.4** |
| Legacy 24, first uncapped / return | 58.1 | 34.2 | 53.9 | 156.0 |
| Final 24.5, first uncapped / return | 58.9 | 41.4 | 47.5 | 169.8 |
| Legacy 24, fresh repeat / forward | 57.5 | 36.2 | 57.6 | 177.6 |
| Final 24.5, fresh repeat / forward | **82.0** | **30.5** | **47.9** | **301.0** |
| Legacy 24, fresh repeat / return | 51.3 | 40.9 | 62.2 | 148.5 |
| Final 24.5, fresh repeat / return | **69.5** | **32.6** | **51.3** | **135.4** |

The fresh pair improves about 42.5% / 35.6%, but the first pair prevents claiming a universal recovery. Rounded >50 ms counts in the fresh pair fall from 53→44 forward and 41→26 return. The 301 ms repeat stall also remains. These are two sequential pairs on a shared laptop, not a statistically controlled hardware benchmark. Power settings/user processes were not changed: Balanced scheme, AC, 100% battery; observed GPU operating points vary considerably. GPU clock/temperature readings are observations, not proof of the cause of a particular stall. [Operating points](gpu-operating-points.csv).

The standard, capped-context comparison improves from **47.6/41.4** to **53.1/51.9 FPS**, with p95 about 33 ms in both. The current full night route measures **54.0/53.6 FPS**, p95 33.3 ms. Those runs cluster around the browser's 60 FPS cadence and cannot establish 90 FPS headroom.

The earlier **77.4/66.3** intermediate pair is retained at `walk-after-uncapped/`, but predates the provisional-LOD correctness fix and is not substituted for final results. Historical Step 24's 74.6/62.2 and pre-24's 112.2/96.2 were obtained in older sessions; they are context rather than an identical current-session control.

All final route runs pass, including the poor-performance run: all sampled positions are grounded/in bounds and both endpoints/court excursion pass. Rendering performance and physical correctness are separate acceptance results.

## Controlled feature costs and bottlenecks

WebGL2 `EXT_disjoint_timer_query_webgl2` is available. The preserved control run hides one visual layer at a time, restores it, and separately tests shadows/reflections. QHD, camera and preset remain fixed. GPU values below are **mean timed renderer calls**, including occasional reflection calls; they are not complete GPU-frame telemetry. CPU render-call wall time can include driver backpressure. Raw ledgers also provide timed GPU sums per RAF. Controls are sequential, non-additive and subject to scheduling/clock/cache variance.

| Terrace control | GPU render-call mean ms | Calls at sample end |
|---|---:|---:|
| All features | 11.74 | 619 |
| New woodland hidden | 10.85 | 545 |
| Near buildings hidden | 11.47 | 441 |
| Terrain coats hidden | 11.26 | 600 |
| Campus plant library hidden | 11.45 | 613 |
| Grass/legacy vegetation group hidden | 11.04 | 562 |
| Distant 23A scenery hidden | 9.92 | 455 |
| Shadow passes disabled | 10.32 | 598 |
| Water reflection disabled | 10.80 | 598 |

These were diagnostic controls, not selected feature removals. Near Anderson, hiding campus plants saves about 1.9 ms in that control, shadow disabling about 1.3 ms, and new woodland about 1.1 ms. The court sequence drifts enough to produce negative apparent savings; those results are retained rather than presented as causal costs.

CPU samples expose geometry-attribute update checks, material/program setup, uniform uploads and matrix work. Submission is material, but reducing a counter alone is insufficient: the rejected native multi-draw test reduced 683→579 calls without a repeatable FPS gain. The selected simpler cohorts and terrain consolidation preserve working behavior.

Representative matched terrace submissions fall **619→about 476–501**; court submissions fall **896→about 683–690**. Triangle totals remain close: an uncapped terrace diagnostic changes 4.766→4.812 M and court 4.927→4.990 M because broader cohorts alter frustum granularity. The views and source geometry remain; this is not a resolution/detail reduction. Static held-view throughput can exceed 100 FPS, but it does not establish sustained route performance.

Remaining highest costs are first-visible buffer/texture/program work, GC/driver stalls, alpha vegetation/native campus detail, shadow work and CPU material/attribute submission. No full-scene reflection pass was added. No broad matrix freeze or unproven BatchedMesh migration was promoted.

## Startup, transfers and memory

| Cold-browser development run | Local ready | Full background ready |
|---|---:|---:|
| Matched legacy held-view probe | 44.1 s | 94.9 s |
| Revised held-view probe | 36.1 s | 87.8 s |
| Final accepted screenshot run | **34.1 s** | **64.7 s** |
| Final complete mode/network run | **31.9 s** | **58.6 s** |

Startup follows the prior harness's Balanced startup then High preparation; all timed/captured gameplay is High. Browser profiles are fresh, while OS/driver shader caches and other desktop work are not cleared. The final runs improve against the current matched legacy probe, but historical Step 24's 30.2 s local readiness was already faster than some final measurements. A guaranteed reduction from that historical number is not claimed. Background readiness is nonblocking and not added to local readiness.

The full CDP ledger measures **365.6 MB / 2,929 requests** by background readiness: development application/other 15.4 MB, environment 80.1 MB, campus 242.0 MB, maritime 0.14 MB and distant 23A 27.9 MB. The entire production collection/all LODs are not fetched at startup. [Network/mode ledger](modes-final.json).

Final multi-view scene storage estimate is **3.972 GB**: 487 MB buffers and 3.484 GB texture variants. It includes hidden/source CPU geometry and excludes driver padding, dormant caches and render targets. Additional cohort copies cost about 37 MB; texture residency has not substantially recovered. Matched three-view estimates were 3.770 GB before / 3.806 GB after the structural changes. Different mode/view sweeps naturally retain different resources.

Peak sampled final walking JS heap is **1.382 GB**. End-of-mode CDP reports 215 MB used heap, 1.267 GB backing storage and 18 MB embedder heap. Own-browser process sums are 6.945 GB working set / 8.970 GB private commit; these sums are not unique physical RAM. NVIDIA's mode-end reading is **5,077/12,282 MiB globally used/total**, not this browser's allocation. Water target estimate remains 2.765 MB. Per-browser driver VRAM telemetry is unavailable.

## Night and visual review

The actual warm mapped pools now spread across pavement, and an inferred existing-facade entrance mount helps orientation. Sky/ground fill and a moon key separate near silhouettes; bounded adaptation is gradual rather than a global daytime brightness change. Existing distant window/bridge/vessel emission and water context reflections remain.

The final fade-out/restore control holds **706→706 programs**, one spot shadow and zero point cube shadows. Its p95 is **16.8 ms**, worst **16.9 ms**, showing that zero-power reassignment no longer changes the shader layout. This is a held capped-camera control, not the whole-campus FPS result.

Night remains approximate and incompletely lit. Unlit lawn/facade areas, opaque windows and foliage fringes remain. Coordinate-following Playwright traversal proves physical navigability, not comfortable human navigation in every dark corner. The PNGs and recordings expose this limitation; no claim of calibrated real fixture photometry or completed nighttime realism is made.

Daylight materials/exposure and corrected normals are preserved. Source paving folds/seams, apparent contact offsets and some clean/flat/opaque surfaces remain visible. Geographic positions were not moved to conceal them. No global post-processing colour adjustment or reflective treatment of unclassified dark openings was used. See the implementation audit and publisher coordination for exact remaining data needs.

## Functional regression and source preservation

- **114 unit tests**, TypeScript/private build, browser/streaming, actual campus and native-splat suites pass. The browser suite was rerun after synchronizing both pointer-lock test harnesses; assertions are unchanged.
- **11 mode selections**, including experimental baked mode, and all four quality presets pass. Fixed-pose **1,796 static colliders** serialize identically within the session. Movement streaming counts can vary normally along the route.
- Original furniture/hoops/railing and replaced near-building duplicates remain hidden when replacements are ready. Photographic comparison/native decoding and missing-SPZ fallback pass.
- Injected 24A manifest HTTP 503 leaves **54 old near-building batches** visible; the player walks **7.79 m** grounded/in bounds. Expected 503s and the native-splat failure fixture's expected 404 are not unexpected application failures.
- All **7 protected legacy/deployment digests, 755 v23 scenery files, 34 maritime files and 676 v24 files** pass. Campus data, original GLB/SPZ/textures and deployment inputs are unchanged by this task.
- Final runtime source hashes are frozen in `final-source-hashes-v2.json` / `final-source-v2/`. Earlier snapshots and rejected experiments are retained. Only regression-harness synchronization and documentation were updated after the GPU captures.

## Recordings and reproduction

[Day gameplay](video-day-final/walk.mp4) is 143.0 s; [night gameplay](video-night-final/walk.mp4) is 143.3 s. Both retain continuous two-way walking, court/café visit, stairs, lateral movement, wall approach and two complete rotations. End-to-end video/audio decoding passes, with no capture-write errors. Real Web Audio master is retained; no substituted soundtrack.

Native QHD PNGs are the visual-quality reference. Videos use QHD CDP JPEG quality 78 and a 15 FPS encoded timeline with **10.35 / 10.16 distinct captured frames/s**. These are capture rates, not engine FPS. Encoding ran only after GPU timing completed. All source JPEGs/audio/timestamps remain.

Use `http://127.0.0.1:5173/?production=1` or `?production=night` for the current private application. `legacyPerformance245=1` restores the Step 24 paths; `legacyNight245=1` retains performance changes with the older night calibration. `legacyRendering24=1` also disables the new 24.5 paths. No public deployment was performed.
