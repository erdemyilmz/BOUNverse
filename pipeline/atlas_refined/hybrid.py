"""Hybrid candidate: refined C2 where its refinement converged, the original Atlas splat (cleaned, GIS-aligned) where not.

Both refined runs (C1, C2) are sharp and photographically faithful from the Güney Meydan approach to ~452 s, but
diverged into near-camera floaters in the sunlit Hamlin-Washburn passage and court (both on held-out and on training
views), while the original draft splat of that segment is coherent. Each splat is assigned to the walk-time of the
nearest point on the camera path; splats with t >= SEAM that also lie within NEAR_M (plan) of the passage/court
part of the path come from the original, everything else from C2 (so distant buildings seen from Güney Meydan
keep their sharper refined version). Tested on the 13 held-out frames: a pure time seam gave 16.8 / 14.7 dB
(meydan / passage), 6 m and 12 m corridors 18.1 / 13.4 and 17.1 / 14.0, this rule 17.2 / 14.3.
"""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from atlas_refined import geometry as g, spz
from atlas_refined.select import OUT, t_of

SEAM = 452.0
NEAR_M = 20.0


def path():
    names = g.views().names
    C = np.array([g.cam_matrices(n)[1] for n in names])
    t = np.array([t_of(n) for n in names])
    tt = np.linspace(385, 500, 3000)
    return tt, np.column_stack([np.interp(tt, t, C[:, k]) for k in range(3)])


def compose(refined, original, dst, seam=SEAM, near=NEAR_M) -> dict:
    tt, P = path()
    tree = cKDTree(P)
    seg = cKDTree(P[tt >= seam][:, [0, 2]])
    a, b = spz.read(refined), spz.read(original)
    ta, tb = tt[tree.query(a.xyz)[1]], tt[tree.query(b.xyz)[1]]
    da, db = seg.query(a.xyz[:, [0, 2]])[0], seg.query(b.xyz[:, [0, 2]])[0]
    A, B = a.subset(~((ta >= seam) & (da < near))), b.subset((tb >= seam) & (db < near))
    H = spz.Splats(np.vstack([A.xyz, B.xyz]), np.concatenate([A.alpha, B.alpha]), np.vstack([A.rgb_dc, B.rgb_dc]),
                   np.vstack([A.log_scale, B.log_scale]), np.vstack([A.quat, B.quat]), np.concatenate([A.sh, B.sh]),
                   a.sh_degree, a.frac_bits, a.flags, 2)
    spz.write(H, dst)
    return {"seam_walk_time_s": seam, "original_within_m_of_passage_path": near, "from_refined": len(A), "from_original": len(B), "total": len(H)}


def chunk_to_W(chunk_op: str) -> dict:
    """Similarity mapping an images2PosedRGBD chunk frame onto W, from its camera centres vs the calibrated ones."""
    from common import read_json
    from scipy.spatial.transform import Rotation
    from atlas_refined import atlas_ops
    from atlas_refined.select import OUT
    lo, hi = [float(x.strip(".")) / 1000 for x in chunk_op.split("_")[2:4]]
    tr = read_json(OUT / "selection.json")["train"]
    names = [n for n in tr if lo - 1e-6 <= t_of(n) <= hi + 1e-6]
    posed = read_json(atlas_ops.OPS / chunk_op / "posed_frames.json")
    A = np.array([p["camera"]["extrinsics"]["position"] for p in posed])
    B = np.array([g.camera(n)["extrinsics"]["position"] for n in names])
    ma, mb = A.mean(0), B.mean(0)
    # rotation from the camera orientations (rotation averaging; centres along a nearly straight walk leave the
    # roll about the path undetermined), then scale and translation from the centres
    Rs = [Rotation.from_quat(g.camera(n)["extrinsics"]["quaternion"]) * Rotation.from_quat(p["camera"]["extrinsics"]["quaternion"]).inv()
          for p, n in zip(posed, names)]
    R = Rotation.from_quat(np.array([r.as_quat() for r in Rs])).mean().as_matrix()
    A0, B0 = (R @ (A - ma).T).T, B - mb
    s = float((A0 * B0).sum() / (A0 ** 2).sum())
    t = mb - s * R @ ma
    res = np.linalg.norm((s * (R @ A.T)).T + t - B, axis=1)
    rot = []
    for p, n in zip(posed, names):
        qa = Rotation.from_matrix(R) * Rotation.from_quat(p["camera"]["extrinsics"]["quaternion"])
        qb = Rotation.from_quat(g.camera(n)["extrinsics"]["quaternion"])
        rot.append(np.degrees((qa.inv() * qb).magnitude()))
    return {"s": s, "R": R, "t": t, "centre_rms_m": float(np.sqrt((res ** 2).mean())),
            "rotation_residual_deg_median": float(np.median(rot))}


def to_W(src, dst, T: dict):
    from scipy.spatial.transform import Rotation
    sp = spz.read(src)
    Rr = Rotation.from_matrix(T["R"])
    sp.xyz = T["s"] * Rr.apply(sp.xyz) + T["t"]
    sp.quat = (Rr * Rotation.from_quat(sp.quat)).as_quat()
    sp.log_scale = sp.log_scale + np.log(T["s"])
    spz.write(sp, dst)
