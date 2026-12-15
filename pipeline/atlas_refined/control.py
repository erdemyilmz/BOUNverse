"""Control points and scale investigation for the TMsyf4WBJ9Q 385-500 s reconstruction.

Reconstruction side (COLMAP sparse points, 0.6-0.8 px reprojection, expressed in the old georef "current local"
frame): four building faces are segmented around seed lines and fitted by RANSAC in x/z:
  W_SW Washburn passage face, W_NW Washburn north-west face, H_NE Hamlin passage face, H_NW Hamlin north-west face.
Control points: Washburn W corner = W_SW x W_NW, Hamlin N corner = H_NE x H_NW, Washburn S corner = end of W_SW
(the facade ends against open sky in frames 466-472 s, so its texture, and the sparse points, stop at the corner).
Map side: university GIS footprints (official) and, for comparison, OSM.
A 2D similarity is fitted on the corners (+ point-to-line terms for the four faces); leave-one-out residuals and
independent scale cues (passage gap, camera height, quad footway ICP) are reported. Nothing is assumed correct.
"""
from __future__ import annotations

import numpy as np

from common import DATA_DIR, read_json, write_json
from atlas_refined import geometry as g, topview as tv

OUT = DATA_DIR / "atlas_refined" / "alignment"
SEEDS = {"W_SW": ((192, 67), (211, 84), 1.5), "W_NW": ((194, 69), (214, 50), 1.5),
         "H_NE": ((195, 82), (219, 100), 1.5), "H_NW": ((196, 83), (175, 104), 2.0)}
# map corners (GIS vertex ids from building_footprints.geojson, registry role) and OSM equivalents
MAP = {"gis": {"W_corner": (191.2, 65.6), "N_corner_hamlin": (191.3, 79.4), "S_corner": (205.4, 78.4),
               "lines": {"W_SW": ((191.2, 65.6), (205.4, 78.4)), "W_NW": ((191.2, 65.6), (207.7, 49.2)),
                         "H_NE": ((191.3, 79.4), (214.9, 100.5)), "H_NW": ((191.3, 79.4), (168.6, 105.1))}},
       "osm": {"W_corner": (189.2, 64.3), "N_corner_hamlin": (189.8, 77.0), "S_corner": (204.7, 77.9),
               "lines": {"W_SW": ((189.2, 64.3), (204.7, 77.9)), "W_NW": ((189.2, 64.3), (199.0, 58.3)),
                         "H_NE": ((189.8, 77.0), (216.9, 100.5)), "H_NW": ((189.8, 77.0), (166.2, 104.1))}}}


def _ransac_line(P, it=2000, tol=0.25, rng=np.random.default_rng(0)):
    best = None
    for _ in range(it):
        a, b = P[rng.choice(len(P), 2, replace=False)]
        d = b - a
        if np.linalg.norm(d) < 2:
            continue
        d = d / np.linalg.norm(d)
        nrm = np.array([-d[1], d[0]])
        inl = np.abs((P - a) @ nrm) < tol
        if best is None or inl.sum() > best.sum():
            best = inl
    Q = P[best]
    c = Q.mean(0)
    u, s, vt = np.linalg.svd(Q - c)
    d = vt[0]
    res = (Q - c) @ np.array([-d[1], d[0]])
    return c, d, best, float(np.sqrt((res ** 2).mean()))


def _intersect(c1, d1, c2, d2):
    A = np.column_stack([d1, -d2])
    t = np.linalg.solve(A, c2 - c1)
    return c1 + t[0] * d1


def _sim2(src, dst, w=None):
    w = np.ones(len(src)) if w is None else w
    ms, md = (w[:, None] * src).sum(0) / w.sum(), (w[:, None] * dst).sum(0) / w.sum()
    A, B = src - ms, dst - md
    H = (w[:, None] * B).T @ A
    U, S, Vt = np.linalg.svd(H)
    D = np.diag([1, np.sign(np.linalg.det(U @ Vt))])
    R = U @ D @ Vt
    s = np.trace(np.diag(S) @ D) / (w * (A ** 2).sum(1)).sum()
    return s, R, md - s * R @ ms


def walls():
    ids, X, err, tl = g.points3d()
    L = g.local_to_old_local(g.W_to_local(X))
    cams = g.local_to_old_local(g.W_to_local(np.array([g.cam_matrices(n)[1] for n in g.views().names])))
    yg = np.median(cams[:, 1]) - 1.14
    good = (err < 1.2) & (tl >= 5) & (L[:, 1] > yg + 2.5) & (L[:, 1] < yg + 16)
    P = L[good][:, [0, 2]]
    out = {}
    for k, (a, b, tol) in SEEDS.items():
        a, b = np.array(a, float), np.array(b, float)
        d = (b - a) / np.linalg.norm(b - a)
        n = np.array([-d[1], d[0]])
        t = (P - a) @ d
        m = (np.abs((P - a) @ n) < tol) & (t > -2) & (t < np.linalg.norm(b - a) + 2)
        c, dd, inl, rms = _ransac_line(P[m])
        if dd @ d < 0:
            dd = -dd
        Q = P[m][inl]
        tt = (Q - c) @ dd
        out[k] = {"c": c, "d": dd, "n_points": int(inl.sum()), "rms_m_old": rms, "t_range": np.percentile(tt, [1, 99]),
                  "pts": Q}
    return out, cams, yg


