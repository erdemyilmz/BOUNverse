"""Step 19A matched QA renders at the registered reference cameras (headless three.js, production-daylight-v1).
The library is placed exactly as Codex's production-library.ts does (same ids, seeds, heights), so the QA scene matches the app;
on top: the v19 lawn material, v19 trees and other v19 assets as they become available.
  python render19.py <tag> [opts...]    opts: lawn  v19trees  v19ground  nobake  grass"""
import json, sys
from functools import lru_cache
import numpy as np, trimesh
from common_ng import NG, CAMPUS
from atlas_refined import render as R
import render18 as R18
from terr19 import ty

EV = NG / "eval19"; PUB = CAMPUS / "production"
W19 = NG / "work/v19"


def seed(s):
    h = 2166136261
    for ch in s:
        h = ((h ^ ord(ch)) * 16777619) & 0xffffffff
    return h


def appearance(t, i):
    if "umbrella" in t: return "umbrella"
    if any(k in t for k in ("pine", "conifer", "needle")): return "conifer"
    if "broadleaf" in t or "shrub" in t: return "broadleaf"
    n = seed(i) % 10; return "broadleaf" if n < 7 else "umbrella" if n < 9 else "conifer"


def placements(ids, mapping=None):
    """port of ProductionLibrary.initialize (vegetation + evidence trees/shrubs). mapping: optional overrides
    {"cedar": [...ids]} used for proposed v19 contract changes."""
    mapping = mapping or {}
    c = json.load(open(CAMPUS / "campus.json", encoding="utf-8")); out = []
    has = lambda a: a in ids
    def add(i, a, x, z, yaw, h): out.append((a, x, z, yaw, h))
    for p in c["vegetation"]:
        x, _, z = p["position"]
        if x < 20 or x > 260 or z < 0 or z > 180: continue
        s = seed(p["id"]); st = appearance(p["type"], p["id"]); yaw = s % 6283 / 1000
        if p["type"] == "shrub":
            add(p["id"], "veg_shrub_low" if has("veg_shrub_low") else "shrub_02", x, z, yaw, 1.1)
        elif "cedar" in p["type"] and mapping.get("cedar"):
            L = [a for a in mapping["cedar"] if has(a)]; h = 16 * (.9 + (s % 21) / 100); add(p["id"], L[s % len(L)], x, z, yaw, h)
        elif st == "conifer" and has("cypress_procedural"):
            L = [a for a in ("cypress_procedural", "cypress_b", "cypress_c") if has(a)]; h = 10 * (.9 + (s % 21) / 100); add(p["id"], L[s % len(L)], x, z, yaw, h)
        elif st == "umbrella" and has("stonepine_a"):
            L = [a for a in ("stonepine_a", "stonepine_b", "stonepine_c", "stonepine_young") if has(a)]; h = 10 * (.9 + (s % 21) / 100); add(p["id"], L[s % len(L)], x, z, yaw, h)
        elif st == "broadleaf":
            small = "small" in p["type"] or "birch" in p["type"]; h = (5.5 if small else 9) * (.9 + (s % 21) / 100)
            a = ("broadleaf_young" if small else ["plane_a", "plane_b", "plane_old", "broadleaf_a", "broadleaf_b"][s % 5]) if has("broadleaf_a") else "tree_small_02"
            add(p["id"], a, x, z, yaw, h)
    items = json.load(open(NG.parent.parent / "frontend/public/environment/production/placements.json", encoding="utf-8"))["items"]
    for it in items:
        x, z = it["xz"]; s = seed(it["id"])
        yaw = float(np.arctan2(it["face"][0] - x, it["face"][1] - z)) if it.get("face") else 0.0
        if it["kind"] == "cypress": add(it["id"], "cypress_procedural", x, z, yaw, 8)
        if it["kind"] == "weeping_tree": add(it["id"], mapping.get("weeping", "island_tree_02_mature"), x, z, s % 6283 / 1000, 3.5 if it.get("small") else 6.5)
        if it["kind"] == "shrub_ball": add(it["id"], mapping.get("shrub_ball", "shrub_02"), x, z, yaw, 1.0)
    return out


@lru_cache(None)
def native_h(path):
    m = trimesh.load(str(path), force="scene"); return float(m.bounds[1][1] - m.bounds[0][1])


def library(s, man, override=None, mapping=None, lod=0):
    """override: {id: (served url, local path)} for v19 replacements."""
    lib = {e["id"]: e for e in man["library"]}; override = override or {}
    ids = set(lib) | set(override)
    groups = {}
    for a, x, z, yaw, h in placements(ids, mapping):
        if a in override: url, path = override[a]
        elif a in lib: url, path = "/campus/" + lib[a]["lods"][f"lod{lod}"]["url"], CAMPUS / lib[a]["lods"][f"lod{lod}"]["url"]
        else: continue
        f = h / native_h(path)
        groups.setdefault(url, []).append([x, float(ty(x, z)), z, yaw, f])
    for url, inst in groups.items():
        s["extraMeshes"].append({"url": url, "instances": inst})
    return s


