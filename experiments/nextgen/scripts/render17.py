"""Step 17A matched screenshots: baked indirect light on vs off (same geometry, same real-time sun), plus neutral.
usage: render17.py bake [tag] | sheet OUT cols names"""
import json
import sys

import cv2
import numpy as np

from common_ng import NG, asset
from atlas_refined import compare as Cm, render as R
import render16 as R16

EV = NG / "eval17"
WB = "/experiments/nextgen/work/bake17"
L = Cm.look
LM_SCALE = 4.0


def cams_p1():
    keep = {"hamlin_closeup_stone", "hamlin_front_8m", "hamlin_lateral_nw", "hamlin_reverse_court", "hamlin_silhouette_high",
            "washburn_front_nw", "washburn_closeup_entrance", "washburn_oblique", "passage_forward", "court_elevated"}
    extra = [L("passage_low_back", (213.0, 92.0), (193.0, 74.0), tgt_h=4.0),
             L("passage_up", (199.0, 77.0), (207.0, 70.0), eye=1.7, tgt_h=10.0)]
    return [c for c in R16.building_cams() if c["name"] in keep] + extra


NEW = {"BSC-053": ["bldg-osm-way-162852672"], "BSC-041": ["bldg-osm-way-162852671", "bldg-osm-way-350966143"], "BSC-048": ["bldg-osm-way-162852660"]}


def cams_new():
    return [L("rect_entrance", (92.0, 84.0), (70.0, 108.0), tgt_h=5.0), L("rect_meydan", (122.0, 88.0), (72.0, 108.0), tgt_h=6.0),
            L("rect_west", (40.0, 120.0), (68.0, 108.0), tgt_h=6.0),
            L("hw_dodge_sw", (138.0, 34.0), (170.0, 16.0), tgt_h=7.0), L("hw_from_washburn", (176.0, 64.0), (182.0, 30.0), tgt_h=8.0),
            L("hw_east", (215.0, 40.0), (188.0, 32.0), tgt_h=8.0), L("infirmary_up", (198.0, 24.0), (205.0, 5.0), tgt_h=4.0),
            L("meydan_high", (118.0, 72.0), (168.0, 30.0), eye=22.0, tgt_h=6.0)]


def new_meshes(src="campus"):
    out, skip = [], []
    for b, rep in NEW.items():
        meta = json.load(open(NG.parent.parent / f"data/architecture/{b}/metadata.json"))
        url = f"/campus/models/architecture/{b}.glb" if src == "campus" else f"/experiments/nextgen/work/v17/{b}/{b}_lod0.glb"
        out.append({"url": url, "position": meta["position"]}); skip += rep
    return out, skip


