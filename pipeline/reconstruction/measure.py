"""Measure building heights from a ground-level COLMAP reconstruction, registered to OSM.

Nothing is assumed about where the video was shot. The procedure is:

1. Up direction: mean of the cameras' up vectors (walking / gimbal footage is held
   roughly level). Model is rotated so +Y is up.
2. Metric scale prior: camera height above the ground points under the trajectory is
   assumed to be `camera_height_m` (default 1.6 m, hand-held). This prior only bounds the
   scale search (+-35 %); the final scale comes from step 3.
3. Horizontal registration to OSM: model points are projected to the ground plane and
   matched against an OSM building-outline distance field by exhaustive search over
   rotation x scale with FFT cross-correlation for translation, then refined by ICP on
   outline points. Accepted only if (a) the best peak clearly beats the best peak from a
   different pose (ratio >= `min_peak_ratio`). The score adds how well the camera track lies
   on OSM ways (a walker stays on paths) and penalises cameras inside building footprints; and (b) >= `min_inlier_fraction` of facade
   points lie within `inlier_m` of an OSM outline.
4. Heights: for each OSM footprint with >= `min_points` facade points matched to its
   outline, ground = local ground (DEM-free: 5th percentile of nearby low points, or the
   camera height prior), height = 98th percentile of matched facade point heights - ground.
   Sparse points rarely reach the top of the roof, so values are LOWER BOUNDS of eave
   height unless `topCoverage` shows points near the visible top in the images.

Outputs data/reconstructions/<group>/measurements.json; nothing is written into
building_overrides.json automatically (see `apply_measurements`).
"""
from __future__ import annotations

import math
import struct
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon

from common import RECON_DIR, log, now_iso, read_json, write_json
from geospatial.scene import load_scene

DEFAULTS = {"camera_height_m": 1.6, "scale_tolerance": 0.35, "raster_m": 1.0, "rot_step_deg": 3.0,
            "scale_steps": 9, "min_peak_ratio": 1.25, "min_inlier_fraction": 0.45, "inlier_m": 1.5,
            "min_points": 60, "search_margin_m": 60,
            "path_sigma_m": 4.0, "path_weight": 1.0,
            "wall_min_h_m": 2.5, "wall_nbhd_m": 4.0, "wall_linearity": 0.12}


