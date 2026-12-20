"""23A QA: vessel lineup renders (lod0 and lod2) with the QA renderer."""
import json, math, sys
from common_ng import NG
from atlas_refined import render as R
import numpy as np
names = ["ferry_bosphorus","ferry_catamaran","motor_passenger","tug","fishing_purse","yacht_motor","yacht_sail","cargo_general","cargo_container","cargo_bulk","tanker_product"]
L = {"ferry_bosphorus":68,"ferry_catamaran":35,"motor_passenger":22,"tug":30,"fishing_purse":24,"yacht_motor":24,"yacht_sail":14,"cargo_general":95,"cargo_container":150,"cargo_bulk":180,"tanker_product":183}
def q(yaw, pitch):
    cy, sy, cp, sp = math.cos(yaw/2), math.sin(yaw/2), math.cos(pitch/2), math.sin(pitch/2)
    return [cy*sp, sy*cp, -sy*sp, cy*cp]  # yaw about Y then pitch about X (YXZ)
def run(lod, tag, small):
    sel = [n for n in names if (L[n] < 70) == small]
    ex = []; x = 0
    for n in sel:
        ex.append({"url": f"/data/bosphorus/v23/maritime/{n}_lod{lod}.glb", "position": [x + L[n]/2, 0, 0]}); x += L[n] + (8 if small else 20)
    span = x; cx = span/2; d = span*0.62
    cams = [{"name": f"side", "position": [cx, d*0.35, d], "quaternion": q(0, -0.33), "fx": 900, "fy": 900, "cx": 640, "cy": 360},
            {"name": f"bowq", "position": [cx + d*0.7, d*0.25, d*0.7], "quaternion": q(math.pi/4, -0.25), "fx": 900, "fy": 900, "cx": 640, "cy": 360}]
    s = {"background": 0x9fc3e6, "extraMeshes": ex, "lighting": "bounverse"}
    R.render(s, cams, NG / "eval23" / tag, settle=6)
for lod in (0, 2):
    run(lod, f"ships_small_lod{lod}", True); run(lod, f"ships_large_lod{lod}", False)
