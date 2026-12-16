from pathlib import Path
import json, math, hashlib
from PIL import Image, ImageDraw
root=Path(__file__).resolve().parent
read=lambda n:json.loads((root/n).read_text(encoding='utf-8-sig'))
comparison=read('comparison.json');perf=read('performance.json');loading=read('loading.json');physics=read('geometry-proof.json');inspection=read('inspection.json');presets=read('presets.json');fallback=read('fallback.json');checks=read('checks.json')
walks={n:read('walking-'+n+'.json') for n in ['recorded','interactive']}
assert comparison.get('pass') and len(comparison['captures'])==104
assert all(not r.get('fatal') for r in [perf,loading,physics,inspection,presets,fallback])
assert all(c['exit']==0 for c in checks)
assert inspection['pass'] and fallback['pass']
assert any(abs(c['normal']['y'])<.3 and abs(c['normal']['x'])+abs(c['normal']['z'])>.5 for a in inspection['wall']['contacts'] for c in a)
assert all(w.get('pass') for w in walks.values())
assert len(set(x['sha256'] for x in physics['geometry']))==1
for row in presets['presets']:
 q=row['quality'];light=row['state']['environment']['lighting'];assert light['quality']==q
 assert light['shadows']==(q!='low')
 assert max(t['anisotropy'] for t in row['textures'])=={'low':2,'medium':8,'high':16,'ultra':16}[q]
 assert bool(light['ultraSky']['loaded'])==(q=='ultra')
 if q=='low':assert row['state']['environment']['production']['ground']['level']=='lod1'
manifest=json.loads(Path('frontend/public/campus/production/manifest.json').read_text())
for row in physics['transforms']:
 source=next((a for a in manifest['buildings'] if a['assetId']==row.get('assetId')),None)
 if source:
  assert row['position']==source['position'] and row['rotation']==source['rotation'] and row['scale']==source['scale']
 else:assert row['position']==[0,0,0]

assert not perf['errors'] and not perf['failures']
# Exact camera parity is evaluated independently from successful images or FPS.
by={};maxpos=maxrot=maxfov=0
for c in comparison['captures']:
 name,label=c['name'].rsplit('-',1);s=c['state'];by.setdefault(name,{})[label]=s
 assert Image.open(root/'comparison'/(c['name']+'.png')).size==(2560,1440)
 if label in 'CD':assert all(b['loaded'] and b['visible'] and not b['error'] for b in s['environment']['production']['buildings'])
for name,m in by.items():
 a=m['A']['camera']
 for label in 'BCD':
  b=m[label]['camera'];maxpos=max(maxpos,math.dist(a['position'],b['position']));maxrot=max(maxrot,max(abs(x-y) for x,y in zip(a['rotation'],b['rotation'])));maxfov=max(maxfov,abs(a['fov']-b['fov']))
parity={'groups':len(by),'images':len(comparison['captures']),'dimensions':[2560,1440],'maxCameraPositionDeltaMetres':maxpos,'maxRotationDeltaRadians':maxrot,'maxFovDeltaDegrees':maxfov}
assert maxpos<.001 and maxrot<1e-6 and maxfov==0
(root/'camera-parity.json').write_text(json.dumps(parity,indent=2))
def stats(a):
 a=sorted(a);mean=sum(a)/len(a);return {'frames':len(a),'durationSeconds':sum(a)/1000,'fps':1000/mean,'meanMs':mean,'p95Ms':a[int(len(a)*.95)],'p99Ms':a[int(len(a)*.99)],'maxMs':max(a),'over50':sum(x>50 for x in a),'over100':sum(x>100 for x in a),'over500':sum(x>500 for x in a)}
walkingStats={}
for n,w in walks.items():
 walkingStats[n]=[]
 for r in w['walks']:
  st=stats(r['frames']);st.update({'reverse':r['reverse'],'waypoints':r['waypoints'],'total':r['total'],'endErrorMetres':r['distance'],'pass':r['pass']});walkingStats[n].append(st)
(root/'walking-performance.json').write_text(json.dumps(walkingStats,indent=2))
files=read('source-preservation.json');unchanged=[]
for f in files:
 p=Path(f['path']);h=hashlib.sha256(p.read_bytes()).hexdigest();unchanged.append({'path':f['path'],'before':f['sha256'],'after':h,'unchanged':h==f['sha256']})
