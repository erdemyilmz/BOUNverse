from pathlib import Path
import json,math,csv,html
q=Path('qa_review/iteration_24_5')
def read(p):
 p=q/p
 return json.loads(p.read_text(encoding='utf-8-sig')) if p.exists() else None
def stats(a):
 s=sorted(a)
 return dict(n=len(s),seconds=sum(s)/1000,fps=1000*len(s)/sum(s),meanMs=sum(s)/len(s),p95=s[min(len(s)-1,int(len(s)*.95))],p99=s[min(len(s)-1,int(len(s)*.99))],worst=max(s),over50=sum(round(x,1)>50 for x in s)) if s else {}
r={'walks':[],'profiles':[],'startup':[],'checks':{},'cameraParity':[]}
for phase in ['walk-before','walk-before-uncapped','walk-after-uncapped','walk-after-lod-final','walk-after','walk-night-after','walk-before-repeat','walk-after-repeat','video-day-final','video-night-final']:
 p=read(Path(phase)/('walking-recorded.json' if phase.startswith('video') else 'walking-interactive.json'))
 if not p:continue
 for w in p.get('walks',[]):r['walks'].append(dict(phase=phase,direction='return' if w['reverse'] else 'forward',passRoute=w['pass'],stats=stats(w['frames']),samples=len(w['samples']),grounded=sum(s['grounded']for s in w['samples']),inside=sum(s['inside']for s in w['samples']),peakSampledHeap=max((s.get('heap',0)for s in w['samples']),default=0)))
for phase in ['baseline-retry','before-uncapped','after-uncapped','static-control','multidraw-control']:
 p=read(phase+'.json')
 if not p:continue
 r['startup'].append(dict(phase=phase,localMs=p.get('ready'),backgroundMs=p.get('assets24Ready')))
 for c in p.get('costs',[]):r['profiles'].append(dict(phase=phase,pose=c['pose'],feature=c['feature'],frames=stats(c['frames']),cpuMeanMs=sum(c['cpu'])/len(c['cpu']),gpuRenderCallMeanMs=sum(c['gpu'])/len(c['gpu']) if c['gpu'] else None,gpuTimedSumPerRafMs=sum(c['gpu'])/len(c['frames']) if c['gpu'] else None,gpuSamples=len(c['gpu']),calls=c['calls'],triangles=c['triangles']))
for name in ['accepted','fixture-final','modes-final','fallback-final','integrity']:
 p=read(name+'.json');r['checks'][name]=p.get('pass') if p else False
p=read('accepted.json');r['finalResources']=p.get('renderDiagnostics') if p else None
m=read('modes-final.json');r['startup'].append(dict(phase='modes-final',localMs=m['ready'],backgroundMs=m['fullReady']));r['networkAtReady']=m['networkAtReady'];r['memory']={k:m.get(k)for k in ['heap','cpuMemory','vendorGPU']};r['nightPool']={'stable':m['nightPoolStable'],'programsBefore':m['nightPoolBefore']['programs'],'programsAfter':m['nightPoolAfter']['programs'],'frames':stats(m['nightPoolControl']['frames'])}
old=json.loads(Path('qa_review/iteration_24b/final24.json').read_text(encoding='utf-8-sig'));before={c['name']:c for c in old['captures']};after={c['name']:c for c in p['captures']};sun=read('sunset-final.json');after.update({c['name']:c for c in sun['captures']} if sun else {});figures=[]
for mode in (['production','production-sunset','production-bosphorus-night'] if sun else ['production','production-bosphorus-night']):
 for name in ['square','passage','court','terrace','overlook','anderson','woodland','istanbul']:
  key=mode+'-'+name;a=after[key]['state']['camera'];b=before[key]['state']['camera'];ok=all(abs(x-y)<1e-5 for x,y in zip(a['position']+a['rotation']+[a['fov']],b['position']+b['rotation']+[b['fov']]));r['cameraParity'].append({'name':key,'pass':ok,'before':b,'after':a});figures.append((key,name,mode,'../iteration_24b/final24/'+key+'.png',('sunset-final/' if mode=='production-sunset' else 'accepted/')+key+'.png'))
