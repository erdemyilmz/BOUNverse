"""Alignment residuals: vertices of the masked multi-video dense mesh (OpenMVS) vs the GIS architecture faces and terrain."""
import json
import numpy as np
import trimesh
from common_ng import NG, asset, load_local, colmap_to_local
from atlas_refined import compare as Cm

pc = trimesh.load(NG / "methodA/mv/a2_mesh.ply", process=False)
P = colmap_to_local(np.asarray(pc.vertices))
out = {}
for b in ("BSC-018", "BSC-021"):
    a = asset(f"arch-{b}")
    ms = [m for n, m in load_local(a["url"], a["position"]) if n.split("_")[-1] in ("stone", "trim", "fascia")]
    m = trimesh.util.concatenate(ms)
    lo, hi = m.bounds[0] - 2, m.bounds[1] + 2
    Q = P[np.all((P > lo) & (P < hi), axis=1)]
    Q = Q[np.random.default_rng(0).permutation(len(Q))[:40000]]
    res = [trimesh.proximity.closest_point(m, Q[i:i + 2000]) for i in range(0, len(Q), 2000)]
    q = np.vstack([r[0] for r in res]); d = np.concatenate([r[1] for r in res]); tri = np.concatenate([r[2] for r in res])
    n = m.face_normals[tri]
    sd = np.einsum("ij,ij->i", Q - q, n)
    k = d < 1.5
    out[b] = {"points_within_1.5m": int(k.sum()), "abs_distance_m_p50_p90": np.percentile(d[k], [50, 90]).round(3).tolist(),
              "signed_m_median(+ = photo surface outside model)": round(float(np.median(sd[k])), 3)}
ty = Cm.terrain_y(P[:, 0], P[:, 2])
dh = P[:, 1] - ty
g = (np.abs(dh) < 1.0)
out["terrain"] = {"points_within_1m_vertical": int(g.sum()), "height_above_terrain_m_p10_50_90": np.percentile(dh[g], [10, 50, 90]).round(3).tolist()}
(NG / "eval/residuals.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