assert all(f['unchanged'] for f in unchanged),'Concurrent source publication changed; investigate rather than overwrite'
(root/'source-preservation-final.json').write_text(json.dumps({'checked':len(files),'unchanged':True,'files':unchanged},indent=2))
# Compact proof sheets; all underlying screenshots remain full QHD.
for title,names in [('quad-review',[f'quad-{i}' for i in range(9)]),('passage-review',[f'passage-{i}' for i in range(9)]),('detail-review',['albert-long','anderson','stone-close','stairs','grass','court','bosphorus','cafe'])]:
 sheet=Image.new('RGB',(1600,240*((len(names)+3)//4)),'#171c20');d=ImageDraw.Draw(sheet)
 for i,n in enumerate(names):
  im=Image.open(root/'comparison'/(n+'-D.png'));im.thumbnail((400,225));x=i%4*400;y=i//4*240;sheet.paste(im,(x,y+15));d.text((x+4,y+2),n,fill='white')
 sheet.save(root/(title+'.jpg'),quality=92)
lines=['# Step 17B — production integration and gameplay QA','', '15 December 2026, Europe/Istanbul. **The actual production collection is integrated and tested in playable BOUNverse. The final modern-game visual target is improved but not fully achieved; genuine indirect lightmaps remain unpublished.**','', '[Open live Production daylight](http://127.0.0.1:5173/?production=1&v=17b). Production is the default for the real campus; Architectural, Step 16B NextGen, photographic preview and reconstruction comparison remain selectable. Ultra is optional; Balanced remains the graphics default.','', '## Actual gameplay evidence','', '- [Matched A–D comparison slider](comparison.html): 104 actual QHD browser screenshots at 26 viewpoints, including two complete rotations, sunny/shaded stonework, Anderson/Albert Long, stairs, grass, court, café and Bosphorus. [Camera parity](camera-parity.json) verifies the same eye position, heading and 68° FOV.','- [Continuous QHD gameplay](walking-recorded/continuous-two-way-walk.webm): two-way WASD walking, lawn, rotations, sideways/wall approach, passage/stairs, court and café. The original recording includes loading/setup and capture pauses; 25 encoded FPS is not renderer FPS.','- [Visual review](VISUAL_REVIEW.md), [implementation / contracts](IMPLEMENTATION.md), [asset inventory](asset-audit.json), [source preservation](source-preservation-final.json).','', 'A = original Architectural. B = Step 16B NextGen. C = full production under prior engine lighting. D = full production with calibrated daylight. REPORT16 uses neutral studio RoomEnvironment, not the outdoor C setup. **E is pending Claude’s genuine indirect bake; D is not relabelled as E.**','', '## Integration confirmed','', 'All 60 GLB files (186,539,508 bytes) match the published SHA-256/size and GLB-v2 format. Four complete buildings use their supplied transforms once; ground stays in absolute campus coordinates and contains 14 staircase visuals. Gates and unrelated source buildings remain available. All 25 library types are registered; 15 types are placed where existing records support them, rather than scattering every supplied prop. The production source files, campus.json and topography remain byte-identical across all 64 protected files.','', 'LOD/decode concurrency is two; local instances, frustum/distance culling and delayed release avoid an all-collection startup download. Whole source buildings are replaced only after successful loading; source colliders stay active. Production-only spatial batching reduces 848 small pedestrian structure meshes to 11 batches. Reversible floor winding/support-height corrections remove discovered source slivers without editing the GLBs. Repeated switching also exposed and fixed duplicate bench shader patches and LODs arriving while disabled remaining invisible. Every final C/D capture asserts all four replacement roots are loaded and visible.','', '## Sustained QHD performance','', f"Chromium WebGL renderer: `{perf['environment']['renderer']}`. Viewport 2560 × 1440. Headless Chromium, hardware acceleration, uncapped headless RAF cadence. These are renderer timing samples, not monitor-presented FPS. Sequential browser workloads, no concurrent encoder during this table; 15-second RAF windows after settling. Warm stationary performance is separate from continuous walking and first-use stalls.",'', '| View | Mode | Preset | Mean FPS | Mean ms | p95 ms | p99 ms | Frames >50 ms |','|---|---|---|---:|---:|---:|---:|---:|']
for c in perf['captures']:
 s=c['sustained'];lines.append(f"| {c['name']} | {c['mode']} | {c['quality']} | {s['fps']:.1f} | {s['mean']:.2f} | {s['p95']:.2f} | {s['p99']:.2f} | {s['over50']} |")
lines+=['','### Continuous interactive frame times','','No >500 ms shader/streaming stalls are censored. Screenshot/capture pauses are explicitly excluded; real walking/rotation stalls remain. Recorded walking includes encoder overhead and is reported separately.','', '| Run | Direction | Sample seconds | Mean FPS | p95 ms | p99 ms | Worst ms | >50 / >100 / >500 ms |','|---|---|---:|---:|---:|---:|---:|---|']
for n,rows in walkingStats.items():
 for s in rows:lines.append(f"| {n} | {'reverse' if s['reverse'] else 'forward'} | {s['durationSeconds']:.1f} | {s['fps']:.1f} | {s['p95Ms']:.2f} | {s['p99Ms']:.2f} | {s['maxMs']:.1f} | {s['over50']} / {s['over100']} / {s['over500']} |")
lines += ['', 'The earlier successful unrecorded route exposed mask-rebuild stalls: forward 135.1 FPS / p99 113.7 ms with 10 frames over 500 ms; reverse 75.9 FPS / p99 244.4 ms with 24 frames over 500 ms. The final table above follows the stable-uniform correction, using the same route and waypoint controller. The retained diagnostic trace is under attempts/material-rebuild-hitches/.', '']
p=loading['state']['environment']['production'];requests=p['loading']['requests'];unique={r['url']:r['bytes'] for r in requests};decodes=[r['decodeMs'] for r in requests]
lines+=['','## Loading and resources','', f"Fresh browser/local-server run: physical player ready in **{loading['groundedMs']/1000:.2f} s**; all four production replacements, ground, grass and queued GLB work ready in **{loading['readyMs']/1000:.2f} s**. The production loader fetched {sum(unique.values())/1e6:.2f} MB across {len(unique)} unique GLBs, versus 186.54 MB in the collection. This is a local-server measurement with browser caching disabled by a fresh context; OS disk cache may be warm, so it is not an Internet download estimate.",f"GLB decode span: {min(decodes):.1f}–{max(decodes):.1f} ms. Hashing and queued waits are represented in request timing; separate physical readiness avoids a gameplay loading screen. Runtime request/LOD/texture/heap state is in [loading.json](loading.json). Browser heap and WebGL object counts are diagnostics, not a claimed VRAM byte measurement.", '', 'Ultra loads the optional 20.7 MB 4K CC0 sky only when selected in production; leaving Ultra restores the smaller sky. Preset screenshots and resource states are in [presets.json](presets.json). First-use HDR decode/PMREM and texture uploads can hitch even when warm exploration exceeds 60 FPS.','', '## Movement, physics and regression','', f"Two continuous {walks['interactive']['walks'][0]['total']}-waypoint traversals pass in both directions in both recorded and unrecorded runs; the café/court excursion passes in each. Three source staircase routes each pass ascent/descent using WASD, and wall contacts remain active. No representation-specific collider is added. [Complete collider geometry proof](geometry-proof.json) hashes enabled/sensor flags, collision/solver groups, shapes, vertices, triangle indices, heights, positions and rotations across eight visual-mode samples: **{physics['geometry'][0]['colliders']} colliders, identical SHA-256 `{physics['geometry'][0]['sha256']}`**.",'', 'The intentionally corrupted Hamlin production response is rejected by integrity checking while the original building and its colliders remain available: [fallback test](fallback.json). Low/Balanced/High/Ultra and return to Balanced are checked separately; [preset states](presets.json).','', 'Build and 56 unit tests pass. Existing browser smoke/streaming, campus and native Gaussian Splat regressions pass; see [check results](checks.json) and adjacent regression logs. Existing photographic modes remain optional and production does not use heading-dependent scene replacement or unvalidated hybrid blending.','', '## Limits and handoff','', 'A real indirect bake is not published in the manifest. The runtime supports exact-hash UV/material bindings, linear HDR/EXR indirect irradiance and suppression of duplicate sky diffuse/AO; Claude’s export contract is appended to the root NEXTGEN_RENDERING_HANDOFF.md. E remains pending and must be captured after publication. Source floor winding and terrain agreement should be corrected in the exporter, rather than treating the runtime repair as a permanent geographical change.','', 'Remaining visual limits include source dark interiors, repeated stone/tree variants, inferred Anderson materials and simple unrelated buildings. Opposite-shore OSM footprints improve geographic structure, but roof shapes/heights/vegetation are inferred; this is approximate scenery, not a digital twin. No planar reflections, ray-traced GI or path tracing is claimed. See VISUAL_REVIEW.md for ranked visual findings.','', 'No paid APIs, paid assets or cloud GPU services were used. Source/license records are in frontend/public/environment/production/SOURCES.md and the unchanged production/LICENSES.md. The free OSM derivative retains its source data and ODbL attribution.']
(root/'QA_REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf8');print('Final QA assertions pass; report generated.')
