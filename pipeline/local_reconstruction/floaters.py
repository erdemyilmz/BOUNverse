"""Floater removal for locally trained splats, tuned so the held-out photographs do not get worse.

Uses the evidence the pilot already has (atlas_refined: sky masks and depth maps of the training views):
  free space  - centre lies clearly in front of the observed surface (z < 0.85 * depth and > 1.5 m in front) in
                >= 2 views and >= 50 % of the views with valid depth;
  sky         - centre projects into masked sky in >= 2 views and >= 50 % of the views that see it;
  giants      - within 60 m of the walk and longest axis > 3 m (smeared near-camera blobs).
Unlike atlas_refined.clean it keeps low-opacity splats and does not clamp anisotropy (both cost ~1 dB on Brush
output, which relies on many faint splats).    sparse free space (--reg=NAME) - keypoint rays of every camera in an extended registration, including the
                other videos (see sparse_free_space).
usage: python -m local_reconstruction.floaters IN.spz OUT.spz [MIN_VIEWS] [--reg=km_hw]"""
import json
import sys

import cv2
import numpy as np
from scipy.spatial import cKDTree

from atlas_refined import clean as AC, geometry as g, spz
from atlas_refined.select import H, W


def sparse_free_space(sp, reg, radius=6, front_frac=0.8, front_m=1.0):
    """Free-space evidence from every camera of an extended registration (pilot + other videos): each COLMAP
    keypoint with a triangulated point is a ray of known depth; a splat that projects within `radius` px of such a
    keypoint and lies clearly in front of it (z < front_frac * depth - front_m) sits in space that camera saw through.
    Returns (hits, covered) per splat."""
    from scipy.spatial.transform import Rotation
    from local_reconstruction import extra_cams as XC
    txt = XC.EX / "colmap" / reg / "sparse_txt"
    cams = XC._cams(txt)
    P = {}
    for l in (txt / "points3D.txt").read_text().splitlines():
        if l and l[0] != "#":
            q = l.split()
            if float(q[7]) < 2.0:
                P[int(q[0])] = (float(q[1]), float(q[2]), float(q[3]))
    w = g.world()
    n0 = len(sp)
    hits = np.zeros(n0, np.int16); cov = np.zeros(n0, np.int16)
    lines = [l for l in (txt / "images.txt").read_text().splitlines() if l and l[0] != "#"]
    for a, b in zip(lines[0::2], lines[1::2]):
        q = a.split()
        cam = cams[int(q[8])]
        qw, qx, qy, qz = map(float, q[1:5])
        Rc = Rotation.from_quat([qx, qy, qz, qw]).as_matrix()
        Cc = -Rc.T @ np.array(list(map(float, q[5:8])))
        R = (w["R"] @ Rc.T).T                       # W -> camera
        C = g.colmap_to_W(Cc)[0]
        obs = np.array(b.split(), float).reshape(-1, 3)
        obs = obs[(obs[:, 2] >= 0)]
        obs = obs[[int(i) in P for i in obs[:, 2]]]
        if len(obs) < 20:
            continue
        X = g.colmap_to_W(np.array([P[int(i)] for i in obs[:, 2]]))
        dk = ((X - C) @ R.T)[:, 2]
        fx, fy, cx, cy = cam["params"][:4]
        W_, H_ = cam["w"], cam["h"]
        # keypoint depth discs, nearest surface wins (distortion ignored: discs are generous)
        D = np.full((H_, W_), np.inf, np.float32)
        for (u, v, _), d in sorted(zip(obs, dk), key=lambda t: -t[1]):
            if d > 0:
                cv2.circle(D, (int(round(u)), int(round(v))), radius, float(d), -1)
        Pc = (sp.xyz - C) @ R.T
        z = Pc[:, 2]
        ok = z > 0.3
        u = np.full(n0, -1); v = np.full(n0, -1)
        u[ok] = np.round(fx * Pc[ok, 0] / z[ok] + cx).astype(int)
        v[ok] = np.round(fy * Pc[ok, 1] / z[ok] + cy).astype(int)
        ins = ok & (u >= 0) & (u < W_) & (v >= 0) & (v < H_)
        ii = np.where(ins)[0]
        dd = D[v[ins], u[ins]]
        fin = np.isfinite(dd)
        cov[ii[fin]] += 1
        hits[ii[fin & (z[ins] < front_frac * dd - front_m)]] += 1
    return hits, cov


