"""Step 21A QA renders (20A scene = current production state) at the 21A cameras (work/v21/cams21.json).
  python render21.py <tag> <cam list|all> [opts]
  opts: land=<landscape json path>   apply a landscape contract (hide listed placements, add its placements and meshes)
        night                         experimental night lighting (20A)"""
import json, sys
import numpy as np
from common_ng import NG
from atlas_refined import render as R
import render20 as R20, render19 as R19
sys.path.insert(0, str(NG / "scripts/l21"))
from common21 import sy, W21, CAMPUS

EV = NG / "eval21"


def apply_land(s, path):
    L = json.load(open(path, encoding="utf-8")); hide = set(L.get("hides", []))
    # hidden placements: drop instances whose (x, z) match a hidden id's position
    pos = {}
    c = json.load(open(CAMPUS / "campus.json", encoding="utf-8"))
    for v in c["vegetation"]: pos[v["id"]] = (v["position"][0], v["position"][2])
    segs = []
    for it in json.load(open(NG.parent.parent / "frontend/public/environment/production/placements.json", encoding="utf-8"))["items"]:
        pos[it["id"]] = tuple(it["xz"])
        if it.get("to") and it["id"] in hide: segs.append((np.array(it["xz"], float), np.array(it["to"], float)))
    hx = [pos[h] for h in hide if h in pos]
    def on_seg(x, z):
        for a, b in segs:
            d = b - a; t = np.clip((np.array([x, z]) - a) @ d / (d @ d), 0, 1)
            if np.linalg.norm(a + d * t - [x, z]) < .8: return True
        return False
    for m in s["extraMeshes"]:
        if m.get("instances") and hx:
            m["instances"] = [t for t in m["instances"] if min(abs(t[0] - a) + abs(t[2] - b) for a, b in hx) > .05 and not on_seg(t[0], t[2])]
    lib = {e["id"]: e for e in json.load(open(R20.PUB / "manifest.json", encoding="utf-8"))["library"]}
    extra = {k: v for k, v in L.get("assets", {}).items()}
    groups = {}
    for g in L.get("groundcover", []):
        L["placements"].append({"asset": g["asset"], "xz": g["xz"], "yaw": g.get("yaw", 0), "height_m": lib[g["asset"]]["height_m"] * g.get("scale", 1.0)})
    for p in L["placements"]:
        a = p["asset"]
        if a in extra: url, path = extra[a]["qa_url"], NG.parent.parent / extra[a]["qa_url"].lstrip("/")
        else: url, path = "/campus/" + lib[a]["lods"]["lod0"]["url"], R20.CAMPUS / lib[a]["lods"]["lod0"]["url"]
        x, z = p["xz"]; f = p["height_m"] / R19.native_h(path)
        groups.setdefault(url, []).append([x, float(sy(x, z)) + p.get("dy", 0.0), z, p.get("yaw", 0.0), f])
    for url, inst in groups.items(): s["extraMeshes"].append({"url": url, "instances": inst})
    for m in L.get("meshes", []): s["extraMeshes"].append({"url": m["qa_url"], "position": m.get("position", [0, 0, 0])})
    for a in L.get("qa_skip_assets", []): s["skipAssets"].append(a)
    for m in s["extraMeshes"]:
        if m.get("url") in L.get("qa_replace", {}): m["url"] = L["qa_replace"][m["url"]]
    for m in L.get("qa_meshes", []): s["extraMeshes"].append({"url": m["url"], "position": m.get("position", [0, 0, 0])})
    return s


if __name__ == "__main__":
    tag, which, opts = sys.argv[1], sys.argv[2], sys.argv[3:]
    s, man = R20.setup19()
    # Step 22A fix: setup19 binds the 18A lightmap contract (render18.base bake="v18"); rebinding every building to the
    # live contract named in the manifest, so rebuilt models (Anderson v20, Washburn v20, Theodorus v21) get their own bakes.
    live = {}
    for e in json.load(open(R20.PUB / man["lightmaps"].replace("production/", ""), encoding="utf-8"))["entries"]:
        live.setdefault((e["assetId"], e["lod"]), "/campus/" + e["url"])
    for b in man["buildings"]:
        for m in s["extraMeshes"]:
            if m.get("url", "").endswith(b["lods"]["lod0"]["url"]) and (b["assetId"], "lod0") in live and "lightmap" in m:
                m["lightmap"] = dict(m["lightmap"], url=live[(b["assetId"], "lod0")])
    for o in opts:
        if o.startswith("land="): apply_land(s, o[5:])
        if o.startswith("bldg="):          # bldg=BSC-014:<url>[|<lightmap url>]
            rid, url = o[5:].split(":", 1); url, _, lmurl = url.partition("|")
            b = next(b for b in man["buildings"] if b["assetId"].endswith(rid) or b.get("registryId") == rid)
            for m in s["extraMeshes"]:
                if m.get("url", "").endswith(b["lods"]["lod0"]["url"]):
                    m["url"] = url
                    if lmurl: m["lightmap"] = dict(m.get("lightmap") or {"intensity": 1.0, "patch": True, "skyRatio": 0.0, "zeroIrradiance": True, "includesAO": True}, url=lmurl)
                    elif "lightmap" in m: m.pop("lightmap")
        if o == "ground=v21":              # 21A paving on the 20B support + its 21A bake
            for m in s["extraMeshes"]:
                if m.get("url", "").endswith(man["ground"]["lods"]["lod0"]["url"]):
                    m["url"] = "/experiments/nextgen/work/bake21/guney_ground_lod0_lm.glb"
                    m["lightmap"] = dict(m.get("lightmap") or {"intensity": 1.0, "patch": True, "skyRatio": 0.0, "zeroIrradiance": True, "includesAO": True}, url="/experiments/nextgen/work/bake21/guney_ground_lod0_lightmap.hdr")
    for o in opts:
        if o.startswith("distant"):                  # Step 22A: distant Bosphorus environment (distant or distant=<root>)
            _, _, root = o.partition("=")
            s["distant"] = {"root": root or "/data/bosphorus/", "centre": [150, 80], "far": 30000}
            s["query"] = "logz"
    if "evening" in opts:
        s["evening"] = {}
        if "distant" in s:
            s["distant"].update({"hazeColor": 0xd6b79a, "hazeDensity": 1.9e-4})
    if "night" in opts:
        s["night"] = R20.night_lights()
        for m in s["extraMeshes"]:
            if "lightmap" in m: m["lightmap"] = dict(m["lightmap"], intensity=m["lightmap"]["intensity"] * 0.02)
    C = json.load(open(W21 / "cams21.json"))
    C.update({r["id"]: dict(r["qa"], name=r["id"]) for r in json.load(open(NG / "work/v19/refs/refs19.json"))})
    R.render(s, [C[n] for n in (C if which == "all" else which.split(","))], EV / tag, settle=20)
    print("rendered", tag)
