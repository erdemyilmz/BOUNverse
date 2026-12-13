import json,html,re,math,hashlib
from pathlib import Path
r=Path('qa_review/iteration_08')
def read(name):return json.loads((r/name).read_text())
b,a,q,live,wind,walk=map(read,['before.json','after.json','quality-final.json','current-live.json','wind-proof.json','passage-regression-walks.json'])
baseline=read('inputs/source_hashes.json');now={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in Path('frontend/public/campus').rglob('*') if p.is_file()}
audit={'note':'Concurrent Claude exports are recorded, not reverted. No renderer work writes these source paths. Matched views and strict regressions use fixed input bytes.','changed':[p for p,h in baseline.items() if now.get(p)!=h],'added':[p for p in now if p not in baseline],'reconstructionUnchanged':all(now.get(p)==h for p,h in baseline.items() if 'reconstructions' in p or p.endswith('.spz')),'currentHashes':now}
(r/'source-audit.json').write_text(json.dumps(audit,indent=2))
assert audit['reconstructionUnchanged']
assert len(b['captures'])==len(a['captures'])==9
assert not a.get('fatal') and not q.get('fatal') and not live.get('fatal')
assert all(x['pass'] for x in walk['routes'])
assert q['hybridAttempt']['reconstruction']['mode']=='architecture'
assert not q['gaussian']['environment']['post']['active']
assert all(not x['visible'] for x in q['visibleRepresentations'] if x['id'] in ['arch-BSC-021','arch-BSC-018'])
assert wind['wind-frame']['pixelsChangingByMoreThan2']>0 and wind['wind-off']['pixelsChangingByMoreThan2']==0
labels=['Güney Meydan','Anderson, ground level','Hamlin–Washburn passage','Hamlin northwest stone facade','Washburn shaded windows','Close stonework','Anderson windows','Western paths / vegetation overview','Pavement and stair connection']
rows=[];cards=[];comparisons=[]
for label,before,after in zip(labels,b['captures'],a['captures']):
 assert before['requestedCamera']==after['requestedCamera']
 fps0,fps1=before['performance']['fps'],after['performance']['fps'];p95=after['performance']['p95']
 rows.append(f"| {label} | {fps0:.1f} | {fps1:.1f} | {1000/fps1:.2f} | {p95:.2f} | {before['snapshot']['environment']['render']['calls']} → {after['snapshot']['environment']['render']['calls']} |")
 comparisons.append({'view':label,'beforeFPS':fps0,'afterFPS':fps1,'afterMeanMs':1000/fps1,'afterP95Ms':p95})
 cards.append(f'''<article><h2>{html.escape(label)}</h2><div class="compare"><img src="{after['file']}" loading="lazy" alt="After"><img class="before" src="{before['file']}" loading="lazy" alt="Before"></div><label>Before / after <input type="range" min="0" max="100" value="50" oninput="this.closest('article').querySelector('.before').style.clipPath='inset(0 '+(100-this.value)+'% 0 0)'"/></label><p><a href="{before['file']}">Original before</a> · <a href="{after['file']}">Full after</a></p></article>''')
