"""Step 16A matched screenshots: production assets vs current models, neutral + BOUNverse lighting.
usage: render16.py buildings | library | sheet"""
import json
import sys

import cv2
import numpy as np

from common_ng import NG
from atlas_refined import compare as Cm, render as R

EV = NG / "eval16"
B = {"BSC-021": [191.833, -17.851, 102.904], "BSC-018": [209.121, -18.668, 59.818], "BSC-057": [153.366, -14.272, 122.247], "BSC-050": None}
L = Cm.look
PROD = "/experiments/nextgen/work/prod"


def bpos(b):
    from common_ng import asset
    return asset(f"arch-{b}")["position"]


def building_cams():
    return [
        # Hamlin
        L("hamlin_closeup_stone", (204.4, 88.5), (203.1, 90.0), tgt_h=1.9),
        L("hamlin_front_8m", (176.0, 76.0), (190.0, 90.0), tgt_h=5.0),
        L("hamlin_lateral_nw", (168.0, 82.0), (182.0, 94.0), tgt_h=6.0),
        L("hamlin_reverse_court", (214.0, 90.5), (192.0, 72.0), tgt_h=3.0),
        L("hamlin_silhouette_high", (150.0, 60.0), (192.0, 102.0), cam_h=28.0, tgt_h=8.0),
        # Washburn
        L("washburn_front_nw", (182.0, 52.0), (199.0, 57.0), tgt_h=6.0),
        L("washburn_closeup_entrance", (200.8, 77.4), (202.0, 75.8), tgt_h=1.6),
        L("washburn_oblique", (186.0, 60.0), (204.0, 70.0), tgt_h=6.0),
        # passage + stairs + ground
        L("passage_forward", (192.5, 73.5), (213.0, 92.0)),
        L("stairs_closeup", (196.5, 74.0), (194.0, 75.5), eye=1.6, tgt_h=0.2),
        L("court_elevated", (222.0, 106.0), (198.0, 78.0), cam_h=12.0, tgt_h=2.0),
        # Albert Long Hall
        L("alh_front", (128.0, 100.0), (153.0, 122.0), tgt_h=8.0),
        L("alh_lateral", (175.0, 140.0), (153.0, 122.0), tgt_h=8.0),
        L("alh_closeup", (140.0, 112.0), (146.0, 118.0), tgt_h=2.0),
        # Anderson Hall
        L("anderson_front", (70.0, 70.0), (43.0, 47.0), tgt_h=8.0),
        L("anderson_silhouette_high", (90.0, 90.0), (43.0, 47.0), cam_h=30.0, tgt_h=6.0),
        # plaza overview
        L("guney_overview", (120.0, 40.0), (160.0, 90.0), cam_h=20.0, tgt_h=0.0),
    ]


def spec(kind, light):
    s = {"background": 0x9fc3e6, "meshes": True, "lighting": light, "skipAssets": list(Cm.skip_assets())}
    if kind == "prod":
        ids = ["BSC-021", "BSC-018", "BSC-057", "BSC-050"]
        s["skipAssets"] += [f"arch-{b}" for b in ids]
        s["extraMeshes"] = [{"url": f"{PROD}/{b}/{b}_lod0.glb", "position": bpos(b)} for b in ids]
        g = json.load(open(NG / "work/prod/ground/meta.json"))
        s["skipAssets"] += g["stairs"]
        s["extraMeshes"].append({"url": f"{PROD}/ground/guney_ground_lod0.glb", "offset": 1})
    return s


