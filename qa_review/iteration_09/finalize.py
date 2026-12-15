from pathlib import Path
import json,csv,hashlib,html
from PIL import Image
root=Path('qa_review/iteration_09')
read=lambda n:json.loads((root/n).read_text(encoding='utf-8-sig'))
before,after,comparison,checks=map(read,['before.json','after.json','candidate-comparison.json','integration.json'])
walks=read('after-walks.json');draft=read('draft-regression-walks.json');refined=read('refined-regression-walks.json');refined_provenance=read('refined_provenance.json');seam=read('seam-final-walks.json');hashes=read('source_hash_audit.json');provenance=read('candidate_provenance.json')
roi=(1000,1020,1500,1350);metrics={}
for phase in ['before','after']:
 im=Image.open(root/phase/'03-guney-meydan-native-ground.png').convert('RGB').crop(roi);pixels=list(im.getdata());metrics[phase]={'meanRGB':[round(sum(p[i] for p in pixels)/len(pixels),2)for i in range(3)],'nearWhitePercent':round(100*sum(min(p)>210 for p in pixels)/len(pixels),3)}
(root/'grass_metrics.json').write_text(json.dumps({'roi':roi,'metrics':metrics},indent=2))
rows=[]
for a,b in zip(before['captures'],after['captures']):
 assert a['name']==b['name'];assert a['requestedCamera']==b['requestedCamera']
 rows.append([a['name'],a['performance']['fps'],b['performance']['fps'],1000/b['performance']['fps'],b['performance']['p95']])
with (root/'performance.csv').open('w',newline='') as f:
 writer=csv.writer(f);writer.writerow(['view','before_fps','after_fps','after_mean_ms','after_p95_ms']);writer.writerows(rows)
table='\n'.join(f'| {r[0]} | {r[1]:.1f} | {r[2]:.1f} | {r[3]:.2f} | {r[4]:.2f} |'for r in rows)
candidate_table='\n'.join(f"| {name} | {v['performance']['fps']:.1f} | {1000/v['performance']['fps']:.2f} | {v['performance']['p95']:.2f} | {v['snapshot']['reconstruction']['loadMs']:.0f} |"for name,v in comparison['candidates'].items())
physics={v['physicsHash']for v in checks['modes'].values()};assert len(physics)==1
for name in ['after.json','integration.json','candidate-comparison.json','containment.json']:
 data=read(name);assert not data.get('fatal'),name;assert not data['errors'],name
