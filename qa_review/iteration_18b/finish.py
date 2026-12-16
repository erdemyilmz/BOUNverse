from pathlib import Path
import json,hashlib,html
from PIL import Image,ImageDraw

root=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def summary(frames):
 a=sorted(frames)
 return dict(seconds=sum(a)/1000,frames=len(a),fps=1000*len(a)/sum(a),p95=a[int(len(a)*.95)],p99=a[int(len(a)*.99)],worst=max(a),over50=sum(v>50 for v in a),over500=sum(v>500 for v in a))

before=read(root/'before.json');after=read(root/'after.json');assert before['pass'] and after['pass']
encoding=read(root/'after/walking-recorded/encoding.json');assert encoding['pass']
assert not any('street_lamp' in m['name'] for m in after['shaderAudit']['materials'])
checks=read(root/'checks.json');assert len(checks)==9 and all(c['exit']==0 for c in checks)
assert read(root/'final-focus.json')['pass']
assert read(root/'shadow-check.json')['pass']
assert len(after['captures'])==len(before['captures'])==16
poses=[]
for a,b in zip(before['captures'],after['captures']):
 assert a['name']==b['name']
 delta=max(abs(x-y) for k in ['position','rotation'] for x,y in zip(a['state']['camera'][k],b['state']['camera'][k]))
 assert delta<.001 and a['state']['camera']['fov']==b['state']['camera']['fov']==68
 assert a['state']['environment']['lighting']['quality']==b['state']['environment']['lighting']['quality']
 poses.append(dict(name=a['name'],maxCameraDelta=delta,fov=68,quality=b['state']['environment']['lighting']['quality']))
(root/'camera-parity.json').write_text(json.dumps(poses,indent=2))
wind=read(root/'wind-image-difference.json');assert wind['off']['pixelsChangedOver3']==0 and wind['on']['pixelsChangedOver3']>1000
assert all(m['wind'] and m['depth'] and m['distance'] for m in after['shaderAudit']['materials'])
proof=read(root/'geometry-proof.json');assert len({x['sha256'] for x in proof['geometry']})==1
performance=read(root/'performance.json');assert not performance.get('fatal') and not performance['errors'] and not performance['failures']
walking={};rows=[]
for phase,kind in [('before','walking-interactive'),('after','walking-interactive'),('after','walking-recorded')]:
 w=read(root/phase/(kind+'.json'));assert w['pass'] and all(x['pass'] for x in w['walks']) and w['courtVisit']['pass']
 label=phase+' '+kind
 walking[label]=[dict(reverse=v['reverse'],**summary(v['frames'])) for v in w['walks']]
 for a in walking[label]:rows.append('| {} | {} | {:.1f} | {:.1f} | {:.1f} | {:.1f} | {:.1f} | {} / {} |'.format(label,'return' if a['reverse'] else 'forward',a['seconds'],a['fps'],a['p95'],a['p99'],a['worst'],a['over50'],a['over500']))
(root/'walking-performance.json').write_text(json.dumps(walking,indent=2))
source=read(root/'source-before.json');audit=[]
for name,old in source.items():
 p=Path(name);current=hashlib.sha256(p.read_bytes()).hexdigest();audit.append(dict(path=name,unchanged=current==old['sha256'],sha256=current))
(root/'source-preservation.json').write_text(json.dumps(audit,indent=2));assert all(x['unchanged'] for x in audit),'Publisher changed a protected source; inspect before finalizing.'

for name in ['grass','tree-trunk','tree-backlit','quad-5','bosphorus','stairs']:
 out=Image.new('RGB',(1600,470),'#172026');d=ImageDraw.Draw(out)
 for i,phase in enumerate(['before','after']):
  im=Image.open(root/phase/(name+'.png'));im.thumbnail((800,450));out.paste(im,(i*800,20));d.text((i*800+10,4),phase+' — '+name,fill='white')
 out.save(root/(name+'-comparison.jpg'),quality=91)

