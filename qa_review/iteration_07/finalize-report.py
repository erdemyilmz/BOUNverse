import json,math,html
from pathlib import Path
root=Path('qa_review/iteration_07')
def read(name):return json.loads((root/name).read_text())
before,after=read('before.json'),read('after.json')
walks=read('resumed-live-walks.json');dev=read('developer-walks.json');diagnostic=read('diagnostics-walks.json');fixtures=read('fixtures-walks.json');audit=read('source-audit.json')
routes=walks['routes']+read('zone-stairs-walks.json')['routes'];passed=sum(r['pass'] for r in routes)
unexpected=[]
for r in routes:
 for a,b in zip(r['samples'],r['samples'][1:]):
  d=math.hypot(a['position']['x']-b['position']['x'],a['position']['z']-b['position']['z']);dt=(b['elapsedMs']-a['elapsedMs'])/1000
  if d>max(3,dt*12):unexpected.append({'id':r['id'],'distance':d,'elapsedSeconds':dt})
summary={'continuousWalks':len(routes),'passed':passed,'unexpectedPositionJumps':unexpected,'fixtureChecks':len(fixtures['routes']),'fixturePasses':sum(r['pass'] for r in fixtures['routes']),'developerChecks':dev.get('checks',[]),'missingGround':diagnostic['passage']['collisionDebug'],'sourceReconstructionUnchanged':audit['reconstructionUnchanged'],'terrainGeometryUnchanged':audit['terrainGeometryUnchanged'],'unitTests':25,'commands':['npm test','npm run build','npm run test:browser','npm run test:campus','npm run test:splats']}
(root/'summary.json').write_text(json.dumps(summary,indent=2))
rows=[];cards=[]
for b,a in zip(before['captures'],after['captures']):
 rows.append(f"| {a['name']} | {b['performance']['fps']:.1f} | {a['performance']['fps']:.1f} | {a['performance']['p95']:.1f} |")
 name=html.escape(a['name']);cards.append(f'<article><h2>{name}</h2><div class="pair"><figure><img loading="lazy" src="{b["file"]}"><figcaption>Before</figcaption></figure><figure><img loading="lazy" src="{a["file"]}"><figcaption>After · same camera</figcaption></figure></div></article>')
