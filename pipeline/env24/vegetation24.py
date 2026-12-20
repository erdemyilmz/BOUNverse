"""Step 24A: geographically grounded placement of the v24 trees and understory (instancing-ready tiles).

Zone A (within 1.6 km of the campus centre, outside the app's campus keep-out): a new dense stand.
  Candidate trees on a jittered 7.5 m grid (one per ~56 m2, closed-canopy stocking) wherever the 23A canopy mask is set
  or the OSM class is wood / park / cemetery (observed classes), plus the wooded campus slopes inside the heightfield
  rectangle (inferred, as 22A/23A).  Stocking is thinned by a 60-120 m noise field (gaps, stands of different age).
Zone B (1.6-5 km): the 22A crown positions (same evidence as 22A: OSM classes + Copernicus DSM canopy), re-assigned to
  v24 species variants; heights from 22A (estimated where the DSM gave them, else inferred).
Beyond 5 km the 23A canopy surface stays the only vegetation layer.
Species (inferred from the regional flora and the 2005/2015 photographs; no tree is individually surveyed):
  wood / DSM canopy / campus slopes: oak-chestnut-hornbeam 42 %, linden-type 14 %, stone pine 14 %, black pine 10 %,
        plane 6 %, cypress 4 %, laurel-type small trees 10 %;  stone pine favoured on ridges and steep south slopes,
        plane in valley bottoms near the shore, pines on slopes > 30 deg
  shore gardens / residential: plane 15 %, linden 20 %, stone pine 18 %, cypress 12 %, oak 15 %, laurel 20 %
  parks: linden 20 %, plane 15 %, stone pine 20 %, cypress 10 %, oak 20 %, black pine 5 %, laurel 10 %
  cemeteries: cypress 50 %, stone pine 15 %, oak 15 %, linden 10 %, laurel 10 %
Understory (zone A): shrubs along woodland edges (within 12 m of the stand boundary), sparse under the canopy, on OSM
  scrub and along road verges outside built-up land.
Output: tiles of Float32 stride 8 [x, y_ground, z, yaw, scale, variant, tint, height_m] + vegetation24.json.
usage: python -m env24.vegetation24"""
from __future__ import annotations

import json
import math

import cv2
import numpy as np
from shapely import contains_xy

from env24.common24 import WORK, DATA
from bosphorus23.canopy23 import fbm
from bosphorus.osmgeo import ground_y

OUT = WORK / "vegetation"
C0 = np.array([150.0, 80.0])
ZONE_A = 1600.0; ZONE_B = 5000.0
TILE_A, TILE_B = 500.0, 2000.0
TREES = ["oak_a", "oak_b", "oak_c", "linden_a", "linden_b", "plane_a", "plane_b", "stonepine_a", "stonepine_b", "stonepine_c",
         "cypress_a", "cypress_b", "blackpine_a", "blackpine_b", "laurel_a", "laurel_b", "shrub_a", "shrub_b"]
SP = ["oak", "linden", "plane", "stonepine", "cypress", "blackpine", "laurel"]
MIX = {"wood": [0.42, 0.14, 0.06, 0.14, 0.04, 0.10, 0.10], "shore": [0.15, 0.20, 0.15, 0.18, 0.12, 0.0, 0.20],
       "park": [0.20, 0.20, 0.15, 0.20, 0.10, 0.05, 0.10], "cemetery": [0.15, 0.10, 0.0, 0.15, 0.50, 0.0, 0.10]}


def pick_species(ctx, slope, sd, gy, ridge, rng):
    n = len(ctx); out = np.zeros(n, int)
    for name, mix in MIX.items():
        m = ctx == name
        if not m.any(): continue
        P = np.tile(np.array(mix, float), (m.sum(), 1))
        if name == "wood":
            P[:, 3] *= 1 + 1.8 * ridge[m]                       # stone pine on ridges / upper sunny slopes
            P[:, 5] *= 1 + 1.5 * (slope[m] > 30)                # black pine on steep rocky slopes
            P[:, 2] *= 1 + 2.5 * ((sd[m] < 250) & (gy[m] < -60))  # plane in the low valley bottoms near the shore
        P /= P.sum(1, keepdims=True)
        u = rng.random(m.sum())[:, None]
        out[m] = (u > np.cumsum(P, 1)).sum(1)
    return out


