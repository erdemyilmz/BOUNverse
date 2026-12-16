"""Step 18A QA renders (headless three.js page frontend/public/campus/atlas_pilot/render.html), lighting = the app's
production-daylight-v1 reproduced (Neutral, sun-suppressed IBL 1.15, hemisphere 0.8, sun fff3df 2.8).
  python render18.py trees <tag> <lod> [v17|v18]      tree comparison
  python render18.py scene <tag> <ground: v17|v18> <bake: off|v17|v18> [cams] [extras.json]"""
import json
import sys

from common_ng import NG
from atlas_refined import compare as Cm, render as R
import render17 as R17

EV = NG / "eval18"; EV.mkdir(exist_ok=True)
L = Cm.look
PUB = NG.parent.parent / "frontend/public/campus/production"
TP17 = [("tree_stonepine/stonepine_a", 112.0, 62.0), ("tree_stonepine/stonepine_b", 128.0, 48.0), ("tree_stonepine/stonepine_c", 100.0, 44.0),
        ("tree_plane/plane_a", 86.0, 70.0), ("tree_plane/plane_b", 140.0, 72.0)]
TP18 = [("tree_stonepine/stonepine18_a", 112.0, 62.0), ("tree_stonepine/stonepine18_b", 128.0, 48.0), ("tree_stonepine/stonepine18_c", 100.0, 44.0),
        ("tree_plane/plane18_a", 86.0, 70.0), ("tree_plane/plane18_b", 140.0, 72.0), ("tree_cypress/cypress18_a", 152.0, 84.0),
        ("tree_cypress/cypress18_b", 155.0, 87.0), ("tree_broadleaf/broadleaf18_a", 74.0, 52.0), ("tree_stonepine/stonepine18_young", 120.0, 76.0)]


def tree_cams():
    return [L("trees_wide", (114.0, 100.0), (114.0, 55.0), tgt_h=6.0), L("pine_under", (110.0, 66.0), (113.0, 61.0), eye=1.7, tgt_h=9.0),
            L("pine_side", (126.0, 72.0), (122.0, 50.0), tgt_h=7.0), L("trees_far", (120.0, 140.0), (114.0, 55.0), eye=8.0, tgt_h=6.0),
            L("trees_high", (70.0, 110.0), (115.0, 55.0), eye=26.0, tgt_h=4.0), L("plane_close", (92.0, 76.0), (86.0, 70.0), eye=1.7, tgt_h=5.0),
            L("cypress_close", (146.0, 92.0), (153.0, 85.0), eye=1.7, tgt_h=6.0)]


def base(ground="v17", bake="off", light="production"):
    """ground/bake v17 = the published 17A state (manifest.v17.json); v18 = the published 18A ground and lightmaps."""
    m17 = PUB / "manifest.v17.json"
    man = json.load(open(m17 if (ground == "v17" and m17.exists()) else PUB / "manifest.json", encoding="utf-8"))
    s = {"background": 0x9fc3e6, "meshes": True, "lighting": light, "extraMeshes": [],
         "skipAssets": list(Cm.skip_assets()) + [b["assetId"] for b in man["buildings"]] + [x for b in man["buildings"] for x in b.get("alsoReplaces", [])]
         + man["ground"]["replaces_stair_assets"]}
    lm = {}
    if bake in ("v17", "v18"):
        for e in json.load(open(PUB / f"lightmaps/{bake}/lightmaps.json"))["entries"]:
            lm.setdefault((e["assetId"], e["lod"]), "/campus/" + e["url"])
    for b in man["buildings"]:
        x = {"url": "/campus/" + b["lods"]["lod0"]["url"], "position": b["position"]}
        if (b["assetId"], "lod0") in lm:
            x["lightmap"] = {"url": lm[(b["assetId"], "lod0")], "intensity": 1.0, "patch": True, "skyRatio": 0.0, "zeroIrradiance": True, "includesAO": True}
        s["extraMeshes"].append(x)
    g = {"url": "/campus/" + man["ground"]["lods"]["lod0"]["url"], "offset": 1}
    if (man["ground"]["assetId"], "lod0") in lm and bake == ground:
        g["lightmap"] = {"url": lm[(man["ground"]["assetId"], "lod0")], "intensity": 1.0, "patch": True, "skyRatio": 0.0, "zeroIrradiance": True, "includesAO": True}
    s["extraMeshes"].append(g)
    return s


