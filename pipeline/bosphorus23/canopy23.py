"""Step 23A: continuous forest canopy for the Bosphorus hills (replaces scattered 22A crowns inside woods).

Canopy mask on a 10 m grid within 9 km of the campus:
  OSM landuse=forest / natural=wood        p 0.95 (observed class)
  OSM park / garden / cemetery / scrub      p 0.60 (observed class)
  no land use, Copernicus DSM-DTM > 5 m     p 0.80 (estimated)
  residential with DSM-DTM > 8 m            p 0.30 (gardens; inferred)
  residential / unclassified within 700 m of the water: p 0.58 (Bosphorus back-view zone gardens; photographs of
                                            Rumelihisari, Arnavutkoy and Kandilli show houses half hidden in trees; inferred)
  campus heightfield outside the playable area, no land use: p 0.75 (wooded slopes in the 2005 / 2015 photographs; inferred)
  -> plus multi-octave noise, thresholded: irregular, non-geometric boundaries; buildings (+2 m), major roads, sea and the
     playable campus are cut out; specks under 400 m2 removed.
Height: DSM-DTM where it reads 6-28 m (estimated; in practice the 30 m Copernicus DSM-DTM difference reads < 2 m almost
everywhere, so heights are inferred), else 13 m x noise(0.75-1.3) (inferred).  The surface sits at 0.62 x tree height as a
closed, darker understory fill; within 5 km the crowns23 instances (22A crowns, recoloured) rise above it; tapers to ~2 m over the
outer 12 m of each stand (crown sides) and drops below ground in a skirt.  Surface lumps at crown scale (~9 m).
Species / colour (inferred): broadleaf mix (oak, chestnut, linden, plane: mid to yellow greens) with conifer patches
(stone pine, maritime pine, cypress: dark greens), conifer share higher in cemeteries and on ridges; patch scale 60-120 m;
lump hollows darker (baked crown shadowing).  Vertex colours are linear.
LODs per 1 km chunk (published only where the playable campus can select them): lod0 6 m grid, lod1 15 m, lod2 40 m.
Also writes crowns23 (22A crowns outside the canopy = isolated / street trees), stride 11 with a crown shape index.
usage: python -m bosphorus23.canopy23"""
from __future__ import annotations

import json
import math

import cv2
import numpy as np
from shapely import contains_xy

from bosphorus.landcover import classify
from bosphorus.osmgeo import area_geom, campus_keepout, elements, ground_y, line_geom, polys
from bosphorus23.glbw import write
from common import DATA_DIR, PROCESSED_DIR

OUT = DATA_DIR / "bosphorus/v23/canopy"
C0 = np.array([150.0, 80.0]); R = 9000.0; CELL = 10.0; CH = 1000.0
LOD_D = [2500, 5000, 9000]; LOD_STEP = [6.0, 15.0, 40.0]
CAMPUS_R = 600.0
NEAR_CUT_M = 220.0   # no canopy surface within this distance of the playable boundary (viewed closer than ~150 m it reads as a slab)
FILL = 0.62          # canopy surface = closed understory fill at 0.62 x tree height; crowns23 instances rise above it within 5 km


def lin(c):
    c = np.clip(c, 0, 1); return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def fbm(shape, rng, scales, amps):
    out = np.zeros(shape, np.float32)
    for s, a in zip(scales, amps):
        n = rng.normal(0, 1, (int(shape[0] / s) + 3, int(shape[1] / s) + 3)).astype(np.float32)
        out += cv2.resize(n, (shape[1], shape[0]), interpolation=cv2.INTER_CUBIC)[: shape[0], : shape[1]] * a
    return out


