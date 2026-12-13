"""Local terrain refinement for the focus areas (Anderson Hall, Güney Meydan, Hamlin–Washburn passage).

What this is: a 1 m terrain patch built from the 8 m game heightfield (itself from the 30 m GEDTM30
terrain model), corrected only where there is evidence:

  provenance 0  dem_interpolated   the 30 m terrain model resampled; NOT higher-resolution data
  provenance 1  photogrammetric    within the aligned Atlas reconstruction ground samples (estimated)
  provenance 2  constructed_level  inside a mapped walkway, stair or pitch: constructed surfaces are level
                                   across their width and follow a smoothed (or, for stairs, uniform)
                                   gradient along their length (inferred)
  provenance 3  bank               transition between a constructed surface and the surrounding slope
  provenance 4  retaining_wall     near-vertical step where a bank would be steeper than `wall_slope_deg`
                                   (inferred; no wall is mapped in OSM or the university GIS)

Nothing here is survey data. Absolute elevations remain those of the 30 m model (± several metres); what
improves is the local shape: flat walkway cross-sections, continuous stair flights, level courts and
explicit level changes at their edges. Config: config/topo_refinement.json.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter1d
from shapely.geometry import LineString, Point, Polygon, box
from shapely.prepared import prep

from common import PIPELINE_DIR, PROCESSED_DIR, log, read_json, write_json
from geospatial.terrain import Heightfield, conform_to_ground_samples

CFG_PATH = PIPELINE_DIR / "config" / "topo_refinement.json"
DETAIL_PATH = PROCESSED_DIR / "terrain_detail.npz"
REPORT_PATH = PROCESSED_DIR / "terrain_refinement_report.json"
PROV = {0: "dem_interpolated", 1: "photogrammetric", 2: "constructed_level", 3: "bank", 4: "retaining_wall"}
WALK = {"footway", "path", "pedestrian", "steps", "cycleway", "service", "track", "road"}


class DetailedHeightfield(Heightfield):
    """Heightfield whose `sample` uses the 1 m detail patch inside its extent."""
    detail: Heightfield | None = None

    @classmethod
    def wrap(cls, hf: Heightfield, detail: Heightfield | None):
        o = cls(hf.x0, hf.z0, hf.step, hf.y, hf.sea_mask)
        o.detail = detail
        return o

    def sample(self, x, z):
        base = Heightfield.sample(self, x, z)
        d = self.detail
        if d is None:
            return base
        x = np.asarray(x, float)
        z = np.asarray(z, float)
        x0, z0, x1, z1 = d.extent
        inside = (x >= x0) & (x <= x1) & (z >= z0) & (z <= z1)
        if not np.any(inside):
            return base
        return np.where(inside, Heightfield.sample(d, x, z), base)


def _grid_extent(hf, ext):
    """Snap the requested extent outwards to base grid lines so the patch boundary lies on base-mesh edges."""
    x0 = hf.x0 + math.floor((ext[0] - hf.x0) / hf.step) * hf.step
    z0 = hf.z0 + math.floor((ext[1] - hf.z0) / hf.step) * hf.step
    x1 = hf.x0 + math.ceil((ext[2] - hf.x0) / hf.step) * hf.step
    z1 = hf.z0 + math.ceil((ext[3] - hf.z0) / hf.step) * hf.step
    return x0, z0, x1, z1


def _profile(line: LineString, sampler, step=1.0, sigma_m=3.0, uniform=False):
    n = max(2, int(math.ceil(line.length / step)) + 1)
    s = np.linspace(0, line.length, n)
    pts = np.array([line.interpolate(v).coords[0] for v in s])
    y = sampler(pts[:, 0], pts[:, 1]).astype(float)
    if uniform:
        y = y[0] + (y[-1] - y[0]) * s / max(line.length, 1e-9)
    elif sigma_m > 0 and n > 3:
        y = gaussian_filter1d(y, sigma_m / step, mode="nearest")
    return s, y


def refine(hf: Heightfield, scene_like: dict, ground_samples: list, cfg_override: dict | None = None):
    """Return (DetailedHeightfield, detail Heightfield, report). scene_like needs paths, areas, buildings."""
    cfg = read_json(CFG_PATH)
    if cfg_override:
        cfg.update(cfg_override)
    if not cfg.get("enabled", True):
        return DetailedHeightfield.wrap(hf, None), None, {"enabled": False}
    st = cfg["step_m"]
    x0, z0, x1, z1 = _grid_extent(hf, cfg["extent_xz"])
    xs = np.arange(x0, x1 + 1e-6, st)
    zs = np.arange(z0, z1 + 1e-6, st)
    X, Z = np.meshgrid(xs, zs)
    y_dem = hf.sample(X, Z).astype(float)          # base heightfield (incl. its 8 m recon conform)
    prov = np.zeros(X.shape, np.uint8)

    # 1. photogrammetric ground at 1 m (same weights as the base conform, finer grid)
    det = Heightfield(float(x0), float(z0), float(st), y_dem.astype(np.float32), np.zeros(X.shape, bool))
    recon_w = np.zeros(X.shape)
    if ground_samples:
        S = np.asarray(ground_samples, float)
        from scipy.spatial import cKDTree
        d, _ = cKDTree(S[:, [0, 2]]).query(np.column_stack([X.ravel(), Z.ravel()]))
        d = d.reshape(X.shape)
        full, fade = cfg["recon_full_m"], cfg["recon_fade_m"]
        a = np.clip(1 - (d - full) / fade, 0, 1)
        recon_w = a * a * (3 - 2 * a)
        conform_to_ground_samples(det, S, full, fade)
        prov[recon_w > 0.5] = 1
    y0 = det.y.astype(float)
    sampler0 = lambda x, z: Heightfield.sample(det, x, z)  # noqa: E731

    # 2. constructed surfaces: corridors (walkways, stairs) and level areas (pitches)
    W = np.zeros(X.shape)        # max weight
    acc = np.zeros(X.shape)      # weighted target sum
    wsum = np.zeros(X.shape)
    corridors, flats, walls = [], [], []
    cores, level_masks = [], []
    patch_box = box(x0, z0, x1, z1)
    pc = cfg["corridors"]
    # levels of pitches measured by the reconstruction (walkways along them share the terrace level)
    pre_levels = []
    for a in scene_like.get("areas", []):
        if a["class"] in cfg["level_area_classes"] and ground_samples:
            poly = Polygon(a["exterior"])
            S_in = [q[1] for q in ground_samples if poly.buffer(0.5).contains(Point(q[0], q[2]))]
            if len(S_in) >= cfg["area_min_recon_samples"]:
                pre_levels.append((poly, float(np.median(S_in)), a["id"]))
    for p in scene_like["paths"]:
        hw = p.get("highway")
        if p.get("type") not in WALK or p.get("tunnel") or p.get("bridge") or (p.get("layer") or 0) != 0:
            continue
        pts = np.asarray(p["points"], float)[:, [0, 2]]
        line = LineString(pts)
        if not line.intersects(patch_box) or line.length < 1.5:
            continue
        is_steps = hw == "steps"
        s, prof = _profile(line, sampler0, st, 0 if is_steps else pc["smooth_sigma_m"], uniform=is_steps)
        perim = None
        for poly, lev, aid in pre_levels:
            dpt = np.array([poly.distance(Point(line.interpolate(v).coords[0])) for v in s])
            near = np.clip(1 - (dpt - cfg["perimeter_m"]) / cfg["perimeter_fade_m"], 0, 1)
            if near.max() > 0:
                prof = (1 - near) * prof + near * lev
                perim = aid
        half = p["width"] / 2 + pc["shoulder_m"]
        bank = pc["bank_m"]
        bb = line.buffer(half + bank)
        if not bb.intersects(patch_box):
            continue
        bx0, bz0, bx1, bz1 = bb.bounds
        c0, c1 = max(0, int((bx0 - x0) / st)), min(len(xs) - 1, int((bx1 - x0) / st) + 1)
        r0, r1 = max(0, int((bz0 - z0) / st)), min(len(zs) - 1, int((bz1 - z0) / st) + 1)
        sub_x, sub_z = X[r0:r1 + 1, c0:c1 + 1], Z[r0:r1 + 1, c0:c1 + 1]
        # nearest station along the line for every node
        dense = np.array([line.interpolate(v).coords[0] for v in s])
        from scipy.spatial import cKDTree
        dd, ii = cKDTree(dense).query(np.column_stack([sub_x.ravel(), sub_z.ravel()]))
        dd = dd.reshape(sub_x.shape)
        tgt = prof[ii].reshape(sub_x.shape) - (pc["steps_cut_m"] if is_steps else 0.0)   # stairs sit in a shallow cut
        # end caps: only nodes whose nearest station is interior, or within the end radius
        w = np.where(dd <= half, 1.0, np.clip(1 - (dd - half) / bank, 0, 1))
        w = w * w * (3 - 2 * w)
        rank = pc["rank"].get(p["type"], 1.0)
        w_eff = w * rank * (1 - recon_w[r0:r1 + 1, c0:c1 + 1])
        sl = (slice(r0, r1 + 1), slice(c0, c1 + 1))
        acc[sl] += w_eff * tgt
        wsum[sl] += w_eff
        W[sl] = np.maximum(W[sl], w * (1 - recon_w[sl]))
        core = (dd <= half) & (recon_w[sl] < 0.5)
        prov[sl][core] = 2
        tan = np.gradient(dense, axis=0)[ii].reshape(sub_x.shape + (2,))
        cores.append((sl, core, tan, is_steps))
        grade = np.abs(np.diff(prof)) / st
        corridors.append({"id": p["id"], "highway": hw, "width_m": p["width"], "length_in_patch_m": round(line.intersection(patch_box).length, 1),
                          "profile": "uniform flight between DEM end heights (inferred)" if is_steps else f"DEM smoothed along line, sigma {pc['smooth_sigma_m']} m (inferred)",
                          "rise_m": round(float(prof[-1] - prof[0]), 2), "follows_level_of": perim, "max_grade": round(float(grade.max()) if len(grade) else 0, 3)})
    for a in scene_like.get("areas", []):
        if a["class"] not in cfg["level_area_classes"]:
            continue
        poly = Polygon(a["exterior"])
        if not poly.intersects(patch_box) or poly.area < 50:
            continue
        inside = np.array([poly.contains(Point(x, z)) for x, z in zip(X.ravel(), Z.ravel())]).reshape(X.shape) \
            if poly.area < 5000 else None
        if inside is None or not inside.any():
            continue
        rng = float(y0[inside].max() - y0[inside].min())
        S_in = []
        if ground_samples:
            S_in = [q[1] for q in ground_samples if poly.buffer(0.5).contains(Point(q[0], q[2]))]
        if len(S_in) >= cfg["area_min_recon_samples"]:
            level, src = float(np.median(S_in)), f"median of {len(S_in)} photogrammetric ground samples inside the area (estimated)"
        elif rng <= cfg["max_area_dem_range_m"]:
            level, src = float(np.median(y0[inside])), "median of the DEM under the area (inferred)"
        else:
            flats.append({"id": a["id"], "class": a["class"], "name": a.get("name"), "area_m2": a["area_m2"], "applied": False,
                          "dem_range_inside_m": round(rng, 2),
                          "reason": f"a pitch is level, but the 30 m DEM varies {rng:.1f} m across it, so its terrace level and the "
                                    "height of its edge are unknown; left as DEM"})
            continue
        dist_out = distance_transform_edt(~inside) * st
        bank = cfg["area_bank_m"]
        w = np.where(inside, 1.0, np.clip(1 - dist_out / bank, 0, 1))
        w = w * w * (3 - 2 * w)
        keep_recon = recon_w * (recon_w > 0.5) * (~inside)   # measured ground next to the area wins
        w = w * (1 - keep_recon)
        acc += w * cfg["area_rank"] * level
        wsum += w * cfg["area_rank"]
        W = np.maximum(W, w)
        prov[inside] = 2
        level_masks.append(inside)
        flats.append({"id": a["id"], "class": a["class"], "name": a.get("name"), "area_m2": a["area_m2"], "level_y": round(level, 2),
                      "level_source": src, "applied": True, "dem_range_inside_m": round(rng, 2),
                      "max_fill_m": round(float((level - y0[inside]).max()), 2), "max_cut_m": round(float((y0[inside] - level).max()), 2)})
    target = np.where(wsum > 0, acc / np.maximum(wsum, 1e-9), y0)
    y_blend = (1 - W) * y0 + W * target
    y = _solve(y_blend, hf.sample(X, Z), recon_w, cores, level_masks, cfg["solver"])
    prov[(np.abs(y - y_dem) > 0.15) & (prov == 0)] = 3

    # 3. retaining walls: where the resulting bank is steeper than the threshold, make the step explicit
    gy, gx = np.gradient(y, st)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    steep = (slope > cfg["wall_slope_deg"]) & (prov == 3)
    prov[steep] = 4

    det.y = y.astype(np.float32)

    # level changes steeper than the threshold: reported as inferred retaining walls (terrain keeps the steep face;
    # no separate wall model is generated because neither OSM nor the university GIS maps any wall here)
    from scipy.ndimage import label
    from shapely.ops import unary_union
    lab, n = label(prov == 4)
    for k in range(1, n + 1):
        m = lab == k
        # face height: local relief across the steep band (4 m window), not the along-slope descent
        from scipy.ndimage import maximum_filter, minimum_filter
        relief = maximum_filter(y, size=5) - minimum_filter(y, size=5)
        drop = float(np.percentile(relief[m], 90)) if m.sum() > 1 else 0.0
        if m.sum() < cfg["wall_min_cells"] or drop < cfg["wall_min_drop_m"]:
            prov[m] = 3
            continue
        rr, cc = np.nonzero(m)
        cells = unary_union([box(xs[c] - st / 2, zs[r] - st / 2, xs[c] + st / 2, zs[r] + st / 2) for r, c in zip(rr, cc)])
        cells = cells.simplify(st / 2)
        near_recon = float(recon_w[m].max()) > 0.3 or any(f.get("level_source", "").startswith("median of") and "photogrammetric" in f.get("level_source", "")
                                                          and Polygon(next(a for a in scene_like["areas"] if a["id"] == f["id"])["exterior"]).distance(cells) < 1.5
                                                          for f in flats if f.get("applied"))
        walls.append({"id": f"lc-{len(walls) + 1:03d}", "band_xz": [[round(x, 2), round(z, 2)] for x, z in
                                                                    (cells.exterior.coords if cells.geom_type == "Polygon" else max(cells.geoms, key=lambda g: g.area).exterior.coords)],
                      "length_m": round(float(cells.length / 2), 1), "level_change_m": round(drop, 2), "cells": int(m.sum()),
                      "status": "inferred" if (drop <= cfg["wall_max_inferred_drop_m"] or near_recon) else "unresolved",
                      "evidence": ("level of a constructed surface (walkway, stair or court) meets the DEM slope more steeply than "
                                   f"{cfg['wall_slope_deg']} deg; a retaining wall or steep bank is likely. No wall is mapped in OSM or the "
                                   "university GIS; the height is uncertain by the DEM error (several metres)")})
    det.y = y.astype(np.float32)
    stats = {PROV[k]: int((prov == k).sum()) for k in PROV}
    rep = {"enabled": True, "extent_xz": [float(x0), float(z0), float(x1), float(z1)], "step_m": st, "grid": list(y.shape), "provenance_cells": stats,
           "change_m": {"max_abs": round(float(np.abs(y - y_dem).max()), 2), "p95_abs": round(float(np.percentile(np.abs(y - y_dem), 95)), 2),
                        "mean": round(float((y - y_dem).mean()), 3)},
           "corridors": corridors, "level_areas": flats, "level_changes": walls}
    np.savez_compressed(DETAIL_PATH, x0=x0, z0=z0, step=st, y=det.y, y_dem=y_dem.astype(np.float32), provenance=prov)
    write_json(REPORT_PATH, rep)
    log.info("Terrain detail %dx%d @ %.1f m: %s; %d corridors, %d level areas, %d walls; max change %.2f m",
             y.shape[1], y.shape[0], st, stats, len(corridors), len(flats), len(walls), rep["change_m"]["max_abs"])
    return DetailedHeightfield.wrap(hf, det), det, rep


def _solve(y_t, y_edge, recon_w, cores, level_masks, sc):
    """Regularised least squares on the 1 m grid:
       data    w_d (y - y_t)^2, with y_t the blended constructed-surface target (w_d higher on reconstruction ground)
       smooth  w_s (second differences in x and z)^2: keeps slopes, removes cell-scale steps at corridor junctions
       level   w_x (cross-slope across walkway/stair cores)^2, w_l (gradient inside pitches)^2
       seam    patch boundary fixed to the base mesh heights (watertight)"""
    import scipy.sparse as sp
    from scipy.sparse.linalg import spsolve
    nz, nx = y_t.shape
    N = nz * nx
    idx = np.arange(N).reshape(nz, nx)
    rows, cols, vals, rhs = [], [], [], []
    r = [0]

    def add(ii_list, coef_list, w, b):
        k = len(ii_list[0])
        if k == 0:
            return
        rr = np.arange(r[0], r[0] + k)
        for ii, c in zip(ii_list, coef_list):
            rows.append(rr); cols.append(ii); vals.append(np.full(k, c) * w if np.isscalar(w) else c * w)
        rhs.append(b * w if np.isscalar(w) else b * w)
        r[0] += k
    wd = np.where(recon_w > 0.5, sc["w_recon"], sc["w_data"]).ravel()
    add([idx.ravel()], [1.0], np.sqrt(wd), y_t.ravel())
    ws = np.sqrt(sc["w_smooth"])
    add([idx[:, :-2].ravel(), idx[:, 1:-1].ravel(), idx[:, 2:].ravel()], [1.0, -2.0, 1.0], ws, np.zeros(nz * (nx - 2)))
    add([idx[:-2, :].ravel(), idx[1:-1, :].ravel(), idx[2:, :].ravel()], [1.0, -2.0, 1.0], ws, np.zeros((nz - 2) * nx))
    # cross-slope: y(node) - y(neighbour across the corridor) for the 8-neighbour closest to the normal
    wx = np.sqrt(sc["w_cross"])
    for sl, core, tan, is_steps in cores:
        rr0, cc0 = np.nonzero(core)
        if not len(rr0):
            continue
        t = tan[rr0, cc0]
        nrm = np.column_stack([-t[:, 1], t[:, 0]])
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1), 1e-9)[:, None]
        dc, dr = np.round(nrm[:, 0]).astype(int), np.round(nrm[:, 1]).astype(int)
        R, C = rr0 + sl[0].start, cc0 + sl[1].start
        ok = (R + dr >= 0) & (R + dr < nz) & (C + dc >= 0) & (C + dc < nx) & ((dc != 0) | (dr != 0))
        add([idx[R[ok], C[ok]], idx[R[ok] + dr[ok], C[ok] + dc[ok]]], [1.0, -1.0], wx, np.zeros(int(ok.sum())))
        if is_steps:   # a flight is one straight ramp of steps: no curvature along it
            tt = t / np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
            tc, tr = np.round(tt[:, 0]).astype(int), np.round(tt[:, 1]).astype(int)
            ok2 = ((tc != 0) | (tr != 0)) & (R - tr >= 0) & (R + tr < nz) & (C - tc >= 0) & (C + tc < nx)
            add([idx[R[ok2] - tr[ok2], C[ok2] - tc[ok2]], idx[R[ok2], C[ok2]], idx[R[ok2] + tr[ok2], C[ok2] + tc[ok2]]],
                [1.0, -2.0, 1.0], np.sqrt(sc["w_flight"]), np.zeros(int(ok2.sum())))
    wl = np.sqrt(sc["w_level"])
    for m in level_masks:
        a = m[:, :-1] & m[:, 1:]
        add([idx[:, :-1][a], idx[:, 1:][a]], [1.0, -1.0], wl, np.zeros(int(a.sum())))
        b = m[:-1, :] & m[1:, :]
        add([idx[:-1, :][b], idx[1:, :][b]], [1.0, -1.0], wl, np.zeros(int(b.sum())))
    edge = np.zeros((nz, nx), bool)
    edge[0, :] = edge[-1, :] = edge[:, 0] = edge[:, -1] = True
    add([idx[edge]], [1.0], 1e3, y_edge[edge])
    A = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(r[0], N))
    b = np.concatenate(rhs)
    y = spsolve((A.T @ A).tocsc(), A.T @ b)
    y = y.reshape(nz, nx)
    y[edge] = y_edge[edge]
    return y


def load_detail():
    if not DETAIL_PATH.exists():
        return None
    d = np.load(DETAIL_PATH)
    return Heightfield(float(d["x0"]), float(d["z0"]), float(d["step"]), d["y"], np.zeros(d["y"].shape, bool))
