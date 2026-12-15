"""Task 6: georeference the self-contained 542-frame summer lawn model (kmAyQmmXuNQ 1140-1454 s, COLMAP sub-model 2
of km_all/sparse_kmself2) that has no feature link to the calibrated pilot. Uses only geometry that is independent of
the pilot: the GIS building outlines (facade points vs footprint distance field, exhaustive rotation x scale search +
FFT translation + ICP; pipeline/reconstruction/measure.py), the cameras' up direction and camera height prior, then
the corrected terrain for the vertical offset. Writes work/lawn/registration.json with the similarity
(model -> campus local) and quality figures, and an overlay of GIS edges in lawn frames for visual verification."""
import json
import math

import numpy as np

from common_ng import NG, ROOT, CAMPUS
from reconstruction import measure as Ms
from atlas_refined import compare as Cm

SRC = ROOT / "data/local_reconstruction/extra/colmap/km_all/kmself2_txt/2"
OUT = NG / "work/lawn"


def read_txt():
    cams, imgs = {}, {}
    for l in (SRC / "cameras.txt").read_text().splitlines():
        if l and not l.startswith("#"):
            p = l.split(); cams[int(p[0])] = (p[1], int(p[2]), int(p[3]), list(map(float, p[4:])))
    L = [l for l in (SRC / "images.txt").read_text().splitlines() if l and not l.startswith("#")]
    for l in L[0::2]:
        p = l.split()
        imgs[p[9]] = {"q": np.array(list(map(float, p[1:5]))), "t": np.array(list(map(float, p[5:8]))), "cam": int(p[8])}
    xyz, err = [], []
    for l in (SRC / "points3D.txt").read_text().splitlines():
        if l and not l.startswith("#"):
            p = l.split(); xyz.append(list(map(float, p[1:4]))); err.append(float(p[7]))
    return cams, imgs, np.array(xyz), np.array(err)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    p = dict(Ms.DEFAULTS)
    cams, imgs, xyz, err = read_txt()
    xyz = xyz[err < np.percentile(err, 90)]
    C, U = [], []
    for im in imgs.values():
        Rw = Ms.qvec2rot(im["q"]); C.append(-Rw.T @ im["t"]); U.append(-Rw.T @ np.array([0, 1, 0]))
    C, U = np.array(C), np.array(U)
    up = U.mean(0); up /= np.linalg.norm(up)
    Rup = Ms._rot_to(up, np.array([0, 1, 0]))
    P, Cu = xyz @ Rup.T, C @ Rup.T
    from scipy.spatial import cKDTree
    dh, _ = cKDTree(Cu[:, [0, 2]]).query(P[:, [0, 2]])
    span = np.linalg.norm(np.ptp(Cu[:, [0, 2]], axis=0))
    below = P[dh < span * 0.05][:, 1]
    below = below[below < Cu[:, 1].mean()]
    ground_y = float(np.percentile(below, 10))
    cam_h = float(np.median(Cu[:, 1]) - ground_y)
    scale0 = p["camera_height_m"] / cam_h
    hp = (P[:, 1] - ground_y) * scale0
    fac = Ms.wall_cells(P[:, [0, 2]], hp, scale0, p)
    c = json.loads((CAMPUS / "campus.json").read_text(encoding="utf-8"))
    import sys
    near = float(sys.argv[1]) if len(sys.argv) > 1 else 1e9          # search window radius around Güney Meydan (150, 70)
    def close(b):
        f = np.array(b["footprint"]); return np.hypot(f[:, 0] - 150, f[:, 1] - 70).min() < near
    scene = {"buildings": [{"footprint": b["footprint"], "insideCampus": True} for b in c["buildings"] if close(b)],
             "paths": [{"points": q["points"]} for q in c["paths"] if q.get("type") != "road" or True]}
    best = None
    for flip in (False, True):          # COLMAP z-forward models can come out mirrored in xz relative to x-east/z-south
        f = fac.copy(); cc = Cu[:, [0, 2]].copy()
        if flip:
            f[:, 1] *= -1; cc[:, 1] *= -1
        reg = Ms.register_to_osm(f, cc, scale0, scene, p)
        reg["flip"] = flip
        print("flip", flip, "peak", round(reg["peak"], 3), "ratio", round(reg["peak_ratio"], 2), "inliers", round(reg["inlier_fraction"], 3), "scale", round(reg["s"] / scale0, 3))
        if best is None or reg["peak"] > best["peak"]:
            best = reg
    reg = best
    # full similarity model -> campus local
    Fz = np.diag([1, 1, -1.0]) if reg["flip"] else np.eye(3)
    R2, s, off, mc = reg["R"], reg["s"], reg["offset"], reg["model_centre"]
    def to_local(X):
        Q = (np.atleast_2d(X) @ Rup.T) @ Fz.T
        xz = ((Q[:, [0, 2]] - mc) @ R2.T) * s + off
        return np.column_stack([xz[:, 0], Q[:, 1] * s, xz[:, 1]])
    Cl = to_local(C)
    ty = np.median(np.array([Cm.terrain_y(x, z) for x, _, z in Cl]) + 1.6 - Cl[:, 1])      # hand-held eye height prior
    resid = []
    M3 = np.zeros((4, 4)); M3[3, 3] = 1
    o = to_local(np.zeros(3))[0]
    A = (to_local(np.eye(3)) - o).T
    M3[:3, :3] = A; M3[:3, 3] = o + [0, ty, 0]
    Cl[:, 1] += ty
    ch = Cl[:, 1] - np.array([Cm.terrain_y(x, z) for x, _, z in Cl])
    out = {"model": str(SRC.relative_to(ROOT)), "images": len(imgs), "points": len(xyz), "facade_cells": len(fac),
           "flip": reg["flip"], "scale_vs_camera_height_prior": round(reg["s"] / scale0, 3), "angle_deg": reg["angle_deg"],
           "peak": round(reg["peak"], 4), "peak_ratio": round(reg["peak_ratio"], 3), "inlier_fraction_1p5m": round(reg["inlier_fraction"], 3),
           "top_candidates": reg["top_candidates"], "matrix_model_to_campus_local": M3.tolist(),
           "camera_height_above_terrain_m_p5_50_95": np.percentile(ch, [5, 50, 95]).round(2).tolist(),
           "camera_centroid_local": Cl.mean(0).round(1).tolist(), "camera_bbox_local": [Cl.min(0).round(1).tolist(), Cl.max(0).round(1).tolist()],
           "accepted_by_measure_rules": bool(reg["peak_ratio"] >= p["min_peak_ratio"] and reg["inlier_fraction"] >= p["min_inlier_fraction"])}
    out["search_window_m"] = near
    (OUT / f"registration_{int(near) if near < 1e8 else 'all'}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    np.save(OUT / "cams_local.npy", Cl)
    print(json.dumps({k: v for k, v in out.items() if k not in ("top_candidates", "matrix_model_to_campus_local")}, indent=1))
    print(reg["top_candidates"])


if __name__ == "__main__":
    main()
