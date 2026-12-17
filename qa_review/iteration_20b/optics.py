"""Measure lit edges as a framing check. Images are read only."""
from pathlib import Path
import json,cv2,numpy as np
q=Path(__file__).resolve().parent
r={}
for name,file in [('owner',q/'../../data/references/anderson20/owner_night_lower_approach.jpg'),('legacy',q/'legacy/evening.png'),('20A',q/'finish/evening.png')]:
 rgb=cv2.imread(str(file))[:,:,::-1].astype(float)
 h,w=rgb.shape[:2]
 mask=(rgb[:,:,0]>95)&(rgb[:,:,0]>rgb[:,:,2]*1.5)
 xx=np.where(mask[int(h*.26)])[0]
 r[name]={'width':w,'height':h,'at26pct':[float(xx[0]/w),float(xx[-1]/w)],'spanPct':round(float(100*(xx[-1]-xx[0])/w),2),
 'firstLitPctAt27_50_71':[round(float(100*np.where(mask[:int(.4*h),int(u*w)])[0][0]/h),2) for u in [.27,.5,.71]]}
print(r)
(q/'optics.json').write_text(json.dumps(r,indent=2))

