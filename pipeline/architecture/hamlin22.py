"""Step 22A: Hamlin Hall (BSC-021) roof and silhouette correction against the owner's lawn photograph.

The 14 December standalone model is rebuilt by the same detail builder with a corrected spec; nothing published
is touched (spec copy, work dir, "pub" dir and asset registry copy all live under data/architecture/BSC-021/v22/).

Evidence (reference only, nothing used as texture):
  observed : owner photograph from the lawn (data/references/hamlin22/owner_hamlin_lawn.webp, TURKECO, supplied by
             Erdem for Step 22A): tall slate mansard about 0.3 of the masonry height; large dormers with raised curved
             (bonnet) pediments, one per window axis; raised square mansard pavilions over the corners (the near one
             rises well above the main roof); brick chimneys on the roof; dentil course under the cornice
  observed : the official GIS footprint has projecting corner pavilions at all four corners (about 3.3 x 3.3 m)
  estimated: mansard height 4.6 m (photo ratio 0.30 x 15.4 m eave, +-0.5 m); dormer 1.8 x 2.8 m; pavilion mansard
             5.8 m (top about 1.2 m above the main curb, +-1 m)
  inferred : chimney positions other than the two seen; pavilion roofs on the faces not photographed are assumed
             like the photographed ones.
usage: python -m architecture.hamlin22   (pipeline venv)"""
from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import numpy as np

import architecture.build as AB
import architecture.detail as AD
from common import DATA_DIR, PIPELINE_DIR

BSC = "BSC-021"
V22 = DATA_DIR / "architecture" / BSC / "v22"
CORNERS_XZ = [(191.3, 79.4), (168.6, 105.1), (191.9, 126.1), (214.9, 100.5)]   # GIS corner-pavilion tips (N, W, S, E)
PAV = 4.8           # pavilion roof square (m): the 3.3 m projection plus one window axis of the main block
EAVE = 15.4


def spec22():
    s = json.load(open(PIPELINE_DIR / "config/architecture" / f"{BSC}.json", encoding="utf-8"))
    s = copy.deepcopy(s)
    fr = AB.UV(s["frame"]["origin_xz"], s["frame"]["u_dir_xz"])
    main = s["blocks"][0]
    r = main["roof"]
    r["lower_h_m"] = 4.6
    r["inset_m"] = 1.55
    r["dormers"] = {"w": 1.8, "h": 2.8, "style": "bonnet", "rise": 0.45, "win_w": 0.95, "sill_above_eave": 0.45,
                    "set_back": 0.45}
    # chimneys (local xz = world minus footprint centroid, filled in by the builder's centre; given here in world xz
    # and converted in build())
    r["chimneys_world"] = [
        {"xz": [199.0, 108.5], "w": 0.9, "d": 0.7, "h": 1.7, "status": "observed (photo, right of centre)"},
        {"xz": [184.0, 97.0], "w": 0.9, "d": 0.7, "h": 1.7, "status": "inferred (symmetric partner)"},
    ]
    main["source"] += "; Step 22A: mansard 4.6 m, bonnet dormers 2.1 x 2.6 m and chimneys from the owner's lawn photo"
    pav = []
    uv_all = fr.to_uv(np.array(CORNERS_XZ))
    cu, cv = uv_all.mean(0)
    for k, (u, v) in enumerate(uv_all):
        su, sv = np.sign(u - cu), np.sign(v - cv)
        u1, v1 = u - su * PAV, v - sv * PAV
        rect = [float(min(u, u1)) - 0.5, float(min(v, v1)) - 0.5, float(max(u, u1)) + 0.5, float(max(v, v1)) + 0.5]
        pav.append({"id": f"pavilion_{'NWSE'[k]}", "rect_uv": [round(x, 3) for x in rect], "eave_m": EAVE,
                    "roof": {"type": "mansard", "lower_h_m": 5.8, "inset_m": 1.3, "overhang_v2": 0.3,
                             "dormers": dict(r["dormers"])},
                    "status": "observed (photo: raised square mansard pavilions; GIS corner projections) / estimated (height)",
                    "source": "Step 22A owner lawn photograph"})
    s["blocks"] = pav + s["blocks"]
    s["detail"]["dentils"] = {"status": "observed (photo)", "note": "carried by the existing modillion cornice"}
    s["step22"] = {"change": "roof silhouette: taller mansard, bonnet dormers, raised corner pavilions, chimneys",
                   "evidence": __doc__}
    return s


def build():
    V22.mkdir(parents=True, exist_ok=True)
    specdir, work, pub = V22 / "spec", V22 / "work", V22 / "pub"
    for d in (specdir, work / BSC / "runtime", pub / AB.RUNTIME_SUBDIR):
        d.mkdir(parents=True, exist_ok=True)
    s = spec22()
    # chimney positions to the builder's local frame: x - centroid_x, z - centroid_z
    from geospatial.scene import load_scene
    scene, _ = load_scene()
    _, fp = AB._footprint(s, scene)
    c = np.array(fp.centroid.coords[0])
    s["blocks"][-1]["roof"]["chimneys"] = [{**ch, "xz": [ch["xz"][0] - c[0], ch["xz"][1] - c[1]]}
                                           for ch in s["blocks"][-1]["roof"].pop("chimneys_world")]
    json.dump(s, open(specdir / f"{BSC}.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    for f in ("metadata.json",):
        src = DATA_DIR / "architecture" / BSC / f
        if src.exists():
            shutil.copy2(src, work / BSC / f)
    reg = V22 / "architecture_assets.copy.json"
    shutil.copy2(AB.ASSETS_JSON, reg)
    for mod in (AB, AD):
        mod.SPEC_DIR, mod.ARCH_DIR, mod.ASSETS_JSON = specdir, work, reg
    AD.CAMPUS_DIR = pub
    AD.build_detail(BSC)
    out = V22 / f"{BSC}_v22_arch.glb"
    shutil.copy2(work / BSC / "runtime" / f"{BSC}.glb", out)
    print("wrote", out)


if __name__ == "__main__":
    build()
