from pathlib import Path
from PIL import Image, ImageDraw
import json, re

root=Path(__file__).parent
log=(root/'frame-extraction.log').read_text(encoding='utf8')
match=re.search(r'Duration: (\d+):(\d+):([\d.]+)',log)
duration=int(match[1])*3600+int(match[2])*60+float(match[3])
allframes=sorted((root/'video-review').glob('frame-*.png'))
frames=[p for i,p in enumerate(allframes) if i*5<duration]
(root/'video-metadata.json').write_text(json.dumps({'durationSeconds':duration,'width':2560,'height':1440,'codec':'VP9','encodedFps':25,'bytes':(root/'walking-recorded'/'continuous-two-way-walk.webm').stat().st_size,'reviewFrames':len(frames),'note':'Approximate five-second samples; padded tail samples excluded. Encoded cadence is not renderer FPS.'},indent=2))
for start in range(0,len(frames),16):
    sheet=Image.new('RGB',(1920,1160),'#152326');d=ImageDraw.Draw(sheet)
    for j,p in enumerate(frames[start:start+16]):
        x=(j%4)*480;y=(j//4)*290
        sheet.paste(Image.open(p).convert('RGB'),(x,y))
        d.text((x+5,y+272),f'Approx {(start+j)*5:03d}s · {p.name}',fill='white')
    sheet.save(root/'video-review'/f'contact-{start//16+1}.jpg',quality=88)
html='''<!doctype html><meta charset="utf-8"><title>BOUNverse Step 16B comparison</title><style>body{background:#13252b;color:#e9efef;font:16px system-ui;margin:24px}select,input{margin:12px}section{display:flex;gap:16px}figure{margin:0;width:50%}img{width:100%;border:1px solid #72858b}a{color:#80ddc0}small{color:#b5c8cc}</style><h1>BOUNverse — Step 16B matched gameplay views</h1><p>Actual Playwright Chromium, 2560 × 1440. Identical frozen campus/terrain and camera poses. The frozen campus.json and topography hashes also match the live publications. Conventional-world coherence is evaluated; splat visibility is not a quality score.</p><label>Location<select id="place"><option value="quad">Güney Meydan</option><option value="approach">Hamlin approach</option><option value="passage">Hamlin–Washburn passage</option><option value="terrace">Café terrace</option></select></label><label>Rotation<input id="angle" type="range" min="0" max="8" value="0" step="1"><output id="degrees"></output></label><section><figure><figcaption>Before — Step 15B Photorealistic Preview</figcaption><a id="beforeLink"><img id="before"></a></figure><figure><figcaption>After — NextGen experimental mesh world</figcaption><a id="afterLink"><img id="after"></a></figure></section><p><a href="walking-recorded/continuous-two-way-walk.webm">Continuous gameplay recording</a> · <a href="QA_REPORT.md">QA report</a> · <a href="VISUAL_REVIEW.md">Visual review</a></p><h2>Architectural versus NextGen close-ups</h2><p>These six pairs compare the preserved Architectural mode with NextGen in the same final build. They are a different baseline from the 36 pre-change views above.</p><div id="extra"></div><small>Experimental, not a claim of photorealism. Source material calibration, simplified background architecture, dark windows, hedge interiors and texture repetition remain limitations. Click images for full resolution.</small><script>function update(){const n=place.value+'-'+angle.value+'.png';degrees.textContent=Number(angle.value)*45+'°';for(const k of ['before','after']){document.getElementById(k).src=k+'/'+n;document.getElementById(k+'Link').href=k+'/'+n;}}place.onchange=angle.oninput=update;update();for(const n of ['court','bosphorus','masonry-close','sunlit-passage','grass-close','cafe']){extra.insertAdjacentHTML('beforeend','<h3>'+n+'</h3><section>'+['architectural','nextgen'].map(m=>'<figure><figcaption>'+m+'</figcaption><a href="extra-views/'+n+'-'+m+'.png"><img loading="lazy" src="extra-views/'+n+'-'+m+'.png"></a></figure>').join('')+'</section>');}</script>'''
(root/'comparison.html').write_text(html,encoding='utf8')
print('Wrote comparison and',len(frames),'review frames')
