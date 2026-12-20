"""Step 24A QA renders: render23 scene + optional v24 layers (env/v24).
  python render24.py <tag> <cams> distant ships pub v23=... [v24=vegetation,terrain,buildings,props] [evening|night]"""
import json, math, sys, subprocess
import numpy as np
from common_ng import NG
from atlas_refined import render as R
import render20 as R20
sys.argv = sys.argv  # noqa
import render21 as R21
from common21 import W21

ROOT = NG.parent.parent
MAR = ROOT / "frontend/public/campus/production/maritime/v23"


def ships(seed=3):
    r = json.load(open(MAR / "routes.json", encoding="utf-8")); man = json.load(open(MAR / "manifest.json", encoding="utf-8"))
    sea = r["sea_y"]; rng = np.random.default_rng(seed); out = []
    def at(poly, f):
        P = np.array(poly); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; s = f * d[-1]
        k = min(np.searchsorted(d, s), len(P) - 1); k = max(k, 1); a, b = P[k - 1], P[k]
        t = (s - d[k - 1]) / max(d[k] - d[k - 1], 1e-6); p = a + (b - a) * t; v = b - a
        return p, math.atan2(-v[1], v[0])
    def add(vid, p, h, lod=0):
        out.append({"url": f"/campus/production/maritime/v23/{vid}_lod{lod}.glb", "position": [float(p[0]), sea, float(p[1])], "rotationY": h})
    for L in r["transit_lanes"]:
        for f in np.linspace(0.08, 0.92, 9):
            mix = L["vessel_mix"]; vid = rng.choice(list(mix), p=np.array(list(mix.values())) / sum(mix.values()))
            p, h = at(L["polyline"], f + rng.uniform(-0.03, 0.03)); add(vid, p, h)
    for F in r["ferry_lines"][:2]:
        for f in (0.3, 0.65): p, h = at(F["polyline"], f); add(F["vessel"][0], p, h)
    for C in r["crossings"][:3]:
        p, h = at(C["polyline"], 0.5); add("motor_passenger", p, h)
    for A in r["leisure_areas"]:
        for _ in range(3):
            a = rng.uniform(0, 6.28); rr = rng.uniform(0, A["radius_m"]); c = A["centre_xz"]
            add(rng.choice(A["vessels"]), (c[0] + rr * math.cos(a), c[1] + rr * math.sin(a)), rng.uniform(0, 6.28))
    return out


if __name__ == "__main__":
    tag, which, opts = sys.argv[1], sys.argv[2], sys.argv[3:]
    sys.argv = ["render21", tag, which] + [o for o in opts if o in ("distant", "evening", "night") or o.startswith("bldg=")]
    # reuse render21's scene assembly by importing its __main__ logic
    src = open(NG / "scripts/render21.py", encoding="utf-8").read().split('if __name__ == "__main__":')[1]
    src = src.replace("R.render(s, [C[n] for n in (C if which == \"all\" else which.split(\",\"))], EV / tag, settle=20)", "")
    g = dict(R21.__dict__); g["sys"] = sys
    exec(compile("if True:" + src, "render21_main", "exec"), g)
    s, C = g["s"], g["C"]
    if "ships" in opts: s["extraMeshes"] += ships()
    v23 = [o for o in opts if o.startswith("v23")]
    if v23 and "distant" in s:
        parts = set((v23[0].split("=")[1] if "=" in v23[0] else "buildings,bridges").split(","))
        s["distant"]["v23"] = {"root": "/campus/production/distant/v23/" if "pub" in opts else "/data/bosphorus/v23/", **{k: True for k in parts}, "night": any(o in opts for o in ("evening", "night")), "nightScale": 2.5 if "night" in opts else 0.4}
        if "buildings" in parts: s["distant"]["buildings"] = False
        if "canopy" in parts: s["distant"]["vegRoot"] = s["distant"]["v23"]["root"]
        if "water" in parts: s["distant"].update({"waterColor": 0x14303d, "waterRoughness": 0.22})
    if "court" in opts: s["extraMeshes"].append({"url": "/campus/production/garden/v21/court_fence.glb", "position": [0, 0, 0]})   # 21A court fence + hoops
    v24 = [o for o in opts if o.startswith("v24")]
    if v24 and "distant" in s:
        parts = set(v24[0].split("=")[1].split(",")) if "=" in v24[0] else {"vegetation"}
        s["distant"]["v24"] = {"root": "/campus/production/env/v24/", **{k: True for k in parts}}
        if "vegetation" in parts:
            s["distant"]["vegetation"] = False                     # 22A/23A crown spheres replaced by the v24 trees
            if "v23" in s["distant"]: s["distant"]["v23"]["canopyClear"] = {"centre": [150, 80], "radius": 1600}
        if "props" in parts: s["skipAssets"].append("guney-furniture")   # 21A furniture replaced by the v24 props
        for o in opts:
            if o.startswith("lod24="): s["distant"]["v24"]["lodDistance"] = [float(x) for x in o[6:].split(",")]
            if o.startswith("blod="): s["distant"]["v24"]["buildingLodDistance"] = [float(o[5:])]
    C.update(json.load(open(NG / "work/v23/cams23.json"))) if (NG / "work/v23/cams23.json").exists() else None
    C.update(json.load(open(NG / "work/v24/cams24.json"))) if (NG / "work/v24/cams24.json").exists() else None
    R.render(s, [C[n] for n in which.split(",")], NG / "eval24" / tag, settle=20)
    print("rendered", tag)