assert all(v['pass']for r in [walks,draft,refined,seam]for v in r['routes'])
report=f"""# BOUNverse photographic zones — iteration 09

Completed 14 December 2026, Europe/Istanbul. Architectural models remain the default. The local Vite server and actual Playwright/Chromium screenshots were used. A pipeline publication exposed an EBUSY filesystem-watcher crash; Vite now ignores pipeline-owned public/campus files for hot reload, preventing asset writes from crashing/reloading gameplay. Runtime data polling still owns campus refresh, and the server was restarted at the same URL. No paid API requests were submitted and no Claude-owned geography or reconstruction was overwritten.

[Open matched screenshot gallery and walking recordings](gallery.html). [Renderer contract](../../PHOTOGRAPHIC_ZONES.md). [Concrete handoff for Claude](CLAUDE_HANDOFF.md).

## Implemented behavior

The renderer now supports independently registered zones and multiple candidates through frontend-owned `reconstruction-zones.json`, without changing campus.json. Architectural mode uses the existing detailed meshes. Photorealistic mode selects only validated photographic coverage and otherwise retains architecture. Comparison selects original or experimental captures at the same saved/held camera. Unvalidated architectural/photo building blending is blocked.

A candidate without a legacy asset ID can never claim an unlabelled terrain root. Whole-terrain visibility is now exposed and asserted in browser QA. Each candidate carries an anchor, raw-to-anchor transform, reference-space bounds, valid viewing path/radii, clipping volumes, reversible Gaussian size/needle filters, prefetch/release distances and alignment/ground validation flags. Replacement coverage is intersected with source cleanup. Validated coverage can locally suppress architecture and, with explicit approval, procedural props and instanced vegetation. Ground visuals require separate density/height validation before suppression. Ground colliders always remain. Aligned normal exploration can fade locally; developer comparisons switch exclusively. Inactive candidates are immediately deactivated, and overlapping zones use conservative priority arbitration, including outgoing fades.

All zones share one Spark renderer. Assets load near their valid regions or by explicit preload and unload beyond the release distance. Fetch/decode failure retains clean architecture without resetting the player. Failed assets do not retry every frame. Material injections use separate shader namespaces and reversible reverse-order disposal. Static architectural registrations are cached. Unvalidated captures do not allocate ground-mask shader layers or perform unused ground-confidence work. Spatial clipping stays active even if the developer disables Gaussian outlier filtering.

Physics stays in the existing terrain/building/stair/infrastructure system; photographic classes never receive a physics world. No collider is derived from the photographic SPZ. Navigation boundaries, water exclusion, player controls, movement, stair ramps, streaming and existing environmental graphics remain.

Developer settings now include three representation modes, candidate selection/preload, instant A/B, persistent named camera poses, bounds/view-path inspection, alignment targets/residuals, collision visualization, wireframe/fly, and frame-time/resource diagnostics. No normal gameplay UI redesign was made. Memory figures are compressed resident SPZ bytes, texture/geometry counts and optional Chromium JS heap, not actual VRAM measurements.

## Known issues investigated and fixed

**Pale lawns and bright ground highlights.** The landcover shader expanded its roughness chunk before a later dry-surface clamp tried to replace that chunk. The clamp therefore never reached terrain. The source grass roughness map averaged about 0.26, producing broad bright reflections and a washed-out appearance. The terrain blend now applies its dry roughness floor after expansion (grass 0.92; hard surfaces 0.65–0.80) while retaining map variation, normals, AO, real-world scales and sRGB handling. The gray macro texture contribution decreased from 14% to 6%. Exposure, tone mapping and fog were not arbitrarily recolored or saturated. The matched lawn ROI has near-white pixels {metrics['before']['nearWhitePercent']}% before and {metrics['after']['nearWhitePercent']}% after; see [pixel metrics](grass_metrics.json) and the full-resolution images. The grass remains a dry lawn material; asset detail still limits its realism.

**Terrace collision gap at (169.9,66.4).** A small invisible, reversible connector samples the four surrounding real physical supports rather than the photographic surface. It is guarded by the mapped path identity, proximity and consistent elevations, so stale exports or missing support cannot create arbitrary walkable space. It adds one independent collider without changing any source terrain. The same 11×11 support grid has five missing samples when the connector is excluded from queries and zero with it included. This is an isolated collider-exclusion A/B in the same live scene, not a claim that source terrain changed. Direct continuous seam crossings passed both ways.

**Peripheral containment.** The refined candidate is hidden at the matched Güney Meydan view, normal spawn and elevated inspection view. Clean architecture/terrain remain. [Containment checks](containment.json), [aerial bounds](containment/aerial-bounds.png).\n\n**Apparently empty minimap.** No empty-map regression was reproduced. Spawn, held comparisons, both photographic candidates and resized views are populated. The DPR-1 canvas is 218×151 CSS/backing pixels; DPR-2 backing is 436×302 with the same CSS aspect. Pixel variance remains nonzero (approximately 779–982), with 231 path and 233 building records. Draw age stays below 0.2 seconds in these checks. Zero-sized hidden canvases are now guarded and draw diagnostics are exposed. The earlier image cannot be conclusively attributed to a capture artifact; current gameplay/capture evidence does not reproduce an empty minimap.

## Newly available Atlas candidate

The available photographic candidates are the original capture, a **32-frame draft**, and the newly published **refined144 C1 clean** variant. The published draft is gzip Niantic SPZ v2, 524,288 Gaussians, {provenance['bytes']:,} bytes. It was copied unchanged into a hash-named rendering-owned asset. Source and SHA256 are recorded in [candidate provenance](candidate_provenance.json).

The placement follows Claude's `job_draft32.json` exactly: corrected metric Y-up coordinates translated by `[168,-13,75]`, with identity additional rotation/scale. The original SPZ/GLB and their registrations were not altered. Initial draft viewing coverage is restricted to the established passage bounds; its full connected-campus coverage has not been accepted. All three are selectable experimental comparison candidates. None has validated complete replacement coverage, so Photorealistic mode intentionally retains architecture. The refined candidate is also a Niantic SPZ v2: 1,852,490 Gaussians, 30,921,172 bytes, copied unchanged from Claude’s published C1_clean.spz. Its additional transform is exactly the job_C1_clean.json translation [168,-13,75]; there is no manual fitting. [Refined provenance](refined_provenance.json). Raw C1 and Claude’s other variants remain untouched.

The refined candidate **also fails visual promotion**: large blurred near-camera clouds and coloured streaks obscure the passage. These reproduce in Claude’s reference renderer at the same camera without BOUNverse region filters; see [reference comparison](candidate-comparison/refined-reference-viewer.png) and [reference metadata](reference-check.json). The QA response normalizes only its import map to the same Vite Three module Spark uses, resolving a duplicate shader-registry error; renderer logic and source files are unchanged. Reference resolution is 1280×720, so this is artifact attribution rather than a pixel-identical color/performance comparison. Reproduction outside BOUNverse rules out its clipping as the sole cause; it does not rule out shared Spark/export compatibility. An Atlas-native or independently decoded held-out view is still needed for definitive source attribution.\n\nThe draft **fails visual promotion**: the left/Hamlin-side facade is absent in the matched view, the right facade is blurred/stretched at close range, captured pavement disagrees with physical/procedural ground, and vegetation/background fragments remain unreliable. Procedural pedestrian visuals are retained because photographic ground/prop coverage has not been validated. The comparison exposes these defects; it is not a validated hybrid environment or a production replacement. Missing photographic detail must be corrected or excluded by Claude before promotion. The horizontal GIS control report does not provide full raw-SPZ/campus XYZ control points, so no 3D alignment accuracy is claimed. Exact export requirements are in the handoff.

## Verification

- Production build and **37 unit tests pass**. Existing movement/streaming, real-campus and SPZ regressions pass, including GLTF collision loading, missing assets/terrain, invalid-update retention, original SPZ decoding, exclusive views and failed-SPZ fallback. Logs: [build](build.log), [unit](unit.log), [movement/streaming](browser-regression.log), [campus](campus-regression.log), [SPZ](splat-regression.log).
- **28 continuous WASD runs pass across {len(set(v['id']for v in walks['routes']))} routes**, including repeated staircase ascent/descent. [Route evidence](after-walks.json). The draft and refined candidates also pass passage traversal in both directions; [refined traversal](refined-regression-walks.json), [draft traversal](draft-regression-walks.json). The repaired seam passes both ways; [seam traversal](seam-final-walks.json). Initial poses are set only before each test; travel uses actual W/mouse steering and collision response.
- Original, draft and refined have continuous QHD walking recordings in `recordings/`, encoded at 25 FPS. They include initial browser/setup time and a continuous traversal; no mid-route teleportation is used. Recording cadence is distinct from render throughput.
- All held representation modes retain **1,791 colliders** and an identical sorted collider handle/type/transform hash: `{next(iter(physics))}`. Cameras/FOV are equal across the four candidate captures. [Integration evidence](integration.json), [candidate comparison](candidate-comparison.json).
- Request-intercepted test metadata exercises multiple zones, two resident candidates, one shared renderer, partial local clipping (whole architectural roots remain visible), instanced vegetation shader composition, far-distance unloading and stable failed-load fallback. The synthetic metadata is never published as a real validated candidate. [Zone regression](zone-regression.json).
- All **{hashes['checked']} baseline campus files remain byte-identical**; both pinned new candidates are unchanged. [Hash audit](source_hash_audit.json). New work produced independently by Claude was neither reverted nor overwritten.

## QHD performance

Chromium 160 headless, ANGLE Direct3D11, **RTX 4080 Laptop GPU**, 2560×1440, DPR 1, Balanced preset. Four-second uncapped RAF samples after settling; canonical before/after poses, FOVs and archived campus data match. The archived 299 baseline files also remain identical to the published application. Camera pose equality is checked in [camera_match.json](camera_match.json); all final pose deltas are exactly zero. Loaded terrain root visibility is asserted before saving each final capture. These are short throughput measurements, not a locked-vsync or long-duration thermal guarantee.

| Matched view | Before FPS | After FPS | After mean ms | After p95 ms |
|---|---:|---:|---:|---:|
{table}

A separate identical-camera architectural/original/draft/refined comparison:

| Representation | FPS | Mean ms | p95 ms | SPZ loading ms |
|---|---:|---:|---:|---:|
{candidate_table}

The native comparisons bypass screen-space AO and have different/incomplete coverage, so their higher FPS does **not** establish equal-quality performance superiority. Full source Gaussian detail remains enabled, with reversible filtering rather than lossy source edits. All three photographic candidates cached together use approximately 46.3 MiB compressed; this excludes decoded CPU/GPU storage.

The quadrangle retains roughly 1,200 color draw calls from the current architectural scene and is the main CPU/render submission concern. Intermediate captures with an undefined legacy-ID registration defect were rejected: that defect hid the unlabelled terrain root for new candidates while physics remained active. It is fixed with an explicit ID guard and a dedicated regression. All final captures enforce loaded, visible terrain before saving, and affected screenshots, videos and performance measurements were replaced. Earlier FPS figures from the hidden-terrain captures are invalid and are not used here. The final p95 value above is the relevant 60-FPS assessment: where it exceeds 16.67 ms, locked 60 is not demonstrated. Performance varies with the workstation's concurrent workload, power and thermals. The refined candidate throughput is measured above, but its corrupt/incomplete coverage prevents a quality-equivalent performance claim. First decode/confidence preparation can still cause loading-time frame spikes; explicit preload is available and clean architecture remains visible. Wider source coverage, lower draw-call cost and longer interactive profiling remain necessary before claiming stable campus-wide 60 FPS.

## Remaining limits and next handoff

Draft32 and refined144 C1 clean are now integrated as experiments. None of the current captures is approved for automatic photographic replacement. No broad photographic ground/prop suppression or unvalidated building blending was enabled. Recorded viewing regions are spatial corridors; complete direction/coverage review is still required before validation. Gaussian clipping/filtering works on surfel centres/scales, so coverage margins must account for soft Gaussian support near boundaries. Materials/mask composition cost grows with registered validated coverage; larger registries require profiling on the target GPU. Resource diagnostics do not measure exact VRAM.

To inspect: open `http://127.0.0.1:5173/?dev=1`, Settings → Developer inspection → Reconstruction zones. Visit the passage, hold/save the camera, preload a candidate and choose Comparison. Photorealistic intentionally shows architecture until an asset passes the documented alignment, coverage and walkability checks. Reload deliberately after publishing registry changes; registry-only edits do not reset the player through the geographic-data poll.
"""
(root/'REPORT.md').write_text(report)
style='body{margin:24px;background:#10191b;color:#e3e9e7;font:16px system-ui}a{color:#aad7ce}section{margin:32px 0}.pair{position:relative;aspect-ratio:16/9;max-width:1500px}.pair img{position:absolute;width:100%;height:100%;object-fit:contain}.pair .after{clip-path:inset(0 0 0 50%)}input{width:100%;max-width:1500px}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.grid img{width:100%}video{width:100%;max-width:1280px}small{color:#bdc8c4}'
parts=[f'<!doctype html><meta charset="utf-8"><title>BOUNverse iteration 09</title><style>{style}</style><h1>Photographic zones · iteration 09</h1><p><a href="REPORT.md">Detailed QA report</a> · <a href="../../PHOTOGRAPHIC_ZONES.md">Renderer metadata contract</a></p><p>Direct QHD Playwright captures. Move a slider: before on the left, after on the right. Open an image for full resolution.</p>']
for a,b in zip(before['captures'],after['captures']):
 parts.append(f'<section><h2>{html.escape(a["name"])}</h2><div class="pair"><img src="{a["file"]}"><img class="after" src="{b["file"]}"></div><input aria-label="Before after comparison" type="range" value="50" oninput="this.previousElementSibling.lastElementChild.style.clipPath=`inset(0 0 0 ${{this.value}}%)`"><p><a href="{a["file"]}">Before full resolution</a> · <a href="{b["file"]}">After full resolution</a></p></section>')
