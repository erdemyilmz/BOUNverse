"""Step 22A: campus sightlines over the Bosphorus -> the extent of the distant environment.

Observers: every walkable point of the playable boundary on a 40 m grid, eye 1.7 m above the campus terrain
(data/processed/heightfield.npz), plus a +12 m variant (upper terraces, stairs, windows people look out of).
Blockers: Copernicus GLO-30 DSM (trees and buildings included), except within 350 m of the campus, where the
near field is the campus's own modelled geometry, not 30 m DSM blobs.  Earth curvature with standard refraction
(k = 0.13).  A cell is visible when its elevation angle from an observer reaches the running maximum along the ray.

Output data/bosphorus/viewshed.npz + viewshed.json (extent per sector, tile-edge hits) + viewshed.png.
usage: python -m bosphorus.viewshed"""
from __future__ import annotations

import json
import math

import cv2
import numpy as np
import tifffile

from common import DATA_DIR, PROCESSED_DIR, CAMPUS_DIR
from geospatial.projection import LocalFrame

OUT = DATA_DIR / "bosphorus"
DEM = DATA_DIR / "raw/dem/Copernicus_DSM_COG_10_N41_00_E029_00_DEM.tif"
R_EARTH, K_REFR = 6_371_000.0, 0.13
RANGE_M, NRAYS = 30_000.0, 2880


