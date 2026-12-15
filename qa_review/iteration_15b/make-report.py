import json,statistics,math
from pathlib import Path
R=Path(__file__).parent
load=lambda name:json.loads((R/name).read_text(encoding='utf8'))
a,b,w,p,g=map(load,['before.json','after.json','walking-recorded.json','performance.json','geometry-proof.json'])
rot=lambda j:[max(x['switches'] for x in j['rotations'] if x['name']==name) for name in ['quad','approach','passage','terrace']]
fmt=lambda n:f'{n:.1f}'
memories=[x['state']['performance']['memory'] for x in p['captures']]
heapMiB=[x['jsHeapBytes']/1048576 for x in memories if x.get('jsHeapBytes')]
rows=[]
moving=load('moving-frame-times.json')
movingrows=[]
for x in moving['results']:
 movingrows.append(f"| {'Reverse' if x['reverse'] else 'Forward'} | {x['frames']:,} | {x['movingSeconds']:.1f} | {x['fps']:.1f} | {x['meanMs']:.1f} | {x['p95Ms']:.1f} | {x['p99Ms']:.1f} | {x['over50Ms']} |")
for x in p['captures']:
 s=x['sustained'];rows.append(f"| {x['name']} | {x['mode']} | {s['fps']:.1f} | {s['mean']:.1f} | {s['p95']:.1f} | {s['p99']:.1f} |")
walkrows=[]
for x in w['walks']:
 f=x['frames'];fs=sorted(f);mean=statistics.mean(f);walkrows.append(f"| {'Reverse' if x['reverse'] else 'Forward'} | {x['pass']} | {x['waypoints']+1}/{x['total']} | {x['distance']:.2f} m | {1000/mean:.1f} | {fs[int(.95*len(fs))]:.1f} ms |")
coverage=[s['coverage']['nativePixelFraction'] for x in w['walks'] for s in x['samples'] if s.get('coverage')];meanCoverage=statistics.mean(coverage) if coverage else 0
old=load('../iteration_11/walking-recorded.json') if (R/'../iteration_11/walking-recorded.json').exists() else None
switches=lambda samples:sum(x['visible']!=y['visible'] for x,y in zip(samples,samples[1:]))
newSwitches=sum(switches(x['samples']) for x in w['walks']);oldSwitches=sum(switches(x['samples']) for x in old['walks']) if old else None
sources=load('../../frontend/public/reconstruction-assets/surfaces/manifest.json')['sources'] if False else json.loads(Path('frontend/public/reconstruction-assets/surfaces/manifest.json').read_text())['sources']
loads=[]
for z in w['captures'][0]['state']['reconstruction']['zones']:
 if z['id'].startswith('surface-'):loads.append(f"| {z['id']} | {z['bytes']:,} | {z['splats']:,} | {z['loadMs']:.0f} | {z['fetchMs']:.0f} | {z['decodeMs']:.0f} | {z['decodedPackedBytes']:,} |")
