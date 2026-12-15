"""A/B/C comparison from identical cameras (campus-local, GIS-corrected frame).

A  current detailed architectural models + terrain + every campus asset (campus.json as shipped)
B  original Atlas splat (20261213 draft, 32 frames), re-placed with the same control-point correction so that
   differences come from the reconstruction, not from its old 0.857 placement
C  refined candidate(s)
Cameras: the 13 held-out genuine frames (never sent to Atlas; metrics vs the photo) and designed viewpoints:
frontal, close-up, oblique, reverse-direction, side, and the previously problematic ones (court looking back,
elevated). Ground heights come from the refined terrain; eye height 1.6 m.
"""
from __future__ import annotations

import numpy as np
from scipy.spatial.transform import Rotation

from common import DATA_DIR, PROCESSED_DIR, read_json
from atlas_refined import geometry as g

FOCAL = 640.0       # designed views: ~90 deg horizontal FOV like the action camera


def terrain_y(x, z):
    d = np.load(PROCESSED_DIR / "terrain_detail.npz")
    x0, z0, st, Y = float(d["x0"]), float(d["z0"]), float(d["step"]), d["y"]
    fx, fz = (np.asarray(x) - x0) / st, (np.asarray(z) - z0) / st
    ix, iz = np.floor(fx).astype(int), np.floor(fz).astype(int)
    ax, az = fx - ix, fz - iz
    return (Y[iz, ix] * (1 - ax) * (1 - az) + Y[iz, ix + 1] * ax * (1 - az) + Y[iz + 1, ix] * (1 - ax) * az
            + Y[iz + 1, ix + 1] * ax * az)


def look(name, cam_xz, tgt_xz, eye=1.6, tgt_h=None, cam_h=None):
    cy = float(terrain_y(*cam_xz)) + (eye if cam_h is None else cam_h)
    ty = float(terrain_y(*tgt_xz)) + (eye if tgt_h is None else tgt_h)
    p = np.array([cam_xz[0], cy, cam_xz[1]])
    t = np.array([tgt_xz[0], ty, tgt_xz[1]])
    f = (t - p) / np.linalg.norm(t - p)
    r = np.cross(f, [0, 1, 0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    Rm = np.column_stack([r, u, -f])                     # RUB camera axes in world
    return {"name": name, "position": p.tolist(), "quaternion": Rotation.from_matrix(Rm).as_quat().tolist(),
            "fx": FOCAL, "fy": FOCAL, "cx": 640.0, "cy": 360.0}


def designed() -> list[dict]:
    return [
        look("v01_passage_frontal_washburn", (194.3, 76.5), (198.3, 72.0), tgt_h=4.5),
        look("v02_closeup_hamlin_stone", (204.4, 88.5), (203.1, 90.0), tgt_h=1.9),
        look("v03_oblique_passage_entry", (183.0, 68.0), (206.0, 86.0), tgt_h=4.0),
        look("v04_reverse_from_court", (214.0, 90.5), (192.0, 72.0), tgt_h=3.0),
        look("v05_side_hamlin_nw_face", (168.0, 82.0), (182.0, 94.0), tgt_h=6.0),
        look("v06_meydan_reverse_to_roundabout", (150.0, 70.0), (100.0, 60.0), tgt_h=2.0),
        look("v07_frontal_washburn_nw_face", (182.0, 52.0), (199.0, 57.0), tgt_h=6.0),
        look("v08_passage_forward_walk", (192.5, 73.5), (213.0, 92.0)),
        look("v09_elevated_court_over_passage", (222.0, 106.0), (198.0, 78.0), cam_h=12.0, tgt_h=2.0),
        look("v10_closeup_washburn_entrance", (200.8, 77.4), (202.0, 75.8), tgt_h=1.6),
    ]


def old_splat_transform() -> dict:
    """Spark mesh transform placing the original raw Atlas splat in the corrected campus frame."""
    v = g.views()

    def f(X):
        return g.old_local_to_local(v.atlas_to_local(np.atleast_2d(np.asarray(X, float))))

    o = f(np.zeros(3))[0]
    M = (f(np.eye(3)) - o).T
    s = float(np.cbrt(np.linalg.det(M)))
    return {"position": o.tolist(), "quaternion": Rotation.from_matrix(M / s).as_quat().tolist(), "scale": [s, s, s]}


def skip_assets() -> list[str]:
    data = read_json(g.views().ws.parent.parent.parent / "frontend/public/campus/campus.json")
    ra = read_json(PROCESSED_DIR / "reconstruction_assets.json") if (PROCESSED_DIR / "reconstruction_assets.json").exists() else {}
    ids = [a["id"] for a in data["assets"] if a["id"].startswith("recon-")]
    return ids
