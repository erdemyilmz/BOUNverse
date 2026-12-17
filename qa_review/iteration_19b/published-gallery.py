from pathlib import Path
import json,html
root=Path(__file__).resolve().parent
refs=json.loads((root/'../../experiments/nextgen/work/v19/refs/refs19.json').read_text())
shots=json.loads((root/'shared/report.json').read_text())['shots']
assert len(shots)==20 and all(s['ok'] and all(s['camera'][k]==s['want'][k] for k in ['position','rotation','fov']) for s in shots)
notes=[
'The registered camera falls inside a crown. This failed match is retained. See Grass and Quad 5 below for lawn comparisons.',
'A weeping tree now frames the right side. Its crown and the empty roadway differ from the video. The spring reference has fewer leaves.',
'The sett strip is now present. The real path has a broken border and clipped hedges. The broad, evenly lit path in the game remains conspicuous.',
'The real hedge line and shadows break up the paving. The game still reads as a continuous bright strip.',
'Compare the warm setts and dense shrub masses with the cooler square and isolated crowns.',
'The low sun and broad cedar cast long shadows in the recording. The rendered square has a cooler, flatter foreground and an awkward bench silhouette at lower left.',
'The approach needs a better landing profile, railings and entrance detail. Baked bounce warms the stone.',
'The railing-side gap is closed in the stair detail below. Abrupt geometry and the distant green hills remain visible.',
'The nearest tables and façade are recognizable. The court mesh is visible. The sparse skyline, tree cover and surface relief differ sharply.',
'The summer frame includes people. Compare the fence, actual building openings and tree silhouettes around them.'
]
out="""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Güney Meydan • Field comparisons</title>
<style>
*{box-sizing:border-box}body{background:#111c20;color:#ebf1ed;font:16px/1.5 system-ui;margin:0 auto;max-width:2000px;padding:3vw}header{max-width:880px;margin-bottom:42px}h1{font-size:clamp(36px,5vw,74px);line-height:1.04;letter-spacing:-.05em;margin:18px 0}a{color:#aadbc3;text-decoration:none}small,figcaption{font:12px/2 monospace;color:#b6d7ca;letter-spacing:.05em}section{border-top:1px solid #375055;margin:30px 0;padding-top:18px}h2{margin:0;font-weight:520;font-size:23px}p{color:#bdcace;max-width:950px}article{display:flex;gap:12px}figure{margin:0;flex:1}img,video{display:block;width:100%;height:auto}nav{display:flex;gap:20px;flex-wrap:wrap}h3{font-size:32px;margin-top:56px;letter-spacing:-.03em}@media(max-width:900px){article{display:block}figure{margin:10px auto}}
</style>
<header><small>BOUNVERSE &nbsp; / &nbsp; FIELD REVIEW &nbsp; / &nbsp; 19B WITH 19A ASSETS</small><h1>Güney Meydan</h1><p>Ten registered walking-video frames, each paired with two actual WebGL views. The app matches camera position, yaw, pitch and vertical field of view. It levels the horizon. Seasons, sun, exposure and people vary. Open any image at its original resolution.</p>
<nav><a href="#details">QHD details ↓</a><a href="published/walk.mp4">Walk with audio ↗</a><a href="published/rotation-1.mp4">Lawn 360° ↗</a><a href="published/rotation-2.mp4">Passage 360° ↗</a></nav></header>"""
def panel(title,subtitle,items,note=''):
 global out
 out+=f'<section><h2>{html.escape(title)}</h2><small>{subtitle}</small><article>'
 for caption,url in items:
  out+=f'<figure><figcaption>{caption}</figcaption><a href="{url}"><img loading="lazy" alt="{html.escape(title)} {caption}" src="{url}"></a></figure>'
 out+='</article><p>'+note+'</p></section>'
for i,r in enumerate(refs):
 a=r['app'];id=r['id']
 panel(f'{i+1:02}  /  '+r['category'],f"XYZ {a['position']} m &nbsp; • &nbsp; VFOV {a['fov']:.2f}° &nbsp; • &nbsp; SOURCE ROLL {r['roll_deg']}°",[
 ('01  CAMPUS FRAME','../../experiments/nextgen/work/mv_dense/images/'+r['frame']),
 ('02  DAYLIGHT','shared/'+id+'-production.png'),
 ('03  INDIRECT BAKE','shared/'+id+'-production-baked.png')],notes[i])
out+='<h3 id=details>Pedestrian details</h3>'
for name in ['grass','quad-5','tree-sun-front','tree-backlit','stairs','passage-0','cafe','stair-entry','stair-return']:
 edge=name.startswith('stair-')
 panel(name.replace('-',' ').title(),'2560 × 1440 &nbsp; • &nbsp; 68° &nbsp; • &nbsp; BALANCED', [('19B  OPEN EDGE' if edge else '18B  DAYLIGHT',('diagnostic/' if edge else '../iteration_18b/after/')+name+'.png'),('19B  DAYLIGHT','shared-details/'+name+'.png')])
(root/'published.html').write_text(out+'</html>',encoding='utf8')
