"""Step 22A: master elevation grid of the distant Bosphorus environment in the campus frame.

Extent from the campus sightlines (viewshed.json, 99.5 % of the visible cells plus margin):
X -4500 .. 14000 m (east), Z -14500 .. 8500 m (south), 20 m posts.
Elevation: Copernicus GLO-30 DSM (EGM2008 heights; water is 0.0 in the product) sampled bilinearly,
Y = h - origin.elevation.  Two surfaces are kept:
  dsm : the DSM as is (canopy and roofs included) - used where no buildings are instanced (skyline hills)
  dtm : a 3x3-post grey opening of the DSM (~60 m), removes isolated building / tree blobs - used in the
        building corridor, where instanced buildings stand on it.
water mask: DSM <= 0.05 m and connected to the strait (sea level, observed: the product flattens water to 0).
Visible mask: the viewshed resampled to the grid (dilated by 3 posts).
usage: python -m bosphorus.grid"""
from __future__ import annotations

import json

import cv2
import numpy as np
import tifffile

from common import CAMPUS_DIR, DATA_DIR
from geospatial.projection import LocalFrame

OUT = DATA_DIR / "bosphorus"
DEM = DATA_DIR / "raw/dem/Copernicus_DSM_COG_10_N41_00_E029_00_DEM.tif"
X0, X1, Z0, Z1, STEP = -4500.0, 14000.0, -14500.0, 8500.0, 20.0


def bilinear(a, r, c):
    r0 = np.clip(np.floor(r).astype(int), 0, a.shape[0] - 2); c0 = np.clip(np.floor(c).astype(int), 0, a.shape[1] - 2)
    fr = np.clip(r - r0, 0, 1); fc = np.clip(c - c0, 0, 1)
    return (a[r0, c0] * (1 - fr) * (1 - fc) + a[r0 + 1, c0] * fr * (1 - fc) + a[r0, c0 + 1] * (1 - fr) * fc
            + a[r0 + 1, c0 + 1] * fr * fc)


def main():
    o = json.load(open(CAMPUS_DIR / "campus.json", encoding="utf-8"))["origin"]
    F = LocalFrame(o["lat"], o["lon"], o["elevation"])
    dem = tifffile.imread(DEM).astype(np.float32)
    xs = np.arange(X0, X1 + 0.1, STEP); zs = np.arange(Z0, Z1 + 0.1, STEP)
    X, Z = np.meshgrid(xs, zs)
    lon, lat = F.xz_to_lonlat(X.ravel(), Z.ravel())
    # pixel-is-area grid: centre of pixel (i, j) at lat 42 - (i + .5)/3600 ... tiepoint is the outer corner
    r = (42.0 - lat) * 3600 - 0.5; c = (lon - 29.0) * 3600 - 0.5
    h = bilinear(dem, r, c).reshape(X.shape)
    water = (h <= 0.05).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(water, 4)
    big = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA])) if n > 1 else 0
    sea = lab == big
    dtm = cv2.morphologyEx(h, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    vs = np.load(OUT / "viewshed.npz")
    vr = np.clip(((42.0 - lat) * 3600).astype(int), 0, 3599); vc = np.clip(((lon - 29.0) * 3600).astype(int), 0, 3599)
    vis = (vs["vis"][vr, vc] > 0).reshape(X.shape).astype(np.uint8)
    vis = cv2.dilate(vis, np.ones((7, 7), np.uint8)) > 0
    np.savez_compressed(OUT / "grid.npz", x0=X0, z0=Z0, step=STEP, dsm=h - o["elevation"], dtm=dtm - o["elevation"],
                        sea=sea, vis=vis, sea_y=np.float32(0.0 - o["elevation"]))
    info = {"extent_xz": [X0, Z0, X1, Z1], "step_m": STEP, "shape": list(X.shape), "sea_y": round(-o["elevation"], 3),
            "sea_cells": int(sea.sum()), "visible_cells": int(vis.sum()),
            "max_y": round(float(h.max() - o["elevation"]), 1)}
    json.dump(info, open(OUT / "grid.json", "w"), indent=1)
    print(info)


if __name__ == "__main__":
    main()
