"""Step 22A: instanced tree crowns for the wooded Bosphorus shores within 5 km of the campus (beyond that the
land-cover albedo carries the woods).

Placement on a jittered 12 m grid over visible land outside the campus heightfield:
  OSM landuse=forest / natural=wood (ODbL)          -> tree, density 0.9   (observed class)
  OSM park / garden / cemetery / scrub              -> tree, density 0.55  (observed class)
  no OSM land use, Copernicus canopy (DSM - DTM) > 5 m -> tree, density 0.7 (estimated from the DSM)
  OSM residential / commercial, canopy > 8 m         -> tree, density 0.12 (gardens, street trees; inferred)
  OSM building footprints (when present) and roads    -> no tree
Height from the canopy model where it reads 6-25 m (estimated), else 11 m x U(0.7, 1.35) (inferred); crown radius 0.28 h + 1-2 m.
Instance layout as buildings.json (Float32 x y z yaw sx sy sz r g b, stride 10); geometry "crown" = unit sphere
centred at the instance origin (origin = crown centre, 0.58 h above ground).
usage: python -m bosphorus.vegetation"""
from __future__ import annotations

import json

import cv2
import numpy as np

from bosphorus.landcover import classify
from bosphorus.osmgeo import area_geom, elements, line_geom, polys
from common import DATA_DIR, PROCESSED_DIR

OUT = DATA_DIR / "bosphorus"
R_MAX = 5000.0
CELL = 10.0
SPACING = 12.0
TILE = 2000.0