report=f"""# Step 15B — localized photographic world

15 December 2026 · actual BOUNverse application · experimental, not surveyed production coverage.

Implemented and tested localized photographic surfaces, a calibrated photo-colour fallback, registration of the latest Brush multi-view candidate, a visual-only mesh/LOD/compression handoff pipeline and an isolated WebGPU experiment. **The coherent photorealistic open-world target is only partially achieved.** Whole-scene heading swaps are removed in the localized preview, but missing source coverage, local warping and material seams remain.

## Try the running application

[Live preview](http://127.0.0.1:5173/?preview=1&v=15b). Choose **Photorealistic Preview** and **Visit photographic walk**. Architectural remains the reliable mode. **Reconstruction Comparison** exposes the full Brush multi-view, original pilot, final Atlas hybrid variants and diagnostic C2. Original legacy Atlas remains available in developer settings. Comparison deliberately exposes candidate defects; it is not production coverage. No camera rotation restrictions are imposed. Normal mode selection never teleports; the explicit visit action does.

[Matched screenshot browser](comparison.html) · [coverage visualization](coverage.html) · [continuous QHD gameplay recording](walking-recorded/continuous-two-way-walk.webm) · [mesh handoff](PHOTOGRAMMETRY_HANDOFF.md) · [renderer experiment](RENDERER_EXPERIMENT.md).

## Actual coverage audit

Read Claude's LOCAL_MULTIVIEW_RECONSTRUCTION.md, LOCAL_RECONSTRUCTION_PILOT.md and ATLAS_REFINED_PILOT.md plus the published manifests, transforms, coverage sectors and calibrated camera dataset. [Byte/format/transform ledger](asset-audit-hashes.json) records ten registered assets. The new compact multi-view publication is SPZ v2, SH1, 2,454,250 Gaussians, 54,893,072 bytes; SHA-256 b1aacfb7f68a291d57f1cace655e36abb8944f66a4095e131765944c118c294d. W is metric Y-up. Runtime anchor is [168,-13,75], raw-to-asset identity: translation is applied once.

| Existing source | Useful region / direction | Limitation and decision |
|---|---|---|
| Original legacy Atlas, 524,288 Gaussians | Captured passage; legacy reference | Different original registration and limited viewing corridor. Keep explicit comparison, not automatic whole-campus overlay. |
| Refined Atlas C2, 1,975,754 Gaussians | Quad in recorded directions | Published diagnostic explicitly warns against using its passage floaters. Registered as a diagnostic with published hash 560072b4…; not confused with C1. |
| Final Atlas hybrids, 1,402,924 Gaussians | C2 quad + cleaned/re-aligned original passage | Some designed reverse/oblique views remain more coherent than Brush, but alignment/photographic ground mismatches prevent safe automatic per-heading blending. Both variants remain available. |
| Brush pilot, 2,475,014 Gaussians | Recorded quad walk / forward ground | Best pilot held-out result in Claude's report; reverse/lateral lawn views remain unreliable. Supplies the western ground partition. |
| Brush multi-view, 2,454,250 Gaussians | Hamlin/Washburn stonework, passage and cafe obliques | Improves independently registered oblique/reverse samples, but lawn/court reverse views still break. Supplies bounded facades/eastern ground and is directly selectable in comparison. |
| Five detailed architecture models | Unobserved walls, roofs, court, wider campus | Stable silhouette, terrain contact and lighting; materials still visibly procedural. Preserve them and enrich supported facade colour without rebuilding geometry. |

Claude's source sector table has **97 verified, 48 supported and 391 unobserved sectors out of 536**. Verified means nearby training cameras, not unrestricted quality or geographic approval. The independent reverse benchmark contains only one held-out reverse image. No candidate is promoted to validated and no unvalidated overlapping full candidates are enabled.

[Actual in-game candidate audit](asset-audit.json) and asset-audit/ contain matched quad/passage forward and reverse views. Old and new raw candidates are not interchangeable with the localized preview. A candidate outside its retained safety bounds can show fallback; its recorded visibility/state must be checked before interpreting the screenshot.

## What changed

The normal experimental preview uses renderer-owned derived SPZ partitions and **30 surface patches: 15 facade planes and 15 ground ribbons**. Pilot ground owns x<178; multi-view ground owns x>=178; facade detail comes from multi-view. Derived files retain 331,884 + 793,589 Gaussians, **24,616,191 compressed bytes** instead of loading both full 110 MB candidates. Originals are immutable.

The source-point filter retains compact facade detail while removing peripheral sky/vegetation and oversized outliers. A reversible 0.25–0.55 m largest-axis filter leaves 93.38% of multi-view points unchanged and fully rejects 1.47%; it does not rewrite a source SPZ. GPU support is relative to each surface and an observed ray field, not a gate on the player's head heading. Twelve direction bins keep nearby verified observations, with 3–8 m positional fading and 25–55 degree eye-to-surface ray support. A fixed surface does not switch because the player turns to another direction. Unsupported walls use photo-textured geometry. Native facade support fades over 24–38 m; unsupported distant photographs are not stretched over the lawn. Ground is a narrow local ribbon with height/depth agreement. Full camera rotation remains unrestricted.

A depth-aware photo pass is composited over a **complete visible architectural base**. Proxy surface depth, calibrated colour agreement, actual Gaussian centre depth and base/foreground depth reject out-of-surface fragments. Native facade ownership is restricted to stone/trim, preserving authored roofs, rails, glass and openings. A batched depth-only copy of the existing two architectural models identifies their surfaces, preserving foreground vegetation and props. The copy is rendering-owned; it creates no colliders. Ground and local distance edges feather. Misaligned facade detail is replaced opaquely rather than concealed through a double-image dissolve; small local threshold pops/patch edges remain a limitation. Gaussian centre depth is an approximation, not a watertight reconstructed mesh.

A calibrated **4096×4096 RGBA atlas** projects existing imagery onto the original architectural topology and tagged ground. It rejects sky/person masks, green vegetation and weak or inconsistent Gaussian-supported samples. It blends up to 55% photographic base colour while retaining existing normal/roughness/AO, daylight and shadows. Surface normals guard the projection; tile reads are skipped outside coverage. This keeps photo-textured colour/detail when native view support is insufficient, but does not repair missing topology or all window alignment.

Renderer-owned instanced leaf cards enrich existing hedge envelopes using the already licensed oak atlas, seeded variation, subtle wind and distance/quality density. The existing hedge cores remain; this is silhouette detail, not a claim that all primitive vegetation has been replaced or botanically identified.

GLB/LOD support is independent of Rapier. It verifies model hashes, preserves PBR maps, supports Meshopt and KTX2/Basis loading, masks only named old visuals in explicit bounds, retains old visuals until replacement readiness, applies hysteresis and disposes released resources. The production mesh registry remains empty pending material/production review. The initial browser fixture uses an existing validated architectural GLB at two thresholds to verify lifecycle; a separate late-publication canary now loads Claude's actual experimental photo-textured building GLBs.

### Claude's newly published photo-textured meshes

The final publication check found Step 15A assets under campus/nextgen/. Read experiments/nextgen/REPORT.md and the published manifest. **All seven GLB hashes match.** The two buildings retain the registered campus transforms; their unique vertex counts match and maximum bidirectional nearest-vertex difference is 0.000142 m after 0.1 mm rounding. This is a geometric placement check, not unrestricted photographic validation. [Audit](nextgen-publication-audit.json) and [proposed registry](nextgen-proposed-registry.json) retain the actual transforms/hashes with validated:false.

An additional actual-application [browser canary](nextgen-publication.json) loads both building publications through the implemented loader with local replacement and unchanged collider count. Browser-only fixtures do not promote the production registry. Matched architecture, lit-photo, reverse, close-up and unlit diagnostic screenshots are under nextgen-publication/. The main walking recording and numerical coverage review above concern the localized SPZ/photo-atlas implementation, **not these later fixture-only meshes**.

The late mesh audit corrected world-space replacement masking for instanced/batched details: instance/batching transforms now precede the object model matrix. An actual GPU pixel test checks inside/outside instances separately. This is a rendering-only loader correction; the empty production mesh registry means it does not change the main recorded walk.

The new base colour contains filmed lighting. Under current PBR lights/approximate normal maps the result is dark and shows shading/aliasing artifacts; the publisher also warns about this. The unlit diagnostic preserves filmed brightness but is not an agreed physically lit production material. The handoff requests a delit export and calibrated normal strength before promotion. Published observed texel shares are 32.3% Hamlin, 31.6% Washburn and 15.8% ground; unobserved surfaces remain inferred. The noisy dense ground layer is not automatically overlaid on walkable ground. No Claude files were changed.

## Measured switching and coverage

Four identical poses, nine captures each (0 through 360 degrees):

| Pose | Before: whole-scene availability changes | After |
|---|---:|---:|
| Güney Meydan | {rot(a)[0]} | {rot(b)[0]} |
| Hamlin approach | {rot(a)[1]} | {rot(b)[1]} |
| Passage | {rot(a)[2]} | {rot(b)[2]} |
| Cafe terrace | {rot(a)[3]} | {rot(b)[3]} |

Total **{sum(rot(a))} → {sum(rot(b))}**. The continuous route samples show {oldSwitches} availability changes in the previous Step 13B recording and {newSwitches} in this iteration. This count measures whole-scene availability, not the absence of local seams or the proportion of a frame that is photorealistic.

The diagnostic mean native-composited pixel fraction was {meanCoverage:.1%} across {len(coverage)} route probes. This excludes the photo-textured architectural fallback and is explicitly not a quality metric. Do not count a ready/visible SPZ or a supported camera sector as convincing coverage. The independent sampled visual review is in VISUAL_REVIEW.md. A completely coherent photorealistic scene is **not achieved**: even the best views include remaining fallback, registration errors or material boundaries.

The conservative visual review accepts useful local photographic detail in **1 of 42 gameplay samples (2.4%)**, marks five further samples as compromised, and classifies the remaining 36 as predominantly architectural. **Zero samples qualify as a coherent predominantly photographic scene.** This is a subjective five-second time-sampled proxy, not route-length coverage. The connected photographic-area acceptance target remains partial/failed; the continuity implementation does not substitute for missing photographic quality. See [classification and contact sheets](VISUAL_REVIEW.md).

## Continuous movement and physical parity

The recording uses actual mouse and WASD events. One initial placement begins the route; there is no teleport between the forward, court and reverse traversals. It includes lawn lateral movement, two complete rotations, wall approach, passage, cafe, court through its mapped gate, return, sideways exploration and a walk away from/re-entering photo support. Separate staircase tests traverse all three registered routes in both directions.

| Recorded walk | Pass | Waypoints reached | End distance | Recorded FPS | p95 frame |
|---|---|---:|---:|---:|---:|
{chr(10).join(walkrows)}

Court visit: **{w.get('courtVisit',{}).get('pass')}**. All samples remain in the playable boundary; physical ground stays active beneath photo imagery. The complete fixed-pose collider serialization includes shape parameters and every vertex/index/height array: **1,800 colliders, {g['geometry'][0]['serializedBytes']:,} bytes, SHA-256 {g['geometry'][0]['sha256']}**, identical across Architectural, Preview and Comparison. No terrain, building, staircase ramp or boundary geometry is changed by visual selection.

[Stair/collision/disposal tests](inspection.json) · [complete geometry parity](geometry-proof.json) · [corrupt SPZ fallback](corruption.json) · [mesh lifecycle canary](mesh-pipeline.json).

## Performance and loading

{p['environment']['renderer']}. QHD 2560×1440, Balanced, local Vite development server, Chromium headless. The following are **15-second stationary camera samples without video encoding**. They are not short uncapped frame counters or the tiny WebGPU scene.

| View | Mode | FPS | Mean ms | p95 ms | p99 ms |
|---|---|---:|---:|---:|---:|
{chr(10).join(rows)}

The separate recorded-walk figures include QHD encoder, screenshot capture, diagnostic readback and automation overhead. They must not be conflated with the clean rendering measurements. Stable 60 FPS across all viewpoints is not established; report the measured table rather than claiming the target is met. The pre-optimization table is retained in performance-before-texture-optimization.json.

A separate **actual continuous WASD traversal without the video encoder** measures moving frames. Adjacent position probes must be less than 500 ms apart and indicate speed above 0.4 m/s; standing rotations, screenshot pauses and debugger intervals are excluded. Coverage readback remains an overhead. Different visibility and occlusion explain why the two directions have different loads; these numbers are not a guaranteed minimum FPS.

| Direction | Moving frames | Sampled seconds | FPS | Mean ms | p95 ms | p99 ms | Frames >50 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(movingrows)}

[Raw moving-frame summary](moving-frame-times.json) and walking-interactive.json retain the source timestamps and complete frame/position samples. Both traversals pass. The recording is 228.4 seconds, QHD VP9 at a 25 FPS recording cadence; that cadence is not the game renderer's FPS.

First recorded run's partition loading measurements (local/cache conditions, not a cold internet download):

| Partition | Compressed bytes | Gaussians | Total ms | Fetch ms | Decode ms | Packed CPU bytes |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(loads)}

Detailed JS heap, texture/geometry counts, packed bytes and per-candidate load times are in performance.json and walking-recorded.json. WebGL provides no reliable per-process VRAM byte counter here; these are resource/CPU estimates, not claimed measured GPU memory. Two derived partitions preload without a loading screen and unload when inactive/distant. They are still monolithic SPZ decodes, not true per-cell network paging or Gaussian LOD.

Across the six stationary-mode snapshots, reported JS heap ranged **{min(heapMiB):.1f}–{max(heapMiB):.1f} MiB**, with at most **{max(m['textures'] for m in memories)} textures** and **{max(m['geometries'] for m in memories)} geometries**. These are sampled resource counts across mixed modes, not peak VRAM or a leak diagnosis. The localized SPZ residency is 24,616,191 compressed bytes plus decoded CPU/GPU resources and the calibrated atlas.

## Advanced renderer result

The isolated WebGPU lab rendered two existing models in about 620 ms, about 360 uncapped FPS, and reported BC texture compression with a 16384 maximum 2D texture dimension. **That is not a full-campus performance result.** Spark initialization failed with getContext().getExtension incompatibility. The application stays WebGL2; WebGPU would also require conversion of current ShaderMaterial/onBeforeCompile extensions. Full findings and primary links are in RENDERER_EXPERIMENT.md.

## Remaining limitations and precise next inputs

1. **High — source/alignment:** local facade/photo windows, balconies and ivy can still warp or disagree with the model, especially obliquely. Supply aligned textured photogrammetry and control points with residuals; do not solve this by blending misregistered whole models.
2. **High — missing coverage:** lawn reverse, court reverse, roofs/back walls and parts of the surrounding campus remain architectural or partially photo-textured. Supply calibrated reverse walks, lateral lawn footage and court-to-passage turns. No existing candidate supports a fully convincing unrestricted world.
3. **Medium — integration:** photo ribbons and facade masks show local edges, threshold changes and ground colour/scale discontinuities. The base world prevents visual holes, but does not make these seams invisible.
4. **Medium — rendering/performance:** extra depth/composition passes, large building draw counts and expensive materials remain. Real paged assets/mesh LOD and compressed texture publications should be measured before broader coverage.
5. **Medium — fallback quality:** pale grass, repetitive stone in unobserved parts, dark openings and coarse hedge cores still limit realism. Photo colour and leaf detail improve them only locally.

## Preservation, recovery and reproducibility

Validation includes **47 passing unit tests**, a passing TypeScript/production build, browser smoke/streaming, campus and native-splat regressions. Final rerun exit codes are in final-checks.json; detailed logs are regression-browser.log, regression-campus.log and regression-splats.log. Additional browser canaries cover corrupt hashes, mesh lifecycle, independent physical geometry and all six staircase traversals. The production build retains a bundle-size advisory.

No paid API/cloud GPU/asset requests, source reconstruction changes, new training or geographic edits were made. Original SPZ/GLB/images/camera datasets remain untouched. Rendering-owned assets live under reconstruction-assets and environment. Reused vegetation attribution and the Basis Apache-2.0 notice are included locally.

Pre-iteration renderer files and registry are in snapshot/. `?legacyPhoto=1` retains the old heading-gated comparison path. Restore individual rendering-owned files if needed; never reset Claude's simultaneous repository work. The same frozen F04 campus/topography used by Step 13B is served read-only by the QA harness, avoiding concurrent publisher changes. The live application also gets a separate current-data check.

Reproduction scripts are in this directory: rotations.mjs, walking.mjs (BOUNVERSE_VIDEO=1), performance.mjs, asset-audit.mjs, inspection.mjs, geometry-proof.mjs, corruption.mjs, mesh-pipeline.mjs and lab.mjs. Set PLAYWRIGHT_BROWSERS_PATH to qa_review/.browser-cache for recording. Earlier attempts are retained under attempts/ or diagnostic probe folders; they are not final evidence. In particular, the first encoder lookup failed, the initial corrupt-asset glob missed nested surface assets, and the first court driver counted a screenshot pause as a stall. Those harness defects were corrected and retested rather than reported as engine collision defects.
"""
(R/'QA_REPORT.md').write_text(report,encoding='utf8')
print('Report generated')