def load():
    a = tifffile.imread(DEM).astype(np.float32)              # 3600 x 3600, 1 arc-second, NW corner 42N 29E
    return a


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    camp = json.load(open(CAMPUS_DIR / "campus.json", encoding="utf-8"))
    o = camp["origin"]
    F = LocalFrame(o["lat"], o["lon"], o["elevation"])
    dem = load()
    H, W = dem.shape
    lat0, lon0 = 42.0, 29.0
    d = 1 / 3600
    # campus terrain heightfield (local)
    hf = np.load(PROCESSED_DIR / "heightfield.npz")
    x0, z0, st, hy = float(hf["x0"]), float(hf["z0"]), float(hf["step"]), hf["y"]
    poly = np.array(camp["playableBoundary"]["polygon"], float)
    from shapely.geometry import Point, Polygon
    pg = Polygon(poly)
    obs = []
    xs = np.arange(poly[:, 0].min(), poly[:, 0].max(), 40.0)
    zs = np.arange(poly[:, 1].min(), poly[:, 1].max(), 40.0)
    for x in xs:
        for z in zs:
            if not pg.contains(Point(x, z)):
                continue
            i, j = int((z - z0) / st), int((x - x0) / st)
            if 0 <= i < hy.shape[0] and 0 <= j < hy.shape[1]:
                obs.append((x, z, float(hy[i, j]) + o["elevation"]))
    obs = np.array(obs)
    print(len(obs), "observers")
    # DEM -> local metric grid indices: we march in lon/lat with local metres-per-degree (scale error < 1e-4 at 30 km)
    mlat = 111_132.954 - 559.822 * math.cos(2 * math.radians(o["lat"]))
    mlon = 111_412.84 * math.cos(math.radians(o["lat"]))
    # near-field: DSM replaced by a 5x5 minimum (ground under trees/roofs) within 350 m of the playable area
    near = np.zeros_like(dem, bool)
    lonc, latc = F.xz_to_lonlat(pg.centroid.x, pg.centroid.y)
    rr = (lat0 - np.arange(H)[:, None] * d - latc) * mlat
    cc = (lon0 + np.arange(W)[None, :] * d - lonc) * mlon
    near = (rr ** 2 + cc ** 2) < (pg.exterior.length / (2 * math.pi) + 350) ** 2
    grd = cv2.erode(dem, np.ones((5, 5), np.uint8))
    blk = np.where(near, grd, dem)
    vis = np.zeros_like(dem, np.uint16)
    ang = np.linspace(0, 2 * math.pi, NRAYS, endpoint=False)
    steps = np.arange(15.0, RANGE_M, 15.0)
    ca, sa = np.cos(ang)[:, None], np.sin(ang)[:, None]
    drop = steps ** 2 / (2 * R_EARTH) * (1 - K_REFR)
    for k, (ox, oz, gy) in enumerate(obs):
        olon, olat = F.xz_to_lonlat(ox, oz)
        for lift in (1.7, 12.0):
            e = gy + lift
            east = ca * steps[None, :]; north = sa * steps[None, :]
            r = ((lat0 - (olat + north / mlat)) / d).astype(np.int32)
            c = (((olon + east / mlon) - lon0) / d).astype(np.int32)
            ok = (r >= 0) & (r < H) & (c >= 0) & (c < W)
            r = np.clip(r, 0, H - 1); c = np.clip(c, 0, W - 1)
            h = np.where(ok, blk[r, c], -1e4)
            tang = (h - drop[None, :] - e) / steps[None, :]
            run = np.maximum.accumulate(tang, axis=1)
            seen = (tang >= run - 1e-9) & ok
            vis[r[seen], c[seen]] += 1
        if k % 25 == 0:
            print(k, "/", len(obs))
    v = vis > 0
    rows, cols = np.nonzero(v)
    lat = lat0 - rows * d; lon = lon0 + cols * d
    X, Z = F.lonlat_to_xz(lon, lat)
    dist = np.hypot(X, Z)
    az = (np.degrees(np.arctan2(X, -Z)) + 360) % 360                 # 0 = north, 90 = east
    sectors = []
    for a0 in range(0, 360, 15):
        m = (az >= a0) & (az < a0 + 15)
        if m.any():
            sectors.append({"az": [a0, a0 + 15], "cells": int(m.sum()), "p95_m": round(float(np.percentile(dist[m], 95))),
                            "max_m": round(float(dist[m].max()))})
    edge = {"south_edge_41N": int((rows >= H - 3).sum()), "west_edge_29E": int((cols <= 2).sum()),
            "north_edge_42N": int((rows <= 2).sum()), "east_edge_30E": int((cols >= W - 3).sum())}
    info = {"observers": int(len(obs)), "eye_heights_m": [1.7, 12.0], "range_m": RANGE_M, "rays": NRAYS,
            "dem": "Copernicus GLO-30 DSM N41E029", "near_field_m": 350, "visible_cells": int(v.sum()),
            "visible_area_km2": round(float(v.sum()) * (d * mlat) * (d * mlon) / 1e6, 2),
            "bbox_local_xz": [round(float(X.min())), round(float(Z.min())), round(float(X.max())), round(float(Z.max()))],
            "bbox_p99_local_xz": [round(float(np.percentile(X, 0.5))), round(float(np.percentile(Z, 0.5))),
                                  round(float(np.percentile(X, 99.5))), round(float(np.percentile(Z, 99.5)))],
            "dist_p50_p90_p99_m": [round(float(np.percentile(dist, q))) for q in (50, 90, 99)],
            "tile_edge_hits": edge, "sectors": sectors}
    np.savez_compressed(OUT / "viewshed.npz", vis=vis, lat0=lat0, lon0=lon0, d=d)
    json.dump(info, open(OUT / "viewshed.json", "w"), indent=1)
    img = cv2.normalize(dem, None, 0, 200, cv2.NORM_MINMAX).astype(np.uint8)
    img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    img[dem <= 0.5] = (120, 60, 20)
    img[v] = (0.4 * img[v] + 0.6 * np.array([40, 200, 255])).astype(np.uint8)
    cv2.imwrite(str(OUT / "viewshed.png"), cv2.resize(img, (1800, 1800), interpolation=cv2.INTER_AREA))
    print(json.dumps({k: info[k] for k in info if k != "sectors"}, indent=1))


if __name__ == "__main__":
    main()