def tree_cams():
    """close views of the v19 trees: weeping trees gm-001 (102.1,58.1) and roundabout (88.5,69), cedars by Hamlin (166-173, 53-59) and (117-120, 92-96)."""
    L = R18.L
    return [L("t_weeping", (112.0, 66.0), (102.1, 58.1), tgt_h=2.5), L("t_weeping2", (96.0, 82.0), (87.0, 72.0), tgt_h=2.5),
            L("t_cedar", (150.0, 70.0), (170.0, 55.0), tgt_h=8.0), L("t_cedar2", (106.0, 112.0), (115.0, 95.0), tgt_h=8.0),
            L("t_mixed", (140.0, 95.0), (115.0, 70.0), tgt_h=5.0)]


def bldg_cams():
    L = R18.L
    return [L("b_theodorus", (88.0, 40.0), (84.0, 2.0), tgt_h=8.0), L("b_theodorus2", (115.0, 25.0), (85.0, 0.0), tgt_h=8.0),
            L("b_hut064", (90.0, 40.0), (80.0, 26.0), tgt_h=2.0), L("b_kiosk", (82.0, 98.0), (73.0, 89.0), tgt_h=2.0)]


def cams(ids=None):
    if ids == ["trees"]:
        return tree_cams()
    if ids == ["bldg"]:
        return bldg_cams()
    refs = json.load(open(W19 / "refs/refs19.json"))
    return [r["qa"] for r in refs if not ids or r["id"] in ids]


NEWB = {"BSC-014": "osm-way-162852683", "BSC-064": "osm-way-746783197", "BSC-066": "osm-way-746788644", "BSC-008": "gis-yapi-108",
        "BSC-022": "osm-way-167449861", "BSC-010": "osm-way-162852688", "BSC-037": "osm-way-162852658"}
LAWN = {"root": "/experiments/nextgen/work/v19/lawn/", "x0": 20.0, "z0": 0.0, "x1": 260.0, "z1": 180.0, "tiles": [2.2, 2.4, 2.6, 2.0, 1.8]}

if __name__ == "__main__":
    tag, opts = sys.argv[1], set(sys.argv[2:])
    man = json.load(open(PUB / "manifest.json", encoding="utf-8"))
    s = R18.base("v18", "off" if "nobake" in opts else "v18")
    # the app masks the pipeline weeping trees / cypresses where the library replaces them (production-world plantMask);
    # QA equivalent: the same plants.glb without those three meshes (hedges, box, privet, juniper kept)
    s["skipAssets"].append("guney-plants")
    s["extraMeshes"].append({"url": "/experiments/nextgen/work/v19/plants_qa.glb", "position": [140.0, -13.892, 65.0]})
    if "lawn" in opts: s["lawn"] = dict(LAWN)
    dbg = [o for o in opts if o.startswith("debug=")]
    if dbg: s["lawn"]["debug"] = dbg[0][6:]
    ov = {}; mp = {}
    if "v19trees" in opts:
        T = json.load(open(W19 / "library/library19.json"))
        for k, v in T["override"].items(): ov[k] = ("/experiments/nextgen/work/v19/library/" + v, W19 / "library" / v)
        mp = T.get("mapping", {})
    library(s, man, ov, mp)
    if "v19bldg" in opts:                    # Step 19A buildings replacing white placeholders (work/v17/<B> after the realism pass)
        for b, rid in NEWB.items():
            meta = json.load(open(NG / f"work/v17/{b}/meta.json"))
            s["extraMeshes"].append({"url": f"/experiments/nextgen/work/v17/{b}/{b}_lod0.glb", "position": meta["position"]})
            s["skipAssets"].append("bldg-" + rid)
    s["extraMeshes"].append({"url": "/campus/production/decals/v18/guney_decals_lod0.glb", "offset": 3})
    if "details" in opts:
        s["extraMeshes"].append({"url": "/experiments/nextgen/work/v19/details/guney_setts_lod0.glb", "offset": 3})
    if "grass" in opts:
        for a, inst in R18.veg_instances(0).items():
            s["extraMeshes"].append({"url": f"/campus/production/library/ground_veg/v18/{a}_lod0.glb", "instances": inst})
    sel = [o for o in opts if o.startswith("ids=")]
    R.render(s, cams(sel[0][4:].split(",") if sel else None), EV / tag, settle=20)
    print("rendered", tag)