def main():
    L = np.load(WORK / "landscape24.npz")
    x0, z0, cell = float(L["x0"]), float(L["z0"]), float(L["cell"])
    cls, canopy, keep, sea, sd, gyr, slope, inrect = L["cls"], L["canopy"], L["keep"], L["sea"], L["sd"], L["gy"], L["slope"], L["inrect"]
    blocked, road, scrub, shore_res = L["blocked"], L["road"].astype(np.float32), L["scrub"], L["shore_res"]
    n = cls.shape[0]
    rng = np.random.default_rng(2404)
    lib = json.load(open(WORK / "trees/trees24.json"))
    vi = {v: i for i, v in enumerate(TREES)}
    # stand structure noise (60-120 m) and a ridge index (local elevation above the 300 m mean)
    stand = fbm((n, n), rng, [6, 12], [0.6, 0.4])
    ridge = np.clip((gyr - cv2.blur(gyr, (31, 31))) / 25.0, 0, 1)
    cell_of = lambda X, Z: (np.clip(((Z - z0) / cell).astype(int), 0, n - 1), np.clip(((X - x0) / cell).astype(int), 0, n - 1))
    # ------------------------------------------------------------------ zone A: dense stand
    sp_ = 7.5
    xs = np.arange(C0[0] - ZONE_A, C0[0] + ZONE_A, sp_)
    X, Z = np.meshgrid(xs, np.arange(C0[1] - ZONE_A, C0[1] + ZONE_A, sp_))
    X = (X + rng.uniform(-3.0, 3.0, X.shape)).ravel(); Z = (Z + rng.uniform(-3.0, 3.0, Z.shape)).ravel()
    r = np.hypot(X - C0[0], Z - C0[1]); m = r < ZONE_A; X, Z = X[m], Z[m]
    ci, cj = cell_of(X, Z)
    c = cls[ci, cj]; can = canopy[ci, cj]
    wooded = can | (c == 1) | (c == 2) | (c == 5) | (inrect[ci, cj] & (c == 0))
    p = np.where(c == 1, 0.92, np.where(c == 5, 0.6, np.where(c == 2, 0.55, np.where(can, 0.85, 0.7))))
    p = p * np.clip(0.75 + 0.5 * stand[ci, cj], 0.25, 1.0)
    take = wooded & keep[ci, cj] & ~sea[ci, cj] & (blocked[ci, cj] == 0) & (road[ci, cj] < 0.2) & (rng.random(len(X)) < p)
    # building clearance at 2 m resolution (Overture / OSM footprints): no trunk within 4.5 m of a wall, and residential
    # shore land (houses in gardens) is thinned to 55 % so the houses read through the trees as in the photographs
    from bosphorus.osmgeo import area_geom, elements, polys
    g2 = 2.0; n2 = int(2 * ZONE_A / g2) + 2; bx0, bz0 = C0[0] - ZONE_A, C0[1] - ZONE_A
    B2 = np.zeros((n2, n2), np.uint8)
    for el in elements("buildings"):
        for pg in polys(area_geom(el)):
            P = np.asarray(pg.exterior.coords)[:, :2]
            if np.hypot(*(P.mean(0) - C0)) > ZONE_A + 50: continue
            cv2.fillPoly(B2, [np.round((P - [bx0, bz0]) / g2 * 4).astype(np.int32)], 1, shift=2)
    DB = cv2.distanceTransform((1 - B2).astype(np.uint8), cv2.DIST_L2, 5) * g2
    bi = np.clip(((Z - bz0) / g2).astype(int), 0, n2 - 1); bj = np.clip(((X - bx0) / g2).astype(int), 0, n2 - 1)
    res = shore_res[ci, cj] & ~canopy[ci, cj]
    take &= (DB[bi, bj] > 4.5) & ~(res & (rng.random(len(X)) > 0.55))
    XA, ZA = X[take], Z[take]; ci, cj = cell_of(XA, ZA)
    cA = cls[ci, cj]
    ctx = np.where(cA == 5, "cemetery", np.where(cA == 2, "park", np.where(shore_res[ci, cj] & ~canopy[ci, cj], "shore", "wood")))
    spA = pick_species(ctx, slope[ci, cj], sd[ci, cj], gyr[ci, cj], ridge[ci, cj], rng)
    # stand age: heights vary smoothly across stands, +-12 % per tree
    ageA = np.clip(0.88 + 0.22 * stand[ci, cj], 0.65, 1.15) * rng.uniform(0.88, 1.12, len(XA))
    # ------------------------------------------------------------------ zone B: 22A crowns
    src = DATA / "bosphorus/vegetation"
    info22 = json.load(open(src / "vegetation.json"))
    B = np.concatenate([np.fromfile(src / b["file"], np.float32).reshape(-1, 10) for b in info22["batches"]])
    hB = B[:, 5] / 0.45; XB, ZB = B[:, 0].astype(float), B[:, 2].astype(float)
    rB = np.hypot(XB - C0[0], ZB - C0[1]); m = (rB >= ZONE_A) & (rB < ZONE_B)
    XB, ZB, hB = XB[m], ZB[m], hB[m]
    ci, cj = cell_of(XB, ZB); cB = cls[ci, cj]
    ctxB = np.where(cB == 5, "cemetery", np.where(cB == 2, "park", np.where(cB == 3, "shore", "wood")))
    spB = pick_species(ctxB, slope[ci, cj], sd[ci, cj], gyr[ci, cj], ridge[ci, cj], rng)
    # ------------------------------------------------------------------ understory (zone A)
    XU, ZU = [], []
    edge = (cv2.dilate(canopy.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0) & ~cv2.erode(canopy.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    verge = (cv2.dilate((road > 0.3).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0) & (road < 0.3) & (cls != 3)
    for spacing, mask_, prob in ((4.5, edge, 0.75), (8.0, canopy, 0.22), (5.0, scrub.astype(bool), 0.6), (6.0, verge, 0.35)):
        g = np.arange(C0[0] - ZONE_A, C0[0] + ZONE_A, spacing)
        X, Z = np.meshgrid(g, np.arange(C0[1] - ZONE_A, C0[1] + ZONE_A, spacing))
        X = (X + rng.uniform(-spacing / 2, spacing / 2, X.shape)).ravel(); Z = (Z + rng.uniform(-spacing / 2, spacing / 2, Z.shape)).ravel()
        mm = np.hypot(X - C0[0], Z - C0[1]) < ZONE_A; X, Z = X[mm], Z[mm]
        ci, cj = cell_of(X, Z)
        t = mask_[ci, cj] & keep[ci, cj] & ~sea[ci, cj] & (blocked[ci, cj] == 0) & (road[ci, cj] < 0.15) & (rng.random(len(X)) < prob)
        XU.append(X[t]); ZU.append(Z[t])
    XU, ZU = np.concatenate(XU), np.concatenate(ZU)
    spU = np.where(rng.random(len(XU)) < 0.3, 6, 7)          # laurel-type small trees / low shrubs
    # ------------------------------------------------------------------ assemble
    def variants(sp_idx, rng):
        names = []
        for s in sp_idx:
            nm = (SP + ["shrub"])[s]; vs = [v for v in TREES if v.startswith(nm + "_")]
            names.append(vs[rng.integers(len(vs))])
        return np.array([vi[v] for v in names])
    play = L["play"]
    DPL, LBL = cv2.distanceTransformWithLabels((~play).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    DPL = DPL * cell
    pz = np.argwhere(play)                                   # label k (1-based) -> flat index of that playable cell
    LAB_IDX = np.zeros(len(pz) + 1, np.int64); LAB_IDX[1:] = pz[:, 0] * n + pz[:, 1]
    rows = []
    for X, Z, spi, hgt, zone in ((XA, ZA, spA, None, "A"), (XB, ZB, spB, hB, "B"), (XU, ZU, spU, None, "U")):
        v = variants(spi, rng)
        base = np.array([lib[TREES[k]]["height_m"] for k in v])
        if hgt is None:
            age = ageA if zone == "A" else rng.uniform(0.7, 1.25, len(X))
            target = base * age
            if zone in ("A", "U"):                         # campus view corridors (matched photos ref_b876 / b877 / pano05 show open views
                ci_, cj_ = cell_of(X, Z)                   # over the slope): crowns below the sight line from the playable edge
                dpl = DPL[ci_, cj_]; ypl = gyr.ravel()[LAB_IDX[LBL[ci_, cj_]]]
                cap = (ypl - 1.0) - ground_y(X, Z) + dpl * 0.27
                near = dpl < 160
                target = np.where(near, np.clip(np.minimum(target, cap), 2.5 if zone == "A" else 0.6, None), target)
        else:
            # 22A heights are for broadleaf canopy trees; cypress / laurel keep their own proportions
            target = np.where(np.isin(spi, [4, 6]), base * rng.uniform(0.85, 1.15, len(X)), np.clip(hgt, 7, 24))
        s = target / base
        y = ground_y(X, Z) - 0.15                          # sink the trunk base slightly into sloping ground
        yaw = rng.uniform(0, 2 * math.pi, len(X))
        tint = rng.uniform(0.86, 1.12, len(X))
        rows.append((np.c_[X, y, Z, yaw, s, v, tint, target].astype(np.float32), zone))
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("v_*.bin"): f.unlink()
    tiles = []; counts = {}
    for A, zone in rows:
        T = TILE_A if zone in ("A", "U") else TILE_B
        tx = np.floor(A[:, 0] / T).astype(int); tz = np.floor(A[:, 2] / T).astype(int)
        for key in sorted(set(zip(tx.tolist(), tz.tolist()))):
            m = (tx == key[0]) & (tz == key[1])
            kind = {"A": "trees", "B": "trees_far", "U": "understory"}[zone]
            name = f"v_{kind}_{key[0]}_{key[1]}.bin"
            A[m].tofile(OUT / name)
            tiles.append({"file": name, "layer": kind, "count": int(m.sum()), "bounds_xz": [key[0] * T, key[1] * T, (key[0] + 1) * T, (key[1] + 1) * T]})
        for k in np.unique(A[:, 5]).astype(int):
            counts.setdefault(zone, {})[TREES[k]] = int((A[:, 5] == k).sum())
    meta = {"schema": "bounverse.vegetation.v24", "step": "24A",
            "layout": "Float32 stride 8: x, y_ground, z, yaw (rad about +Y), scale (uniform), variant (index into variants), tint (brightness x), height_m",
            "variants": TREES, "tiles": tiles, "counts": counts,
            "totals": {"zoneA_trees": int(len(XA)), "zoneB_trees": int(len(XB)), "understory": int(len(XU))},
            "zones_m": {"A_dense_stand": ZONE_A, "B_22A_positions": ZONE_B},
            "evidence": {"positions_A": "inferred stocking inside observed OSM classes / 23A canopy mask / wooded campus slopes",
                         "positions_B": "22A crown placements (OSM classes observed, DSM canopy estimated)",
                         "species": "inferred mix by context (see module doc)", "heights": "inferred (zone A); 22A estimated/inferred (zone B)"}}
    json.dump(meta, open(OUT / "vegetation24.json", "w"), indent=1)
    print(meta["totals"], {z: sum(v.values()) for z, v in counts.items()})


if __name__ == "__main__":
    main()