parts.append('<h2>Identical camera: architectural / original / draft32 / refined144</h2><p>The draft is experimental and fails coverage validation. Its faster frame rate is not an equal-quality comparison.</p><div class="grid">')
for name in ['architecture','atlas-original','atlas-pilot-draft32','atlas-pilot-refined144-clean']:
 parts.append(f'<figure><a href="candidate-comparison/{name}.png"><img src="candidate-comparison/{name}.png"></a><figcaption>{name}</figcaption></figure>')
parts.append('</div><p><a href="candidate-comparison/refined-reference-viewer.png">Refined artifact attribution in Claude’s reference viewer</a></p><h2>Continuous actual WASD recordings</h2><p>QHD, encoded at 25 FPS; includes setup followed by uninterrupted route traversal. Physical support stays active in both captures.</p>')
for name in ['photo-walk','draft-walk','refined-walk']:
 parts.append(f'<h3>{name}</h3><video controls preload="metadata" src="recordings/{name}-continuous-passage.webm"></video>')
parts.append('<h2>Containment and aerial inspection</h2><div class="grid"><a href="containment/quad-comparison.png"><img src="containment/quad-comparison.png"></a><a href="containment/aerial-bounds.png"><img src="containment/aerial-bounds.png"></a></div><h2>Developer inspection</h2><div class="grid"><a href="integration/bounds.png"><img src="integration/bounds.png"></a><a href="integration/collision.png"><img src="integration/collision.png"></a><a href="candidate-comparison/spawn-draft-selected.png"><img src="candidate-comparison/spawn-draft-selected.png"></a></div>')
(root/'gallery.html').write_text(''.join(parts))
print('Wrote report, gallery, performance CSV and grass ROI metrics')
