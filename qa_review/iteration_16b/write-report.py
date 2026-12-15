import json
from pathlib import Path
r=Path(__file__).parent
def read(n):return json.loads((r/n).read_text(encoding='utf8'))
perf=read('performance.json');moving=read('moving-frame-times.json');walk=read('walking-interactive.json');recorded=read('walking-recorded.json');inspection=read('inspection.json');geometry=read('geometry-proof.json');checks=read('qa-checks.json');audit=read('asset-audit.json')
assert all(v==0 for v in checks.values()),checks
for result in [perf,walk,recorded,inspection,geometry]:
 assert result.get('finished') and not result.get('fatal'), 'Incomplete QA result'
 assert not result.get('errors') and not result.get('failures'), 'Unexpected runtime/network error'
for result in [walk,recorded,inspection]:assert all(w['pass'] for w in result['walks'])
assert recorded['courtVisit']['pass'], 'Continuous court visit failed'
assert all(s['inside'] for result in [walk,recorded] for w in result['walks'] for s in w['samples']), 'Route left navigation boundary'
assert len({g['sha256'] for g in geometry['geometry']})==1
assert audit['originalPublicationsUnchanged'] and audit['allActiveHashesMatch'] and audit['allPbrMd5Match']
rows=[]
for c in perf['captures']:
 s=c['sustained'];rows.append(f"| {c['name']} | {c['mode']} | {s['fps']:.1f} | {s['mean']:.2f} | {s['p95']:.2f} | {s['p99']:.2f} | {s['over50']} |")
movingrows=[]
for c in moving['results']:
 movingrows.append(f"| {'Reverse' if c['reverse'] else 'Forward'} | {c['movingSeconds']:.1f} | {c['frames']} | {c['fps']:.1f} | {c['meanMs']:.2f} | {c['p95Ms']:.2f} | {c['p99Ms']:.2f} | {c['over50Ms']} |")
