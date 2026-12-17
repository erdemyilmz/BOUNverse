# Step 19B acceptance on 19A · 16 December 2026

[Play daylight](http://127.0.0.1:5173/?production=1) · [Matched gallery](published.html) · [Prioritized scene review](PUBLISHED_REVIEW.md) · [QHD walk with audio](published/walk.mp4) · [Lawn rotation](published/rotation-1.mp4) · [Passage rotation](published/rotation-2.mp4)

The connected route works in both directions. The most visible gains are the lawn at walking distance, recognizable buildings around the square and the repaired stair side. The most conspicuous failures are the blocked first reference, the uphill paving profile and the empty skyline beyond the terrace. The route still hitches. Use daylight for play and keep indirect lighting experimental.

## What changed with the publication

The [19A handoff](../../ENVIRONMENT_ASSETS_HANDOFF_19A.md) and real manifest supersede the [intermediate pass](QA_REPORT.md). The [integrity audit](publication-proof.json) checks the published transforms against campus registrations, asset hashes, shared tree copies, controls and bakes. The renderer makes no edits to the publisher data.

- Fourteen buildings are registered, including seven additions. The renderer retains fallback until replacements load. The new opaque sett strip follows published geometry once ground is ready. At the court, mesh infill uses the original station pairs and gate opening. The fallback wire and intermediate visual posts yield only after all three maps verify. The first distant view lost thin wire under a hard alpha cutoff. The final shader uses filtered alpha at distance. See [earlier](live/r09_cafe_terrace-production.png) and [current](shared/r09_cafe_terrace-production.png) views.
- The 55 library entries include new cedar and weeping variants. Stable seeds select among variants at existing placements. Use the GLB ancestor extras for v1-final pivots. Wind remains synchronized across color, depth and distance passes. New leaves use published materials with the existing provisional transmission response. The legacy calibration is restricted to old hashes. See [lighting and foliage findings](PUBLISHED_REVIEW.md).
- The lawn uses one mipmapped WebGL2 array, five 512 px albedo/GL normal/ORH triplets and two independent linear control slices. The shader uses occlusion and roughness and omits height. Controls preserve the residual base weight, fade over 4 m at the boundary and drive short blades as well as the ground. Path and sports coverage retains priority. Denser, wider near blades and distant patches share variation. All 17 source images match the publication. The [2.17 MB runtime copy](../../frontend/public/environment/lawn19/lawn.json) avoids extra sampler pressure. Retain the single array and raw control channels. The earlier separate samplers exceeded the fragment limit.
- Web Audio starts with a gesture. Local [CC0 samples and processing notes](SOURCES.md) cover wind, leaf movement, birds, distant traffic, café sounds and footsteps. The wind follows environmental strength. The café uses stereo direction and distance relative to the seating. Ambience and footsteps have independent saved controls and a master mute. Distance and speed drive cadence, with mapped steps, road corridors and lawn coverage selecting the surface. Hard surfaces share source recordings with playback variations. These are approximations of the site. The earlier wind track with distant speech was discarded for playback.

## Ground and indirect lighting

The [three tracks across stair 162852684](shared-details.json) returned 170 terrain hits from 183 probes. Of these, 136 were above treads by up to 0.982 m. **All 136 were visually masked.** Triangle union at texel centers closes shared diagonal cracks. The visible opening under the railing was below the short curb. A renderer-only return face extends the curb vertically for the two reviewed ground hashes. It has no lightmap or physics component. A new ground hash disables the return. Uphill paving still folds. The support report flags 180 samples over 2 cm, maximum 0.6073 m. Coverage passed while alignment requires review.

The [binding audit](binding-proof.json) verifies all 126 unique asset/LOD/material keys against 30 master GLBs, including the five ground materials on both levels. TEXCOORD_2 counts match positions. Maps and geometry hashes passed. All ten [baked views](shared/report.json) applied 63 active bindings with none pending. Daylight applied zero. The ground is still the support-conformed v18 publication. No reflattening, collision ramp edits or new UVs were introduced.

## Loading and streaming

Chromium, RTX 4080 Laptop GPU, 2560 × 1440 Balanced. The fresh run opened a new browser context. The second navigation reused it. OS and GPU caches may be warm. Vite campus responses use no-store. The selected visual gate waits for the visible production set. It does not include every possible off-route LOD.

| [Final load audit](shared/report.json) | Grounded | Visual gate | All measured transfer | Production and shared trees |
|---|---:|---:|---:|---:|
| Fresh browser | 7.63 s | 22.75 s | 234.89 MB | 121.38 MB |
| Same context | 3.76 s | 10.45 s | 183.28 MB | 108.00 MB |

The [first 19A load](live/report.json) reached its visual gate in 23.10 s fresh and 11.73 s on reload. The same 21 tree LOD requests transferred 23.97 MB embedded versus 13.40 MB including shared images. The broader production subtotal fell from 131.96 MB to 121.38 MB. Treat timing differences as individual observations. The readiness gate is still long compared with the time to first movement.

[Renderer derivatives](tree-derivatives.json) externalize 280 image slots from 40 compressed copies into 66 content-addressed KTX2 images. Source attribution and licenses follow [the publisher](../../frontend/public/campus/production/LICENSES.md). Materials, nodes, wind extras and compressed accessor bytes match. The store checks source provenance and derivative hashes, shares decoded Sources between owned clones and falls back on load failure. Pending work is bounded by three concurrent decodes, the existing 48 MB predictive buffer limit and a 2 ms scheduling window for up to three compact uploads. Individual uploads and compilation can overrun the window. Native short grass starts early and scatter work yields.

## Sustained movement

[Ultra QHD, capture disabled](published/walking-interactive.json) · [Calculated results](published-metrics.json)

| Direction | RAF samples | Mean FPS | p95 | p99 | Worst | Over 50 ms |
|---|---:|---:|---:|---:|---:|---:|
| Lawn to terrace | 6,807 | 115.9 | 16.7 ms | 22.3 ms | 233.2 ms | 12 |
| Return | 3,020 | 90.6 | 19.4 ms | 33.4 ms | 69.5 ms | 7 |

The driver used normal mouse and keyboard controls after initial setup. Both legs stayed inside the navigation boundary and passed, including a separate court visit. Setup and screenshot holds are excluded. FPS uses sample count divided by summed RAF time. No sampled frame exceeded 500 ms. The worst hitch is still plainly perceptible. The app reported 19 decoded clips with zero errors and 198 stone, 21 stair, 16 grass and 10 concrete steps in this pass.


## Recording and reproducibility

The separate [recorded run](published/walking-recorded.json) delivered 1,535 frames to the capture driver with no capture errors. The app reported nine bird calls, nine café events and footstep counts of 201 stone, 22 stair, 16 grass and 11 concrete. Both mixer channels reached zero independently. The first turn starts around 12.8 s and the second around 46.2 s. The yaw changes are 6.280 and 6.284 radians. Both are within 0.01 rad of a full turn. The walk includes the approach, lawn, square, passage, café terrace, court visit and uninterrupted return navigation. The UI stays visible.

The [offline encoder](encode.py) holds the most recent actual frame on a 15 Hz output timeline. Audio was recorded from the Web Audio master and transcoded to AAC. Frame capture has its own cost. Under recording, measured app frame rates averaged 72.2 and 59.8 FPS. Use the interactive ledger for gameplay timing. The video cannot reproduce every rendered frame or establish high-refresh smoothness.

[Preset results](live/preset-check.json) include Low with LOD1 ground and shadows off, then Balanced, High and Ultra with LOD0 and shadows on. All four reported 63 baked bindings. [Source parity](published-physical-parity.json) matches 18B after excluding only lawn setup in world.ts and visual court tags in infrastructure.ts, using the original CRLF normalization. See [procedure and file history](README.md).

The [Rapier audit](live/geometry-proof.json) produced the same SHA-256 over all 1,794 serialized colliders in each of 11 successive checks. These include Architectural, NextGen, Production reference, daylight and baked, Preview, Comparison, wind off, gusts and returns to prior modes. The digest includes handles, collision groups, transforms and shape arrays. Compare hashes within one running world. Creation order can differ between launches.

The [encoder ledger](published/encoding.json) shows 1,534 distinct frames used over 137.09 seconds, about 11.19 per second. The initial frame timestamp is 6 ms after audio start. Midpoint checks in the encoded clips show the terrace approach, lawn with the historical building frontage and the reverse view of the stair lip. The last shows the conspicuous raised cobble edge still requiring publisher work.

## Regression checks

[Unit suite](unit-shared.log) passed 74/74. The [production build](build-shared.log) passed with Vite's large chunk warning. [Browser smoke and streaming](browser-19.log) passed, including fallback, locomotion, settings, triangle collision, distance unloading and reloading, and terrain safety checks.

[Campus](campus-19.log) and [splats](splats-19.log) passed. Campus hashes were unchanged. The splat suite includes a deliberate HTTP 404 to test missing SPZ fallback. [All exit codes](checks19.log) were zero. The [final verification](published-verification.json) checked gallery targets, the publication digest, route events, independent mixer settings, both turns, geometry and the three MP4s. Beginning, midpoint and end samples decoded at 2560 × 1440. Peak audio levels were −16.7 dBFS for the walk, −30.0 for the lawn and −20.3 for the passage.
