# BOUNverse • Step 21B environmental integration

[Matched views and videos](index.html) · [Camera audit](camera-pairs.json) · [Support review](SUPPORT.md) · [Measurements](results.json) · [Published assets](../../ENVIRONMENT_ASSETS_HANDOFF_21A.md)

## Decision

Keep Production daylight as the benchmark. The 21A vegetation, garden and Theodorus update are running on the Step 20B physical world. Keep the legacy paving adaptation pending a corrected export. Neither the current ground nor the replacement is fully aligned. The approach is more recognizable, particularly from the stair feet. The photo still shows narrower seating, closer stairs, denser planted banks and a different foreground path. No geography, collider, FOV, global exposure, engine or interaction changes were made.

## Visual evaluation

Fourteen pairs use identical reported position, rotation and FOV in Chromium. The existing portrait control was used only for owner.png. The other captures use 62° vertical FOV, 1600 × 900, Balanced. The baseline is the original 20B app on 20A. Its only console error was a missing favicon. The final run uses 21A and new runtime changes together. The comparison does not isolate the contribution of individual shaders. Cameras move between captures, so preparation can still be in progress, particularly in the first approach and last portrait.

* Anderson has an identifiable hedge line, stone terrace fronts, planted banks and flanking tree crowns. Both stair runs remain visible. The new geometry follows existing support. Trunks still read thick, crowns repeat and the terrace is too wide relative to the photo. The lower approach remains too paved. Retaining cheeks and the areaway rail have no new barrier colliders. See the [physical limitations](SUPPORT.md).
* Nearby off-camera trees now remain shadow casters. The square already had distinct dappled light, with little difference in its matched still. Close leaves can still obstruct the canopy camera. A root-seeded ±3.5% diffuse variation and up to 9.5% reduction of indirect diffuse inside the crown approximate shelter. The shadowed thin-leaf term retains the calibrated scale with modest angular shaping. This is not measured leaf optics. A symmetric derivative ramp on tree cutouts softens edges where alpha-to-coverage is available. Binary cutout remains for non-MSAA passes. Fine leaf shimmer and discrete changes in crown density remain possible.
* Branch and trunk timing vary by root within 3%, flutter uses pivot phase. Colour, depth and distance use the same anchored rig. Existing LODs remain until replacements are resident. The switch distance follows height within bounded limits with a four-metre hysteresis band. No cross-fade or new wind motion was imposed on the wall climber.
* The passage remains comparatively bare. The selected stone-only daylight adjustment warms diffuse shade. Glass is unchanged. The existing daylight distance fog and horizon were retained without evidence for heavier haze. The 21A closed court fence would obstruct the functional gate. Only its hoops are drawn alongside the existing fence. The court sits farther from the café than in the photo.
* Evening exchanges the directional shadow for a downward stair light. The blue background and warm façade separate silhouettes, but the flood washes remain uniform, the path pools have hard edges and the roundabout is dark. The two previous attempts (candidate and after) exceeded 16 fragment texture units on grass. The retained approach passed in verified and landscape. No second shadow sampler is needed.

## Walking and performance

Actual Chromium gameplay at Ultra, 2560 × 1440. The harness sets the initial pose, then uses continuous keyboard and mouse input. Two full turns per outbound north and square route, plus lateral and court checks. Timing excludes still capture and recording. FPS is total frames divided by sampled RAF seconds. Quantiles use the sorted frame at floor(n × fraction). Sampled heap is JavaScript memory in decimal MB, including QA overhead. It is neither VRAM nor total browser memory.

| Route | Frames | FPS | p50 ms | p95 ms | p99 ms | Max ms | >50 ms | Peak sampled heap MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [North up](hall21/walking-interactive.json) | 3366 | 105.3 | 8.3 | 16.7 | 30.5 | 88.8 | 10 | 974 |
| North return | 1145 | 92.9 | 11.0 | 19.4 | 36.1 | 80.5 | 7 | 894 |
| [South up](south21/walking-interactive.json) | 857 | 82.0 | 10.9 | 27.6 | 63.8 | 152.7 | 13 | 1018 |
| South return | 923 | 89.7 | 11.1 | 19.4 | 30.7 | 66.6 | 3 | 882 |
| [Square through passage](square21/walking-interactive.json) | 6692 | 113.0 | 8.3 | 16.7 | 30.6 | 313.9 | 21 | 1147 |
| Terrace return | 2990 | 89.1 | 11.1 | 22.2 | 38.9 | 116.7 | 16 | 1106 |