def main():
    g = np.load(OUT / "grid.npz")
    x0, z0, st = float(g["x0"]), float(g["z0"]), float(g["step"])
    canopy = (g["dsm"] - g["dtm"]).astype(np.float32)
    th = np.load(OUT / "terrain_heights.npz")["y"]
    sea = g["sea"]; vis = g["vis"]
    c0 = np.array([150.0, 80.0])
    bx0, bz0 = c0 - R_MAX
    n = int(2 * R_MAX / CELL)
    tf = lambda P: np.round((np.asarray(P)[:, :2] - [bx0, bz0]) / CELL).astype(np.int32)
    cls = np.zeros((n, n), np.uint8)     # 0 none, 1 wood, 2 park-like, 3 urban, 9 blocked
    order = {"wood": 1, "park": 2, "cemetery": 2, "scrub": 2, "grass": 0, "urban": 3, "industrial": 9, "farm": 0,
             "beach": 9, "rock": 9, "inland_water": 9}
    items = []
    for el in elements("landcover"):
        c = classify(el.get("tags", {}))
        if c is None:
            continue
        for p in polys(area_geom(el)):
            items.append((order[c], p))
    for v, p in sorted(items, key=lambda a: (a[0] == 1, a[0])):   # wood painted last (wins over urban)
        m = np.zeros((n, n), np.uint8); cv2.fillPoly(m, [tf(p.exterior.coords)], 1)
        for h in p.interiors:
            cv2.fillPoly(m, [tf(h.coords)], 0)
        cls[m > 0] = v
    blocked = np.zeros((n, n), np.uint8)
    nb = 0
    for el in elements("buildings"):
        for p in polys(area_geom(el)):
            cv2.fillPoly(blocked, [tf(p.buffer(2).exterior.coords)], 1); nb += 1
    for el in elements("roads"):
        ls = line_geom(el)
        if ls is not None:
            cv2.polylines(blocked, [tf(ls.coords)], False, 1, 2)
    hf = np.load(PROCESSED_DIR / "heightfield.npz")
    cx0, cz0 = float(hf["x0"]), float(hf["z0"])
    cx1 = cx0 + float(hf["step"]) * (hf["y"].shape[1] - 1); cz1 = cz0 + float(hf["step"]) * (hf["y"].shape[0] - 1)
    rng = np.random.default_rng(2207)
    xs = np.arange(bx0, bx0 + 2 * R_MAX, SPACING)
    X, Z = np.meshgrid(xs, xs)
    X = X + rng.uniform(-4.5, 4.5, X.shape); Z = Z + rng.uniform(-4.5, 4.5, Z.shape)
    X = X.ravel(); Z = Z.ravel()
    keep = np.hypot(X - c0[0], Z - c0[1]) < R_MAX
    from bosphorus.osmgeo import campus_keepout, ground_y
    from shapely import contains_xy
    keep &= ~contains_xy(campus_keepout(), X, Z)           # the app's campus keeps its own vegetation
    X, Z = X[keep], Z[keep]
    gi = np.clip(np.round((Z - z0) / st).astype(int), 0, sea.shape[0] - 1); gj = np.clip(np.round((X - x0) / st).astype(int), 0, sea.shape[1] - 1)
    ci = np.clip(((Z - bz0) / CELL).astype(int), 0, n - 1); cj = np.clip(((X - bx0) / CELL).astype(int), 0, n - 1)
    k = cls[ci, cj]; cp = canopy[gi, gj]
    visd = cv2.dilate(vis.astype(np.uint8), np.ones((5, 5), np.uint8))[gi, gj] > 0
    p = np.where(k == 1, 0.9, np.where(k == 2, 0.55, np.where((k == 0) & (cp > 5), 0.7, np.where((k == 3) & (cp > 8), 0.12, 0.0))))
    near = np.hypot(X - c0[0], Z - c0[1]) < 1500
    inrect = (X > cx0) & (X < cx1) & (Z > cz0) & (Z < cz1)
    p = np.where(inrect & (k == 0) & (p == 0), 0.6, p)      # campus slopes outside the playable area: wooded (2005 / 2015 photos), inferred
    take = (rng.random(len(p)) < p) & ~sea[gi, gj] & (visd | near) & (blocked[ci, cj] == 0)
    X, Z, cp, k = X[take], Z[take], cp[take], k[take]
    ev = np.where((cp >= 6) & (cp <= 25), "estimated", "inferred")
    h = np.where(ev == "estimated", cp * rng.uniform(0.85, 1.1, len(cp)), 11.0 * rng.uniform(0.7, 1.35, len(cp)))
    r = 0.28 * h + rng.uniform(1.0, 2.0, len(h))
    gy = ground_y(X, Z)
    # colours: dark broadleaf / pine greens, slight per-tree variation (sRGB 0-1)
    base = np.array([[0.15, 0.20, 0.12], [0.13, 0.18, 0.12], [0.18, 0.23, 0.14], [0.11, 0.16, 0.12]])   # dark, as in the 2015 photos
    col = base[rng.integers(0, len(base), len(h))] * rng.uniform(0.88, 1.12, (len(h), 1))
    yaw = rng.uniform(0, 6.283, len(h))
    A = np.c_[X, gy + 0.58 * h, Z, yaw, r, 0.45 * h, r * rng.uniform(0.85, 1.15, len(h)), col].astype(np.float32)
    (OUT / "vegetation").mkdir(parents=True, exist_ok=True)
    batches = []
    tx = ((X - x0) // TILE).astype(int); tz = ((Z - z0) // TILE).astype(int)
    for key in sorted(set(zip(tx.tolist(), tz.tolist()))):
        m = (tx == key[0]) & (tz == key[1])
        name = f"crowns_{key[0]}_{key[1]}.bin"
        A[m].tofile(OUT / "vegetation" / name)
        batches.append({"file": name, "geometry": "crown", "stride": 10, "count": int(m.sum()),
                        "bounds_xz": [x0 + key[0] * TILE, z0 + key[1] * TILE, x0 + (key[0] + 1) * TILE, z0 + (key[1] + 1) * TILE]})
    info = {"layout": "Float32 x y z yaw sx sy sz r g b (sRGB 0-1); geometry 'crown' = unit sphere centred on the instance",
            "radius_m": R_MAX, "instances": int(len(A)), "batches": batches,
            "evidence": {"by_class": {"osm_wood": int((k == 1).sum()), "osm_park_like": int((k == 2).sum()),
                                      "dsm_canopy_only": int((k == 0).sum()), "urban_gardens": int((k == 3).sum())},
                         "height": {"estimated_from_dsm": int((ev == "estimated").sum()), "inferred_11m": int((ev == "inferred").sum())},
                         "building_footprints_excluded": nb},
            "sources": "OSM landuse/natural (ODbL); Copernicus GLO-30 DSM canopy (DSM - opened DSM)"}
    json.dump(info, open(OUT / "vegetation/vegetation.json", "w"), indent=1)
    print(info["instances"], info["evidence"])


if __name__ == "__main__":
    main()