# ------------------------------------------------------------------ COLMAP binary readers
def read_images_bin(path: Path) -> dict:
    out = {}
    with open(path, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        for _ in range(n):
            iid = struct.unpack("<I", f.read(4))[0]
            q = struct.unpack("<4d", f.read(32))
            t = struct.unpack("<3d", f.read(24))
            cam = struct.unpack("<I", f.read(4))[0]
            name = b""
            while (c := f.read(1)) != b"\x00":
                name += c
            np2 = struct.unpack("<Q", f.read(8))[0]
            f.read(24 * np2)
            out[iid] = {"q": np.array(q), "t": np.array(t), "camera": cam, "name": name.decode()}
    return out


def read_points_bin(path: Path):
    xyz, err = [], []
    with open(path, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        for _ in range(n):
            f.read(8)
            p = struct.unpack("<3d", f.read(24))
            f.read(3)
            e = struct.unpack("<d", f.read(8))[0]
            tl = struct.unpack("<Q", f.read(8))[0]
            f.read(8 * tl)
            if tl >= 3:
                xyz.append(p)
                err.append(e)
    return np.array(xyz), np.array(err)


def qvec2rot(q):
    w, x, y, z = q
    return np.array([[1 - 2 * y * y - 2 * z * z, 2 * x * y - 2 * w * z, 2 * x * z + 2 * w * y],
                     [2 * x * y + 2 * w * z, 1 - 2 * x * x - 2 * z * z, 2 * y * z - 2 * w * x],
                     [2 * x * z - 2 * w * y, 2 * y * z + 2 * w * x, 1 - 2 * x * x - 2 * y * y]])


# ------------------------------------------------------------------ helpers
def _rot_to(a, b):
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    v, c = np.cross(a, b), float(np.dot(a, b))
    if np.linalg.norm(v) < 1e-9:
        return np.eye(3) if c > 0 else np.diag([1, -1, -1])
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx * (1 / (1 + c))


def _outline_field(buildings, bounds, res):
    x0, z0, x1, z1 = bounds
    W, H = int((x1 - x0) / res) + 1, int((z1 - z0) / res) + 1
    edge = np.zeros((H, W), bool)
    for b in buildings:
        ring = np.array(b["footprint"] + [b["footprint"][0]])
        for (ax, az), (bx, bz) in zip(ring[:-1], ring[1:]):
            n = int(max(abs(bx - ax), abs(bz - az)) / res) + 2
            xs = np.linspace(ax, bx, n)
            zs = np.linspace(az, bz, n)
            c = ((xs - x0) / res).astype(int)
            r = ((zs - z0) / res).astype(int)
            ok = (c >= 0) & (c < W) & (r >= 0) & (r < H)
            edge[r[ok], c[ok]] = True
    dist = ndimage.distance_transform_edt(~edge) * res
    return edge, dist


def wall_cells(xz: np.ndarray, h: np.ndarray, scale: float, p: dict) -> np.ndarray:
    """Model-space ground positions of points that look like walls seen from above.

    Points between wall_min_h_m and 40 m are kept when their horizontal neighbourhood
    (radius wall_nbhd_m) is a thin line: the second PCA eigenvalue is < wall_linearity of the
    first. Tree crowns are blobs and drop out; facades are long thin runs."""
    m = (h > p["wall_min_h_m"]) & (h < 40)
    cell = 0.5 / scale                                   # 0.5 m cells, weight by occupancy
    ij, cnt = np.unique(np.floor(xz[m] / cell).astype(np.int64), axis=0, return_counts=True)
    pts = (ij[cnt >= 2] + 0.5) * cell
    if len(pts) < 20:
        return pts
    tree = cKDTree(pts)
    r = p["wall_nbhd_m"] / scale
    keep = np.zeros(len(pts), bool)
    for i, nb in enumerate(tree.query_ball_point(pts, r)):
        if len(nb) < 8:
            continue
        q = pts[nb] - pts[nb].mean(0)
        ev = np.linalg.eigvalsh(q.T @ q)
        keep[i] = ev[0] < p["wall_linearity"] * ev[1]
    return pts[keep]


def register_to_osm(xz_model: np.ndarray, cam_xz: np.ndarray, scale0: float, scene, p) -> dict:
    """Search rotation/scale; translation by FFT correlation against an outline score map."""
    res = p["raster_m"]
    blds = [b for b in scene["buildings"] if b.get("insideCampus")] or scene["buildings"]
    allpts = np.array([pt for b in blds for pt in b["footprint"]])
    m = p["search_margin_m"]
    bounds = (allpts[:, 0].min() - m, allpts[:, 1].min() - m, allpts[:, 0].max() + m, allpts[:, 1].max() + m)
    _, dist = _outline_field(blds, bounds, res)
    score_map = np.exp(-(dist / p["inlier_m"]) ** 2)          # 1 on outlines, ~0 beyond 3 m
    inside = np.zeros_like(score_map, bool)                    # cameras cannot be inside buildings
    from PIL import Image, ImageDraw
    img = Image.new("L", (score_map.shape[1], score_map.shape[0]), 0)
    dr = ImageDraw.Draw(img)
    for b in blds:
        dr.polygon([((x - bounds[0]) / res, (z - bounds[1]) / res) for x, z in b["footprint"]], fill=1)
    inside = np.array(img, bool)
    # walkers stay on mapped ways: distance field of OSM paths (footways, steps, roads)
    pedge = np.zeros_like(inside)
    for pth in scene.get("paths", []):
        pts_ = np.array([[q[0], q[2]] for q in pth["points"]])
        for (ax, az), (bx, bz) in zip(pts_[:-1], pts_[1:]):
            n = int(max(abs(bx - ax), abs(bz - az)) / res) + 2
            c_ = ((np.linspace(ax, bx, n) - bounds[0]) / res).astype(int)
            r_ = ((np.linspace(az, bz, n) - bounds[1]) / res).astype(int)
            ok = (c_ >= 0) & (c_ < inside.shape[1]) & (r_ >= 0) & (r_ < inside.shape[0])
            pedge[r_[ok], c_[ok]] = True
    path_map = np.exp(-((ndimage.distance_transform_edt(~pedge) * res) / p["path_sigma_m"]) ** 2)
    F_path = np.fft.rfft2(path_map)
    Hs, Ws = score_map.shape
    F_score = np.fft.rfft2(score_map)
    F_inside = np.fft.rfft2(inside.astype(float))
    pts = xz_model - xz_model.mean(0)
    cams = cam_xz - xz_model.mean(0)
    results = []
    scales = scale0 * np.linspace(1 - p["scale_tolerance"], 1 + p["scale_tolerance"], p["scale_steps"])
    for ang in np.arange(0, 360, p["rot_step_deg"]):
        a = math.radians(ang)
        R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
        for s in scales:
            q = (pts @ R.T) * s / res
            c = (cams @ R.T) * s / res
            span = np.ptp(np.vstack([q, c]), axis=0)
            if span[0] >= Ws or span[1] >= Hs:
                continue
            mn = np.vstack([q, c]).min(0)
            occ = np.zeros((Hs, Ws))
            qi = np.floor(q - mn).astype(int)
            np.add.at(occ, (qi[:, 1], qi[:, 0]), 1.0)
            camocc = np.zeros((Hs, Ws))
            ci = np.floor(c - mn).astype(int)
            np.add.at(camocc, (ci[:, 1], ci[:, 0]), 1.0)
            # correlation: sum_k score[pos + k] * occ[k]
            corr = np.fft.irfft2(F_score * np.conj(np.fft.rfft2(occ)), s=(Hs, Ws)) / len(q)
            pen = np.fft.irfft2(F_inside * np.conj(np.fft.rfft2(camocc)), s=(Hs, Ws)) / max(len(c), 1)
            onpath = np.fft.irfft2(F_path * np.conj(np.fft.rfft2(camocc)), s=(Hs, Ws)) / max(len(c), 1)
            total = corr + p["path_weight"] * onpath - 2.0 * pen
            valid_r = Hs - int(span[1]) - 1
            valid_c = Ws - int(span[0]) - 1
            sub = total[:valid_r, :valid_c]
            r, cc = np.unravel_index(np.argmax(sub), sub.shape)
            results.append((float(sub[r, cc]), ang, float(s), int(r), int(cc), mn))
    results.sort(key=lambda x: -x[0])
    best = results[0]

    def pose_xz(rr):
        _, ang, s, r, cc, mn = rr
        a = math.radians(ang)
        R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
        off = np.array([bounds[0] + (cc - mn[0]) * res, bounds[1] + (r - mn[1]) * res])
        return R, s, off

    R, s, off = pose_xz(best)
    centre = (cams @ R.T) * s + off
    # best competitor = best result whose camera centroid is > 20 m away or rotated > 20 deg
    second = 0.0
    for rr in results[1:]:
        R2, s2, off2 = pose_xz(rr)
        c2 = (cams @ R2.T) * s2 + off2
        dang = abs((rr[1] - best[1] + 180) % 360 - 180)
        if np.linalg.norm(c2.mean(0) - centre.mean(0)) > 20 or dang > 20:
            second = rr[0]
            break
    distinct = [best]
    for rr in results[1:]:
        Rk, sk, ok_ = pose_xz(rr)
        ck = ((cams @ Rk.T) * sk + ok_).mean(0)
        if all(np.linalg.norm(ck - ((cams @ pose_xz(d_)[0].T) * pose_xz(d_)[1] + pose_xz(d_)[2]).mean(0)) > 20
               for d_ in distinct):
            distinct.append(rr)
        if len(distinct) == 5:
            break
    top = [{"score": round(d_[0], 4), "angle_deg": d_[1], "scale": round(d_[2], 3),
            "camera_centroid_xz": np.round(((cams @ pose_xz(d_)[0].T) * pose_xz(d_)[1]
                                           + pose_xz(d_)[2]).mean(0), 1).tolist()} for d_ in distinct]
    # ICP refinement (similarity 2D) on points near outlines
    world = (pts @ R.T) * s + off
    outline_pts = np.vstack([np.array(LineString(b["footprint"] + [b["footprint"][0]])
                                      .segmentize(0.5).coords) for b in blds])
    tree = cKDTree(outline_pts)
    A_ = pts.copy()
    for _ in range(30):
        d, idx = tree.query(world)
        mask = d < max(p["inlier_m"] * 2, 2.0)
        if mask.sum() < 20:
            break
        src, dst = A_[mask], outline_pts[idx[mask]]
        mu_s, mu_d = src.mean(0), dst.mean(0)
        cov = (dst - mu_d).T @ (src - mu_s) / len(src)
        U, S, Vt = np.linalg.svd(cov)
        D = np.diag([1, np.sign(np.linalg.det(U @ Vt))])
        R = U @ D @ Vt
        s = float(np.trace(np.diag(S) @ D) / ((src - mu_s) ** 2).sum(1).mean())
        off = mu_d - s * R @ mu_s
        world = (A_ @ R.T) * s + off
    d, _ = tree.query(world)
    inl = float((d < p["inlier_m"]).mean())
    return {"R": R, "s": s, "offset": off, "model_centre": xz_model.mean(0), "peak": best[0],
            "second_peak": second, "peak_ratio": best[0] / max(second, 1e-9), "inlier_fraction": inl,
            "angle_deg": best[1], "top_candidates": top}


def tall_structures(P: np.ndarray, H: np.ndarray, cams: np.ndarray, scale: float, top: int = 6) -> list[dict]:
    """Connected clusters of 0.5 m cells holding >= 4 points 3-40 m above ground (metric frame).

    Reported without any OSM assignment; heights are percentiles of point heights in metres."""
    M = P[:, [0, 2]] * scale
    camM = cams * scale
    o = M.min(0)
    ij = np.floor((M - o) / 0.5).astype(int)
    m = (H > 3) & (H < 40)
    g = np.zeros(ij.max(0) + 1, int)
    np.add.at(g, (ij[m, 0], ij[m, 1]), 1)
    hi = g >= 4
    lab, n = ndimage.label(ndimage.binary_dilation(hi, iterations=1))
    if n == 0:
        return []
    sizes = ndimage.sum(hi, lab, range(1, n + 1))
    out = []
    for k in np.argsort(-sizes)[:top]:
        sel = lab[ij[:, 0], ij[:, 1]] == k + 1
        pts, h = M[sel], H[sel]
        q = pts - pts.mean(0)
        ev = np.linalg.eigvalsh(q.T @ q / len(q))
        dist = float(np.min(np.linalg.norm(camM - pts.mean(0), axis=1)))
        out.append({"cells": int(sizes[k]), "points": int(sel.sum()),
                    "extentM": [round(float(2 * 1.73 * np.sqrt(ev[1])), 1), round(float(2 * 1.73 * np.sqrt(ev[0])), 1)],
                    "nearestCameraM": round(dist, 1),
                    "heightP50M": round(float(np.percentile(h, 50)), 1),
                    "heightP95M": round(float(np.percentile(h, 95)), 1),
                    "heightP99M": round(float(np.percentile(h, 99)), 1)})
    return out


def measure_group(group_id: str, params: dict | None = None) -> dict:
    p = {**DEFAULTS, **(params or {})}
    ws = RECON_DIR / group_id
    a = read_json(ws / "assessment.json")
    model = Path(a["colmap"]["best_model"])
    imgs = read_images_bin(model / "images.bin")
    xyz, err = read_points_bin(model / "points3D.bin")
    keep = err < np.percentile(err, 90)
    xyz = xyz[keep]
    centres, ups = [], []
    for im in imgs.values():
        Rw = qvec2rot(im["q"])
        centres.append(-Rw.T @ im["t"])
        ups.append(-Rw.T @ np.array([0, 1, 0]))      # COLMAP camera y points down
    centres, ups = np.array(centres), np.array(ups)
    up = ups.mean(0)
    # Hand-held cameras are often pitched; if the walk itself spans a plane, its normal is the
    # better vertical (a level walk). Sign follows the cameras' up.
    cc = centres - centres.mean(0)
    w, v = np.linalg.eigh(cc.T @ cc / len(cc))
    if w[1] > 0 and w[0] / w[1] < 0.3:
        n = v[:, 0] * np.sign(v[:, 0] @ up)
        up_source = "trajectory plane"
        up = n
    else:
        up_source = "mean camera up"
    Rup = _rot_to(up, np.array([0, 1, 0]))
    P = xyz @ Rup.T
    C = centres @ Rup.T
    # ground under the trajectory: low points within 6 model-units horizontally of cameras
    tree = cKDTree(C[:, [0, 2]])
    dh, _ = tree.query(P[:, [0, 2]])
    span = np.linalg.norm(np.ptp(C[:, [0, 2]], axis=0))
    near = dh < span * 0.05
    below = P[near][:, 1][P[near][:, 1] < C[:, 1].mean()]
    if len(below) < 50:
        return {"group": group_id, "ok": False, "reason": "no ground points under the trajectory"}
    ground_y = float(np.percentile(below, 10))
    cam_h_model = float(np.median(C[:, 1]) - ground_y)
    scale0 = p["camera_height_m"] / cam_h_model
    # facade points: above ground + 0.5 m, horizontal xz
    hp = (P[:, 1] - ground_y) * scale0
    structures = tall_structures(P, hp, C[:, [0, 2]], scale0)
    fac = wall_cells(P[:, [0, 2]], hp, scale0, p)
    reg = register_to_osm(fac, C[:, [0, 2]], scale0, load_scene()[0], p)
    accepted = reg["peak_ratio"] >= p["min_peak_ratio"] and reg["inlier_fraction"] >= p["min_inlier_fraction"]
    out = {"group": group_id, "at": now_iso(), "params": p, "up_source": up_source, "registered_images": len(imgs),
           "points": int(len(xyz)), "scale_prior": scale0, "scale": reg["s"],
           "scale_vs_prior": reg["s"] / scale0, "peak_ratio": round(reg["peak_ratio"], 3),
           "inlier_fraction": round(reg["inlier_fraction"], 3), "registration_accepted": bool(accepted),
           "wall_cells": int(len(fac)), "metric_scale_source": f"camera height prior {p['camera_height_m']} m",
           "structures_unassigned": structures, "top_candidates": reg["top_candidates"],
           "buildings": {}}
    if not accepted:
        out["reason"] = "registration to OSM outlines is ambiguous or weak; no heights reported"
        write_json(ws / "measurements.json", out)
        log.warning("Registration not accepted (peak ratio %.2f, inliers %.2f)", reg["peak_ratio"],
                    reg["inlier_fraction"])
        return out
    s, R, off, mc = reg["s"], reg["R"], reg["offset"], reg["model_centre"]
    W = (P[:, [0, 2]] - mc) @ R.T * s + off
    Hm = (P[:, 1] - ground_y) * s
    cams_w = (C[:, [0, 2]] - mc) @ R.T * s + off
    out["camera_track_xz"] = np.round(cams_w[::5], 2).tolist()
    scene, hf = load_scene()
    for b in scene["buildings"]:
        poly = Polygon(b["footprint"])
        ring = LineString(b["footprint"] + [b["footprint"][0]])
        bb = poly.buffer(p["inlier_m"]).bounds
        cand = np.nonzero((W[:, 0] > bb[0]) & (W[:, 0] < bb[2]) & (W[:, 1] > bb[1]) & (W[:, 1] < bb[3]))[0]
        if len(cand) < p["min_points"]:
            continue
        dd = np.array([ring.distance(Point(*W[i])) for i in cand])
        m = cand[dd < p["inlier_m"]]
        if len(m) < p["min_points"]:
            continue
        # ground at this building relative to the camera-track ground: use the DEM difference
        # between the building base and the nearest camera position (both from the same DEM)
        k = int(np.argmin(np.linalg.norm(cams_w - np.array(b["centroid"]), axis=1)))
        dem_delta = float(b["baseY"] - hf.sample(cams_w[k, 0], cams_w[k, 1]))
        top = float(np.percentile(Hm[m], 98)) - dem_delta
        out["buildings"][b["id"]] = {
            "name": b["name"], "facadePoints": int(len(m)),
            "observedTopAboveBaseM": round(top, 2),
            "p50PointHeightM": round(float(np.percentile(Hm[m], 50)) - dem_delta, 2),
            "osmHeightM": b["height"], "osmHeightSource": b["heightSource"],
            "nearestCameraDistanceM": round(float(np.linalg.norm(cams_w[k] - np.array(b["centroid"]))), 1),
            "note": "98th percentile of sparse facade points; a lower bound of the eave/parapet height",
        }
    write_json(ws / "measurements.json", out)
    log.info("Registration accepted (ratio %.2f, inliers %.2f, scale %.3f vs prior %.3f); %d buildings measured",
             reg["peak_ratio"], reg["inlier_fraction"], s, scale0, len(out["buildings"]))
    return out