def library_scene():
    lib = json.load(open(NG / "work/library/library.json"))
    order = sorted(lib, key=lambda k: (lib[k]["category"], k))
    x0, z = 120.0, 92.0
    items = []
    x = x0
    for k in order:
        w = 6.0 if "tree" in lib[k]["category"] or "cypress" in k else (4.5 if "hedge" in k else 2.6)
        y = float(Cm.terrain_y(x + w / 2, z))
        items.append({"url": f"/experiments/nextgen/work/library/{lib[k]['lods']['lod0']['file']}", "position": [x + w / 2, y, z], "id": k})
        x += w
    return items


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "buildings":
        cams = building_cams()
        for kind in ("orig", "prod"):
            for light in ("bounverse", "neutral"):
                R.render(spec(kind, light), cams, EV / f"{kind}_{light}", settle=20)
                print("rendered", kind, light)
    elif what == "library":
        from scipy.spatial.transform import Rotation
        lib = json.load(open(NG / "work/library/library.json"))
        groups = [["island_tree_02_mature", "tree_small_02_mature", "cypress_procedural", "island_tree_02", "tree_small_02"],
                  ["hedge_procedural", "shrub_01", "shrub_02", "shrub_03", "shrub_04"],
                  ["grass_medium_01", "grass_medium_02", "potted_plant_02", "planter_box_01", "rock_moss_set_01"],
                  ["painted_wooden_bench", "modular_street_seating", "outdoor_table_chair_set_01", "gallinera_chair", "gallinera_table"],
                  ["bar_chair_round_01", "round_wooden_table_01", "metal_trash_can", "street_lamp_01", "street_lamp_02"]]
        spacing = [9.0, 4.0, 2.6, 2.6, 2.4]; dist = [22.0, 6.0, 5.0, 5.0, 6.0]; th = [5.0, 0.6, 0.5, 0.6, 1.2]
        def cam(name, p, t):
            p = np.array(p, float); t = np.array(t, float); f = (t - p) / np.linalg.norm(t - p)
            r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, f)
            return {"name": name, "position": p.tolist(), "quaternion": Rotation.from_matrix(np.column_stack([r, u, -f])).as_quat().tolist(),
                    "fx": 900.0, "fy": 900.0, "cx": 640.0, "cy": 360.0}
        items, cams = [], []
        for gi, ids in enumerate(groups):
            z = -gi * 60.0; w = spacing[gi] * (len(ids) - 1)
            for k, aid in enumerate(ids):
                items.append({"url": f"/experiments/nextgen/work/library/{lib[aid]['lods']['lod0']['file']}", "position": [k * spacing[gi] - w / 2, 0, z], "id": aid})
            cams.append(cam(f"lib_group{gi}", [0, th[gi] + 0.8, z + dist[gi] + w * 0.55], [0, th[gi], z]))
            cams.append(cam(f"lib_group{gi}_lod1", [0, th[gi] + 0.8, z + dist[gi] + w * 0.55], [0, th[gi], z]))
        items_lod1 = [dict(i, url=i["url"].replace("_lod0.glb", "_lod1.glb")) for i in items]
        for light in ("bounverse", "neutral"):
            for tag, its in (("lod0", items), ("lod1", items_lod1)):
                s = {"background": 0xb8bcc0, "lighting": light, "extraMeshes": [{"url": i["url"], "position": i["position"]} for i in its] + [{"url": "/experiments/nextgen/work/library/_floor.glb", "position": [0, 0, 0]}]}
                R.render(s, [c for c in cams if c["name"].endswith("_lod1") == (tag == "lod1")], EV / f"library_{light}", settle=20)
        json.dump(items, open(EV / "library_layout.json", "w"), indent=1)
        print("library", len(items), "items")
    elif what == "library_old":
        items = library_scene()
        xs = [i["position"][0] for i in items]
        cams = []
        for j in range(0, len(items), 6):
            seg = items[j:j + 6]; cx = (seg[0]["position"][0] + seg[-1]["position"][0]) / 2
            cams.append(L(f"lib_{j:02d}", (cx, 92.0 - 13.0), (cx, 92.0), tgt_h=1.8, eye=2.2))
        cams.append(L("lib_overview", (min(xs) - 8, 70.0), ((min(xs) + max(xs)) / 2, 92.0), cam_h=10, tgt_h=1))
        for light in ("bounverse", "neutral"):
            s = {"background": 0x9fc3e6, "meshes": True, "lighting": light, "skipAssets": list(Cm.skip_assets()), "extraMeshes": [{"url": i["url"], "position": i["position"]} for i in items]}
            R.render(s, cams, EV / f"library_{light}", settle=20)
        json.dump(items, open(EV / "library_layout.json", "w"), indent=1)
        print("library", len(items), "items", len(cams), "cams")
    elif what == "sheet":
        out, cols, names = sys.argv[2], sys.argv[3].split(","), sys.argv[4].split(",")
        rows = []
        for n in names:
            r = []
            for c in cols:
                im = cv2.imread(str(EV / c / f"{n}.png"))
                im = np.full((720, 1280, 3), 40, np.uint8) if im is None else im
                im = cv2.resize(im, (480, 270), interpolation=cv2.INTER_AREA)
                cv2.rectangle(im, (0, 0), (480, 20), (0, 0, 0), -1)
                cv2.putText(im, f"{c}  {n}", (5, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
                r.append(im)
            rows.append(np.hstack(r))
        cv2.imwrite(out, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 86])
