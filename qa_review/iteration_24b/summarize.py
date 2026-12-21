"""Summarize retained browser ledgers; never substitutes stationary/capture FPS for walking."""
import json, math, html
from pathlib import Path
from PIL import Image, ImageDraw
p=Path(__file__).resolve().parent
def read(f): return json.loads((p/f).read_text(encoding='utf-8-sig'))
def stats(a):
 a=sorted(a)
 if not a:return None
 return dict(samples=len(a),seconds=sum(a)/1000,meanFPS=1000/(sum(a)/len(a)),meanMs=sum(a)/len(a),p50Ms=a[int((len(a)-1)*.5)],p95Ms=a[int((len(a)-1)*.95)],p99Ms=a[int((len(a)-1)*.99)],maxMs=max(a),over33ms=sum(x>33.34 for x in a),over100ms=sum(x>100 for x in a))
metrics={}
for phase in ['before','accepted','optimized','complete','final24']:
 if not (p/(phase+'.json')).exists():continue
 r=read(phase+'.json');metrics[phase]={'pass':r.get('pass'),'localReadyMs':r.get('ready'),'errors':len(r.get('consoleErrors',[]))+len(r.get('errors',[])),'windows':[]}
 for w in r.get('windows',[]):
  a=w['state']['environment']['production']['atmosphere'];metrics[phase]['windows'].append(dict(mode=w['mode'],timing=stats(w['frames']),diagnostics=w['diagnostics'],city=a.get('scenery23'),water=a.get('water23')))
 metrics[phase]['renderDiagnostics']=r.get('renderDiagnostics')
for phase in ['walk-before','walk-accepted','walk-optimized','walk-final24','video-day','video-night','video-sunset','video-day-final','video-night-final','video-sunset-final']:
 if not (p/phase/'walking-interactive.json').exists() and not (p/phase/'walking-recorded.json').exists():continue
 r=read(phase+('/walking-recorded.json' if phase.startswith('video') else '/walking-interactive.json'))
 metrics[phase]=dict(pass_=r.get('pass'),errors=len(r.get('consoleErrors',[]))+len(r.get('errors',[])),walks=[])
 for w in r.get('walks',[]):
  s=w['samples'];metrics[phase]['walks'].append(dict(reverse=w['reverse'],pass_=w['pass'],timing=stats(w['frames']),grounded=sum(x['grounded'] for x in s),inside=sum(x['inside'] for x in s),samples=len(s),colliders=sorted(set(x['colliders'] for x in s)),peakHeap=max([x.get('heap',0) for x in s] or [0])))
(p/'metrics.json').write_text(json.dumps(metrics,indent=2))
modes=['production','production-sunset','production-bosphorus-night'];locations=['square','passage','court','terrace','overlook','anderson','woodland','istanbul']
doc=['<!doctype html><meta charset="utf-8"><title>BOUNverse Step 24B comparisons</title><style>body{background:#17191c;color:#eee;font:16px system-ui;margin:24px}a{color:#a9d7ff}article{margin:32px 0}figure{margin:0}img{width:100%}.pair{display:grid;grid-template-columns:1fr 1fr;gap:8px}summary{cursor:pointer}video{max-width:100%}</style><h1>Step 24B · actual gameplay comparisons</h1><p>QHD · High · 62° FOV · matched poses. Left: Step 23; right: final Step 24B + 24A assets. Original PNGs are linked. Istanbul is an aerial inspection pose.</p><p><a href="QA_REPORT.md">QA report</a> · <a href="metrics.json">Timing and loading ledger</a> · <a href="README.md">Reproduction instructions</a></p>']
for mode in modes:
 sheet=Image.new('RGB',(1280,len(locations)*360));d=ImageDraw.Draw(sheet)
 for j,loc in enumerate(locations):
  name=mode+'-'+loc;doc.append('<article><h2>'+html.escape(name)+'</h2><div class="pair">')
  for i,phase in enumerate(['before','final24']):
   file=p/phase/(name+'.png')
   if file.exists():
    sheet.paste(Image.open(file).convert('RGB').resize((640,360)),(i*640,j*360));d.rectangle((i*640,j*360,i*640+400,j*360+22),fill='black');d.text((i*640+5,j*360+4),phase+' '+loc,fill='white')
    url=phase+'/'+name+'.png';doc.append(f'<figure><a href="{url}"><img loading="lazy" src="{url}"></a><figcaption>{phase}</figcaption></figure>')
  doc.append('</div></article>')
 sheet.save(p/('contact-'+mode+'.jpg'),quality=90)
for phase in ['video-day','video-night','video-sunset','video-day-final','video-night-final','video-sunset-final']:
 if (p/phase/'walk.mp4').exists():doc.append(f'<h2>{phase} · real walking both directions</h2><video controls preload="metadata" src="{phase}/walk.mp4"></video><p><a href="{phase}/encoding.json">Capture cadence and timestamp ledger</a></p>')
doc.append('<h2>Controlled tests</h2><p><a href="normal-correction.jpg">Isolated ground-normal correction</a>. Final night default/off/half/restored controls are below; exposure stays 1.</p>')
for name in ['control-night-default','control-night-practicals-off','control-night-half-practicals','control-night-restored']:
 if (p/'final24'/(name+'.png')).exists():doc.append(f'<details><summary>{name}</summary><img loading="lazy" src="final24/{name}.png"></details>')
(p/'index.html').write_text('\n'.join(doc),encoding='utf-8')
print(json.dumps(metrics,indent=2)[:1000])



