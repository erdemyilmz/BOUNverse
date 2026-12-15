"""Registered extra cameras (other videos) in the W frame, with registration quality.
read(name) -> list of dicts: image, video, t_s, camera params, R_w2c (RDF, W), C (W), n_obs, reproj_med_px."""
from __future__ import annotations

import numpy as np
from scipy.spatial.transform import Rotation

from common import DATA_DIR
from atlas_refined import geometry as g

EX = DATA_DIR / "local_reconstruction/extra"
FPS = {"KM": 3.0, "KM2": 2.0, "HW": 3.0}
T0 = {"KM": 1436.0, "KM2": 1140.0, "HW": 1080.0}
VIDEO = {"KM": "kmAyQmmXuNQ", "KM2": "kmAyQmmXuNQ", "HW": "HWS0S5J4CrM"}


def _cams(txt):
    out = {}
    for l in (txt / "cameras.txt").read_text().splitlines():
        if l and l[0] != "#":
            p = l.split()
            out[int(p[0])] = {"model": p[1], "w": int(p[2]), "h": int(p[3]), "params": [float(x) for x in p[4:]]}
    return out


def _pts(txt):
    P = {}
    for l in (txt / "points3D.txt").read_text().splitlines():
        if l and l[0] != "#":
            p = l.split()
            P[int(p[0])] = [float(p[1]), float(p[2]), float(p[3])]
    return P


def _distort(xn, k):
    k1, k2, p1, p2 = k
    x, y = xn[:, 0], xn[:, 1]
    r2 = x * x + y * y
    rad = 1 + k1 * r2 + k2 * r2 * r2
    return np.column_stack([x * rad + 2 * p1 * x * y + p2 * (r2 + 2 * x * x),
                            y * rad + p1 * (r2 + 2 * y * y) + 2 * p2 * x * y])


def read(name: str, prefixes=("KM", "KM2", "HW")):
    txt = EX / "colmap" / name / "sparse_txt"   # written by register_extra (last mode run)
    cams, P = _cams(txt), _pts(txt)
    w = g.world()
    lines = [l for l in (txt / "images.txt").read_text().splitlines() if l and l[0] != "#"]
    out = []
    for a, b in zip(lines[0::2], lines[1::2]):
        p = a.split()
        img = p[9]
        pre = img.split("/")[0]
        if pre not in prefixes:
            continue
        qw, qx, qy, qz = map(float, p[1:5])
        t = np.array(list(map(float, p[5:8])))
        Rc = Rotation.from_quat([qx, qy, qz, qw]).as_matrix()          # colmap w2c
        Cc = -Rc.T @ t
        obs = np.array(b.split(), float).reshape(-1, 3)
        obs = obs[obs[:, 2] >= 0]
        cam = cams[int(p[8])]
        fx, fy, cx, cy = cam["params"][:4]
        X = np.array([P[int(i)] for i in obs[:, 2] if int(i) in P]) if len(obs) else np.zeros((0, 3))
        err = np.nan
        if len(X):
            c = (X - Cc) @ Rc.T
            uv = _distort(c[:, :2] / c[:, 2:3], cam["params"][4:8]) * [fx, fy] + [cx, cy]
            err = float(np.median(np.linalg.norm(uv - obs[:len(X), :2], axis=1)))
        Rc2w = w["R"] @ Rc.T
        idx = int(img.split("_")[-1].split(".")[0])
        out.append({"image": img, "video": VIDEO[pre], "prefix": pre, "t_s": T0[pre] + (idx - 1) / FPS[pre],
                    "camera": cam, "R_w2c": Rc2w.T, "C": g.colmap_to_W(Cc)[0], "n_obs": int(len(obs)),
                    "reproj_med_px": err})
    return out


if __name__ == "__main__":
    import sys
    r = read(sys.argv[1] if len(sys.argv) > 1 else "km_hw")
    for c in r:
        f = c["R_w2c"][2]
        print(f'{c["image"]:14s} t={c["t_s"]:7.1f} C=({c["C"][0]:6.1f},{c["C"][1]:5.1f},{c["C"][2]:6.1f}) '
              f'yaw={np.degrees(np.arctan2(f[0], -f[2])):6.0f} obs={c["n_obs"]:4d} err={c["reproj_med_px"]:.2f}')
