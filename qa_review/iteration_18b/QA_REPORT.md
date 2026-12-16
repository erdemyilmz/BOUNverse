# Step 18B — living environment and natural realism

Implemented in the existing WebGL2 application and tested against the actual campus. The final version consumes Claude’s **18A** production publication, including native branch rigs, photographic ground vegetation, contextual decals, corrected paving and optional genuine indirect maps. Reliable daylight remains the default. Existing visual modes, geography and physical geometry are preserved.

[Live campus](http://127.0.0.1:5173/?production=1&v=18b) · [Developer wind settings](http://127.0.0.1:5173/?production=1&dev=1&v=18b) · [Matched gallery](comparison.html) · [Continuous gameplay](after/walking-recorded/continuous-two-way-walk.webm)

## What changed

- One campus-space travelling wind field drives trunk/branch rotation, leaf/needle flutter, grass and shrubs. Source root weights and branch pivots anchor the plants. The same deformation reaches colour, depth and distance passes; no per-leaf CPU simulation is added.
- Final four-component wind attributes and parent-owned compressed pivots are decoded correctly. Native trunk origins are preserved. Integer geometry is expanded before transforms, avoiding quantization wrap. Profile uniforms share programs across tree appearances and LODs.
- Thin diffuse transmission uses the authored linear alpha/colour contract, shadowed sunlight and reduced frontal diffuse energy. The source canopy normals/vertex colour, roughness and alpha masks remain active. A reversible 0.35 preview gain limits the excessively strong published transmission texture; source factor and runtime gain are recorded separately. Ground plants with only a human-readable translucency hint use the conservative wrap fallback; an indexed binding is requested in the handoff. Bark is explicitly excluded from foliage shading. This is a custom adapter: the installed Three loader does not natively support KHR_materials_diffuse_transmission.
- Fourteen new tree appearances are registered at existing locations. Near lawn uses the actual photographic short-grass mesh; curved sparse geometry remains the distant approximation. Clover, sparse weeds, edge grass, dry patches, ground cover and three litter types follow lawn/tree/path logic. Registered shrubs use the new low shrub.
- The 823 source decals replace the older overlapping microdetail layer after loading. Paving/embedded step triangles generate localized visual terrain coverage; physical ground remains active.
- Sun-suppressed HDR IBL and direct sunlight stay aligned. Production removes duplicated hemisphere sky fill after HDR readiness. Distant-only height haze and wind-related water micro-normals improve context without a cinematic filter or fog concealing nearby assets.
- Compact SHA-bound LODs, shared KTX2 decoded Sources, worker pools, serialized texture preparation, shadow precompilation, LOD hysteresis and bounded predictive buffer prefetching improve streaming. Native masters remain available as fallback.

## Actual visual evidence

16 matched QHD camera pairs cover grass, trunk/canopy, front-lit/backlit leaves, Güney Meydan, passage, stairs, Rectorate, café, court, Anderson and Bosphorus. [Camera parity](camera-parity.json) verifies position, rotation, 68° vertical FOV and matching quality. Most views use Balanced; the two Rectorate preset views are explicitly labelled. Original before images use preserved Step 17B code and v17 assets; intermediate 18B/v17 evidence is preserved under phases/initial-v17. Final images use the complete 18A integration, not the partial automatic drop-in phase.

Four additional matched daylight/baked pairs are in after/*-production*.png and [the lighting review sheet](publication18/baked-review.jpg). [Visual assessment](VISUAL_REVIEW.md) separates improvements from unresolved source/rendering defects. Passing technical tests is not proof of photorealism.

Wind-off/on/strong-gust pairs use a held backlit camera. The fixed canopy crop has 0 changed pixels above 3 channel levels with wind off, 723,344 with breeze and 751,008 with stronger gusts. 46 resident library parts expose matching animated colour/depth/distance materials; static lamps are excluded. [Differences](wind-image-difference.json), [states/shader audit](after.json), [moving-shadow inspection](shadow-check.json).

## Continuous exploration and performance

The route uses continuous keyboard/mouse movement through lawn, passage, stairs, wall approach, café/court, coverage exit and complete return. It includes repeated full rotations, lateral movement and held wind-off/on observation. There is no teleport between route waypoints or between forward and return. Setup relocations precede the route. All final route and court checks pass.

Ultra, 2560×1440, FOV 68. These are actual RAF samples; genuine long frames are retained. Screenshot pauses are excluded. The recorded run is separately labelled because browser JPEG capture adds overhead. Single-run cache/scheduling variance applies.

| Run | Direction | Seconds | Mean FPS | p95 ms | p99 ms | Worst ms | >50 / >500 ms |
|---|---|---:|---:|---:|---:|---:|---|
| before walking-interactive | forward | 53.3 | 159.0 | 8.4 | 16.7 | 422.2 | 22 / 0 |
| before walking-interactive | return | 33.6 | 133.9 | 11.1 | 19.4 | 225.0 | 15 / 0 |
| after walking-interactive | forward | 53.6 | 142.3 | 11.3 | 19.4 | 447.1 | 8 / 0 |
| after walking-interactive | return | 33.0 | 109.7 | 16.6 | 25.1 | 83.3 | 5 / 0 |
| after walking-recorded | forward | 54.2 | 82.6 | 19.4 | 30.4 | 469.2 | 8 / 0 |
| after walking-recorded | return | 33.2 | 69.1 | 22.3 | 36.1 | 99.8 | 8 / 0 |

The video lasts 274.9 seconds and is encoded offline at 15 FPS from 2674 actual browser frames (~9.7 distinct frames/s). Timestamp-preserving prior-frame holds are used without interpolation. These capture/encoding rates are distinct from game FPS. Encoding ran after GPU timing tests. A prior built-in live-encoder run stalled; its cause is unproven and the preserved failed attempt is not counted as a pass. The final bounded CDP/offline capture completed. [Encoding metadata](after/walking-recorded/encoding.json), [walk metrics](walking-performance.json).

## Sustained warm views

Each view/preset is sampled for 15 seconds after relevant loading/preparation settles. These results do not describe cold loading. Actual renderer: `ANGLE (NVIDIA, NVIDIA GeForce RTX 4080 Laptop GPU (0x000027A0) Direct3D11 vs_5_0 ps_5_0, D3D11)`. [Full measurements](performance.json), [quality-transition loading frames](quality-transition-performance.json).

| View | Preset | FPS | p95 ms | p99 ms | >50 ms |
|---|---|---:|---:|---:|---:|
| guney-meydan | medium | 159.6 | 11.00 | 11.20 | 0 |
| guney-meydan | ultra | 93.2 | 11.20 | 13.80 | 0 |
| passage | medium | 329.4 | 5.50 | 5.70 | 0 |
| passage | ultra | 219.4 | 8.20 | 8.40 | 1 |
| tree-backlit | medium | 315.4 | 5.60 | 5.70 | 0 |
| tree-backlit | ultra | 215.3 | 8.30 | 8.40 | 0 |
| grass-close | medium | 173.2 | 8.40 | 11.20 | 0 |
| grass-close | ultra | 121.1 | 8.50 | 11.10 | 0 |

## Loading and presets

Native wind profiles now share programs. The retained initial 18A capture used 290 resident programs at its shader-audit point; the final shared-profile capture used 133. Recorded preparation time also fell, but driver/cache differences prevent treating those elapsed values as a controlled benchmark. All final walking stalls remain in the measurements.

Final fresh-browser selected visual gate: 25.11 s, physical walking available after 7.81 s. Original before gate: 17.16 s. These are local-server browser runs, potentially warm in OS/driver caches; they are not Internet estimates. Readiness now waits for native ground vegetation and relevant shader preparation. The earliest pre-optimization 18A capture is retained in publication18/first-capture.json; a severe Ultra compilation burst motivated shared profile uniforms. Final transition and walking metrics still report all observed stalls rather than claiming locked 60 FPS.

At the initial performance gate, production resources total 87.86 MB decoded response bodies, including 8.87 MB KTX2. This is observed selected coverage, not collection size; later movement requests more LODs. After the full matched-view/bake sequence, shared texture Sources: 79; native ground dressing: 78,459 instances across 10 loaded source assets. Renderer memory counters are in every state; JavaScript heap/texture counts and device-wide nvidia-smi samples are not an exact per-app VRAM measurement.

| Preset | Near/far grass m | Density fraction | Library detail/shadows |
|---|---|---|---|
| Low | 8 / 20 | 0.30 | Short draw ranges; no tree shadow maps |
| Balanced | 14 / 35 | 0.62 | Moderate ranges and shadows |
| High | 19 / 48 | 0.83 | Longer ranges; detailed nearby trees |
| Ultra | 24 / 62 | 1.00 | Highest nearby tree LOD range, 8K sun map and optional 4K sky |

Fine lawn blades receive shadows but do not cast individual shadow maps. Low/Balanced remain available; Ultra is optional. A 48 MB compressed-buffer prefetch budget is independent of GPU/decoded texture memory.

## Ground and corrected lighting review

Published paving/curbs/steps are not flattened or modified. 95,553 upward paving vertex samples have p99 0.000262 m residual against support +0.015 m; the worst is 0.6073 m. 180 samples exceed 0.02 m. The court is within one micrometre. This is **mostly aligned visual coverage, not complete alignment validation**. Triangle-interior sampling avoids float32 boundary ownership ambiguity, but remaining export/support disagreements are retained in [runtime validation](after.json) and the [shared handoff](../../NEXTGEN_RENDERING_HANDOFF.md).

Optional v18 HDR KTX2 irradiance binds by exact master/geometry hashes and UV2. Linear dynamic range is preserved; diffuse sky/fill is replaced, AO is applied once, and real-time sun/specular remain. Source geometry is unchanged, so ground bake binding is possible. Baked stone gains warmer indirect light, but dark ground/contact patches and remaining floor seams prevent promotion to the default. No claim of fully validated ground alignment or a finished photorealistic bake is made.

## Verification and preservation

70 unit tests and production build pass. Final smoke/streaming, native campus, Gaussian Splat, wind UI, shader/shadow, continuous traversal and collider parity checks pass. [All four preset checks](preset-check.json) also verify ground LOD1/bake binding on Low and ground LOD0 on Balanced/High/Ultra. [Check ledger](checks18.json). Complete serialized collider shapes, vertices/indices/heights, transforms and flags have one SHA across 11 visual/wind states (1794 colliders). [Physics proof](geometry-proof.json). The world/infrastructure source files also match the original baseline byte-for-byte: [source parity](physical-source-parity.json). This checks the entire physical snapshot, not merely collider counts.

Historical asset bytes and geography are unchanged. Claude independently republished manifest.json/LICENSES.md; manifest.v17.json matches the original manifest hash. All 334 files in the new publication snapshot remain unchanged. [Source preservation](source-preservation.json), [frozen frontend hashes](implementation-final.json), [implementation notes](IMPLEMENTATION.md), [test history](TEST_HISTORY.md).

Asset URLs/licenses are in [production licenses](../../frontend/public/campus/production/LICENSES.md) and the [18A source ledger](../../frontend/public/campus/production/licenses18.json). [Renderer credits](../../frontend/public/environment/production/SOURCES.md) include the copied decoder licenses and existing sky/context sources. No paid API, asset or cloud GPU service was used.