All six directions passed with 979 grounded, in-bounds samples. Both court crossings passed. There was no sampled locomotion regression. Full turns were approximately 6.282–6.284 radians. The [north](hall21/walk.mp4) and [square](square21/walk.mp4) videos are separate recorded passes with the game audio mix. South has a timing ledger and endpoint captures. Video encodes at 15 Hz using captured timestamps. See [north cadence](hall21/encoding.json) and [square cadence](square21/encoding.json) for actual unique frames.

Frame stability remains a regression against the [20B run](../iteration_20b/QA_REPORT.md). Every p95 was higher. North uphill worst improved from 172 to 89 ms, but south ascent p99 increased from 38.9 to 63.8 ms and square worst rose from 233 to 314 ms. These are single runs, not causal benchmarks. The earlier 21B runtime on 20A also had spikes. See hall, south and square without the 21 suffix in results.json.

## Startup, repeated work and memory

[Fresh and repeat run](current.json) · [Fresh resources](current/fresh.json) · [Repeat resources](current/reload.json) · [Initial private session](initial.json) · [20A disk session](disk.json)

| Balanced QHD | Grounded s | Ready s | Transfer MB | Campus MB | JS heap MB | Geometries / textures / programs |
|---|---:|---:|---:|---:|---:|---|
| 20B fresh private | 9.6 | 26.7 | 232.7 | 165.7 | 536.6 | 362 / 542 / 85 |
| 20B reload private | 5.4 | 15.4 | 184.0 | 165.3 | 521.8 | 349 / 534 / 85 |
| 21B + 21A fresh disk | 8.7 | 25.2 | 243.2 | 176.4 | 518.2 | 376 / 611 / 96 |
| 21B + 21A reload disk | 4.9 | 13.4 | 7.5 | 1.0 | 457.2 | 374 / 611 / 95 |

Grounded is the pre-Explore checkpoint. Readiness also waits for native meadow, ground, buildings, all four landscape entries and empty library, fetch and preparation queues. Transfer sizes use Resource Timing. The Vite dev middleware conditionally revalidates campus binaries with stat-based weak ETags and leaves metadata live. Private Chromium on the revised server with 20A still transferred 201.4 MB on reload. A disk-backed profile with 20A transferred 7.3 MB. Benefits depend on browser cache capacity and hosting headers.

The runtime prioritizes ground and close building loads within the existing queue. Stable instance lists avoid rewriting transforms and recomputing bounds on every camera rotation. Shader readiness, texture uploads and revisits still cost time. The fresh 21A run prepared 539 textures with 4.21 s cumulative compile wait and 27.6 ms maximum upload. South timing recorded a 189.5 ms maximum upload since startup. This does not locate that upload within a specific walking frame.

At the final square capture 83 of 203 decoded records reused a previous SHA, representing about 172 MB of repeated input over the session. Large building LOD switches and released tree batches contribute. Browser cache hits still require parsing, preparation and GPU upload. A bounded resident LOD policy merits a separate memory and timing comparison before extending retention. The current 48 MB prefetch budget and unloading remain in place.

## Verification and evidence

[78 tests passed](unit-final.log) · [Build passed with chunk-size advisory](build-final.log) · [Browser](browser-21.log) · [Campus](campus-21.log) · [Splats](splats-21.log) · [Exit codes](checks21.log)

The smoke and streaming checks, campus integrity checks and native decoding and failure fallback tests passed. The expected missing-resource exercise is retained in the splat log. All six MP4 files decoded at the beginning, middle and end at 2560 × 1440. Unique captured cadence was 10.71 and 10.75 frames/s. No GPU memory estimate was inferred from object counts.

Use a new iteration directory for future runs. The controls were views-21.mjs, disk-21.mjs, walk20-21.mjs for hall and square, south-21.mjs, and encode.py after timing. For the final walks ROUTE was hall or square and BOUNVERSE_PHASE was hall21, south21 or square21. BOUNVERSE_VIDEO was set only for recording. The initial camera baseline and startup snapshot predate 21A. The final manifest copy matches the live SHA-256 at review. Earlier attempts and test logs remain for diagnosis.
