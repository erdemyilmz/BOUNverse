"""Offline cleanup of an Atlas splat (W frame) against the photographic evidence.

Each rule removes a splat only when the photographs contradict it, so legitimate detail stays:
  1. invisible: opacity < 0.02 (contributes nothing; removes haze floaters);
  2. sky carving: the splat centre projects into masked sky in >= 2 training views and in >= 50 % of the views
     that see it unoccluded (a sky pixel means nothing opaque lies along that ray);
  3. free-space carving: the centre lies in front of the observed surface (depth < 0.85 x observed depth and
     > 1.5 m in front) in >= 2 views and >= 50 % of the views where it projects onto valid depth;
  4. needles / giants near the walk: within 60 m of the camera path, longest axis > 3 m, or needle ratio (longest /
     middle axis) > 40 with longest axis > 0.6 m, are removed; remaining needles are clamped to ratio 25 by shrinking
     the longest axis (flat surface disks are not needles and are kept as they are)
     (the colour and centre stay; elongated streaks become compact);
  5. far field: splats > 250 m from the camera path (sky shells / horizon blobs) are removed.
Statistics per rule go to the clean report.
"""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from common import log, read_json
from atlas_refined import exr, geometry as g, spz
from atlas_refined.select import H, OUT, W

import cv2


def _views(step: int = 4):
    tr = read_json(OUT / "selection.json")["train"]
    out = []
    for n in tr[::step]:
        stem = n.replace(".jpg", "")
        R, C = g.cam_matrices(n)
        m = cv2.imread(str(OUT / "masks" / f"{stem}.png"), cv2.IMREAD_GRAYSCALE) == 0
        d = exr.read(OUT / "depth" / f"{stem}.exr")
        out.append((n, R, C, m, d))
    return out


def clean(src, dst, report: dict | None = None, step: int = 4, free_space: bool = True, min_hits: int = 2) -> dict:
    sp = spz.read(src)
    n0 = len(sp)
    rep = {"input": str(src), "input_splats": n0}
    keep = np.ones(n0, bool)
    # 1 invisible
    r1 = sp.alpha < 0.02
    keep &= ~r1
    rep["removed_invisible"] = int(r1.sum())
    # camera path distance
    cams = np.array([g.cam_matrices(n)[1] for n in g.views().names])
    tree = cKDTree(cams)
    dpath, _ = tree.query(sp.xyz, k=1)
    # 5 far field
    r5 = keep & (dpath > 250)
    keep &= ~r5
    rep["removed_far_field"] = int(r5.sum())
    # 2/3 carving
    sky_hits = np.zeros(n0, np.int16)
    vis = np.zeros(n0, np.int16)
    front_hits = np.zeros(n0, np.int16)
    dvis = np.zeros(n0, np.int16)
    idx = np.where(keep)[0]
    for (n, R, C, m, d) in _views(step):
        P = (sp.xyz[idx] - C) @ R.T
        z = P[:, 2]
        ok = z > 0.3
        u = np.full(len(z), -1, int)
        v = np.full(len(z), -1, int)
        u[ok] = np.round(g.FX * P[ok, 0] / z[ok] + g.CX).astype(int)
        v[ok] = np.round(g.FY * P[ok, 1] / z[ok] + g.CY).astype(int)
        ins = ok & (u >= 0) & (u < W) & (v >= 0) & (v < H)
        ii = idx[ins]
        dd = d[v[ins], u[ins]]
        sk = m[v[ins], u[ins]]
        valid = np.isfinite(dd)
        occluded = valid & (z[ins] > dd * 1.15 + 0.5)       # behind the observed surface: no evidence
        vis[ii[~occluded]] += 1
        sky_hits[ii[sk & ~occluded]] += 1
        dvis[ii[valid]] += 1
        front_hits[ii[valid & (z[ins] < 0.85 * dd) & (dd - z[ins] > 1.5)]] += 1
    r2 = keep & (sky_hits >= min_hits) & (sky_hits * 2 >= vis)
    keep &= ~r2
    r3 = keep & free_space & (front_hits >= min_hits) & (front_hits * 2 >= dvis)
    keep &= ~r3
    rep["removed_sky_carving"] = int(r2.sum())
    rep["removed_free_space_carving"] = int(r3.sum())
    # 4 needles / giants near the walk
    sc = np.exp(sp.log_scale)
    mx, md = sc.max(1), np.maximum(np.median(sc, 1), 1e-5)     # needle ratio: longest / middle axis (flat
    near = dpath < 60                                            # surface disks are legitimate and kept)
    r4 = keep & near & ((mx > 3.0) | ((mx / md > 40) & (mx > 0.6)))
    keep &= ~r4
    rep["removed_needles_giants"] = int(r4.sum())
    out = sp.subset(keep)
    sc = np.exp(out.log_scale)
    lim = np.maximum(np.median(sc, 1, keepdims=True), 1e-5) * 25
    clamp = (sc > lim).any(1) & (cKDTree(cams).query(out.xyz, k=1)[0] < 60)
    sc[clamp] = np.minimum(sc[clamp], lim[clamp])
    out.log_scale = np.log(sc)
    rep["clamped_anisotropy"] = int(clamp.sum())
    rep["output_splats"] = len(out)
    rep["kept_fraction"] = round(len(out) / n0, 4)
    spz.write(out, dst)
    log.info("clean %s -> %s: %s", src, dst, rep)
    if report is not None:
        report.update(rep)
    return rep


def stats(path) -> dict:
    sp = spz.read(path)
    cams = np.array([g.cam_matrices(n)[1] for n in g.views().names])
    dpath, _ = cKDTree(cams).query(sp.xyz, k=1)
    sc = np.exp(sp.log_scale)
    mx, mn = sc.max(1), np.maximum(np.median(sc, 1), 1e-5)
    near = dpath < 40
    return {"splats": len(sp), "within_40m_of_walk": int(near.sum()),
            "max_axis_m_p50_p90_p99_near": np.percentile(mx[near], [50, 90, 99]).round(3).tolist() if near.any() else None,
            "needle_ratio_long_over_mid_p50_p90_p99_near": np.percentile((mx / mn)[near], [50, 90, 99]).round(1).tolist() if near.any() else None,
            "beyond_100m_share": float((dpath > 100).mean()), "opacity_below_0.05_share": float((sp.alpha < 0.05).mean())}