quality_rows='\n'.join(f"| {c['label']} | {'on' if c['snapshot']['environment']['post']['active'] else 'off'} | {c['performance']['fps']:.1f} | {1000/c['performance']['fps']:.2f} | {c['performance']['p95']:.2f} |" for c in q['captures'])
lighting=a['captures'][0]['snapshot']['environment']['lighting'];sun=lighting['sunDirection'];elevation=math.degrees(math.asin(sun[1]))
summary={'unitTests':31,'matchedViews':comparisons,'qualityMeasurements':q['captures'],'windProof':wind,'passageChecks':[{'id':x['id'],'reverse':x['reverse'],'pass':x['pass'],'finishDistance':x['finishDistance']} for x in walk['routes']],'livePublisherSummary':live['datasetSummary'],'hybridBlocked':q['hybridAttempt']['reconstruction']['mode']=='architecture','originalReconstructionUnchanged':audit['reconstructionUnchanged']}
(r/'summary.json').write_text(json.dumps(summary,indent=2))
report=f'''# BOUNverse rendering realism — iteration 08

Completed 2026-12-14, Europe/Istanbul. The five validated architectural models remain
the normal representation. The existing local development server was used throughout.
No Claude-owned asset, campus.json or geographic dataset was overwritten.

## Audit of the running application

The GLBs already contained stone normal, roughness and AO maps. Missing maps were
not the primary problem. Architectural textures retained their default anisotropy,
the directional source did not follow the HDR panorama's sun, ambient light and
environment light were not balanced, and nearby window/foundation details had little
contact occlusion. Grass classification changed terrain color while leaving grass
normal/roughness response on paved terrain. Foliage was static; distant impostors
used a different tone-mapping path. Repeated paths and individual step meshes also
created a large CPU draw-call cost. The five detailed models were already efficiently
batched; the major savings came from pedestrian visuals.

Before measurements and browser material inspection are in [before.json](before.json).
The original embedded material inventory is in [material-inventory.json](inputs/material-inventory.json).

## Implemented improvements

**Lighting and atmosphere.** The existing high-dynamic-range CC0 sky now supplies
the sun direction, environment reflections, diffuse fill and horizon fog chromaticity.
Extracted source elevation is approximately {elevation:.1f}°. Directional sunlight,
reduced redundant hemisphere fill and consistent panorama rotation make shadows
and reflections agree. Exposure stays fixed at 1 with AgX tone mapping and explicit
sRGB output. Smaller local shadow coverage, reduced normal bias, stable tracking
and softened PCF improve nearby detail. The panorama remains sharp; no bloom,
vignette, saturation treatment or full-image blur was added.

**Architectural materials.** Every authored map and UV is retained. Color maps use
sRGB; normal/roughness/metallic/AO maps remain linear data. Filtering now follows
the graphics preset. Explicit stone/trim materials get restrained normal response,
dry roughness bounds and 2.5% world-space variation. Explicitly named glass uses a
dielectric physical material (IOR 1.52), mipmapped HDR reflections and zero
metalness. Dark recesses/openings remain rough diffuse materials; dark pixels are
never used to classify glass. Opaque interior backing is preserved.

**Contact detail.** Balanced and High enable restrained, half-resolution GTAO around
actual geometry. Its 0.65 m radius and 0.38 blend emphasize recesses, foundations
and architectural relief. Foliage cards and collision overlays are excluded from
the normal/depth pass to prevent false solid-card occlusion. Authored AO and a
higher-resolution foundation/trunk contact mask remain in the material pipeline.
AO and wind are independently configurable in the existing settings dialog.

**Vegetation.** Instanced foliage receives warmer backlighting, per-instance color
and proportion variation, and anchored canopy motion with small leaf flutter.
Color and depth shaders share the wind clock, so shadows move with the foliage.
Silhouette-preserving LOD is retained; multiview impostors keep the corresponding
height/width proportions and use consistent output tone mapping. Distant impostors
remain static to keep cost low. Appearance classes are not species identifications.

**Ground.** Stochastic grass sampling and broader variation reduce obvious repeated
patches. Terrain classification now blends normal, roughness and AO response as
well as color. Cobblestone normals have more readable relief. Metre-based repeats
are retained, and path edges have a narrow 4 cm visual transition. World-anchored
material coordinates maintain phase across compatible paving. No surface elevation,
stair placement or collision ramp was moved to hide a visual seam.

**Performance.** Compatible static path segments and staircase visuals are batched
in memory. The batches preserve transformed vertices, UVs, material assignments and
mirrored winding. Collider creation stays separate and occurs before stair visual
batching. Architectural files are not repacked or rewritten. Multisampling improves
thin window/frame edges. Gameplay FOV is 62°; all matched screenshots retain the
original 70° so the comparison does not benefit from a narrower view.

## Matched before/after measurements

Nine direct Playwright/Chromium captures, 2560×1440, DPR 1, Balanced preset, RTX 4080
Laptop GPU through ANGLE. Both phases replay the same frozen campus assets and exact
camera position, rotation and FOV. After four seconds of settling, four seconds of
requestAnimationFrame samples were measured. These are short, uncapped headless
throughput samples, not a guarantee of foreground/vsync-limited FPS. Power, thermals
and background GPU work cause variation. Values below are the final run, rather
than the faster exploratory pilot runs.

| View | Before FPS | After FPS | After mean ms | After p95 ms | Color draw calls |
|---|---:|---:|---:|---:|---|
'''+ '\n'.join(rows)+f'''

Initial grounded time: {b['groundedMs']/1000:.2f} s before and {a['groundedMs']/1000:.2f} s
after. This is a local development load measurement, not a cold-network benchmark.
Color-pass draw calls exclude the additional AO normal/depth pass. Material/texture
and renderer diagnostics are included with every capture in [after.json](after.json).

[Interactive matched gallery](gallery.html). The historical filename
`hamlin-sunny-stone.png` is a northwest facade view with shaded wall areas; the
additional [southeast sunlit facade](quality-final/hamlin-sunny-southeast-extra.png)
demonstrates direct sunlight and relief, and is explicitly **after-only**.
Near foliage and its shadows are shown in [wind frame A](wind/wind-frame-a.png) and
[wind frame B](wind/wind-frame-b.png), also after-only inspection views. The central
quadrangle pair includes matched wider vegetation context.

## Quality and effect cost

Low retains lower tree detail/filtering and disables sun shadows and GTAO. Balanced
uses 2048 shadows, 8× texture anisotropy and contact occlusion. High uses 4096 shadows,
16× filtering and longer 3D vegetation ranges. Ultra was not justified: High already
has a measurable cost on the target laptop GPU. AO can be switched off separately.

Same Anderson camera:

| Setting | GTAO | FPS | Mean ms | p95 ms |
|---|---|---:|---:|---:|
{quality_rows}

These short sequential samples include GPU state/thermal variability and different
forward/composited multisampling paths. They are not an isolated microbenchmark of
AO cost; the AO-off sample must not be interpreted as a promise of a fixed speedup.
Raw data and preset screenshots: [quality-final.json](quality-final.json),
[Low](quality-final/anderson-low.png), [Balanced](quality-final/anderson-medium.png),
[Balanced without AO](quality-final/anderson-medium-no-ao.png),
[High](quality-final/anderson-high.png).

## Verification

- 31 unit tests pass, including texture color-space roles, explicit glass/recess
  classification, authored-map preservation, static-batch bounds/triangle totals,
  mirrored facade winding, independent colliders, HDR source extraction and wind controls.
- Production TypeScript/Vite build passes.
- Existing Playwright smoke/movement, collision, jump, streaming, campus replacement,
  synthetic fallback and native Gaussian comparison/failure regressions pass.
- Strict campus/SPZ regressions use the immutable snapshot because Claude published
  while an initial test was running. That first live hash assertion correctly caught
  a concurrent source export; it was not ignored or worked around by changing assets.
- Continuous W/mouse traversal of the passage passes in both directions on the live
  export. [Movement traces](passage-regression-walks.json).
- A separate fresh live check loads all five priority models, explicit infrastructure
  and the updated quadrangle, and verifies actual WASD movement without synthetic
  fallback. [Live state](current-live.json), [current quadrangle](current-live/new-quad-publisher.png).
- Wind is verified by pixel differences at a specific nearby tree, with the same held
  camera and no UI in the measured crop. Wind-on changes
  {wind['wind-frame']['pixelsChangingByMoreThan2']:,} pixels by more than two channel levels;
  wind-off changes {wind['wind-off']['pixelsChangingByMoreThan2']}. [Pixel evidence](wind-proof.json).

Logs: [unit tests](unit-tests.log), [build](build.log), [movement/streaming](browser-regression.log),
[campus](campus-regression.log), [Gaussian](splat-regression.log).

## Representation and ownership

Validated standalone Hamlin and Washburn models remain the default alongside Albert
Long, Anderson and Gates. Hybrid requests are rejected while alignment is unvalidated.
Gaussian comparison switches Hamlin/Washburn visuals exclusively, retains region
containment, and bypasses geometry AO. The optional comparison still decodes the
original 524,288-splat reconstruction; original SPZ/GLB/collider bytes remain unchanged.
Missing SPZ keeps the architectural fallback, with unchanged physics.

Claude concurrently changed {len(audit['changed'])} baseline files and added
{len(audit['added'])} quadrangle asset files. Those publisher changes were preserved.
The renderer's matched pairs deliberately exclude them, so new materials and
quadrangle geometry are not incorrectly credited to this engine change.
[Source hash audit](source-audit.json). No paid API, new photographic reconstruction
or external asset download was used. Existing local asset sources/licenses remain
in [ATTRIBUTION.md](../../frontend/public/environment/ATTRIBUTION.md).

## Remaining limitations

This is a substantial physical rendering upgrade, not a claim of parity with a
large contemporary game's authored environment. Source UV repetition, inferred
facades, simplified openings, generic context buildings and incomplete interiors
remain visible. Subtle shader variation does not replace Claude's ongoing material work.
Glass reflects the HDR sky/environment, not ray-traced nearby buildings or invented
lit rooms. Raster PCF shadows and screen-space AO are not full global illumination;
AO can miss off-screen occluders and foliage relies on authored/contact/sun shadows.
The sky is a static local 2K HDR panorama. Grass remains a textured surface rather
than individual near-field blades. Some terrain/constructed-surface geometric seams
and photographic alignment defects require source improvements, not rendering masks.
Hybrid remains disabled. No geographical repair or collision redesign was attempted.

Implementation/material contract: [PHYSICAL_RENDERING.md](../../contracts/PHYSICAL_RENDERING.md).
'''
(r/'REPORT.md').write_text(report,encoding='utf8')
gallery='''<!doctype html><meta charset="utf-8"><title>BOUNverse rendering comparison</title><style>body{background:#152125;color:#e8efeb;font:16px system-ui;max-width:1500px;margin:32px auto;padding:0 24px}article{margin:40px 0}h1{font-size:28px}h2{font-size:20px}a{color:#b7ddca}.compare{position:relative}.compare img{width:100%;display:block}.compare .before{position:absolute;inset:0;clip-path:inset(0 50% 0 0)}input{width:60%;vertical-align:middle}label{display:block;margin-top:12px}</style><h1>BOUNverse · physical rendering comparison</h1><p>Left: before. Right: after. Same frozen assets, camera and FOV. <a href="REPORT.md">Detailed QA report</a></p>'''+''.join(cards)
(r/'gallery.html').write_text(gallery,encoding='utf8')
missing=[x for x in re.findall(r'\]\(([^)]+)\)',report) if not x.startswith('http') and not (r/x).exists()]
assert not missing,missing
print('Report and gallery saved; 9 camera pairs verified; all report links exist.')
