"""Per-building rigid refinement between the photographic reconstruction and the GIS architecture model.
Point-to-plane ICP of the masked multi-video dense mesh vertices (photo frame, campus local) onto the model's
stone/trim/fascia faces, robust (Huber) weights, rotation restricted to yaw + small tilt, translation free.
The model (GIS geometry) is never moved: the result T maps photo-frame points onto the model, and the projector
uses its inverse to look up model texels in the photos (so windows and openings in the photos land on the model's
openings). Writes work/align/<B>.json with T, residuals before/after."""
import json
import sys
import numpy as np
import trimesh
from common_ng import NG, asset, load_local, colmap_to_local

OUT = NG / "work/align"


def solve(P, Q, N, w):
    # minimise sum w ((R P + t - Q) . N)^2 with small-angle R = I + [a]x
    A = np.hstack([np.cross(P, N), N]); b = np.einsum("ij,ij->i", Q - P, N)
    W = w[:, None]
    x = np.linalg.lstsq(A * np.sqrt(W), b * np.sqrt(w), rcond=None)[0]
    a, t = x[:3], x[3:]
    th = np.linalg.norm(a)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    R = np.eye(3) + (np.sin(th) / th if th > 1e-12 else 1) * K + ((1 - np.cos(th)) / th**2 if th > 1e-12 else 0.5) * K @ K
    return R, t


def main(b):
    OUT.mkdir(parents=True, exist_ok=True)
    a = asset(f"arch-{b}")
    ms = [m for n, m in load_local(a["url"], a["position"]) if n.split("_")[-1] in ("stone", "trim", "fascia")]
    M = trimesh.util.concatenate(ms)
    V = colmap_to_local(np.asarray(trimesh.load(NG / "methodA/mv/a2_mesh.ply", process=False).vertices))
    lo, hi = M.bounds[0] - 1.5, M.bounds[1] + 1.5
    P0 = V[np.all((V > lo) & (V < hi), axis=1)]
    P0 = P0[np.random.default_rng(1).permutation(len(P0))[:30000]]
    T = np.eye(4); hist = []
    for it in range(12):
        P = P0 @ T[:3, :3].T + T[:3, 3]
        res = [trimesh.proximity.closest_point(M, P[i:i + 2000]) for i in range(0, len(P), 2000)]
        Q = np.vstack([r[0] for r in res]); d = np.concatenate([r[1] for r in res]); tri = np.concatenate([r[2] for r in res])
        N = M.face_normals[tri]
        sd = np.einsum("ij,ij->i", P - Q, N)
        k = d < (1.0 if it < 4 else 0.5)
        hist.append({"iter": it, "inliers": int(k.sum()), "median_abs_m": round(float(np.median(np.abs(sd[k]))), 4),
                     "median_signed_m": round(float(np.median(sd[k])), 4)})
        r = np.abs(sd[k]); w = np.where(r < 0.1, 1.0, 0.1 / r)
        R, t = solve(P[k], Q[k], N[k], w)
        # constrain: keep vertical axis (no tilt beyond what data supports): project R to yaw only
        yaw = np.arctan2(R[0, 2], R[2, 2])
        Ry = np.array([[np.cos(yaw), 0, np.sin(yaw)], [0, 1, 0], [-np.sin(yaw), 0, np.cos(yaw)]])
        c = P[k].mean(0)
        tt = t + (R - Ry) @ c                                               # rotation about the cloud centre
        J = (N[k] * w[:, None]).T @ N[k]; ev, evec = np.linalg.eigh(J)       # translation observability
        good = ev > 0.15 * ev.max()
        tt = evec[:, good] @ (evec[:, good].T @ tt)                           # drop sliding directions
        Ti = np.eye(4); Ti[:3, :3] = Ry; Ti[:3, 3] = tt
        T = Ti @ T
    out = {"building": b, "T_photo_to_model": T.round(6).tolist(), "translation_m": T[:3, 3].round(3).tolist(),
           "yaw_deg": round(float(np.degrees(np.arctan2(T[0, 2], T[2, 2]))), 3), "history": [hist[0], hist[-1]],
           "note": "signed residual median expected > 0: real walls carry relief (sills, rustication, pilasters) in front of the model planes"}
    (OUT / f"{b}.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "T_photo_to_model"}))


if __name__ == "__main__":
    for b in sys.argv[1:]:
        main(b)
