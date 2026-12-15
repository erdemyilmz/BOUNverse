import numpy as np, cv2, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from common import read_json, DATA_DIR
from atlas_refined import render as R, geometry as g
from atlas_refined.select import OUT
sel=read_json(OUT/"selection.json")
names=[sel["train"][i] for i in (5,40,75,110,135)]+sel["validation"][1:12:5]
url=R.stage_splat(read_json(DATA_DIR/"atlas_refined/ops/splats_draft32_observed/outputs.json")["draft"],"draft32.spz")
out=OUT/"renders/draft32"
R.render({"background":0x000000,"splats":[{"url":url,"transform":{"position":g.OFFSET.tolist()}}]},[R.cam_local(n) for n in names],out)
tiles=[]
for n in names:
    a=cv2.imread(str(out/n.replace(".jpg",".png"))); b=cv2.imread(str(OUT/"frames"/n.replace(".jpg",".png")))
    print(n, {k:round(v,3) for k,v in R.metrics(a,b).items()})
    tiles.append(np.hstack([cv2.resize(b,(480,270)),cv2.resize(a,(480,270))]))
cv2.imwrite(str(OUT/"renders/draft32_sheet.jpg"),np.vstack(tiles))