options=''.join('<option>'+html.escape(a['name'])+'</option>' for a in after['captures'])
gallery='''<!doctype html><meta charset="utf-8"><title>BOUNverse Step 18B matched comparison</title><style>body{margin:24px;background:#142022;color:#e7ebe7;font:16px system-ui}a{color:#a8d7c3}select,input{margin:12px}#view{position:relative;width:min(95vw,1600px);aspect-ratio:16/9;background:#000}img{position:absolute;width:100%;height:100%;object-fit:contain}#new{clip-path:inset(0 0 0 50%)}label{display:block}</style><h1>Step 17B → Step 18B</h1><p>Actual QHD gameplay; matched eyes, angles, 68° vertical FOV and quality. Left: preserved Step 17B. Right: living environment. Animation phases differ. Most views use Balanced; the Rectorate preset views are explicitly labelled.</p><a href="QA_REPORT.md">QA report</a> · <a href="after/walking-recorded/continuous-two-way-walk.webm">Unedited walking video</a><br><select id="pose">'''+options+'''</select><label>Before / after split<input id="split" type="range" min="0" max="100" value="50"></label><div id="view"><img id="old"><img id="new"></div><p><a id="oldLink">Original before PNG</a> · <a id="newLink">Original after PNG</a></p><h2>Wind off / breeze / stronger gust</h2><p>Held backlit camera, approximately 2.5 seconds between each pair. The canopy crop is identical with wind disabled. Controls change shared uniforms, not the camera or physical geometry.</p><select id="wind"><option>off</option><option>on</option><option>gust</option></select><button id="play">Play pair</button><img id="motion" style="position:static;width:min(95vw,1600px);height:auto"><script>const $=s=>document.getElementById(s);function update(){let n=$('pose').value;$('old').src='before/'+n+'.png';$('new').src='after/'+n+'.png';$('oldLink').href=$('old').src;$('newLink').href=$('new').src}update();$('pose').onchange=update;$('split').oninput=()=>{$('new').style.clipPath='inset(0 0 0 '+$('split').value+'%)'};let frame=0,timer;function motion(){$('motion').src='after/wind-'+$('wind').value+'-'+frame+'.png'}motion();$('wind').onchange=motion;$('play').onclick=()=>{if(timer){clearInterval(timer);timer=undefined;$('play').textContent='Play pair'}else{timer=setInterval(()=>{frame=1-frame;motion()},500);$('play').textContent='Pause'}}</script>'''
(root/'comparison.html').write_text(gallery,encoding='utf-8')
perfrows=['| View | Preset | FPS | p95 ms | p99 ms | >50 ms |','|---|---|---:|---:|---:|---:|']
for c in performance['captures']:
 s=c['sustained'];perfrows.append('| {} | {} | {:.1f} | {:.2f} | {:.2f} | {} |'.format(c['name'],c['quality'],s['fps'],s['p95'],s['p99'],s['over50']))
