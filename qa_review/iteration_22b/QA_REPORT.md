# Step 22B · Environmental rendering and transitions

17 December 2026 · [Gameplay gallery](index.html) · [Façade investigation and lighting controls](RENDERING.md) · [Browser transition measurements](live.json) · [Coast checks](published.json)

## Readiness and recovery

On the running Vite server, headless Chromium at 2560 × 1440 with a fresh persistent profile reached gameplay **29.33 s** after navigation. A repeat in that profile took **17.77 s**. Resource Timing counted 142.90 and 7.46 MB transferred through those samples. These trials do not purge OS caches or include all subsequent streaming. Earlier 21B QA waited for a different all-assets condition, so the two steps cannot be compared directly for startup.

The initial screen is present before JS starts. It reports stages and resource counts, waits for physical support, local models, ground and applicable lighting, vegetation and bake resources, then checks shader preparation, GPU completion and stable samples. The distant layer was pending at first reveal and again immediately after compression rebuilds. The old horizon covers those intervals. Walking and normal LOD changes do not call the panel.

| Change | Manager time in seconds |
|---|---:|
| First evening | 30.78 |
| Day, evening, day | 1.10 / 1.11 / 1.08 |
| Rapid night → NextGen → Production, final request | 1.11 |
| Cancel evening and restore | 1.11 |
| Low, High, Balanced | 6.35 / 6.37 / 2.69 |
| Architectural, NextGen, Production | 5.87 / 3.31 / 1.67 |
| Compression off, on | 11.56 / 8.20 |

These times include fades. The first evening change overlapped geographic streaming and remains a long wait. The trace does not isolate all GPU, CPU and network costs. Sampled transition JS heap reached 660 MB, excluding GPU allocations. All spawn and subsequent checkpoints retained 1,778 colliders, the same horizontal position, zero rotation and 62° FOV. Maximum vertical drift was under 0.115 mm. Walks exercise turning separately.

[Injected failure](retry.json) returned HTTP 503 on the first Production manifest. Architectural fallback was usable at 15.67 s and Production restored on the same page at 37.39 s with the collider count intact. This test predates the new geography. The manager uses superseding request IDs, a 90 s deadline, 45 s for rollback and a retry control. The final run exercised rapid selection and cancellation. It did not force a GPU reset or exhaust every deadline.

## Runtime and earlier experiments

The loader shares pending content hashes, retains decoded dormant LODs and shared texture sources, and paces uploads. Vite verifies requested digests before permitting immutable caching. Mutable publication URLs revalidate. A deployment server needs equivalent cache headers. Per-asset preparation uses asynchronous compilation. The transition gate uses compilation and a WebGL2 fence after an earlier global async poll encountered a disposed program. An offshore readiness timeout also exposed a distance gate that was corrected.

Dormant building and library allowances in MiB are 0 + 0 on Low, 40 + 16 on Balanced, 64 + 24 on High and 80 + 40 on Ultra. Estimates include buffers and mip levels, excluding driver overhead and active resources. A 208 MiB trial stalled on the square with a lost renderer. Its cause was not established. [Pre-geography metrics](metrics.json), [earlier transitions](release.json) and [draft coast](coast.json) remain separate. Intermediate indexed walks spanned a publisher revision and are excluded from the final comparison. An earlier splat test detected changed campus files during publication and passed on rerun.

## Live scenery

The final run used the [22A publication](../../ENVIRONMENT_ASSETS_HANDOFF_22A.md) generated at 17:40:03 UTC. Hamlin LOD0 was visible. The new roofline and white frames are clearer in the matched views. The black fragmented façade in S5 was Washburn with a v18 lightmap on its v20 geometry in the standalone comparison. Changing only the map to v20 removed it. Production already used the correct pairing. The [controls](RENDERING.md) preserve the original lighting experiments. Default daylight is unchanged.

The local sea and 30 tiles shared the same material. Both shores, bridge, evening and daylight return rendered without reported errors. Offshore poses use the developer camera. They do not extend navigation. The 22A terrain uses Copernicus DEM GLO-30, © OpenStreetMap contributors (ODbL) and Overture Maps Foundation footprints including Microsoft ML. Retain the [publisher credits](../../frontend/public/campus/production/LICENSES.md). Of 69,917 building heights, 1,494 are observed, 293 estimated and 68,130 inferred. Buildings and tree crowns look simplified up close. Road lines are missing. Water can form regular bands. Evening foliage and shore detail are very dark. Glass still has limited room depth.

The publisher's support-split paving is a candidate. These tests retained the manifest's v18 paving, runtime floor correction and exclusion of the incompatible ground bake. The probe reported valid coverage, incomplete alignment and review required. Candidate paving was neither promoted nor certified.



## Continuous exploration

Ultra daylight, 2560 × 1440. The scripted browser supplied key and mouse inputs after preloading, timing animation-frame intervals during the walks. The square route includes the Hamlin–Washburn passage. Still captures and the separate court visit are excluded from the timing arrays. These are single runs on the same machine at different times. The first geographic pass used the 21A campus with draft 22A scenery. The live pass includes the published 22A Hamlin Hall, revised geographic data, the crown exclusion and indexed instancing. Background load, cache state and changing frame counts limit attribution.

