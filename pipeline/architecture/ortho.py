"""Facade orthophotos from calibrated video frames (architecture.views).

For each footprint wall, a vertical plane is sampled at `ppm` (u along the wall, y up from base).
Every frame that sees the plane point (in front of the camera, inside the image, facing the wall,
ray not blocked by any campus footprint) votes with weight w = cos(view angle)^2 / distance^2.
The output keeps, per pixel, the colour of the best-weighted frame (no blending: no ghosting),
plus a weight map and the source frame index. Pixels are real video pixels resampled onto the plane.
"""
from __future__ import annotations

import json

import cv2
import numpy as np
from shapely.geometry import LineString, Polygon
from shapely.prepared import prep

from architecture.views import Views
from common import DATA_DIR

OUT = DATA_DIR / "architecture" / "ortho"


def _ccw(P):
    P = np.asarray(P, float)
    a = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
    return P if a > 0 else P[::-1]


def wall_orthos(v: Views, footprint, base_y, height, blockers, ppm=40, tag="", frames=None, max_dist=45.0):
    P = _ccw(footprint)
    # in x,z with z "south", CCW in (x,z) means outward normal = (t_z, -t_x)
    res = []
    frames = range(len(v.names)) if frames is None else frames
    imgs = {}
    for k in range(len(P)):
        a, b = P[k], P[(k + 1) % len(P)]
        L = float(np.linalg.norm(b - a))
        t = (b - a) / L
        n = np.array([t[1], -t[0]])
        W, H = max(2, int(L * ppm)), int(height * ppm)
        us = (np.arange(W) + 0.5) / ppm
        ys = height - (np.arange(H) + 0.5) / ppm
        U, Y = np.meshgrid(us, ys)
        X = a[0] + t[0] * U + 0.02 * n[0]
        Z = a[1] + t[1] * U + 0.02 * n[1]
        pts = np.column_stack([X.ravel(), (Y + base_y).ravel(), Z.ravel()])
        best_w = np.zeros(len(pts))
        best = np.zeros((len(pts), 3), np.uint8)
        src = np.full(len(pts), -1, np.int32)
        mid = (a + b) / 2
        for i in frames:
            c = v.CL[i]
            d2 = np.array([c[0], c[2]]) - mid
            if np.dot(d2, n) <= 0.5 or np.linalg.norm(d2) > max_dist + L / 2:
                continue
            # blocked: segment camera -> wall midpoint crossing another footprint (cheap per-frame test)
            uv, z = v.project(i, pts)
            ok = (z > 0.5) & (uv[:, 0] >= 0) & (uv[:, 0] < v.W - 1) & (uv[:, 1] >= 0) & (uv[:, 1] < v.H - 1)
            if not ok.any():
                continue
            vd = pts - c
            dist = np.linalg.norm(vd, axis=1)
            cosang = -(vd[:, 0] * n[0] + vd[:, 2] * n[1]) / np.maximum(dist, 1e-6)
            ok &= (cosang > 0.2) & (dist < max_dist)
            if not ok.any():
                continue
            idx = np.nonzero(ok)[0]
            # occlusion by other footprints (sampled on a coarse subset, then per-column)
            if blockers:
                cols = np.unique((idx % W) // max(1, ppm // 2))
                blocked_cols = set()
                for cc in cols:
                    uu = (cc * max(1, ppm // 2) + 0.5) / ppm
                    wp = (a[0] + t[0] * uu, a[1] + t[1] * uu)
                    seg = LineString([(c[0], c[2]), wp])
                    if any(bp.intersects(seg) for bp in blockers):
                        blocked_cols.add(cc)
                if blocked_cols:
                    keepm = ~np.isin((idx % W) // max(1, ppm // 2), list(blocked_cols))
                    idx = idx[keepm]
            w = cosang[idx] ** 2 / dist[idx] ** 2
            better = w > best_w[idx]
            idx, w = idx[better], w[better]
            if not len(idx):
                continue
            if i not in imgs:
                imgs.clear()
                imgs[i] = cv2.imread(str(v.image_path(i)))
            im = imgs[i]
            m = uv[idx].astype(np.float32)
            n_ = len(m); side = int(np.ceil(np.sqrt(n_)))
            mm = np.zeros((side * side, 2), np.float32); mm[:n_] = m
            col = cv2.remap(im, mm[:, 0].reshape(side, side), mm[:, 1].reshape(side, side), cv2.INTER_LINEAR).reshape(-1, 3)[:n_]
            best[idx] = col
            best_w[idx] = w
            src[idx] = i
        img = best.reshape(H, W, 3)
        wt = best_w.reshape(H, W)
        cov = float((wt > 0).mean())
        # effective resolution: px per metre in the source = f / distance * cos
        eff = float(np.median(np.sqrt(best_w[best_w > 0])) * v.fx) if cov > 0 else 0.0
        name = f"{tag}_w{k:02d}"
        OUT.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(OUT / f"{name}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 92])
        np.save(OUT / f"{name}_src.npy", src.reshape(H, W).astype(np.int16))
        res.append({"wall": k, "a": a.tolist(), "b": b.tolist(), "length_m": round(L, 2), "normal": n.tolist(),
                    "coverage": round(cov, 3), "src_px_per_m_median": round(eff, 1), "image": f"{name}.jpg",
                    "ppm": ppm, "height_m": height})
    return res
