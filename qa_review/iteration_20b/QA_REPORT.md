# Step 20B · Anderson Hall and Güney Meydan

[Daylight](http://127.0.0.1:5173/?production=1) · [Evening photo view](http://127.0.0.1:5173/?production=night&dev=1&view=anderson) · [Gallery](index.html) · [QHD walk](hall20/walk.mp4) · [Lower rotation](hall20/rotation-1.mp4) · [Upper rotation](hall20/rotation-2.mp4)

The new Anderson and Washburn models are active. Both Anderson staircases and the square-to-terrace route passed in both directions. The largest gains are the paired bays, revised roofline, even façade illumination and reduced relief between adjacent square supports. The remaining priorities are the landing profiles and actual source rebake, distant environmental detail, the terraced garden and long frames. Production daylight remains the default benchmark. Evening remains experimental.

## Main findings

- [Camera fit and architecture](PRESENTATION.md) — the owner photo has a fitted 41.4° vertical lens in portrait. The normal view stays at 62° and uses a nominal 1.62 m eye height. At the upper façade measurement row the lit span improved from 86.25% to 88.92% of the frame width, against 89.58% in the photo. The [threshold measurement](optics.json) is sensitive to lighting.
- [Physical support](SUPPORT.md) — nine walkable collider records changed. The two original Anderson ramps and passage ramps remain intact. Across owner boundaries, residuals over 5 cm fell from 129 to 2 on the square, 40 to 21 at the west approach and 22 to 10 at the lower landing. No building collider changes were justified by the tested contacts. See [support export](support20.json), [reversible snapshot](before/floors.json) and [changed vertices](final-colliders.json).
- [Publication audit](architecture-20A.json) — the 20A assets use the existing campus transforms. The renderer selects the highest versioned compression index and validates lightmap source digests, rather than assuming the manifest property name is current. The 20A optional compressed building variants are larger than the native downloads. Native GLBs remain in use. New buildings can supply optional per-LOD world extents and material names for automatic validation. The current publication does not declare those optional fields. Runtime bounds for both LODs are retained in the inspection ledgers.
- [Paving inspection](final.json) — the old bake is excluded for changed ground. Publisher-rebaked building maps loaded with no pending work at the stationary check. Paving still needs regenerated ground and bakes. Coverage validation is separate from complete alignment.

## Interactive measurements

RTX 4080 Laptop GPU, Chromium, WebGL2, 2560 × 1440, Ultra. After initial placement, the route driver used mouse and keyboard controls. Controller and navigation remained active. [Calculated metrics](final-audit.json) are from the runs without continuous video. CPU setup, deliberate screenshot holds and the separate court visit are outside the sampled intervals. Mean FPS uses the frame count divided by summed RAF intervals.

| Route | Frames | Mean FPS | p95 ms | p99 ms | Worst ms | Over 50 ms |
|---|---:|---:|---:|---:|---:|---:|
| [North stair](hall20/walking-interactive.json) uphill | 4,298 | 135.1 | 13.9 | 22.4 | 172.2 | 12 |
| North return | 1,351 | 109.6 | 16.7 | 33.4 | 69.6 | 5 |
| [South stair](south/walking-interactive.json) uphill | 1,127 | 107.4 | 19.4 | 38.9 | 138.9 | 7 |
| South return | 1,007 | 98.8 | 16.8 | 27.8 | 55.6 | 2 |
| [Square to terrace](square20/walking-interactive.json) | 7,070 | 121.2 | 14.0 | 25.1 | 233.4 | 15 |
| Terrace return | 3,427 | 102.9 | 19.3 | 33.4 | 116.5 | 14 |

All 1,002 sampled movement positions were grounded and inside navigation. Short interruptions between samples are possible. The largest hitch, 233.4 ms, remains visible. The early 19A and final 20A runs were separate launches and the results do not isolate the cost of any individual feature.

## Environmental inspection

- The bench in the old cedar-square camera was an end-on solid panel. The shape and finish disagreed with the recorded wooden slats. The replacement uses instanced slatted boards, iron legs and feet with the registered facing and unchanged XZ. The source mesh is preserved. The standalone bench camera aimed beyond the bench, so the gallery uses the actual square view.
- Wear on the first 43 cm of lawn uses the published edge distance and blends thin growth and soil inside mapped coverage. The hard paved edge and clean strip of setts still look more regular than the photographs. Grass, path priority, wind pivots and environmental audio remain in place.
- Foliage uses a wider, nonzero alpha-to-coverage transition. Chain-link uses earlier filtered coverage and higher anisotropy. At the café the mesh remains visible behind the posts. The added pines are inferred from the r09/r10 skyline outside the mapped court, without a collision component. Their spacing and small distant crowns remain approximate. Some wire and leaf shimmer persists. A temporal error reduction has not been quantified.
- The experimental evening rig uses physical spot and point lights. Baked daytime diffuse is disabled. The repeated reference view verifies the camera can return to daylight. The sky, central planting, path paving and foreground fixtures still diverge from the owner photo. The rig is intended for Anderson only.

[Procedure, intermediate failures and source ownership](README.md) · [Reference review](PRESENTATION.md) · [Shared handoff](../../NEXTGEN_RENDERING_HANDOFF.md)


## Loading and video

[Balanced QHD audit](loading.json) on the local Vite server used a fresh browser process and a second navigation in that context. Grounded at 9.51 s and 3.92 s respectively. The selected readiness gate opened at 24.07 s and 10.67 s. The gate requires loaded registered buildings, native grass, ready ground and drained asset and preparation queues. The OS and driver caches may be warm. Measured transfers totalled 229.30 MB fresh and 231.67 MB on reload. Campus assets use no-store. These observations do not show reduced repeat transfer. Neither navigation recorded compression fallback, a library error or a failed request.

[Recording](hall20/walking-recorded.json) includes the lawn path approach, two turns, the ascent and return. Both turns measured 6.282 radians. The audio engine loaded all 19 clips, registered 30 stair contacts and played four bird events. The recording captures Web Audio directly. [Offline encoding](hall20/encoding.json) used 665 distinct frames over 59.66 seconds, approximately 11.15 distinct frames per second on a 15 Hz timeline. The low capture cadence does not reflect gameplay FPS. [Decoding and audio checks](verification.json) passed for all three QHD files. Walk peak was -17.5 dBFS. The gallery links were checked and displayed images passed the blank-frame check.

## Regression results

[Frontend tests](unit-final.log) passed 74/74. The initial run caught an obsolete leaf shader assertion. The updated test checks the lower and upper coverage thresholds and the non-MSAA discard branch. [Six targeted tests](regression.log) passed under the ESM harness. The [production build](build.log) passed with Vite's existing large chunk advisory. [Browser and streaming](browser.log), [campus](campus.log) and [native splat and failure fallback](splats.log) passed. The splat suite deliberately serves a missing SPZ response. [GPU sequence](checks.log) records the final exit codes.