def spec(mode, light, baked=("BSC-021", "BSC-018", "ground"), env=0.0, lod=0, vdir=None, new=None):
    ids = ["BSC-021", "BSC-018", "BSC-057", "BSC-050"] + ([b for b in NEW] if new == "v17" else [])
    s = {"background": 0x9fc3e6, "meshes": True, "lighting": light, "skipAssets": list(Cm.skip_assets()) + [f"arch-{b}" for b in ids]}
    g = json.load(open(NG / "work/prod/ground/meta.json")); s["skipAssets"] += g["stairs"]
    s["extraMeshes"] = []
    for b in ids + ["ground"]:
        stem = f"guney_ground_lod{lod}" if b == "ground" else f"{b}_lod{lod}"
        if b in baked:
            url = f"{vdir or WB}/{stem}_lm.glb" if vdir is None else f"{vdir}/{stem}_lm.glb"
            e = {"url": url}
            if mode == "on":
                e["lightmap"] = {"url": f"{WB}/{stem}_lightmap.jpg", "intensity": LM_SCALE, "aoUrl": f"{WB}/{stem}_ao.jpg", "aoIntensity": 1.0, "patch": True, "skyRatio": .6}
        else:
            e = {"url": f"/experiments/nextgen/work/v17/{'ground' if b == 'ground' else b}/{stem}.glb"}
        if b == "ground":
            e["offset"] = 1
        else:
            e["position"] = __import__("realism17").bpos(b)
        s["extraMeshes"].append(e)
    if new == "campus":
        m, sk = new_meshes(new); s["extraMeshes"] += m; s["skipAssets"] += sk
    elif new:
        s["skipAssets"] += [x for v in NEW.values() for x in v]
    return s


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "bake":
        tag = sys.argv[2] if len(sys.argv) > 2 else "p1"
        cams = cams_p1()
        modes = sys.argv[3].split(",") if len(sys.argv) > 3 else ["off:bounverse", "on:bounverse", "on:neutral", "off:neutral"]
        for mode, light in (m.split(":") for m in modes):
            env = 0
            R.render(spec(mode, light, env=env), cams, EV / f"{tag}_{mode}_{light}", settle=20)
            print("rendered", mode, light, flush=True)
    elif what == "new":
        tag = sys.argv[2]; src = sys.argv[3] if len(sys.argv) > 3 else "campus"
        R.render(spec("off", "bounverse", baked=(), new=src), cams_new(), EV / f"{tag}_off_bounverse", settle=20)
        if src != "campus":
            R.render(spec("on", "bounverse", new=src), cams_new(), EV / f"{tag}_on_bounverse", settle=20)
        print("rendered", tag)
    elif what == "trees":
        tag = sys.argv[2]; lod = int(sys.argv[3]) if len(sys.argv) > 3 else 0
        TP = [("stonepine_a", 112.0, 62.0), ("stonepine_b", 128.0, 48.0), ("stonepine_c", 100.0, 44.0), ("plane_a", 86.0, 70.0), ("plane_b", 140.0, 72.0)]
        s = spec("off", "bounverse", baked=())
        for aid, x, z in TP:
            cat = "tree_stonepine" if aid.startswith("stone") else "tree_plane"
            s["extraMeshes"].append({"url": f"/experiments/nextgen/work/library/{cat}/{aid}_lod{lod}.glb", "position": [x, float(Cm.terrain_y(x, z)), z]})
        cams = [L("trees_wide", (114.0, 100.0), (114.0, 55.0), tgt_h=6.0), L("pine_under", (110.0, 66.0), (113.0, 61.0), eye=1.7, tgt_h=9.0),
                L("pine_side", (126.0, 72.0), (122.0, 50.0), tgt_h=7.0), L("trees_far", (120.0, 140.0), (114.0, 55.0), eye=8.0, tgt_h=6.0),
                L("trees_high", (70.0, 110.0), (115.0, 55.0), eye=26.0, tgt_h=4.0)]
        R.render(s, cams, EV / f"{tag}_lod{lod}", settle=20)
        print("rendered", tag)
    elif what == "final":
        # the published files, lit the way the app's contract applies them (lightmap replaces all diffuse sky light,
        # sun + IBL specular kept, no extra AO) vs. the same files without the lightmap
        tag = sys.argv[2]; modes = sys.argv[3].split(",") if len(sys.argv) > 3 else ["off:bounverse", "on:bounverse", "off:neutral", "on:neutral"]
        man = json.load(open(NG.parent.parent / "frontend/public/campus/production/manifest.json", encoding="utf-8"))
        lmc = json.load(open(NG.parent.parent / "frontend/public/campus/production/lightmaps/v17/lightmaps.json"))
        TP = [("stonepine_a", 112.0, 62.0), ("stonepine_b", 128.0, 48.0), ("stonepine_c", 100.0, 44.0), ("plane_a", 86.0, 70.0), ("plane_b", 140.0, 72.0),
              ("stonepine_b", 150.0, 92.0), ("stonepine_a", 96.0, 132.0), ("plane_b", 214.0, 30.0)]
        cams = cams_p1() + cams_new() + [L("trees_wide", (114.0, 100.0), (114.0, 55.0), tgt_h=6.0), L("pine_under", (110.0, 66.0), (113.0, 61.0), eye=1.7, tgt_h=9.0)]
        for mode, light in (m.split(":") for m in modes):
            s = {"background": 0x9fc3e6, "meshes": True, "lighting": light, "skipAssets": list(Cm.skip_assets()) + [b["assetId"] for b in man["buildings"]]
                 + [x for b in man["buildings"] for x in b.get("alsoReplaces", [])] + man["ground"]["replaces_stair_assets"], "extraMeshes": []}
            for e in man["buildings"] + [man["ground"]]:
                url = "/campus/" + e["lods"]["lod0"]["url"]
                x = {"url": url}
                if e is man["ground"]:
                    x["offset"] = 1
                else:
                    x["position"] = e["position"]
                if mode == "on":
                    hit = [c for c in lmc["entries"] if c["assetId"] == e["assetId"] and c["lod"] == "lod0"]
                    x["lightmap"] = {"url": "/campus/" + hit[0]["url"], "intensity": 1.0, "patch": True, "skyRatio": 0.0, "zeroIrradiance": True, "includesAO": True}
                s["extraMeshes"].append(x)
            for aid, xx, zz in TP:
                cat = "tree_stonepine" if aid.startswith("stone") else "tree_plane"
                s["extraMeshes"].append({"url": f"/campus/production/library/{cat}/{aid}_lod0.glb", "position": [xx, float(Cm.terrain_y(xx, zz)), zz]})
            R.render(s, cams, EV / f"{tag}_{mode}_{light}", settle=20)
            print("rendered", mode, light, flush=True)
    elif what == "sheet":
        R16.EV = EV
        out, cols, names = sys.argv[2], sys.argv[3].split(","), sys.argv[4].split(",")
        rows = []
        for n in names:
            r = []
            for c in cols:
                im = cv2.imread(str(EV / c / f"{n}.png"))
                im = np.full((720, 1280, 3), 40, np.uint8) if im is None else im
                im = cv2.resize(im, (560, 315), interpolation=cv2.INTER_AREA)
                cv2.rectangle(im, (0, 0), (560, 20), (0, 0, 0), -1)
                cv2.putText(im, f"{c}  {n}", (5, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
                r.append(im)
            rows.append(np.hstack(r))
        cv2.imwrite(str(EV / out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 86])