r['media']=read('media-verification.json');(q/'metrics.json').write_text(json.dumps(r,indent=2));(q/'camera-parity.json').write_text(json.dumps(r['cameraParity'],indent=2))
with (q/'walking-metrics.csv').open('w',newline='')as f:
 w=csv.writer(f);w.writerow(['phase','direction','fps','p95_ms','p99_ms','worst_ms','over_50ms','samples','grounded','in_bounds'])
 for a in r['walks']:s=a['stats'];w.writerow([a['phase'],a['direction'],*[round(s[k],3)for k in ['fps','p95','p99','worst']],s['over50'],a['samples'],a['grounded'],a['inside']])
with (q/'feature-costs.csv').open('w',newline='')as f:
 w=csv.writer(f);w.writerow(['phase','pose','feature','fps','cpu_render_mean_ms','gpu_render_call_mean_ms','timed_gpu_sum_per_raf_ms','calls','triangles'])
 for a in r['profiles']:w.writerow([a['phase'],a['pose'],a['feature'],a['frames']['fps'],a['cpuMeanMs'],a['gpuRenderCallMeanMs'],a['gpuTimedSumPerRafMs'],a['calls'],a['triangles']])
page='''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>BOUNverse · Step 24.5 QA</title><style>body{font:16px/1.6 system-ui;background:#11171b;color:#e4edf1;margin:0 auto;max-width:1600px;padding:32px}a{color:#83caed}h1,h2{line-height:1.2}figure{margin:28px 0 48px}.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}img,video{width:100%;background:#000}.label{color:#b3c3cb;font-size:14px}table{border-collapse:collapse}td,th{border-bottom:1px solid #35434c;padding:8px;text-align:left}nav{display:flex;gap:20px;flex-wrap:wrap}@media(max-width:800px){.pair{grid-template-columns:1fr}}</style><h1>Step 24.5 · Performance and night refinement</h1><p>Actual local Chromium gameplay, 2560×1440 / DPR 1 / High / FOV 62°. Renderer changes are reversible. <strong>Stable 90 FPS and p95 below 20 ms remain unmet.</strong> No public deployment.</p><nav><a href="QA_REPORT.md">Detailed report</a><a href="metrics.json">Raw summary</a><a href="walking-metrics.csv">Walking CSV</a><a href="feature-costs.csv">Feature costs</a><a href="camera-parity.json">Camera parity</a></nav><h2>Continuous first-person gameplay</h2><p>Full connected route and court detour, both directions, actual WASD and mouse input. Video timeline is 15 FPS with approximately 10 distinct captured frames/s; that is capture cadence, not renderer FPS. Native QHD PNGs below are the visual-quality reference.</p>'''
for phase,label in [('video-day-final','Daylight'),('video-night-final','Night')]:page+=f'<h3>{label}</h3><video controls preload="none" poster="{phase}/video-review.jpg" src="{phase}/walk.mp4"></video><p><a href="{phase}/walking-recorded.json">Route / capture ledger</a> · <a href="{phase}/encoding.json">Encoding metadata</a></p>'
page+='<h2>Matched before / after</h2><p>Before: retained Step 24 evidence with verified identical baseline source and publisher assets. After: accepted final runtime. Camera parity is checked numerically. UI is hidden intentionally in stills; gameplay videos retain the populated minimap. Istanbul is a diagnostic aerial camera, not a pedestrian destination. Wind and vessel phase vary with time.</p>'
for key,name,mode,b,a in figures:page+=f'<figure id="{key}"><h3>{html.escape(name.title())} · {"Night" if "night" in mode else "Sunset" if "sunset" in mode else "Day"}</h3><div class="pair"><div><div class="label">Before · Step 24</div><a href="{b}"><img loading="lazy" src="{b}" alt="Before {name}"></a></div><div><div class="label">After · Step 24.5</div><a href="{a}"><img loading="lazy" src="{a}" alt="After {name}"></a></div></div></figure>'
page+='<h2>Additional evidence</h2><p><a href="sunset-final/production-sunset-square.png">Sunset quadrangle</a> · <a href="sunset-final/production-sunset-passage.png">Sunset passage</a> · <a href="modes-final/night-fixture-restored.png">Night fade / shadow-layout control</a> · <a href="static-control.json">Rejected static-transform cache control</a> · <a href="multidraw-control.json">Rejected multi-draw control</a></p>'
(q/'index.html').write_text(page,encoding='utf-8')
print('Generated metrics / gallery. Camera parity:',all(x['pass']for x in r['cameraParity']))