def main():
    rng = np.random.default_rng(2302)
    g = np.load(DATA_DIR / "bosphorus/grid.npz")
    gx0, gz0, gst = float(g["x0"]), float(g["z0"]), float(g["step"])
    ndsm = (g["dsm"] - g["dtm"]).astype(np.float32); sea = g["sea"]
    bx0, bz0 = C0 - R; n = int(2 * R / CELL)
    tf = lambda P: np.round((np.asarray(P)[:, :2] - [bx0, bz0]) / CELL).astype(np.int32)
    cls = np.zeros((n, n), np.uint8)
    order = {"wood": 1, "park": 2, "cemetery": 5, "scrub": 2, "grass": 4, "urban": 3, "industrial": 9, "farm": 4, "beach": 9, "rock": 9, "inland_water": 9}
    items = []
    for el in elements("landcover"):
        c = classify(el.get("tags", {}))
        if c is None: continue
        for p in polys(area_geom(el)): items.append((order[c], p))
    for v, p in sorted(items, key=lambda a: (a[0] == 1, a[0])):
        m = np.zeros((n, n), np.uint8); cv2.fillPoly(m, [tf(p.exterior.coords)], 1)
        for h in p.interiors: cv2.fillPoly(m, [tf(h.coords)], 0)
        cls[m > 0] = v
    blocked = np.zeros((n, n), np.uint8)
    for el in elements("buildings"):
        for p in polys(area_geom(el)): cv2.fillPoly(blocked, [tf(p.buffer(2).exterior.coords)], 1)
    for el in elements("roads"):
        ls = line_geom(el)
        if ls is not None: cv2.polylines(blocked, [tf(ls.coords)], False, 1, 2)
    # sample grid rasters at 10 m
    xs = bx0 + (np.arange(n) + 0.5) * CELL; zs = bz0 + (np.arange(n) + 0.5) * CELL
    gj = np.clip(((xs - gx0) / gst).round().astype(int), 0, sea.shape[1] - 1); gi = np.clip(((zs - gz0) / gst).round().astype(int), 0, sea.shape[0] - 1)
    SEA = sea[np.ix_(gi, gj)]; ND = cv2.resize(ndsm, None, fx=1, fy=1)[np.ix_(gi, gj)]
    ND = cv2.GaussianBlur(ND, (0, 0), 1.2)
    hf = np.load(PROCESSED_DIR / "heightfield.npz"); cx0, cz0 = float(hf["x0"]), float(hf["z0"])
    cx1 = cx0 + float(hf["step"]) * (hf["y"].shape[1] - 1); cz1 = cz0 + float(hf["step"]) * (hf["y"].shape[0] - 1)
    X, Z = np.meshgrid(xs, zs)
    inrect = (X > cx0) & (X < cx1) & (Z > cz0) & (Z < cz1)
    sd = cv2.distanceTransform((~SEA).astype(np.uint8), cv2.DIST_L2, 5) * CELL
    shore_res = ((cls == 3) | (cls == 0)) & (sd < 700)          # Bosphorus foreshore / back-view zones: wooded gardens between low houses
    p = np.select([cls == 1, (cls == 2) | (cls == 5), (cls == 0) & (ND > 5), inrect & (cls == 0), shore_res, (cls == 3) & (ND > 8)],
                  [0.95, 0.6, 0.8, 0.75, 0.58, 0.3], 0.0)
    nz = fbm((n, n), rng, [3, 8, 20], [0.45, 0.35, 0.2])
    mask = (p + 0.28 * nz) > 0.62
    mask &= ~SEA & (blocked == 0) & (np.hypot(X - C0[0], Z - C0[1]) < R)
    ko = campus_keepout()
    mask &= ~contains_xy(ko, X, Z)
    from shapely.geometry import Polygon as _P
    import json as _j
    pb = _P(_j.load(open(DATA_DIR.parent / "frontend/public/campus/campus.json", encoding="utf-8"))["playableBoundary"]["polygon"])
    mask &= ~contains_xy(pb.buffer(NEAR_CUT_M), X, Z)        # near field: crowns only (the canopy fill is a far-field layer)
    mask = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)) > 0
    nlab, lab, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    small = stats[:, cv2.CC_STAT_AREA] * CELL * CELL < 400; small[0] = False
    mask &= ~small[lab]
    # attributes
    H = np.where((ND >= 6) & (ND <= 28), ND, 13.0 * np.clip(1 + 0.35 * fbm((n, n), rng, [6, 15], [0.6, 0.4]), 0.75, 1.3)).astype(np.float32)
    hev = (ND >= 6) & (ND <= 28)
    dist = cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 5) * CELL
    conif = (fbm((n, n), rng, [8, 14], [0.6, 0.4]) + np.where(cls == 5, 0.9, 0.0) + 0.002 * (ND - 10)) > 0.75
    patch = fbm((n, n), rng, [6, 11], [0.5, 0.5])
    print("canopy area km2", round(mask.sum() * CELL * CELL / 1e6, 2), "height estimated share", round(float(hev[mask].mean()), 3), "conifer share", round(float(conif[mask].mean()), 3))
    OUT.mkdir(parents=True, exist_ok=True)
    mats = [{"name": "canopy", "color": [1, 1, 1, 1], "rough": 0.95, "metal": 0.0,
             "extras": {"note": "vertex colours carry species and crown shading; flat-ish canopy surface, view from > 150 m"}}]
    chunks = []; tot = {f"lod{k}": [0, 0] for k in range(3)}
    for cxk in range(int(math.floor((C0[0] - R) / CH)), int(math.ceil((C0[0] + R) / CH))):
        for czk in range(int(math.floor((C0[1] - R) / CH)), int(math.ceil((C0[1] + R) / CH))):
            i0 = int((czk * CH - bz0) / CELL); j0 = int((cxk * CH - bx0) / CELL); k_ = int(CH / CELL)
            if i0 + k_ <= 0 or j0 + k_ <= 0 or i0 >= n or j0 >= n: continue
            sub = mask[max(0, i0):i0 + k_, max(0, j0):j0 + k_]
            if sub.sum() < 4: continue
            cc = np.array([(cxk + 0.5) * CH, (czk + 0.5) * CH])
            d = max(0.0, float(np.linalg.norm(cc - C0)) - CAMPUS_R - CH * 0.71)
            lmin = min(next((k for k, x in enumerate(LOD_D) if d < x), 2), 2)
            e = {"id": f"c_{cxk}_{czk}", "bounds_xz": [cxk * CH, czk * CH, (cxk + 1) * CH, (czk + 1) * CH], "area_m2": int(sub.sum() * CELL * CELL), "lods": {}}
            for lod in range(lmin, 3):
                prim = surface(cxk, czk, LOD_STEP[lod], mask, H, dist, conif, patch, bx0, bz0, rng)
                if prim is None: continue
                name = f"c_{cxk}_{czk}_lod{lod}.glb"
                nb = write(OUT / name, [(name[:-4], [prim], {"lod": lod})], mats)
                e["lods"][f"lod{lod}"] = {"file": name, "bytes": nb, "triangles": len(prim["idx"]) // 3}
                tot[f"lod{lod}"][0] += nb; tot[f"lod{lod}"][1] += len(prim["idx"]) // 3
            if e["lods"]: chunks.append(e)
    info = {"schema": "bounverse.canopy.v1", "step": "23A", "frame": "campus-local metres, absolute positions",
            "lod_rule": "as terrain: lodK for chunk distance < lod_distance_m[K]; only LODs selectable from the playable campus are published",
            "lod_distance_m": LOD_D + [1e9], "grid_m": LOD_STEP, "chunks": chunks,
            "area_km2": round(mask.sum() * CELL * CELL / 1e6, 2), "evidence": {
                "mask": "OSM wood/forest (observed class), park/cemetery/scrub (observed class), Copernicus DSM canopy (estimated), campus slopes and gardens (inferred)",
                "height_estimated_share": round(float(hev[mask].mean()), 3), "conifer_share_inferred": round(float(conif[mask].mean()), 3)},
            "min_view_distance_m": 120, "note": "hide or fade canopy within ~120 m of the camera, where the campus's own trees take over (same rule as 22A crowns, 150 m)",
            "totals": {k: {"MB": round(v[0] / 1e6, 2), "triangles": v[1]} for k, v in tot.items()},
            "sources": "OSM (ODbL), Copernicus GLO-30 DSM/DTM (© DLR / Airbus, Copernicus programme)"}
    json.dump(info, open(OUT / "canopy23.json", "w"), indent=1)
    print(info["area_km2"], info["totals"])


def surface(cxk, czk, step, mask, H, dist, conif, patch, bx0, bz0, rng):
    xs = np.arange(cxk * CH, (cxk + 1) * CH + 0.01, step); zs = np.arange(czk * CH, (czk + 1) * CH + 0.01, step)
    X, Z = np.meshgrid(xs, zs)
    n = mask.shape[0]
    fi = np.clip((Z - bz0) / CELL - 0.5, 0, n - 1); fj = np.clip((X - bx0) / CELL - 0.5, 0, n - 1)
    ii, jj = fi.round().astype(int), fj.round().astype(int)
    M = cv2.remap(mask.astype(np.float32), fj.astype(np.float32), fi.astype(np.float32), cv2.INTER_LINEAR) > 0.5
    if M.sum() < 3: return None
    Mi = M.astype(np.uint8)
    ring = (cv2.dilate(Mi, np.ones((3, 3), np.uint8)) > 0) & ~M          # skirt vertices
    use = M | ring
    D = cv2.remap(dist.astype(np.float32), fj.astype(np.float32), fi.astype(np.float32), cv2.INTER_LINEAR)
    Hh = cv2.remap(H, fj.astype(np.float32), fi.astype(np.float32), cv2.INTER_LINEAR)
    gy = ground_y(X.ravel(), Z.ravel()).reshape(X.shape)
    # crown lumps: a deterministic cellular pattern (~9 m), only resolvable at lod0 / lod1
    lump = 0.5 + 0.5 * np.sin(X * 0.70 + np.sin(Z * 0.31) * 2.1) * np.sin(Z * 0.66 + np.sin(X * 0.27) * 2.3)
    taper = np.clip(D / 12.0, 0, 1); taper = taper * taper * (3 - 2 * taper)
    hh = Hh * FILL * (0.25 + 0.75 * taper) * (0.80 + 0.35 * lump if step < 20 else 1.0)
    Y = np.where(M, gy + hh, gy - 1.0)
    cf = conif[ii, jj]; pt = patch[ii, jj]
    broad = np.array([[0.22, 0.29, 0.14], [0.26, 0.32, 0.15], [0.19, 0.25, 0.13], [0.30, 0.34, 0.17]])
    con = np.array([[0.12, 0.17, 0.11], [0.14, 0.19, 0.12], [0.10, 0.15, 0.11]])
    bi = np.clip(((pt + 1.5) / 3 * len(broad)).astype(int), 0, len(broad) - 1); ci_ = np.clip(((pt + 1.5) / 3 * len(con)).astype(int), 0, len(con) - 1)
    col = np.where(cf[..., None], con[ci_], broad[bi])
    shade = 0.62 + 0.30 * (lump if step < 20 else 0.55) + 0.06 * np.clip(D / 30, 0, 1)   # understory fill: darker than the crowns above
    col = lin(col * shade[..., None])
    h_, w_ = X.shape
    idx = -np.ones((h_, w_), np.int64); idx[use] = np.arange(use.sum())
    V = np.c_[X[use], Y[use], Z[use]].astype(np.float32); C = col[use]
    a = idx[:-1, :-1]; b = idx[:-1, 1:]; c = idx[1:, 1:]; d = idx[1:, :-1]
    q = (a >= 0) & (b >= 0) & (c >= 0) & (d >= 0) & (M[:-1, :-1] | M[:-1, 1:] | M[1:, 1:] | M[1:, :-1])
    F = np.c_[a[q], c[q], b[q], a[q], d[q], c[q]].reshape(-1, 3)        # +Y facing (z grows south, x east)
    if len(F) == 0: return None
    keep = np.zeros(len(V), bool); keep[F.ravel()] = True
    remap = -np.ones(len(V), np.int64); remap[keep] = np.arange(keep.sum())
    return {"pos": V[keep], "idx": remap[F.ravel()].astype(np.uint32), "col": C[keep], "mat": 0}


if __name__ == "__main__":
    main()
