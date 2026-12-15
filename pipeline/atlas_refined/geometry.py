"""Reconstruction world for the refined pilot, cameras in Atlas conventions, and COLMAP point access.

World "W" (the frame the splat is built in): the COLMAP model mapped by the accepted chain
COLMAP -> original Atlas frame -> campus local (architecture.views.Views, georef.json) = "old local", then corrected
by the control-point fit against the official GIS footprints (control.py, alignment/control_points.json):
  x/z: similarity s, R, t (corner rms 5 cm);  y: s * y_old + ty (ty from ground points vs refined terrain).
W = corrected campus local - OFFSET, so W -> campus local is a pure translation. W is metric and y-up.
The accepted georeference of the old splat is not changed.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from scipy.spatial.transform import Rotation

from architecture.views import Views
from atlas_refined.select import GROUP, H, W

FX, FY, CX, CY = 604.79878323384003, 574.82285335575966, 640.0, 360.0
FLIP = np.diag([1.0, -1.0, -1.0])      # RDF <-> RUB camera axes


@lru_cache(maxsize=1)
def views() -> Views:
    return Views(GROUP)


TY = 1.6086          # vertical offset after scaling (median of 14k ground points vs terrain_detail, see report)
OFFSET = np.array([168.0, -13.0, 75.0])


@lru_cache(maxsize=1)
def correction():
    from common import DATA_DIR, read_json
    f = read_json(DATA_DIR / "atlas_refined/alignment/control_points.json")["gis"]
    return f["scale_relative_to_old_georef"], np.array(f["R"]), np.array(f["translation"])


def old_local_to_local(L):
    s, R, t = correction()
    L = np.atleast_2d(L)
    xz = (s * (R @ L[:, [0, 2]].T)).T + t
    return np.column_stack([xz[:, 0], s * L[:, 1] + TY, xz[:, 1]])


def _colmap_to_local(X):
    return old_local_to_local(views().colmap_to_local(np.atleast_2d(X)))


@lru_cache(maxsize=1)
def world() -> dict:
    v = views()
    o = _colmap_to_local(np.zeros((1, 3)))[0]
    M = _colmap_to_local(np.eye(3)) - o                      # rows: images of the COLMAP unit axes
    M = M.T                                                   # columns -> linear map
    s = float(np.cbrt(np.linalg.det(M)))
    Rot = M / s
    assert np.allclose(Rot @ Rot.T, np.eye(3), atol=1e-6) and np.linalg.det(Rot) > 0
    return {"scale": s, "R": Rot, "o_local": o, "offset_local": OFFSET}


def colmap_to_W(X):
    return _colmap_to_local(X) - OFFSET


def W_to_local(X):
    return np.atleast_2d(X) + world()["offset_local"]


def index(name: str) -> int:
    return views().names.index(name)


def camera(name: str) -> dict:
    """Atlas PinholeCamera (RUB, camera-to-world) on the 1280x720 grid for a calibrated frame."""
    v, w = views(), world()
    i = index(name)
    Rc2w = w["R"] @ v.R[i].T                                   # RDF camera -> W
    q = Rotation.from_matrix(Rc2w @ FLIP).as_quat()           # xyzw, RUB
    pos = colmap_to_W(v.C[i])[0]
    return {"extrinsics": {"coordinateSystem": "rub", "position": [float(x) for x in pos],
                           "quaternion": [float(x) for x in q]},
            "intrinsics": {"fx": FX, "fy": FY, "cx": CX, "cy": CY, "width": W, "height": H}}


def cam_matrices(name: str):
    """(R_w2c RDF, centre in W) for projection."""
    v, w = views(), world()
    i = index(name)
    Rc2w = w["R"] @ v.R[i].T
    return Rc2w.T, colmap_to_W(v.C[i])[0]


def project(name: str, X):
    R, C = cam_matrices(name)
    c = (np.atleast_2d(X) - C) @ R.T
    z = c[:, 2]
    return np.column_stack([FX * c[:, 0] / z + CX, FY * c[:, 1] / z + CY]), z


@lru_cache(maxsize=1)
def points3d():
    """COLMAP sparse points (W coordinates), their ids, reprojection error and track length."""
    ids, X, err, tl = [], [], [], []
    for l in (views().ws / "dense/sparse_txt/points3D.txt").read_text().splitlines():
        if not l or l[0] == "#":
            continue
        p = l.split()
        ids.append(int(p[0]))
        X.append([float(p[1]), float(p[2]), float(p[3])])
        err.append(float(p[7]))
        tl.append((len(p) - 8) // 2)
    X = colmap_to_W(np.array(X))
    return np.array(ids), X, np.array(err), np.array(tl)


@lru_cache(maxsize=1)
def observations() -> dict:
    """image name -> (uv on the 1280x720 grid, point3D ids) from the undistorted model."""
    lines = [l for l in (views().ws / "dense/sparse_txt/images.txt").read_text().splitlines() if l and l[0] != "#"]
    out = {}
    for a, b in zip(lines[0::2], lines[1::2]):
        name = a.split()[9]
        p = np.array(b.split(), float).reshape(-1, 3)
        p = p[p[:, 2] >= 0]
        out[name] = (p[:, :2] - [34.0, 5.5], p[:, 2].astype(int))   # dense grid -> 1280x720 crop
    return out


def local_to_old_local(L):
    s, R, t = correction()
    L = np.atleast_2d(L)
    xz = (R.T @ ((L[:, [0, 2]] - t).T)).T / s
    return np.column_stack([xz[:, 0], (L[:, 1] - TY) / s, xz[:, 1]])
