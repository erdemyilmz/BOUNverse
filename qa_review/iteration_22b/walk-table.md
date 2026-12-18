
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