walkrows=[]
for c in walk['walks']:walkrows.append(f"| Connected route {'reverse' if c['reverse'] else 'forward'} | {c['pass']} | {c['distance']:.2f} m |")
for c in inspection['walks']:walkrows.append(f"| {c['id']} {'up' if c['reverse'] else 'down'} | {c['pass']} | {c['distance']:.2f} m |")
g=geometry['geometry'];a=next(c for c in perf['captures'] if c['mode']=='nextgen')['state'];mem=a['performance']['memory'];ng=a['environment']['nextgen']
text=f'''# BOUNverse Step 16B — NextGen implementation and gameplay QA

Date: 15 December 2026, Europe/Istanbul. **Implemented as an isolated experimental mode; the contemporary photorealistic visual target is not yet met.** Conventional geometry remains coherent across headings, with improved vegetation, physical materials and distant context. Existing Architectural, Photorealistic Preview and Reconstruction Comparison remain selectable. No whole-scene heading switching or unvalidated photographic blending is enabled in NextGen.

Open the existing live application: [NextGen](http://127.0.0.1:5173/?nextgen=1&v=16b). Use Start exploring, then normal WASD/mouse. The existing top selector contains `NextGen · experimental`; other modes remain accessible. No new menu hierarchy or UI redesign.

## Review the actual result

- [Interactive matched comparisons](comparison.html): 36 QHD before/after pairs at quad, approach, passage and café terrace, including complete rotations. Before is Step 15B Preview; after is NextGen. [Camera parity](camera-parity.json): maximum position difference 0.000132 m, identical recorded rotation and FOV; all 72 images are 2560 × 1440.
- [Additional matched close-ups](extra-views/): six Architectural/NextGen pairs from the same final build, including sunny stonework, grass, court and Bosphorus context. This baseline is separately labelled.
- [Continuous QHD gameplay recording](walking-recorded/continuous-two-way-walk.webm): actual two-way WASD walking, quad/lawn, approach, passage, stairs, court/café, side movement and rotations. Original unedited recording includes loading/setup and capture pauses. VP9, 2560 × 1440, 25 encoded frames/s. Encoded video cadence is not renderer FPS.
- [Visual assessment and remaining defects](VISUAL_REVIEW.md), [pipeline / lightmap investigation](PIPELINE_AND_LIGHTING.md), [source URLs and licenses](ASSET_SOURCES.md).

## What changed

`NextGenWorld` is a visual-only owner. It uses separate rendering-owned masonry derivatives, real licensed branching tree models with near/far LOD, instanced leaf canopies for hedges/shrubs, curved three-dimensional grass blades, ground soil/leaves and mapped wooden furniture. Existing terrain, railings and furniture retain their geographic placement. Grass placement explicitly excludes non-grass pedestrian/sports polygons, including green-painted court surfaces.

Hamlin/Washburn source stone triangles match the original architectural arrays completely within 2 mm: 1,750 Washburn and 2,280 Hamlin masonry faces. Their published anchors apply once. Only stone is replaced; roofs, frames, trim, explicit glass and openings retain their authored detailed meshes. SHA-256 verification and successful loading precede suppression of original stone. The registry stays `validated:false, experimental:true`. The original excessively dark photographed version is not promoted to final; unreliable photo texels use calibrated PBR stone. The confidence-map atlas average is not a photographic facade coverage score.

Materials use sRGB base colour and linear normal/ARM, world-scale tiling, bounded reflectance, dry roughness and calibrated HDR/sun fill. Existing AgX, exposure 1, PCF shadows and configurable contact AO remain. No bloom, depth blur or cinematic grading was added. **No true indirect-light bake was produced:** supplied photo shadows are not a lightmap. A separate indirect-only bake/UV contract is documented for Claude.

WebGL2 remains. Trees use instancing, frustum/distance culling and near/far mesh LOD; grass uses spatial chunks and distance fading. Geometry is Meshopt and transfer textures are WebP. This is not a claim of KTX2 GPU residency compression. Low/Balanced/High remain; Low disables contact AO/shadows and reduces vegetation distances. Inactive masonry variants dispose after the existing grace period; failed assets preserve original visuals. No optional splat enhancement was enabled where it would reduce quality; original native splat modes remain available.

Distant scenery uses the existing georeferenced Copernicus DSM at 60 m visual spacing, with approximate urban massing outside the playable zone. It is not surveyed distant architecture, new reconstruction or physical terrain.

## Gameplay and regression results

| Test | Pass | Final distance to target |
|---|---|---|
{chr(10).join(walkrows)}

Both connected walks follow 144 waypoints using continuous WASD/mouse, not point-to-point teleports. The reverse starts at the forward endpoint. Initial placement and isolated stair test setup use saved positions; movement through each tested route is continuous. Court entry, lawn lateral movement, close wall approach, coverage exit/reentry and two full rotations are included. The filename `rotation-360-108` represents a lateral wall checkpoint, not a third full rotation.

Complete serialized Rapier colliders, including vertices/indices/heights, stayed identical across Architectural → NextGen → Preview → Comparison → Architectural: **{g[0]['colliders']} colliders, {g[0]['serializedBytes']:,} serialized bytes**, SHA-256 `{g[0]['sha256']}`. Physics parity is stronger evidence than unchanged collider count alone. Collision checks and wall contacts are in [inspection.json](inspection.json); geometry proof is in [geometry-proof.json](geometry-proof.json).

Unit tests: 50 passed. TypeScript/production build passed (existing large-bundle advisory). Browser QA exit codes: `{json.dumps(checks,sort_keys=True)}`. Low/Balanced/High preset canary passed: shadows and contact AO disabled on Low, enabled on Balanced/High; vegetation range changes remain active. See [preset snapshots](quality-canary.json). Scripts/logs are retained here. Visual regression drivers pin corrected F04 inputs for matched comparison; current campus.json and topography hashes were independently verified identical to those frozen inputs. No standalone viewer is used. Browser/campus/splat regressions and isolated stairs preceded the final visual-only backdrop addition; the unit/build checks, preset canary, primary captures, recorded route, complete collider parity and stationary performance were repeated after it.

## Performance — actual RTX 4080 Laptop, QHD

Renderer: `{perf['environment']['renderer']}`. Headless Playwright Chromium, viewport 2560 × 1440, device pixel ratio 1, Balanced, hardware WebGL2. GPU browser workloads run sequentially. These are development-server measurements, not production-build benchmarks, foreground-window benchmarks or a thermal endurance certification.

Stationary 15-second RAF samples at identical poses, no encoder:

| Location | Mode | Mean FPS | Mean ms | p95 ms | p99 ms | Frames >50 ms |
|---|---|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

Actual no-encoder continuous walking, moving intervals only:

| Direction | Moving seconds | Frames | Mean FPS | Mean ms | p95 ms | p99 ms | Frames >50 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(movingrows)}

Method: adjacent position samples less than 500 ms apart, speed >0.4 m/s; RAF intervals within those moving ranges only. Standing rotations, screenshot pauses and long debugger gaps are excluded; coverage-readback overhead remains. These filtered moving intervals must not be described as the whole movie's average. This no-encoder walk preceded only the final two visual sky/sea backdrop primitives; the recorded route, stationary measurements and collision parity were repeated after that correction. Recording performance is separately affected by QHD VP9 encoding and screenshot capture. Raw data: [performance.json](performance.json), [moving frame times](moving-frame-times.json), [interactive route](walking-interactive.json), [recorded route](walking-recorded.json).

At one measured NextGen stationary sample: {mem['textures']} textures, {mem['geometries']} geometry resources, {mem['jsHeapBytes']/1024**2:.1f} MiB JavaScript heap. These are resource counts/JS memory, **not measured dedicated VRAM**. Runtime vegetation load reported {ng['vegetation']['loadMs']/1000:.2f} s for that browser session; this is not total cold-start latency. No shader decode or thermal-throttling conclusion is inferred from it. First-visit asset/shader setup can stall; existing visuals remain while assets load.

The 60 FPS target must be judged by these sampled scenes and tail times, not a short uncapped counter. Dense vegetation, new asset/shader activation and recording can still cause spikes. Extended interactive sessions, High preset and production texture compression require further profiling.

The final stationary table is a quiet run taken after offline video decoding stopped. Earlier raw samples are retained in `attempts/before-quiet-performance/` and `attempts/before-sky-completion/`; NextGen quad averages varied roughly 85–101 FPS across these runs. This is not a controlled statistical claim that NextGen improves FPS over Architectural mode. The saved final video is 3 min 46.36 s, 306,668,958 bytes; [video metadata](video-metadata.json) records its encoding and review sampling.

## Preservation and handoff

Source audit: original publications unchanged = **{audit['originalPublicationsUnchanged']}**; all eight active compiled GLB hashes match = **{audit['allActiveHashesMatch']}**; new PBR download MD5 checks pass = **{audit['allPbrMd5Match']}**. Campus.json SHA-256 remains `030f3d84fea9d07b707b3fb685a8d86d22f14c5f4be76f645801a64c469fd766`. See [asset audit](asset-audit.json) and [initial preservation ledger](source-preservation.json).

New assets live under `frontend/public/environment/nextgen/`. Claude-owned campus geometry/publications and geographical registrations were read, not overwritten. No paid assets/APIs/cloud GPU jobs were used. Shared contract coordination is recorded in root `NEXTGEN_RENDERING_HANDOFF.md`; no external messages were sent. Calibrated delit materials, observed/inferred masks and independent indirect-light bake metadata remain requested for future publications.

The visual result is a more detailed, stable mesh world, **not a final photorealistic environment**. Dark windows, repeated material detail, incomplete background architecture, hedge interiors and coarse distant context remain prioritized limitations in the visual review.
'''
(r/'QA_REPORT.md').write_text(text,encoding='utf8');print('Wrote QA_REPORT.md')
