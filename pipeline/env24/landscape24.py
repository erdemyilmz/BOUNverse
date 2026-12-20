"""Step 24A: landscape analysis rasters shared by the v24 vegetation placement and the terrain control maps.

10 m grid, 9 km around the campus centre (150, 80), same frame and extent as canopy23.  Layers:
  cls      OSM land-cover class (0 none, 1 wood, 2 park/scrub, 3 urban, 4 grass/farm, 5 cemetery, 9 blocked class)  observed class
  canopy   23A canopy mask, reproduced exactly (same seed and noise order as bosphorus23.canopy23)                mixed (see 23A)
  bld      building footprints (+0 m)            observed (Overture/OSM)
  road     road surfaces by highway class width  observed centrelines, inferred widths
  sea, sd  sea mask, distance to the sea (m)     observed (Copernicus / OSM coastline as 22A)
  gy       ground height (campus heightfield inside its rectangle, Copernicus terrain outside)
  slope    degrees from gy; aspect (radians, 0 = facing north, pi/2 = east)
  inrect   inside the campus heightfield rectangle; keep = outside the campus keep-out (app's own campus)
usage: python -m env24.landscape24   -> WORK/landscape24.npz"""
from __future__ import annotations

import json
import math

import cv2
import numpy as np
from shapely import contains_xy

from env24.common24 import WORK, CAMPUS
from bosphorus.landcover import classify
from bosphorus.osmgeo import area_geom, campus_keepout, elements, ground_y, line_geom, polys
from bosphorus23.canopy23 import fbm
from common import DATA_DIR, PROCESSED_DIR

C0 = np.array([150.0, 80.0]); R = 9000.0; CELL = 10.0
ROAD_W = {"motorway": 24, "trunk": 20, "primary": 14, "secondary": 11, "tertiary": 9, "residential": 7, "unclassified": 6,
          "service": 4.5, "living_street": 5, "pedestrian": 4, "footway": 2.2, "path": 1.6, "steps": 2.0, "track": 3.0, "cycleway": 2.0}


def main():
    rng = np.random.default_rng(2302)                # canopy23 seed: the first draws reproduce the 23A mask exactly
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
        for p in polys(area_geom(el)): items.append((order[c], p, c))
    for v, p, _ in sorted(items, key=lambda a: (a[0] == 1, a[0])):
        m = np.zeros((n, n), np.uint8); cv2.fillPoly(m, [tf(p.exterior.coords)], 1)
        for h in p.interiors: cv2.fillPoly(m, [tf(h.coords)], 0)
        cls[m > 0] = v
    scrub = np.zeros((n, n), np.uint8); rock = np.zeros((n, n), np.uint8); beach = np.zeros((n, n), np.uint8)
    for v, p, c in items:
        tgt = {"scrub": scrub, "rock": rock, "beach": beach}.get(c)
        if tgt is not None: cv2.fillPoly(tgt, [tf(p.exterior.coords)], 1)
    blocked = np.zeros((n, n), np.uint8); bld = np.zeros((n, n), np.uint8)
    for el in elements("buildings"):
        for p in polys(area_geom(el)):
            cv2.fillPoly(blocked, [tf(p.buffer(2).exterior.coords)], 1); cv2.fillPoly(bld, [tf(p.exterior.coords)], 1)
    road = np.zeros((n, n), np.float32)
    for el in elements("roads"):
        ls = line_geom(el)
        if ls is not None:
            cv2.polylines(blocked, [tf(ls.coords)], False, 1, 2)
            w = ROAD_W.get(el.get("tags", {}).get("highway"), 6) / CELL
            cv2.polylines(road, [np.round((np.asarray(ls.coords)[:, :2] - [bx0, bz0]) / CELL * 4).astype(np.int32)], False, 1.0, max(1, int(round(w * 4))), cv2.LINE_AA, shift=2)
    xs = bx0 + (np.arange(n) + 0.5) * CELL; zs = bz0 + (np.arange(n) + 0.5) * CELL
    gj = np.clip(((xs - gx0) / gst).round().astype(int), 0, sea.shape[1] - 1); gi = np.clip(((zs - gz0) / gst).round().astype(int), 0, sea.shape[0] - 1)
    SEA = sea[np.ix_(gi, gj)]; ND = ndsm[np.ix_(gi, gj)]
    ND = cv2.GaussianBlur(ND, (0, 0), 1.2)
    hf = np.load(PROCESSED_DIR / "heightfield.npz"); cx0, cz0 = float(hf["x0"]), float(hf["z0"])
    cx1 = cx0 + float(hf["step"]) * (hf["y"].shape[1] - 1); cz1 = cz0 + float(hf["step"]) * (hf["y"].shape[0] - 1)
    X, Z = np.meshgrid(xs, zs)
    inrect = (X > cx0) & (X < cx1) & (Z > cz0) & (Z < cz1)
    sd = cv2.distanceTransform((~SEA).astype(np.uint8), cv2.DIST_L2, 5) * CELL
    shore_res = ((cls == 3) | (cls == 0)) & (sd < 700)
    p = np.select([cls == 1, (cls == 2) | (cls == 5), (cls == 0) & (ND > 5), inrect & (cls == 0), shore_res, (cls == 3) & (ND > 8)],
                  [0.95, 0.6, 0.8, 0.75, 0.58, 0.3], 0.0)
    nz = fbm((n, n), rng, [3, 8, 20], [0.45, 0.35, 0.2])
    mask = (p + 0.28 * nz) > 0.62
    mask &= ~SEA & (blocked == 0) & (np.hypot(X - C0[0], Z - C0[1]) < R)
    ko = campus_keepout()
    keep = ~contains_xy(ko, X, Z)
    mask_nearcut = mask & keep
    mask = cv2.morphologyEx(mask_nearcut.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)) > 0
    nlab, lab, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    small = stats[:, cv2.CC_STAT_AREA] * CELL * CELL < 400; small[0] = False
    mask &= ~small[lab]
    gy = ground_y(X.ravel(), Z.ravel()).reshape(X.shape).astype(np.float32)
    gyz, gyx = np.gradient(gy, CELL)
    slope = np.degrees(np.arctan(np.hypot(gyx, gyz))).astype(np.float32)
    aspect = np.arctan2(-gyx, gyz).astype(np.float32)          # downslope direction; 0 = facing north (-Z)... see doc
    pb = json.load(open(CAMPUS / "campus.json", encoding="utf-8"))["playableBoundary"]["polygon"]
    from shapely.geometry import Polygon
    play = contains_xy(Polygon(pb), X, Z)
    np.savez_compressed(WORK / "landscape24.npz", x0=bx0, z0=bz0, cell=CELL, cls=cls, canopy=mask, bld=bld, blocked=blocked, road=np.clip(road, 0, 1).astype(np.float16),
                        sea=SEA, sd=sd.astype(np.float32), gy=gy, slope=slope, aspect=aspect, inrect=inrect, keep=keep, play=play, ndsm=ND.astype(np.float16),
                        scrub=scrub, rock=rock, beach=beach, shore_res=shore_res)
    print("canopy km2", round(mask.sum() * CELL * CELL / 1e6, 2), "keep cells", int(keep.sum()))


if __name__ == "__main__":
    main()