def trees(s, which, lod, terrain=None):
    lst = TP17 if which == "v17" else TP18
    root = "/campus/production/library" if which == "v17" else "/experiments/nextgen/work/v18/library"
    suf = ""
    if which == "shared":                      # compressed runtime variant: meshopt + KTX2 + shared textures
        root, suf = "/experiments/nextgen/work/v18/compressed/trees", "_shared"
    for f, x, z in lst:
        y = float(Cm.terrain_y(x, z)) if terrain is None else terrain(x, z)
        s["extraMeshes"].append({"url": f"{root}/{f}_lod{lod}{suf}.glb", "position": [x, y, z]})
    return s


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "trees":
        tag, lod, which = sys.argv[2], int(sys.argv[3]), sys.argv[4] if len(sys.argv) > 4 else "v18"
        R.render(trees(base("v17", "off"), which, lod), tree_cams(), EV / f"{tag}_{which}_lod{lod}", settle=20)
        print("rendered", tag)
    elif what == "sheet":
        import cv2, numpy as np
        out, cols, names = sys.argv[2], sys.argv[3].split(","), sys.argv[4].split(",")
        rows = []
        for n in names:
            r = []
            for c in cols:
                im = cv2.imread(str(EV / c / f"{n}.png"))
                im = np.full((720, 1280, 3), 40, np.uint8) if im is None else im
                im = cv2.resize(im, (640, 360), interpolation=cv2.INTER_AREA)
                cv2.rectangle(im, (0, 0), (640, 20), (0, 0, 0), -1)
                cv2.putText(im, f"{c}  {n}", (5, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
                r.append(im)
            rows.append(np.hstack(r))
        cv2.imwrite(str(EV / out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 86])


def veg_instances(lod=0, seed=7):
    """QA scatter on the test lawn grid (support query): irregular density, edges, litter under the trees."""
    import numpy as np
    q = json.load(open(NG / "work/v18/veg_q_out.json")); P = np.array(json.load(open(NG / "work/v18/veg_q.json"))["points"]).reshape(-1, 2)
    import decals18 as D
    cov = np.array([c is None for c in q["coverage"]]) & D.lawn_sampler()(P[:, 0], P[:, 1]); H = np.array(q["heights"], float)
    nx = len(np.arange(96, 140, .5)); g = cov.reshape(-1, nx)
    from scipy import ndimage
    dist = ndimage.distance_transform_edt(g) * .5
    rng = np.random.default_rng(seed)
    noise = ndimage.gaussian_filter(rng.random(g.shape), 6); noise = (noise - noise.min()) / np.ptp(noise)
    noise2 = ndimage.gaussian_filter(rng.random(g.shape), 3); noise2 = (noise2 - noise2.min()) / np.ptp(noise2)
    out = {}
    pines = [(x, z) for f, x, z in TP18 if "stonepine" in f]; planes = [(x, z) for f, x, z in TP18 if "plane" in f]
    def add(a, x, z, y, s=1.0):
        out.setdefault(a, []).append([x, y, z, float(rng.uniform(0, 6.283)), s])
    for i, (x, z) in enumerate(P):
        if not cov[i] or dist.ravel()[i] < .35:
            continue
        j = np.unravel_index(i, g.shape); n1, n2 = noise[j], noise2[j]; y = H[i] + .015
        x += rng.uniform(-.25, .25); z += rng.uniform(-.25, .25)
        dp = min(np.hypot(x - a, z - b) for a, b in pines); dl = min(np.hypot(x - a, z - b) for a, b in planes)
        shade = dp < 5.5 or dl < 6.5
        if rng.random() < (.45 if shade else .9) * (.6 + .5 * n2):
            add("lawn_short", x, z, y, rng.uniform(.8, 1.25))
        if dist.ravel()[i] < 1.1 and rng.random() < .3:
            add("grass_long", x, z, y, rng.uniform(.7, 1.1))
        if n1 > .72 and rng.random() < .35:
            add("clover", x, z, y, rng.uniform(.8, 1.2))
        if n1 < .12 and rng.random() < .1:
            add("grass_dry", x, z, y, rng.uniform(.7, 1.0))
        if rng.random() < .012:
            add("weed_dandelion" if rng.random() < .6 else "weed_lanceolate", x, z, y + .005, rng.uniform(.8, 1.2))
        if dp < 6.0 and rng.random() < .55 * (1 - dp / 6.5):
            add("litter_needles", x, z, y + .003, rng.uniform(.8, 1.3))
        if dl < 7.0 and rng.random() < .3 * (1 - dl / 7.5):
            add("litter_plane", x, z, y + .003, rng.uniform(.8, 1.2))
    return out


def veg_cams():
    return [L("veg_low", (118.0, 72.0), (113.0, 62.0), eye=.8, tgt_h=.3), L("veg_ped", (120.0, 76.0), (113.0, 62.0), eye=1.7, tgt_h=.8),
            L("veg_under_pine", (110.0, 66.0), (114.0, 58.0), eye=1.7, tgt_h=.2), L("veg_medium", (126.0, 84.0), (112.0, 58.0), eye=4.0, tgt_h=1.0),
            L("pine_side", (126.0, 72.0), (122.0, 50.0), tgt_h=7.0), L("plane_close", (92.0, 76.0), (86.0, 70.0), eye=1.7, tgt_h=5.0)]


if __name__ == "__main__" and sys.argv[1] == "veg":
    tag, lod = sys.argv[2], int(sys.argv[3])
    s = trees(base("v17", "off"), "v18", lod)
    if len(sys.argv) <= 4 or sys.argv[4] != "nograss":
        for a, inst in veg_instances(lod).items():
            s["extraMeshes"].append({"url": f"/experiments/nextgen/work/v18/library/ground_veg/{a}_lod{lod}.glb", "instances": inst})
            print(a, len(inst))
    R.render(s, veg_cams(), EV / f"{tag}_lod{lod}", settle=20)
    print("rendered", tag)


def full_cams():
    keep = {"hamlin_front_8m", "washburn_closeup_entrance", "passage_forward", "court_elevated", "passage_up"}
    return veg_cams()[:4] + [c for c in R17.cams_p1() if c["name"] in keep] + [c for c in R17.cams_new() if c["name"] in ("rect_entrance", "meydan_high")]


if __name__ == "__main__" and sys.argv[1] == "full":
    # tag, variant: v17 (published 17A world + 17A trees) | v18 (v18 ground + decals + v18 trees + grass)
    tag, var = sys.argv[2], sys.argv[3]; bake = sys.argv[4] if len(sys.argv) > 4 else "off"
    if var == "v17":
        s = trees(base("v17", bake), "v17", 0)
    elif var == "v18c":                       # published compressed runtime variants
        C = "/campus/production/compressed/v18"
        s = trees(base("v18", bake), "shared", 0)
        s["extraMeshes"].append({"url": f"{C}/decals/guney_decals_lod0.glb", "offset": 3})
        for a, inst in veg_instances(0).items():
            s["extraMeshes"].append({"url": f"{C}/library/ground_veg/{a}_lod0.glb", "instances": inst})
    else:
        s = trees(base("v18", bake), "v18", 0)
        s["extraMeshes"].append({"url": "/experiments/nextgen/work/v18/decals/guney_decals_lod0.glb", "offset": 3})
        for a, inst in veg_instances(0).items():
            s["extraMeshes"].append({"url": f"/experiments/nextgen/work/v18/library/ground_veg/{a}_lod0.glb", "instances": inst})
    R.render(s, full_cams(), EV / f"{tag}_{var}_{bake}", settle=20)
    print("rendered", tag, var)
