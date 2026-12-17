"""Step 20A QA renders of the historic buildings at photo-matched cameras (same scene as render19 'lawn v19trees v19bldg details':
the 19A state, with the v19 lawn, trees and placeholder replacements).
  python render20.py <tag> <cams> [opts]   cams: night | <comma list of names in work/v20/cams20.json>
  opts: bldg=<registryId>:<url>[|<lightmap url>]  replace a published building (e.g. bldg=BSC-050:/experiments/nextgen/work/v20/BSC-050/BSC-050_lod0.glb)
        nolm  (no lightmap on replaced buildings)   night  (dusk sky + facade flood lights, experimental)"""
import json, sys, math
import numpy as np
from common_ng import NG, CAMPUS
from atlas_refined import render as R
import render18 as R18, render19 as R19

W20 = NG / "work/v20"; EV = NG / "eval20"; PUB = CAMPUS / "production"


def quat(heading, pitch):
    """three.js camera quaternion for Ry(heading) * Rx(pitch) as [x, y, z, w]."""
    cy, sy, cp, sp = math.cos(heading / 2), math.sin(heading / 2), math.cos(pitch / 2), math.sin(pitch / 2)
    return [cy * sp, sy * cp, -sy * sp, cy * cp]


def photo_cam(name, pose, crop, size=(1280, 720)):
    """pose = {x,y,z,yaw_deg,pitch_deg,f_px} from a photo solve (fwd = (sin yaw, -cos yaw)); crop = (x0, y0, x1, y1) of the
    photo the render reproduces (same aspect as size); photo principal point at its centre."""
    W, H = pose["img"]; s = size[0] / (crop[2] - crop[0])
    return {"name": name, "position": [pose["x"], pose["y"], pose["z"]], "quaternion": quat(-math.radians(pose["yaw_deg"]), math.radians(pose["pitch_deg"])),
            "fx": pose["f_px"] * s, "fy": pose["f_px"] * s, "cx": (W / 2 - crop[0]) * s, "cy": (H / 2 - crop[1]) * s, "crop": crop}


def setup19():
    man = json.load(open(PUB / "manifest.json", encoding="utf-8"))
    s = R18.base("v18", "v18")
    s["skipAssets"].append("guney-plants")
    s["extraMeshes"].append({"url": "/experiments/nextgen/work/v19/plants_qa.glb", "position": [140.0, -13.892, 65.0]})
    s["lawn"] = dict(R19.LAWN)
    T = json.load(open(R19.W19 / "library/library19.json"))
    ov = {k: ("/experiments/nextgen/work/v19/library/" + v, R19.W19 / "library" / v) for k, v in T["override"].items()}
    R19.library(s, man, ov, T.get("mapping", {}))
    s["extraMeshes"].append({"url": "/campus/production/decals/v18/guney_decals_lod0.glb", "offset": 3})
    s["extraMeshes"].append({"url": "/experiments/nextgen/work/v19/details/guney_setts_lod0.glb", "offset": 3})
    return s, man


def night_lights():
    """Experimental night (Step 20A): placement inferred from the owner's night photo of Anderson Hall: the east facade is
    evenly washed in warm (sodium-like) light from below, brightest on the upper floors, the bays included; the ground
    storey sits in shadow behind the terrace trees. Modelled as 9 ground floodlights on the terrace ~7 m in front of the
    facade aiming at mid-height, plus the white LED lamp by the north stair foot seen in the photo. Not baked into albedo."""
    O = np.array([55.76, 27.82]); U = np.array([-7.19, 40.87]); U /= np.linalg.norm(U); N = np.array([U[1], -U[0]]); N = N if N[0] > 0 else -N
    L = []
    for u in np.linspace(2.0, 39.5, 9):
        p = O + u * U + 7.0 * N; t = O + u * U
        L.append({"kind": "spot", "color": 0xffbe5a, "intensity": 1200, "distance": 60, "angle": 0.62, "penumbra": 0.7,
                  "position": [float(p[0]), -9.0, float(p[1])], "target": [float(t[0]), 2.5, float(t[1])], "shadow": bool(u in (2.0, 39.5) or abs(u - 20.75) < 1)})
    L.append({"kind": "point", "color": 0xeef2ff, "intensity": 250, "distance": 25, "position": [84.0, -9.0, 40.5]})
    return {"lights": L, "env": 0.03, "hemi": 0.02, "sky": 0x1a2747, "exposure": 1.0}


def cams(which):
    C = json.load(open(W20 / "cams20.json"))
    return [C[n] for n in which.split(",")]


if __name__ == "__main__":
    tag, which, opts = sys.argv[1], sys.argv[2], sys.argv[3:]
    s, man = setup19()
    for o in opts:
        if o.startswith("bldg="):
            rid, url = o[5:].split(":", 1)
            url, _, lmurl = url.partition("|")
            b = next(b for b in man["buildings"] if rid in json.dumps(b.get("registryId", "")) or b["assetId"].endswith(rid))
            for m in s["extraMeshes"]:
                if m.get("url", "").endswith(b["lods"]["lod0"]["url"]):
                    m["url"] = url
                    if "nolm" in opts: m.pop("lightmap", None)
                    elif lmurl: m["lightmap"] = dict(m["lightmap"], url=lmurl)
        if o.startswith("extra="):
            url, pos = o[6:].split("@"); s["extraMeshes"].append({"url": url, "position": [float(v) for v in pos.split(",")]})
    if "night" in opts:
        s["night"] = night_lights()
        for m in s["extraMeshes"]:
            if "lightmap" in m: m["lightmap"] = dict(m["lightmap"], intensity=m["lightmap"]["intensity"] * 0.02)
    R.render(s, cams(which), EV / tag, settle=20)
    print("rendered", tag)
