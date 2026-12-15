"""Evidence for the Güney Meydan / passage terrain correction (refined Atlas pilot, 2026-12-14).

1. ground_samples_gis.json: walker-ground samples from the calibrated COLMAP model in the GIS-corrected frame
   (replaces the 2026-12-13 samples, which came from the old Atlas mesh placed with the 0.857 georef and were
   therefore up to ~3 m off horizontally in the passage and absent in Güney Meydan).
   Points within 3.5 m (plan) of the camera path, 0.7-2.2 m below the camera, outside every building footprint;
   1 m cells, 30th percentile height (grass and kerbs bias a median up), >= 3 points per cell.
2. The Güney Meydan basin: GEDTM30 (the game DEM) dips up to 4.3 m below the independent GEM-15 DTM in a blob
   around (120, 57); the photographs show a level square with no steps, and the photographic ground profile
   matches GEM-15 to a constant offset. The patch region is the connected area where GEDTM30 lies more than
   `min_dip_m` below GEM-15 + offset around the square, so only the artefact is lifted.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter, label
from scipy.spatial import cKDTree
from shapely.geometry import MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union

from common import CAMPUS_DIR, DATA_DIR, PIPELINE_DIR, read_json, write_json
from atlas_refined import geometry as g
from atlas_refined.select import t_of

OUTD = DATA_DIR / "atlas_refined" / "terrain"
CFG = PIPELINE_DIR / "config" / "terrain_corrections.json"


def _frame():
    from geospatial.projection import LocalFrame
    o = read_json(CAMPUS_DIR / "campus.json")["origin"]
    return LocalFrame(o["lat"], o["lon"], o["elevation"]), o["elevation"]


def cams_local():
    names = g.views().names
    C = np.array([g.cam_matrices(n)[1] for n in names]) + g.OFFSET
    t = np.array([t_of(n) for n in names])
    return names, C, t


def footprints():
    camp = read_json(CAMPUS_DIR / "campus.json")
    polys = [Polygon(b["footprint"]) for b in camp["buildings"]]
    reg = read_json(DATA_DIR / "processed" / "building_footprints.geojson") if (DATA_DIR / "processed" / "building_footprints.geojson").exists() else None
    return unary_union([p.buffer(0) for p in polys if p.is_valid or p.buffer(0).is_valid])


def ground_samples(max_d=3.5, q=30) -> dict:
    _, C, t = cams_local()
    ids, X, err, tl = g.points3d()
    X = X[(err < 1.5) & (tl >= 3)] + g.OFFSET
    d, i = cKDTree(C[:, [0, 2]]).query(X[:, [0, 2]])
    rel = X[:, 1] - C[i, 1]
    m = (d < max_d) & (rel < -0.7) & (rel > -2.2)
    P, ti = X[m], t[i[m]]
    fp = footprints()
    from shapely.prepared import prep
    pf = prep(fp)
    inside = np.array([pf.contains(Point(x, z)) for x, z in P[:, [0, 2]]])
    P, ti = P[~inside], ti[~inside]
    key = np.floor(P[:, [0, 2]]).astype(int)
    uk, inv = np.unique(key, axis=0, return_inverse=True)
    S, T = [], []
    for k in range(len(uk)):
        sel = inv == k
        if sel.sum() < 3:
            continue
        S.append([uk[k][0] + 0.5, float(np.percentile(P[sel, 1], q)), uk[k][1] + 0.5])
        T.append(float(np.median(ti[sel])))
    S = np.array(S)
    return {"samples": S, "t": np.array(T), "points": int(len(P))}


def gem_sampler():
    from topo.sources import samplers
    fr, e0 = _frame()
    S = samplers(fr, (29.04, 41.075, 29.065, 41.095))
    return (lambda x, z: S["gem15_dtm"](x, z) - e0), (lambda x, z: S["gedtm30"](x, z) - e0), (lambda x, z: S["copernicus_dsm"](x, z) - e0)


def basin(gs: dict, min_dip_m=0.75, seed=(120.0, 57.0), bbox=(50, -40, 200, 130), step=2.0) -> dict:
    gem, ged, _ = gem_sampler()
    S, T = gs["samples"], gs["t"]
    sq = T < 445                                          # Güney Meydan part of the walk (before the passage)
    off = float(np.median(S[sq, 1] - gem(S[sq, 0], S[sq, 2])))
    x0, z0, x1, z1 = bbox
    xs, zs = np.arange(x0, x1 + 1e-6, step), np.arange(z0, z1 + 1e-6, step)
    Xg, Zg = np.meshgrid(xs, zs)
    D = gaussian_filter(gem(Xg, Zg) + off - ged(Xg, Zg), 2.0)
    lab, n = label(D > min_dip_m)
    k = lab[int(round((seed[1] - z0) / step)), int(round((seed[0] - x0) / step))]
    reg = lab == k
    cells = unary_union([box(x - step / 2, z - step / 2, x + step / 2, z + step / 2) for x, z in zip(Xg[reg], Zg[reg])])
    poly = cells if cells.geom_type == "Polygon" else max(cells.geoms, key=lambda p: p.area)
    poly = poly.simplify(1.0)
    resid_gem = S[sq, 1] - (gem(S[sq, 0], S[sq, 2]) + off)
    resid_ged = S[sq, 1] - ged(S[sq, 0], S[sq, 2])
    return {"offset_m": off, "polygon": [[round(x, 2), round(z, 2)] for x, z in poly.exterior.coords],
            "area_m2": round(poly.area), "max_dip_m": round(float(D[reg].max()), 2),
            "photo_vs_gem15_plus_offset_m_p5_50_95": np.percentile(resid_gem, [5, 50, 95]).round(2).tolist(),
            "photo_vs_gedtm30_m_p5_50_95": np.percentile(resid_ged, [5, 50, 95]).round(2).tolist(),
            "photo_samples_on_square": int(sq.sum())}


OLD_SAMPLES = DATA_DIR / "reconstructions" / "seg_TMsyf4WBJ9Q_385-500s" / "ground_samples.json"


def atlas_mesh_samples_regeoreferenced(colmap_S):
    """The 2026-12-13 Atlas-mesh walker-ground samples (old 0.857 georef), moved into the GIS-corrected frame with
    the same similarity as the splats. They reach 6 m from the walk and cover the court; kept only where the
    COLMAP samples have no cell within 1 m. Agreement with COLMAP where both exist is reported."""
    old = np.array(read_json(OLD_SAMPLES)["samples"], float)
    T = g.old_local_to_local(old)
    d, i = cKDTree(colmap_S[:, [0, 2]]).query(T[:, [0, 2]])
    both = d < 1.0
    agree = np.percentile(colmap_S[i[both], 1] - T[both, 1], [5, 50, 95]).round(2).tolist()
    return T[~both], {"overlap_cells": int(both.sum()), "colmap_minus_atlas_mesh_m_p5_50_95": agree, "added": int((~both).sum())}


def level_area_surface_samples(min_points=60, max_spread=0.6, cell=2.0):
    """Mapped level areas (pitches, paved squares) seen from the walk: their surface is the dense lowest layer of
    COLMAP points inside the polygon (the court floor), not the walker ground. Accepted only when that layer holds
    >= min_points and its 10-90 % spread across 3 m cells is <= max_spread (the surface is observed and level)."""
    from shapely.prepared import prep
    sc = read_json(DATA_DIR / "processed" / "scene.json")
    _, C, _ = cams_local()
    ids, X, err, tl = g.points3d()
    X = X[(err < 1.5) & (tl >= 3)] + g.OFFSET
    out, rep = [], []
    for a in sc["areas"]:
        if a["class"] not in ("pitch", "paved"):
            continue
        P = Polygon(a["exterior"])
        if P.area < 100 or min(P.distance(Point(x, z)) for x, _, z in C[::10]) > 30:
            continue
        pp = prep(P.buffer(-0.5))
        Y = X[np.array([pp.contains(Point(x, z)) for x, z in X[:, [0, 2]]])]
        if len(Y) < min_points:
            rep.append({"id": a["id"], "class": a["class"], "points": int(len(Y)), "accepted": False, "reason": "too few points"})
            continue
        h, e = np.histogram(Y[:, 1], bins=np.arange(Y[:, 1].min(), Y[:, 1].max() + 0.25, 0.25))
        # lowest bin holding at least 15 % of the points' peak: the floor, not fences, walls or people
        lo = e[np.nonzero(h >= 0.15 * h.max())[0][0]]
        L = Y[(Y[:, 1] >= lo - 0.25) & (Y[:, 1] <= lo + 0.75)]
        k = np.floor(L[:, [0, 2]] / 3).astype(int)
        u, inv = np.unique(k, axis=0, return_inverse=True)
        n = np.bincount(inv)
        lows = np.array([np.median(L[inv == i, 1]) for i in range(len(u))])
        spread = float(np.percentile(lows[n >= 3], 90) - np.percentile(lows[n >= 3], 10)) if (n >= 3).sum() >= 4 else 99
        ok = len(L) >= min_points and spread <= max_spread
        rep.append({"id": a["id"], "class": a["class"], "name": a.get("name"), "points": int(len(Y)), "floor_points": int(len(L)),
                    "floor_y_median": round(float(np.median(L[:, 1])), 2), "cells_3m": int((n >= 3).sum()),
                    "spread_p10_p90_m": round(spread, 2), "accepted": bool(ok)})
        if ok:
            kk = np.floor(L[:, [0, 2]] / cell).astype(int)
            u2, inv2 = np.unique(kk, axis=0, return_inverse=True)
            for i in range(len(u2)):
                sel = inv2 == i
                if sel.sum() >= 2:
                    out.append([u2[i][0] * cell + cell / 2, float(np.median(L[sel, 1])), u2[i][1] * cell + cell / 2])
    return np.array(out).reshape(-1, 3), rep


def build() -> dict:
    OUTD.mkdir(parents=True, exist_ok=True)
    gs = ground_samples()
    add, agree = atlas_mesh_samples_regeoreferenced(gs["samples"])
    _, C, t = cams_local()
    _, ci = cKDTree(C[:, [0, 2]]).query(add[:, [0, 2]])
    surf, surf_rep = level_area_surface_samples()
    _, si = cKDTree(C[:, [0, 2]]).query(surf[:, [0, 2]]) if len(surf) else (None, np.zeros(0, int))
    # surface samples replace walker/mesh samples inside the accepted areas (a floor seen directly beats a fringe)
    if len(surf):
        from shapely.prepared import prep
        sc = {a["id"]: a for a in read_json(DATA_DIR / "processed" / "scene.json")["areas"]}
        acc = unary_union([Polygon(sc[r["id"]]["exterior"]) for r in surf_rep if r["accepted"]])
        pa = prep(acc)
        keep_add = np.array([not pa.contains(Point(x, z)) for x, _, z in add])
        add, ci = add[keep_add], ci[keep_add]
    gs = {**gs, "samples_colmap": len(gs["samples"]), "samples": np.vstack([gs["samples"], add, surf]),
          "t": np.concatenate([gs["t"], t[ci], t[si]])}
    S = gs["samples"]
    write_json(OUTD / "ground_samples_gis.json", {
        "status": "estimated", "full_m": 4.0, "fade_m": 14.0,
        "source": "calibrated COLMAP model of TMsyf4WBJ9Q 385-500 s in the GIS-corrected frame "
                  "(pipeline/atlas_refined/terrain_fix.py); 1 m cells, 30th percentile of walker-ground points "
                  "within 3.5 m of the path, 0.7-2.2 m below the camera, outside building footprints",
        "vertical_datum": "campus local y; anchored by ty = %.4f to the refined terrain in the passage" % g.TY,
        "points": gs["points"],
        "samples_colmap": gs["samples_colmap"],
        "samples_atlas_mesh_regeoreferenced": agree,
        "level_area_surfaces": surf_rep,
        "samples": [[round(float(a), 2), round(float(b), 2), round(float(c), 2)] for a, b, c in S],
        "walk_time_s": [round(float(x), 2) for x in gs["t"]]})
    sq = np.arange(len(S)) < gs["samples_colmap"]
    b = basin({"samples": S[sq], "t": gs["t"][sq]})
    write_json(OUTD / "guney_basin.json", b)
    return {"samples": len(S), "atlas_mesh": agree, "surfaces": surf_rep, **b}


# --- Codex's topography adapter against the corrected terrain -------------------------------------------------
REGEN_ADAPTER = DATA_DIR / "processed" / "topography_adapter_regenerated.json"


def regenerate_adapter() -> dict:
    """Run Codex's frontend/scripts/import-topography.py UNCHANGED in a staging copy of its inputs, so its
    binding matches the corrected terrain, without writing to frontend/public/infrastructure (Codex-owned).
    exporters.campus_export and guney.build use the result only while the live adapter's binding mismatches."""
    import hashlib
    import shutil
    import subprocess
    import sys
    import tempfile
    root = DATA_DIR.parent
    with tempfile.TemporaryDirectory() as td:
        st = Path(td)
        for rel in ("data/processed/scene.json", "data/processed/topo_features.geojson", "data/processed/terrain_refinement_report.json",
                    "frontend/public/campus/campus.json", "frontend/src/reconstructions/hamlin-washburn-region.json",
                    "frontend/scripts/import-topography.py"):
            (st / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / rel, st / rel)
        c = read_json(root / "frontend/public/campus/campus.json")
        tg = c["terrain"]["modelUrl"]
        (st / "frontend/public/campus" / tg).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(CAMPUS_DIR / tg, st / "frontend/public/campus" / tg)
        (st / "frontend/public/infrastructure").mkdir(parents=True)
        r = subprocess.run([sys.executable, "-X", "utf8", "frontend/scripts/import-topography.py"], cwd=st, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(r.stderr)
        out = read_json(st / "frontend/public/infrastructure/topography.json")
    # recorded-passage: Codex derives it from frontend/src/reconstructions/hamlin-washburn-region.json, whose camera path is
    # in the old 0.857 georeference (about 1 m too high and up to ~2 m off in plan). Replace it with the same walk in the
    # GIS registration, on the corrected terrain (which now follows the photographed ground), and say so.
    rp = recorded_passage_gis()
    for k in out["connections"]:
        if k["id"] == "recorded-passage":
            k["pointsCodexOldGeoref"] = k["points"]
            k["points"] = rp["points"]
            k["source"] = "TMsyf4WBJ9Q 448-500 s camera walk in the GIS-validated registration (data/atlas_refined/candidate/recorded_passage_gis.json)"
            k["evidence"] = (k.get("evidence", "") + " Pipeline replacement 2026-12-14: path and floor heights from the GIS-registered camera walk "
                             "and the photographed ground; Codex's region file still holds the old-georeference path.")
    out["provenance"]["regeneratedBy"] = ("pipeline/atlas_refined/terrain_fix.py: Codex's frontend/scripts/import-topography.py run "
                                          "unchanged on a staging copy after the terrain correction; the live adapter in "
                                          "frontend/public/infrastructure is untouched")
    out["provenance"]["scriptSha256"] = hashlib.sha256((root / "frontend/scripts/import-topography.py").read_bytes()).hexdigest()
    write_json(REGEN_ADAPTER, out)
    return {"stdout": r.stdout.strip(), "connections": len(out["connections"]), "areas": len(out["areas"]),
            "terrainSha256": out["binding"]["terrainSha256"]}


def recorded_passage_gis(t0=448.0, t1=500.0, n=32) -> dict:
    """The passage walk (same window as Codex's region path) in campus coordinates, GIS registration, with the floor
    height under each point taken from the corrected terrain and the photographic ground samples."""
    from atlas_refined import hybrid
    from atlas_refined.terrain_check import after
    tt, P = hybrid.path()
    P = P + g.OFFSET
    ts = np.linspace(t0, t1, n)
    Q = np.column_stack([np.interp(ts, tt, P[:, k]) for k in range(3)])
    hf = after()
    gs = read_json(OUTD / "ground_samples_gis.json")
    S = np.array(gs["samples"])[: gs["samples_colmap"]]
    tree = cKDTree(S[:, [0, 2]])
    floor = []
    for x, y, z in Q:
        d, i = tree.query([x, z], k=6)
        ok = d < 2.0
        floor.append(float(np.median(S[i[ok], 1])) if ok.sum() >= 2 else float(hf.sample(x, z)))
    floor = np.array(floor)
    res = {"_doc": "Camera walk TMsyf4WBJ9Q 448-500 s (campus local metres, GIS-validated registration) for "
                   "frontend/src/reconstructions/hamlin-washburn-region.json validViews.path, and the walking floor under it.",
           "t_s": ts.round(3).tolist(), "camera_path": Q.round(3).tolist(),
           "points": [[round(float(x), 3), round(float(f), 3), round(float(z), 3)] for (x, _, z), f in zip(Q, floor)],
           "camera_height_m_median": round(float(np.median(Q[:, 1] - floor)), 3),
           "camera_height_m_p10_p90": np.percentile(Q[:, 1] - floor, [10, 90]).round(3).tolist(),
           "floor_minus_terrain_m_max_abs": round(float(np.abs(floor - hf.sample(Q[:, 0], Q[:, 2])).max()), 3)}
    write_json(DATA_DIR / "atlas_refined" / "candidate" / "recorded_passage_gis.json", res)
    return res
