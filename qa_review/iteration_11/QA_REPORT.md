# Step 13B — playable local photographic reconstruction

14 December 2026 · BOUNverse local development application · experimental integration, not production geographical validation.

The 55 MB Brush compact reconstruction is integrated and recommended by **Photorealistic Preview**. The final C2/original Atlas hybrids and architectural models remain available. All photographic candidates retain `validated:false` and `blendValidated:false`. There is no automatic overlapping hybrid representation.

## Try it

Open [the live preview](http://127.0.0.1:5173/?preview=1&v=13b), then **Start photographic walk**. The top bar offers **Architectural**, **Photorealistic Preview**, and **Reconstruction Comparison**. Comparison exposes a direct candidate selector, populated from registered experimental entries. No developer menus are required. P switches preview/architecture while exploring. “Visit photographic walk” is an explicit visit action; changing visual mode alone never moves the player.

Architectural is still the initial normal-gameplay representation. Preview prefers Brush near its observed walk, falls back to clean architecture outside its positional/directional support, and leaves camera rotation unrestricted. Comparison deliberately holds the selected reconstruction through unsupported directions so its defects can be inspected.

## Verified publication and transforms

Read before integration: `data/processed/LOCAL_RECONSTRUCTION_PILOT.md`, the actual local manifest, and the final Atlas package. [Pinned manifest](inputs/manifest.json), [source/copy verification](asset_verification.json), [format verification](inputs/verification.json).

| Candidate | Bytes | SHA-256 |
|---|---:|---|
| atlas-final-hybrid_conformed | 23,264,149 | `bad4f41d994635c83fb33f0fee2dc05a66b838b7aeca0c0973a8f63cc7e702f4` |
| atlas-final-hybrid | 23,263,908 | `12d48644083ab2be6575b20b1856e10253912653b0f990e114c293b3315054a8` |
| brush-local-compact | 55,317,002 | `2bd3e37f13a3f0d78f41d1b3804cc889881b020071cd56963b1ad4e22691bf5d` |

The compact file is gzip SPZ v2 (`NGSP`), **2,475,014 Gaussians**, SH degree 1, fractional bits 12. Metric, right-handed Y-up **W** coordinates. Runtime anchor is **[168, -13, 75]**, unit scale, zero rotation; `rawToAsset` is identity. Unit checks and the actual runtime matrix verify the translation is applied once. Source files and frontend-owned hash-named copies are byte-identical. The 116 MB full-quality candidate is not fetched.

Neither Atlas final hybrid contains C1: the author manifest explicitly combines C2 in Güney Meydan with cleaned original Atlas in the passage/court. Both final variants are separately registered. The regenerated conformed export `bad4f4…` references corrected terrain `f04abf…`; the old `6c64fd…` export is not selected. Raw hybrid `12d486…` was also compared in the actual game against the corrected terrain in [iteration 10](../iteration_10/QA_REPORT.md).

## Runtime integration

- Separate photographic RGBA pass avoids procedural/captured-ground depth fighting. Covered Hamlin, Washburn and Albert Long visuals are omitted only during that pass; collision bodies remain active. Props and whole vegetation instances are suppressed locally. Terrain is never globally hidden. Source sky/distant fragments are bounded by the two author ROI volumes.
- Runtime filtering remains reversible. Brush uses gentler size/needle thresholds than Atlas to preserve facade surfels. Every Gaussian still receives GPU clipping/filtering. Only CPU diagnostic counts are sampled, explicitly marked estimated, to avoid a synchronous multi-million-point audit during loading.
- Direction confidence compares the full camera forward vector with the nearest observed direction. Optional published pitch is supported; missing pitch defaults to horizontal and is a heuristic. Entry below 65°, exit above 85°, with 0.5 s sustained change. Position uses the existing 3–8 m corridor with separate entry/exit confidence thresholds. Hysteresis limits chatter.
- **Unvalidated representations switch exclusively.** No Brush/Atlas overlap and no model/photo dissolve conceals alignment errors. The visual change can still be noticeable. Compatible, reviewed candidates may use existing fade support later. Fixed Comparison is the stable inspection option.
- Source hash verification precedes decoding. A corrupted browser-only test payload was rejected with `Photographic candidate hash mismatch`; clean architecture remained visible.
- Nonblocking preload, one shared Spark renderer, distance-based release and 60 s inactive disposal. Explicit release changed resident compressed SPZ bytes from **55,317,002 to 0**, without changing physics. The shared renderer may retain reusable scratch buffers; this does not mean all VRAM is released.
- New candidates are registry entries with their own transform, hashes, viewing metadata and rendering options; normal selectors populate dynamically. See [renderer contract](../../PHOTOGRAPHIC_ZONES.md).

## Gameplay and physical verification

Tests used **actual Chromium BOUNverse gameplay**, not Claude's viewer. A read-only frozen copy of the corrected F04 campus export isolates comparisons from concurrent publisher updates. See [dataset fingerprint](../iteration_10/current_dataset.json). Campus/terrain/building assets were not overwritten. The live final UI was also checked using the current published registry.

- Continuous recorded walk: Güney Meydan → building approach → passage and stair descent → café terrace → mapped basketball gate → court interior → gate and terrace → turn around → return to Güney Meydan. Both directions passed. The final two-way recording uses mouse/WASD and has **no teleport between forward and return**; one initial test setup pose is used before the route. Court interior lies beyond photographic support and correctly displays architecture/procedural visuals.
- Three supplied stair routes (`162852654`, `162852684`, `167449858`) passed ascent and descent: **6/6** trials. Normal forward controls and existing smooth ramps were used. No collision geometry was changed.
- Fixed-position serialization of **1,800 complete colliders**, including mesh vertex/index arrays, height arrays, shape parameters, handles, translations and rotations, is exactly identical across Architectural, Preview and Comparison. The 34,716,031-byte serialized geometry has SHA-256 `6fa2e0f04942801e00d814b4acec892e59f02c8748f2840a2f4745dad9150bc9` in every mode ([full geometry proof](geometry-proof.json)). Counts may change during ordinary distance streaming; that is independent of representation.
- Continuous wall approach stopped against Washburn with horizontal contact normals. No wall pass-through was introduced. Walk samples stayed inside navigation boundaries. Existing terrain/world-boundary regression checks passed.
- Sparse near-path upward-surfel probe: **23** samples; photo minus existing physical support p5 / median / p95 = **-0.070 / -0.000 / 0.595 m**. This is diagnostic, `certified:false`, not proof of complete ground alignment. Existing terrain and ramps stay active even under photographic imagery.
- 90° and 180° views, lateral movement, close wall views and coverage exits were exercised. Unsupported upward viewing also falls back to architecture; returning to a supported heading restores Brush. Actual UI candidate switches display at most one photographic candidate.

Evidence: [gameplay state](gameplay.json), [physical/stair/failure checks](inspection.json), [final UI checks](final-ui.json), [precise interactive walk](walking-interactive.json), [recorded walk and court samples](walking-recorded.json).

## Screenshots and recording

All matched captures are **2560 × 1440**, DPR 1, identical camera position/rotation/FOV and physical dataset within each three-way group. Camera equality is checked when generating this report. The initial camera pose is instrumentation; traversal itself uses ordinary controls.

- guney-meydan: [architectural](gameplay/guney-meydan-architectural.png), [Atlas hybrid](gameplay/guney-meydan-atlas-final-hybrid_conformed.png), [Brush](gameplay/guney-meydan-brush-local-compact.png).
- hamlin-approach: [architectural](gameplay/hamlin-approach-architectural.png), [Atlas hybrid](gameplay/hamlin-approach-atlas-final-hybrid_conformed.png), [Brush](gameplay/hamlin-approach-brush-local-compact.png).
- passage: [architectural](gameplay/passage-architectural.png), [Atlas hybrid](gameplay/passage-atlas-final-hybrid_conformed.png), [Brush](gameplay/passage-brush-local-compact.png).
- cafe-terrace: [architectural](gameplay/cafe-terrace-architectural.png), [Atlas hybrid](gameplay/cafe-terrace-atlas-final-hybrid_conformed.png), [Brush](gameplay/cafe-terrace-brush-local-compact.png).

[Interactive comparison gallery](index.html) · [continuous two-way gameplay recording](walking-recorded/continuous-two-way-walk.webm).

Additional views: [final preview entry](final-ui/preview-entry-final.png), [unsupported upward fallback](final-ui/unsupported-look-up.png), [Brush reverse comparison](gameplay/passage-local-comparison-180.png), [Atlas at the same reverse camera](gameplay/passage-atlas-comparison-180.png), [clean reverse fallback](gameplay/passage-rotation-180.png), [Washburn wall contact](inspection/washburn-wall-closeup.png), [outside coverage](gameplay/outside-coverage.png), [stair descent](inspection/stair-osm-way-162852684-down.png), [stair ascent](inspection/stair-osm-way-162852684-up.png).

The forced Brush reverse comparison is intentionally bad. Atlas is less smeared there, but still soft and partly misregistered. It was not promoted to automatic reverse coverage. Brush is visibly clearer in forward cobblestone, stonework, windows and passage views; foliage silhouettes and unobserved surfaces remain imperfect.

## Performance

RTX 4080 Laptop, Chromium 160 / ANGLE D3D11, QHD DPR 1, Balanced preset. No quality decimation in the published Brush candidate. The table records **15 s per held view**, excluding video recording. Values are **mean FPS / p95 frame time (ms)**. These are uncapped samples, not a guarantee of a locked refresh rate.

| View | Architectural | Atlas hybrid | Brush compact |
|---|---|---|---|
| guney-meydan | 69.8 / 19.5 | 76.8 / 19.4 | 77.3 / 16.8 |
| hamlin-approach | 68.4 / 19.5 | 74.8 / 19.4 | 72.1 / 19.5 |
| passage | 85.8 / 16.7 | 100.3 / 14.0 | 100.3 / 13.9 |
| cafe-terrace | 167.2 / 8.5 | 192.5 / 8.3 | 165.8 / 8.4 |

The separate continuous keyboard/mouse traversal measures interactive rendering without recording or screenshot intervals. Setup and capture frames are excluded using timestamps:

| Walk | Movement duration | FPS | Mean ms | p95 ms | p99 ms | Frames >50 ms |
|---|---:|---:|---:|---:|---:|---:|
| Forward (Brush preview) | 32.7 s | 74.2 | 13.47 | 22.3 | 27.9 | 3 |
| Return (architectural fallback) | 33.2 s | 206.1 | 4.85 | 8.4 | 11.2 | 0 |

The return FPS is architectural fallback and must not be presented as Brush performance. Forward average exceeds 60 FPS, but p95 exceeds the 16.7 ms budget and a few larger spikes remain. QHD video encoding adds overhead; its frame rate is not used for the clean performance claim. [Full sustained measurements](performance.json).

Final compact readiness: **3.16 s**, including fetch/hash **1.00 s** and decoder initialization **2.15 s**. Earlier full-detail measurements ranged roughly 3.1–4.1 s before diagnostic-scan optimization. Shader warm-up/first display is separate from this readiness timer.

Decoded Brush source arrays occupied about **59.4 MB** in the sustained run; both resident compact SPZ files totalled **78.6 MB compressed**. Chromium reported roughly 385–459 MB JS heap, 189 textures and up to 1,037 geometries during those comparisons. These are not VRAM measurements. `nvidia-smi` observed **3,456–3,458 MiB total device usage**, including desktop/other applications; browser-specific WDDM VRAM attribution is unavailable in this capture. [GPU samples](gpu-total.csv).

### LOD and streaming investigation

Spark quality hierarchy with a 1.5 M target was tested via a browser-only registry override. It did **not reach readiness within 120 s**; no decoder error was reported and the app retained architecture. [Trial state](lod-quality.json). It is not enabled by any published candidate. Full detail is the current recommendation.

The compact SPZ is one gzip payload: spatial clipping is not network streaming. Runtime quality hierarchy generation does not remove the initial full fetch/decode and had unacceptable startup in this trial. A precomputed supported hierarchy/paged asset, with its own hash and metadata, is the appropriate future handoff. No source Gaussian reduction or additional reconstruction was performed.

## Regression results

Production build passed; **42 unit tests passed**. Existing browser movement/streaming, campus and Gaussian suites passed. Their campus snapshot fingerprints remained unchanged. [Build](build.log), [unit tests](unit.log), [browser/streaming](regression-browser.log), [campus](regression-campus.log), [Gaussian regression](regression-splats.log). The final selector/pitch checks additionally passed after the last UI/diagnostic refinements. No paid API requests were submitted.

## Remaining limitations, ranked

| Severity | Category | Finding and next action |
|---|---|---|
| High for unrestricted photo mode | Reconstruction coverage | Reverse/strongly oblique Brush views contain smears and incomplete surfaces. Automatic preview uses architecture; Comparison exposes defects. Claude should add calibrated reverse and lateral coverage, not re-label this as validated. |
| Medium | Rendering/integration | Exclusive transitions visibly change materials/lighting and geometry. Hysteresis reduces chatter, not popping. Retain stable Comparison until compatible alignment/coverage supports reviewed transitions. |
| Medium | Reconstruction/alignment | Peripheral foliage, fine silhouettes and very close views remain soft. Ground residuals and published wall residuals are nonzero. Additional controls/coverage and source cleanup are needed; colliders were not moved to match imagery. |
| Medium | Loading/streaming | 55 MB monolithic fetch and runtime quality-LOD startup remain substantial. Precompute and publish hierarchy/chunks separately before claiming spatial streaming. |
| Medium for strict 60 Hz | Performance | Forward walking p95 exceeds 16.7 ms despite a 74 FPS average. Streaming/upload/GC/encoding can add spikes. Keep effects configurable and distinguish recorded from unrecorded tests. |
| Low / explicit coverage limit | Coverage/geography | Court interior exits photographic support; clean existing visuals remain. The supplied gate is estimated metadata and still needs real-world confirmation. |

No campus positions, footprints, terrain elevations, original SPZ/GLB assets or Claude-owned reconstruction files were changed by this integration. No unvalidated photographic candidate was promoted to production coverage.