def run(src, dst, step=2, min_hits=2, giant_m=3.0, min_views=0, reg=None) -> dict:
    sp = spz.read(src)
    n0 = len(sp)
    sky = np.zeros(n0, np.int16); vis = np.zeros(n0, np.int16)
    front = np.zeros(n0, np.int16); dvis = np.zeros(n0, np.int16)
    for (n, R, C, m, d) in AC._views(step):
        P = (sp.xyz - C) @ R.T
        z = P[:, 2]
        ok = z > 0.3
        u = np.full(n0, -1); v = np.full(n0, -1)
        u[ok] = np.round(g.FX * P[ok, 0] / z[ok] + g.CX).astype(int)
        v[ok] = np.round(g.FY * P[ok, 1] / z[ok] + g.CY).astype(int)
        ins = ok & (u >= 0) & (u < W) & (v >= 0) & (v < H)
        ii = np.where(ins)[0]
        dd = d[v[ins], u[ins]]
        sk = m[v[ins], u[ins]]
        valid = np.isfinite(dd)
        occl = valid & (z[ins] > dd * 1.15 + 0.5)
        vis[ii[~occl]] += 1
        sky[ii[sk & ~occl]] += 1
        dvis[ii[valid]] += 1
        front[ii[valid & (z[ins] < 0.85 * dd) & (dd - z[ins] > 1.5)]] += 1
    cams = np.array([g.cam_matrices(n)[1] for n in g.views().names])
    dpath = cKDTree(cams).query(sp.xyz, k=1)[0]
    r_free = (front >= min_hits) & (front * 2 >= dvis)
    r_sky = (sky >= min_hits) & (sky * 2 >= vis)
    r_giant = (dpath < 60) & (np.exp(sp.log_scale).max(1) > giant_m)
    # weakly observed: the centre is inside fewer than `min_views` training frusta (all calibrated cameras) -> only
    # ever seen at grazing frame edges; these are the smeared blobs that fill reverse / oblique views
    seen = np.zeros(n0, np.int16)
    for n in g.views().names:
        R, C = g.cam_matrices(n)
        P = (sp.xyz - C) @ R.T
        z = P[:, 2]
        with np.errstate(divide="ignore", invalid="ignore"):
            u = g.FX * P[:, 0] / z + g.CX; v = g.FY * P[:, 1] / z + g.CY
        seen += ((z > 0.3) & (u >= 0) & (u < W) & (v >= 0) & (v < H)).astype(np.int16)
    r_unseen = seen < min_views
    r_sparse = np.zeros(n0, bool)
    if reg:
        sh, sc = sparse_free_space(sp, reg)
        r_sparse = (sh >= min_hits) & (sh * 2 >= sc)
    keep = ~(r_free | r_sky | r_giant | r_unseen | r_sparse)
    spz.write(sp.subset(keep), dst)
    return {"input": n0, "removed_free_space": int(r_free.sum()), "removed_sky": int((r_sky & ~r_free).sum()),
            "removed_giants": int((r_giant & ~r_free & ~r_sky).sum()),
            "removed_weakly_observed": int((r_unseen & ~r_giant & ~r_free & ~r_sky).sum()), "min_views": min_views,
            "removed_sparse_free_space": int((r_sparse & ~r_free & ~r_sky & ~r_giant & ~r_unseen).sum()),
            "sparse_registration": reg, "output": int(keep.sum())}


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    reg = next((x.split("=", 1)[1] for x in sys.argv[1:] if x.startswith("--reg=")), None)
    print(json.dumps(run(a[0], a[1], min_views=int(a[2]) if len(a) > 2 else 0, reg=reg)))