latest=read(root/'after/walking-interactive.json')['captures'][-1]['state']['environment']['production']
colliders=proof['geometry'][0]['colliders'];meadow=after['final']['environment']['production']['base']['vegetation']['meadow']
report=['# BOUNverse Step 18B — living environment and natural realism','',
'Implemented and tested in the actual WebGL2 game. Production now has coherent GPU wind, authored branch weights, matching animated shadow materials, shadow-aware thin-leaf transmission, denser curved grass with spatial LOD and localized lawn microdetail. The reliable daylight mode remains default. This is an environmental rendering improvement; it does not claim that the remaining source assets are uniformly photorealistic.','',
'[Open the live environment](http://127.0.0.1:5173/?production=1&v=18b) · [Developer wind controls](http://127.0.0.1:5173/?production=1&dev=1&v=18b). Open settings for zero wind, natural breeze, stronger gusts, direction and strength. All existing visual modes remain available.','',
'## Actual visual evidence','',
'[Matched comparison gallery](comparison.html): 16 before/after QHD viewpoints, including grass, trunk/canopy, front-lit/backlit leaves, Güney Meydan, passage, stairs, Rectorate, café, court and Bosphorus. The before app uses preserved Step 17B frontend code on an isolated local server with the same asset/geography publication. [Camera parity](camera-parity.json) verifies eyes, angles, 68° vertical FOV and quality. The two preset images show the Rectorate at Balanced and Ultra.','',
'[Continuous Ultra QHD walking video](after/walking-recorded/continuous-two-way-walk.webm) includes stationary wind-off/on observation, repeated rotations, lawn/lateral exploration, passage, stairs, wall approach, court/café and a complete return. Setup/loading and inspection-camera relocations precede the route; there is no teleport between route waypoints or between forward and return traversal. The timestamp-preserving video is encoded offline at 15 FPS from browser JPEG frames; capture averages about 10 distinct frames/s. Prior frames are held when necessary, without interpolation. Both rates are distinct from renderer FPS.','',
'The held canopy crop has **zero changed pixels** with wind disabled. Breeze changes {:,} of {:,} crop pixels by more than 3 channel levels between samples; stronger gusts change {:,}. These image differences prove animation, not its subjective realism. Browser inspection finds {} resident animated plant parts, {} with authored `_wind`, each with matching custom depth/distance materials. [Wind image differences](wind-image-difference.json), [shader audit and states](after.json).'.format(wind['on']['pixelsChangedOver3'],wind['on']['pixels'],wind['gust']['pixelsChangedOver3'],len(after['shaderAudit']['materials']),sum(m['authored'] for m in after['shaderAudit']['materials'])),'',
'## Visual review and controls','',
'[Visual assessment](VISUAL_REVIEW.md) ranks remaining defects and links the recording review sheets. [Wind settings UI check](wind-controls.json) verifies calm, breeze, stronger gusts and direction through actual input events; release mouse capture before opening settings.','',
'## Animated shadow inspection','',
'[Ground shadow comparison](shadow-review.jpg) and [compiled shadow audit](shadow-check.json) capture a held Ultra lawn view with wind off/on. The same world-space deformation reaches colour, directional-depth and distance materials; root anchoring remains unchanged. Individual fine lawn ribbons do not cast shadow maps.','',
'## Continuous movement performance','',
'Same actual route, Ultra, 2560×1440 and 68° vertical FOV. Keyboard/mouse steering and real collision response determine the trajectory; route-end positions are not imposed. Screenshot pauses are excluded from RAF collection; genuine long frames remain. Before/after unrecorded runs are the fair comparison; the browser-capture run is separately labelled; encoding occurs afterwards. Single-run measurements have scheduling/cache variance. The captured run uses acknowledged JPEG frames with offline encoding, so no live VP9 encoder runs during its timing window.','',
'| Run | Direction | Sample seconds | Mean FPS | p95 ms | p99 ms | Worst ms | >50 / >500 ms |','|---|---|---:|---:|---:|---:|---:|---|',*rows,'',
'The refreshed unrecorded route has fewer frames over 50 ms and lower worst stalls while carrying denser grass and animated foliage. Average FPS and every percentile do not improve uniformly; the return p99 is worse than the baseline. It is not locked 60 FPS at every instant. Streaming speculation recorded {} cache hits, {} files fetched cumulatively ({:.2f} MB), with {:.2f} MB still resident under a 48 MB compressed-buffer budget. These bytes are cumulative prefetch traffic, not startup size or GPU memory.'.format(latest['loading']['prefetch']['hits'],latest['loading']['prefetch']['filesFetched'],latest['loading']['prefetch']['bytesFetched']/1e6,latest['loading']['prefetch']['bytes']/1e6),'',
'## Warm stationary performance','',
'Each sample lasts 15 seconds after the selected assets settle; the figures are kept separate from walking. Actual renderer: `{}`. All views are QHD, FOV 68. These high warm FPS values alone are not an environmental-quality verdict.'.format(performance['environment']['renderer']),'',*perfrows,'',
'## Loading and scalability','',
'Fresh-browser selected visual readiness gate: before **{:.2f} s**, after **{:.2f} s**. Physical walking was available after **{:.2f} s** in the after run. Both readiness gates require production buildings, ground and grass; these are local-server runs with a potentially warm OS/driver cache, not Internet download estimates. Added grass/preparation increases initial readiness time; this regression is reported instead of hiding it behind improved warm FPS.'.format(before['readyMs']/1000,after['readyMs']/1000,after['groundedMs']/1000),'',
'One shared queue schedules new texture uploads across frames and precompiles colour/shadow programs before ownership changes. Library LODs gain hysteresis; upcoming building LODs can be prefetched from player motion. No collection-wide startup download is added. Current lawn: {:,} resident clumps, {:,} micro instances in {} near/far tiles. Low/Balanced/High/Ultra retain configurable density, draw distance, filtering and shadows. Individual sub-shadow-texel lawn blades receive tree/building shadows but do not cast their own shadow maps.'.format(meadow['clumps'],meadow['microInstances'],meadow['chunks']),'',
'[Implementation and limitations](IMPLEMENTATION.md) describe preparation, the 48 MB speculative budget and existing disposal. GPU texture compression was investigated but no KTX2 publication is present; existing embedded image/LOD assets remain unchanged. Texture/object counts and JS heap in JSON are not exact VRAM byte measurements.','',
'## Recording failure and retry','',
'One built-in live-recording attempt became unresponsive after the court section and was stopped. Its cause was not conclusively attributed to the engine, driver or encoder. [Failed trace](attempts/stalled-live-encoder/) is retained; it is not a passing timing sample. The same unchanged renderer and route then passed with bounded browser RPCs, immediately acknowledged JPEG frame capture and offline encoding. Capture timestamps and encoding metadata remain under `after/walking-recorded/`. This failure is reported separately from the successful-run frame percentiles.','',
'## Physics, modes and source integrity','',
'All {:,} colliders have identical complete serialized shapes, vertices/indices/heights, transforms and collision settings across visual modes and wind-off/gust samples: [full collider proof](geometry-proof.json). Continuous traversal and court excursions pass for baseline, updated and recorded runs. All 63 unit tests, build, smoke/streaming, campus and Gaussian Splat regressions pass: [checks](checks.json). The final cancellation cleanup also passed a focused build, 62-test run and browser reload/streaming recheck: [final focused checks](final-focus.json). Unit tests verify contracts/shader invariants; actual screenshots/video evaluate appearance.'.format(colliders),'',
'All {} protected source files are byte-identical: [source preservation](source-preservation.json). Campus/topography, original GLBs, SPZs and published metadata were not overwritten. No new paid API, asset or cloud GPU job was used. Existing CC0/MIT/ODbL sources remain attributed in the unchanged asset licenses and renderer-owned sources file.'.format(len(audit)),'',
'## What remains','',
'- **Source trees and small plants:** source alpha cards, simple bark branches and repeated variants remain recognizable up close. Wind/shading improve them but cannot supply missing scanned branch structure. Clover/weeds are modest renderer-authored geometry, not botanical scans; some lawn views still read as a textured base beneath ribbons. Tree LOD silhouette changes remain possible; grass uses a gradual stochastic band rather than whole-tile switching.','- **Ground/lighting:** folded paving, stair/landing seams and small floor-edge openings from Step 17 remain. No corrected Step 18 ground/irradiance publication is available. Ground bake remains excluded; building bake remains experimental. Exact floor geometry and numeric sky/sun calibration must agree before promotion.','- **Microdetail publication:** existing soil/fallen-leaf assets and new seeded needle/weed detail are used. No newly published Step 18 moss/decal scan or replacement tree collection is claimed. The shared handoff specifies the needed metadata and licensing.','- **Atmosphere/reflections:** distant altitude haze and wind-linked dielectric water improve depth without obscuring the near campus. The backdrop is approximate mapped scenery with inferred heights. Unrelated buildings outside the detailed collection still appear as simple white fallback masses. Reflections are HDR-based, not planar reflections of nearby objects. Static HDR clouds remain; inconsistent moving cloud-shadow filters were not added.','- **Performance:** first-use uploads/decodes and browser frame capture can still hitch. More elaborate grass costs fill/vertices; initial visual readiness is slower. The target is smooth exploration, not a claim of universally stable 60 FPS or uniformly high-end-game realism.','',
'See [shared Claude handoff](../../NEXTGEN_RENDERING_HANDOFF.md) for wind attributes, source/LOD requirements and corrected indirect-light metadata.']
(root/'QA_REPORT.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
print('Verified checks, matched cameras, wind evidence, collider parity and protected source hashes; wrote QA report and gallery.')