[Step 21B and live 22A](live-metrics.json) · [First geographic pass](geo-metrics.json) · [North](hall-live/walking-interactive.json) · [South](south-live/walking-interactive.json) · [Square](square-live/walking-interactive.json)

| Route | Version | FPS | p50 ms | p95 ms | p99 ms | Worst ms | Frames >50 ms | Peak sampled JS heap MB |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Anderson north out | 21B | 105.3 | 8.3 | 16.7 | 30.5 | 88.8 | 10 | 974 |
| Anderson north out | 22B initial geography | 61.4 | 13.9 | 36.1 | 72.1 | 191.6 | 47 | 1000 |
| Anderson north out | 22B live 22A | 84.9 | 11.1 | 19.5 | 38.9 | 119.4 | 18 | 1105 |
| Anderson north return | 21B | 92.9 | 11 | 19.4 | 36.1 | 80.5 | 7 | 894 |
| Anderson north return | 22B initial geography | 50.1 | 16.7 | 36.1 | 75 | 241.7 | 15 | 973 |
| Anderson north return | 22B live 22A | 70.8 | 13.9 | 24.9 | 38.8 | 72.3 | 4 | 906 |
| Anderson south out | 21B | 82 | 10.9 | 27.6 | 63.8 | 152.7 | 13 | 1018 |
| Anderson south out | 22B initial geography | 72.5 | 11.1 | 30.5 | 50.2 | 130.5 | 8 | 1120 |
| Anderson south out | 22B live 22A | 73.4 | 11.1 | 30.5 | 58.4 | 94.5 | 9 | 1108 |
| Anderson south return | 21B | 89.7 | 11.1 | 19.4 | 30.7 | 66.6 | 3 | 882 |
| Anderson south return | 22B initial geography | 75.2 | 13.8 | 22.1 | 47.3 | 66.6 | 6 | 1163 |
| Anderson south return | 22B live 22A | 72 | 13.8 | 22.2 | 33.4 | 122.1 | 4 | 1166 |
| Square out | 21B | 113 | 8.3 | 16.7 | 30.6 | 313.9 | 21 | 1147 |
| Square out | 22B initial geography | 89.2 | 11 | 19.5 | 36.1 | 144.4 | 27 | 1046 |
| Square out | 22B live 22A | 95.8 | 8.4 | 19.5 | 36.1 | 138.7 | 27 | 1047 |
| Square return | 21B | 89.1 | 11.1 | 22.2 | 38.9 | 116.7 | 16 | 1106 |
| Square return | 22B initial geography | 45.9 | 16.8 | 44.3 | 91.7 | 350 | 54 | 1014 |
| Square return | 22B live 22A | 76.8 | 11.2 | 22.4 | 39 | 141.6 | 15 | 1016 |

| Series | Repeated hashes | Approx. repeated MB | Texture preparations | Assets prepared | Max upload ms | Sum of compile waits s |
|---|---:|---:|---:|---:|---:|---:|
| 21B | 135 | 258 | 4199 | 709 | 189.5 | 28.48 |
| 22B initial geography | 109 | 246 | 4035 | 667 | 228.6 | 22.83 |
| 22B live 22A | 109 | 243 | 3971 | 667 | 218 | 15.48 |

Each route starts in a separate page. Repeated hashes count requests after the first occurrence in that route, even when served from browser cache. MB totals sum rounded per-route asset lengths. These are indicators of repeated processing, not network transfer measurements. Upload maxima cover preparation across the session. Compilation waits can overlap and include scheduling. Neither directly identifies the cause of an individual slow frame.

All six legs ran on 22A with packet 568cb137. All 944 sampled positions were grounded and inside navigation bounds. The separate court visit passed. The north and square series each completed two full yaw rotations. No browser, request or console errors were recorded on those walks. Sampling cannot exclude shorter transients.

The final walks saw 29 dormant LOD hits and 26 fewer repeated hashes than 21B. Texture preparations fell by 228. The largest walking interval fell from 313.9 to 141.6 ms, but 77 frames exceeded 50 ms compared with 70 previously. Every leg had a slower p95 and lower mean FPS than 21B. Peak sampled JS heap rose from 1,147 to 1,166 MB. The maximum timed upload reached 218 ms across the full sessions. The results support less repeated work and a smaller worst walking hitch in this run. Sustained frame pacing remains unresolved. Next isolate upload waits on the return paths before increasing residency.

## Verification and rollback

[Unit tests](unit-live.log) passed 82/82. The [production build](build-live.log) passed with the existing large-chunk advisory. The sequential [browser](browser-live.log), [campus](campus-live.log) and [splat](splats-live.log) suites passed. These exercise fallback, input, collisions, terrain streaming, live replacement, comparison, native decoding and failure handling. The missing-resource message in the splat failure exercise is expected. The final campus and splat tests confirmed unchanged publisher hashes during their respective runs.

The [pre-change files](snapshot/) and [working tree inventory](start.txt) are selective references. Compare renderer changes individually. Preserve unrelated edits and publisher assets. Append &legacyHorizon=1 to the Production URL to keep the earlier context. A missing or incompatible distant publication also retains fallback. See the [project handoff](../../PROJECT_HANDOFF.md) for the operating baseline.
