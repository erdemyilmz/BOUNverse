"""Step 24A: far-field impostors for the v24 trees.

For variant 'a' of every species, the LOD0 mesh is rendered with an orthographic camera from 8 azimuths (0 deg elevation)
into a 2048 x 2048 atlas (one 256 px row per species, 8 tiles of 256 px):
  impostors_albedo.png  unlit base colour x crown occlusion, sRGB, straight alpha (alpha-bled)
  impostors_normal.png  tangent-space normal of each tile (= view-space normal of the bake camera: x right, y up, z out)
Tile k (column) views the tree from azimuth 2 pi k / 8 measured from +Z towards +X, i.e. the camera stands at
(sin, 0, cos) x d and looks back at the trunk.
lod3 = two crossed vertical quads (front: tiles 0 / 4 back to back, side: tiles 2 / 6), 8 triangles, same material
contract as the foliage (alpha MASK 0.42, single-sided duplicates).  A shader impostor (camera-facing quad choosing the
nearest of the 8 tiles) can use the same atlas; see VEGETATION_HANDOFF_24A.md.
usage: python -m env24.impostor24"""
from __future__ import annotations

import json
import subprocess

import cv2
import numpy as np

from env24 import glbw24
from env24.common24 import WORK, ROOT
from env24.foliage24 import bleed
from env24.trees24 import SPECIES, VARIANTS

OUT = WORK / "impostors"; TREES = WORK / "trees"
TILE, NV = 256, 8
ORDER = list(SPECIES)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    lib = json.load(open(TREES / "trees24.json"))
    items = []; frames = {}
    for sp in ORDER:
        e = lib[f"{sp}_a"]
        H = e["height_m"]; half = max(H, 2 * e["crown_radius_m"]) / 2 * 1.04
        frames[sp] = {"half": half, "cy": half if H < 2 * e["crown_radius_m"] else H / 2}
        frames[sp]["cy"] = max(frames[sp]["cy"], half * 0.98)          # tile bottom at (or just below) the ground
        items.append({"url": "/" + (TREES / f"{sp}_a_lod0.glb").relative_to(ROOT).as_posix(), "tile": TILE, "views": NV, "elevationDeg": 0,
                      "halfExtent": half, "centreY": frames[sp]["cy"], "supersample": 2,
                      "out_albedo": str(OUT / f"_{sp}_albedo.png"), "out_normal": str(OUT / f"_{sp}_normal.png")})
    job = OUT / "job.json"; json.dump({"items": items}, open(job, "w"))
    r = subprocess.run(["node", str(ROOT / "pipeline/env24/impostor24.mjs"), str(job)], capture_output=True, text=True)
    print(r.stdout[-400:], r.stderr[-1500:])
    A = np.zeros((TILE * len(ORDER), TILE * NV, 4), np.float32); N = np.zeros((TILE * len(ORDER), TILE * NV, 4), np.float32)
    for i, sp in enumerate(ORDER):
        a = cv2.imread(str(OUT / f"_{sp}_albedo.png"), cv2.IMREAD_UNCHANGED)[..., [2, 1, 0, 3]].astype(np.float32) / 255
        n = cv2.imread(str(OUT / f"_{sp}_normal.png"), cv2.IMREAD_UNCHANGED)[..., [2, 1, 0, 3]].astype(np.float32) / 255
        a = cv2.resize(a, (TILE * NV, TILE), interpolation=cv2.INTER_AREA); n = cv2.resize(n, (TILE * NV, TILE), interpolation=cv2.INTER_AREA)
        A[i * TILE:(i + 1) * TILE] = bleed(a, 8); N[i * TILE:(i + 1) * TILE, :, :3] = bleed(n, 8)[..., :3]; N[i * TILE:(i + 1) * TILE, :, 3] = a[..., 3]
    cv2.imwrite(str(OUT / "impostors_albedo.png"), cv2.cvtColor((np.clip(A, 0, 1) * 255 + .5).astype(np.uint8), cv2.COLOR_RGBA2BGRA))
    nn = N[..., :3]; nn = np.where(N[..., 3:] > 0.01, nn, np.array([0.5, 0.5, 1.0]))
    cv2.imwrite(str(OUT / "impostors_normal.png"), (np.clip(nn, 0, 1) * 255 + .5).astype(np.uint8)[..., ::-1])
    W_, H_ = TILE * NV, TILE * len(ORDER)
    meta = {"atlas_px": [W_, H_], "tile_px": TILE, "views": NV, "elevation_deg": 0, "rows": ORDER,
            "view_rule": "tile k: camera at azimuth 2*pi*k/8 from +Z towards +X, looking at the trunk; quad local frame x right, y up",
            "species": {}}
    for i, sp in enumerate(ORDER):
        f = frames[sp]; half = f["half"]; cy = f["cy"]
        rect = lambda k: [k / NV, i / len(ORDER), (k + 1) / NV, (i + 1) / len(ORDER)]
        meta["species"][sp] = {"row": i, "half_extent_m": round(half, 3), "centre_y_m": round(cy, 3), "baked_from": f"{sp}_a_lod0"}
        V, UV, Nn, F = [], [], [], []
        def quad(k, axis, sgn):
            u0, v0, u1, v1 = rect(k); e = 0.5 / W_; u0 += e; u1 -= e
            ax = np.array(axis, float)
            nrm = np.cross(ax, [0, 1, 0]) * sgn
            P = np.array([-ax * half + [0, cy - half, 0], ax * half + [0, cy - half, 0], ax * half + [0, cy + half, 0], -ax * half + [0, cy + half, 0]])
            b = len(V) * 4 if False else sum(len(v) for v in V)
            V.append(P); UV.append([[u0, v1], [u1, v1], [u1, v0], [u0, v0]]); Nn.append(np.repeat(nrm[None], 4, 0))
            F.append(np.array([0, 1, 2, 0, 2, 3]) + b)
        # tile 0: camera on +Z looking -Z: its right = +X; tile 4: camera on -Z: right = -X
        quad(0, [1, 0, 0], -1); quad(4, [-1, 0, 0], -1)
        quad(2, [0, 0, -1], -1); quad(6, [0, 0, 1], -1)
        V = np.concatenate(V); Nn = np.concatenate(Nn); F = np.concatenate(F)
        # facing check: normal should point towards the bake camera for each quad
        prim = dict(pos=V, nrm=-Nn, uv=np.concatenate(UV).astype(np.float32), idx=F, mat=0)
        mats = [dict(name="impostor24", tex="../tex/impostors_albedo.png", ntex="../tex/impostors_normal.png", rough=0.85, alpha="MASK", alphaCutoff=0.42,
                     extras={"class": "foliage_impostor", "note": "crossed impostor cards; normal map = tile view-space normals"})]
        for v in range(VARIANTS[sp]):
            glbw24.write(TREES / f"{sp}_{'abc'[v]}_lod3.glb", [(f"{sp}_{'abc'[v]}", [prim], {"species": sp, "lod": "lod3", "triangles": 8})], mats)
    json.dump(meta, open(OUT / "impostors24.json", "w"), indent=1)
    for f in ("impostors_albedo.png", "impostors_normal.png"):
        (WORK / "tex" / f).write_bytes((OUT / f).read_bytes())
    print("impostors", W_, H_)


if __name__ == "__main__":
    main()