route_rows='\n'.join(f"| {r['id']} | {'reverse' if r['reverse'] else 'forward'} | {r['trial']} | {'PASS' if r['pass'] else 'FAIL'} | {r['finishDistance']:.2f} m |" for r in routes)
report=f'''# Iteration 07 — pedestrian infrastructure, representations and inspection

Updated 2026-12-13. **{passed}/{len(routes)} continuous route traversals passed on the current campus export.**
The isolated infrastructure fixtures passed {summary['fixturePasses']}/{summary['fixtureChecks']} checks.
The current passage collision overlay reports **{diagnostic['passage']['collisionDebug']['missingGround']} missing supports out of {diagnostic['passage']['collisionDebug']['groundSamples']} nearby probes**.

## What was already complete when work resumed

Optional campus v1 infrastructure fields and a frontend-owned adapter were in place:
six active polygon surfaces, 37 connection supports (28 stair proxies, eight mapped
walkways and the recorded photographic route), plus 79 boundary barriers. Earlier
tests had reproduced a reverse-direction passage blockage at an approximately
38 cm riser, then verified the smooth replacement support. A small priority seam
near [173.89,70.64] was found with the collision overlay and fixed by checking
terrain triangle edges and centres before removing source terrain beneath supports.
The updated Gates geometry already passed the baseline QA-03 route; the frontend
does not claim credit for Claude's geographic correction.

## Implemented behavior

- Polygon courts, terraces, courtyards and paved areas, including holes and
  terrain-draped or explicit level heights. The known basketball court uses the
  supplied estimated -17.22 m level and batched markings/materials.
- Separate smooth collision ramps under existing stair visuals; detailed generated
  steps and landing intervals for future explicit exports. Existing visible stair
  assets are retained, and redundant flat step ribbons are omitted.
- Continuous physical support under the verified camera walk and enabled mapped
  pedestrian paths. Higher-priority photographic support avoids stacked collision
  risers while the original terrain remains across uncovered seams.
- Solid retaining walls, walls, fences and railings, with physical thickness and
  exact opening intervals, when dimensions are supplied. Unknown dimensions are
  deferred rather than invented. Runtime filtering never rewrites original assets.
- Independent building/terrain/support collision throughout visual representation
  switches. Sea surfaces do not receive walking colliders. Polygon/water movement
  guards and perimeter barriers prevent normal exit; diagonal sliding cannot
  combine two safe axes into an unsafe move.
- Correct minimap backing size and equal X/Z scale. Tests measured 218×151,
  166×105 and 156×95 CSS/backing pixels at DPR 1; 312×190 backing at DPR 2 for
  156×95 CSS, preserving the same world scale in both axes.

## Architectural representation and developer tools

Albert Long, Anderson and Gates use Claude's published detailed architectural
assets and separate colliders. Their transforms and source files are unchanged.
Hamlin/Washburn standalone models were not present in the inspected export.
Normal mode now uses architectural geometry/clean cores; entering a distance
radius does not automatically select the photographic reconstruction.

The optional `representations` contract requires a complete loaded asset group
and explicit validation before replacing the clean fallback. Gaussian and legacy
captured mesh modes remain available for comparison. Hybrid requires separate
alignment validation and complementary regional visual clipping. A synthetic
registration fixture exercises all modes and shader compilation using existing
models; this is not validation of the pending Hamlin/Washburn models.

Open `/?dev=1` and Settings for collisions, wireframe, fly, registered-building
exterior destinations, coordinates/elevation and representation comparisons.
Space/C controls vertical fly movement; leaving fly restores the last walking
pose. The normal interface hides these tools. Developer browser checks:

'''+'\n'.join('- '+x for x in dev.get('checks',[]))+f'''

Developer screenshots: [settings](developer/developer-settings.png),
[Anderson](developer/anderson-architectural-model.png),
[Gates](developer/gates-architectural-model.png),
[Albert Long](developer/albert-long-architectural-model.png),
[normal passage fallback](developer/normal-passage-clean-fallback.png).

## Continuous movement evidence

Only each route's initial test pose is set directly. Every subsequent route sample
comes from actual W input and mouse steering; tight turns may stop to rotate.
There are no destination teleports, fly movement or jumps in these route runs.
Both directions are tested, with three Gates ascents and three descents.
Unexpected position jumps detected in the recorded traces: **{len(unexpected)}**.
Raw states and contact evidence: [current run](resumed-live-walks.json),
[all reconstructed-zone stair branches](zone-stairs-walks.json),
[earlier expanded run](final-live-walks.json), [original blocked route](before-walks.json).
Grounded snapshots are in [resumed-live/](resumed-live/) and [zone-stairs/](zone-stairs/).
The earlier expanded run exercised the Gaussian mode; the resumed run exercises
the new normal architectural/clean-fallback mode with the same independent physics.

| Route | Direction | Trial | Result | End distance |
|---|---|---|---|---|
{route_rows}

The first perimeter driver overshot a tight waypoint and circled without a collision.
Corrected steering passed both ways on the frozen dataset and the current export.
One fence fixture initially began inside another building; its corrected exterior
approach passed. These harness failures remain documented, not counted as fixes.

## Collision and navigation QA

The isolated fixture repeatedly ascends/descends visible stairs with a landing and
an invisible ramp, and a separate ramp. It verifies retaining wall blocking,
an actual opening, building collision, fence blocking/gate clearance and world
boundary containment. [Fixture traces](fixtures-walks.json).
An intentionally removed stair collider produces magenta missing-ground probes;
the intact fixture reports zero. [Overlay](fixtures/collision-overlay.png),
[intentional missing support](fixtures/missing-ground-diagnostic.png).

The actual passage overlay initially found six diagnostic height-estimate false
positives and one genuine seam gap. The height interval check and source terrain
retention resolve them. [Passage overlay](diagnostics/passage-collision-overlay.png).
A continuous coastal approach stays inside the real campus boundary;
sampled Bosphorus locations are rejected. [Coastal boundary](diagnostics/coastal-boundary-collision.png),
[diagnostic states](diagnostics-walks.json).

## Matched screenshots and performance

Both screenshot phases replay the exact archived campus bytes and the camera poses
in `inputs/qa_views.json`; this isolates frontend changes from Claude's concurrent
exports. Current-export route/building screenshots are reported separately above.
QHD 2560×1440, DPR 1, Balanced preset, Chromium 160, RTX 4080 Laptop via ANGLE.
Gaussian comparison is explicitly selected for the paired captures. Measurements
use four seconds of requestAnimationFrame samples after four seconds of settling.
These are short local samples, not a universal benchmark; GPU timing varies.

| View | Before FPS | After FPS | After p95 frame ms |
|---|---:|---:|---:|
'''+ '\n'.join(rows)+f'''

Initial grounded time: {before['groundedMs']/1000:.2f} s before,
{after['groundedMs']/1000:.2f} s after. Court markings were consolidated into one
mesh to remove avoidable draw calls. The oblique court view remains expensive due
to the existing campus rendering load. Raw measurements: [before](before.json),
[after](after.json). [Matched screenshot gallery](index.html).

## Regression checks

Passed: 25 unit tests; TypeScript/Vite production build; existing Playwright smoke,
movement/streaming, live campus/fallback and native Gaussian comparison/failure tests.
The comparison tests now opt into developer settings and explicitly request SPZ
loading, reflecting the architectural default. They still verify unchanged collider
counts, original reconstruction hashes and missing-SPZ clean fallback. The current
native mesh/SPZ comparison is also archived in [gaussian/](gaussian/).

## Remaining source requirements, by severity

| Severity | Category | Remaining requirement |
|---|---|---|
| High | Geographic/elevation | Footways 746783188 and 746783190 contain unresolved steep grades. Export verified flights/landings or mark inaccessible; no invented ramps were added. |
| Medium | Geographic | Full café terrace accessible polygon and edge levels are not supplied; supported mapped approaches and recorded walk do not certify every photographic surface. |
| Medium | Geographic | Five wall lines lack heights; four level-change bands may be banks or walls. Fences/railings lack aligned dimensions/openings. Renderer support is tested, but uncertain campus structures are not fabricated. |
| Medium | Reconstruction | Pending Hamlin/Washburn standalone meshes need completeness and alignment validation before normal/hybrid activation. Existing SPZ still contains incomplete photographic detail and ground blending seams. |
| Medium | Elevation | Northern pitch levels and surveyed Anderson entrance/landing profiles remain uncertain. Current working routes use supplied estimates. |

No inaccessible roof, garden, drop or courtyard is made walkable merely because
it appears in the photograph. Precise export requests are in
[TOPOGRAPHY_HANDOFF.md](../../contracts/TOPOGRAPHY_HANDOFF.md).
This is a documented shared contract handoff, not a claim of direct dialogue with Claude.

## Ownership and reproduction

No campus.json, pipeline, geographic or Claude-owned asset was edited by this work.
Concurrent exports changed {len(audit['changedSinceBaseline'])} baseline files; their list and
hashes are in [source-audit.json](source-audit.json). Original reconstruction SPZ,
GLB, collider and sampled ground are unchanged: **{audit['reconstructionUnchanged']}**.
The re-exported terrain's vertex/face geometry matches the archived terrain:
**{audit['terrainGeometryUnchanged']}**, despite a different file hash. The current
frontend-owned adapter is bound to the current terrain SHA-256.

Contracts: [pedestrian infrastructure](../../contracts/PEDESTRIAN_INFRASTRUCTURE.md),
[representations/developer tools](../../contracts/BUILDING_REPRESENTATIONS.md).
The adapter generator reads sources and writes only rendering-owned infrastructure.
No paid API or new reconstruction was requested.
'''
(root/'REPORT.md').write_text(report,encoding='utf8')
(root/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>BOUNverse iteration 07 comparison</title><style>body{background:#172225;color:#e4ece9;font:16px system-ui;margin:32px}h1{font-size:28px}.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px}figure{margin:0}img{width:100%}article{margin:36px 0}figcaption{padding:8px}a{color:#b7decf}@media(max-width:800px){.pair{grid-template-columns:1fr}}</style><h1>BOUNverse · matched pedestrian infrastructure QA</h1><p>Frozen source dataset, same QHD cameras. <a href="REPORT.md">Detailed report</a></p>'+''.join(cards),encoding='utf8')
print('Saved report, comparison gallery and summary:',passed,'/',len(routes),'route passes')