def fit(source: str = "gis") -> dict:
    W, cams, yg = walls()
    mp = MAP[source]
    rc = {"W_corner": _intersect(W["W_SW"]["c"], W["W_SW"]["d"], W["W_NW"]["c"], W["W_NW"]["d"]),
          "N_corner_hamlin": _intersect(W["H_NE"]["c"], W["H_NE"]["d"], W["H_NW"]["c"], W["H_NW"]["d"]),
          "S_corner": W["W_SW"]["c"] + W["W_SW"]["t_range"][1] * W["W_SW"]["d"]}
    keys = list(rc)
    src = np.array([rc[k] for k in keys])
    dst = np.array([mp[k] for k in keys], float)
    s, R, t = _sim2(src, dst)
    pred = (s * (R @ src.T)).T + t
    corner_res = {k: float(np.linalg.norm(pred[i] - dst[i])) for i, k in enumerate(keys)}
    # leave-one-out: fit on two corners + the face lines, predict the third
    loo = {}
    for i, k in enumerate(keys):
        o = [j for j in range(len(keys)) if j != i]
        s2, R2, t2 = _sim2(src[o], dst[o])
        loo[k] = {"scale": float(s2), "residual_m": float(np.linalg.norm((s2 * R2 @ src[i]) + t2 - dst[i]))}
    # point-to-line residuals of every face after the fit
    faces = {}
    for k, w in W.items():
        a, b = (np.array(p, float) for p in mp["lines"][k])
        d = (b - a) / np.linalg.norm(b - a)
        n = np.array([-d[1], d[0]])
        Q = (s * (R @ w["pts"].T)).T + t
        r = (Q - a) @ n
        faces[k] = {"points": w["n_points"], "line_rms_reconstruction_m": round(w["rms_m_old"] * s, 3),
                    "offset_to_map_line_median_m": round(float(np.median(r)), 3),
                    "angle_to_map_deg": round(float(np.degrees(np.arccos(abs(np.clip((R @ w["d"]) @ d, -1, 1))))), 2)}
    # independent cues
    gap_rec = abs((W["W_SW"]["c"] - W["H_NE"]["c"]) @ np.array([-W["H_NE"]["d"][1], W["H_NE"]["d"][0]]))
    a, b = (np.array(p, float) for p in mp["lines"]["H_NE"])
    dm = (b - a) / np.linalg.norm(b - a)
    gap_map = abs((np.array(mp["lines"]["W_SW"][0]) - a) @ np.array([-dm[1], dm[0]]))
    return {"source": source, "scale_relative_to_old_georef": float(s), "rotation_deg": float(np.degrees(np.arctan2(R[1, 0], R[0, 0]))),
            "translation": t.tolist(), "R": R.tolist(),
            "reconstruction_corners_old_local": {k: np.round(v, 3).tolist() for k, v in rc.items()},
            "map_corners": {k: list(mp[k]) for k in keys},
            "corner_residuals_m": corner_res, "corner_rms_m": float(np.sqrt(np.mean(np.square(list(corner_res.values()))))),
            "leave_one_out": loo, "faces": faces,
            "passage_gap": {"reconstruction_old_m": float(gap_rec), "map_m": float(gap_map),
                            "implied_scale": float(gap_map / gap_rec)}}


def report() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    W, cams, yg = walls()
    res = {"gis": fit("gis"), "osm": fit("osm")}
    # camera height above the reconstructed ground under the cameras (old georef units)
    ids, X, err, tl = g.points3d()
    L = g.local_to_old_local(g.W_to_local(X))
    hs = []
    for c in cams[::5]:
        m = (np.hypot(L[:, 0] - c[0], L[:, 2] - c[2]) < 2.0) & (L[:, 1] < c[1] - 0.5) & (err < 1.5)
        if m.sum() > 10:
            hs.append(c[1] - np.percentile(L[m, 1], 50))
    h_old = float(np.median(hs))
    quad = np.load(DATA_DIR / "guney_meydan/tm_icp_1.226.npy")[0]
    res["independent_scale_cues"] = {
        "camera_height_old_units_m": h_old,
        "camera_height_if_gis_scale_m": h_old * res["gis"]["scale_relative_to_old_georef"],
        "quad_footway_icp_scale_relative_to_old": float(quad),
        "note": "handheld/chest action camera; 1.2-1.6 m is plausible, which favours a scale near 1.1-1.4x the old georef"}
    res["old_georef_scale"] = read_json(g.views().ws / "georef.json")["scale"]
    write_json(OUT / "control_points.json", res)
    # diagram
    c = tv.Canvas(160, 230, 35, 115, 12)
    for props, P in tv.footprints():
        c.poly(P, (255, 0, 0) if props["role"] == "registry" else (0, 160, 0), 1)
    f = res["gis"]
    R, s, t = np.array(f["R"]), f["scale_relative_to_old_georef"], np.array(f["translation"])
    for k, w in W.items():
        c.points((s * (R @ w["pts"].T)).T + t, (60, 60, 60), 1)
    for k, v in f["reconstruction_corners_old_local"].items():
        p = s * (R @ np.array(v)) + t
        c.points([p], (0, 0, 255), 4)
        c.text(p + [1, -1], f"{k} {f['corner_residuals_m'][k]:.2f} m", (0, 0, 255), 0.4)
    c.poly(((s * (R @ cams[:, [0, 2]].T)).T + t), (0, 140, 255), 1, False)
    c.save(OUT / "control_points_gis_fit.png")
    return res
