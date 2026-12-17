"""Paired screen measurements at fixed regions. They are not reflectance estimates."""
from pathlib import Path
import numpy as np,cv2,json
root=Path(__file__).resolve().parent
def roi(path,box):
 a=cv2.imread(str(root/path));h,w=a.shape[:2]
 x,y,u,v=box
 return a[int(y*h):int(v*h),int(x*w):int(u*w),::-1].astype('f')
def describe(a):
 l=a@np.array([.2126,.7152,.0722]);return {'meanRGB':a.mean((0,1)).round(1).tolist(),'meanLuma':round(float(l.mean()),1),'p10_p90':np.percentile(l,[10,90]).round(1).tolist()}
out={}
def compare(key,box,paths):
 frames=[roi(path,box) for path in paths]
 out[key]={'region':box,'views':{path:describe(a) for path,a in zip(paths,frames)}}
 if all(a.shape==frames[0].shape for a in frames):
  out[key]['meanAbsoluteDeltaFromFirst']=[round(float(abs(a-frames[0]).mean()),3) for a in frames[1:]]
for key,rect in [('grass',(.26,.36,.72,.8)),('tree-backlit',(.34,.24,.66,.72)),('tree-sun-front',(.33,.27,.67,.7)),('quad-5',(.22,.68,.52,.89))]:
 compare(key,rect,[f'{k}/{key}.png' for k in ['../iteration_18b/after','shared-details']])
compare('heldLeaves',(.34,.24,.66,.72),['ab/'+k+'.png' for k in ['tree-backlit','no-normal-map','no-transmission']])
compare('heldPassage',(.1,.14,.92,.83),['ab/'+k+'.png' for k in ['passage-0','narrow-pcf','glass-06','local-probe']])
for i,box in [(0,(.29,.86,.58,.96)),(3,(.70,.82,.87,.89)),(5,(.35,.80,.61,.94)),(7,(.63,.29,.85,.62))]:
 r=json.loads((root/'../../experiments/nextgen/work/v19/refs/refs19.json').read_text())[i]
 compare(r['id'],box,['../../experiments/nextgen/work/mv_dense/images/'+r['frame']]+['shared/'+r['id']+'-'+mode+'.png' for mode in ['production','production-baked']])
(root/'published-stats.json').write_text(json.dumps(out,indent=1))
for key,d in out.items(): print(key, [tuple(round(x) for x in v['meanRGB']) for v in d['views'].values()],d.get('meanAbsoluteDeltaFromFirst'))
