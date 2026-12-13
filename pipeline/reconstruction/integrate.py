"""`integrate` stage: place an identified Atlas reconstruction into the playable campus.

Inputs
  config/reconstructions.json        which OSM buildings / control areas the reconstruction shows
                                     (identification cited; geometry is never typed in)
  data/reconstructions/<G>/atlas_mesh.glb, atlas_cameras.json   (from `atlas run`)
  data/processed/scene.json + heightfield.npz                    (OSM + DEM ground truth)

Steps
  1. Atlas frames are gravity aligned (Y up, "rub"), so only a rotation about Y, a uniform
     scale and a translation are solved. Facade points (2-14 m above the walker's ground,
     within 20 m of the camera path) are matched to the identified OSM footprint outlines:
     exhaustive rotation x scale search with FFT translation (coarse 0.5 m, then 0.25 m),
     scored by outline proximity, minus cameras inside any building, plus the last cameras
     near the identified court; then ICP on outline points. Vertical offset = median of
     terrain(x,z) - scaled Atlas ground under each camera.
  2. Acceptance: >= 20 % of wall points (trees and splat blobs included) within 1 m of the outlines, RMS of those <= 0.6 m,
     best pose beats the next distinct pose by >= 15 %. Otherwise nothing is integrated.
  3. Visual GLB: Atlas faces whose centroid lies within `crop_buffer_m` of an identified
     footprint (facades + roofs) and above the terrain; textures kept (photographic).
     A procedural "core" (footprint inset by `core_inset_m`, up to the measured eave) fills
     facades the walk never saw, hidden behind the real facades elsewhere.
  4. Collider GLB: the OSM footprints extruded from terrain to the measured roof top, so the
     passage between buildings stays exactly as wide as OSM says and walls are solid.
  5. Registry: data/processed/reconstruction_assets.json gets the asset and `replacesAssets`
     (the procedural bldg-<id> GLBs); config/building_overrides.json gets the measured
     heights with status "estimated" until alignment is verified in game.
"""
from __future__ import annotations

import json
import math

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon

from common import CAMPUS_DIR, PIPELINE_DIR, PROCESSED_DIR, RECON_DIR, log, now_iso, read_json, write_json

CONFIG = PIPELINE_DIR / "config" / "reconstructions.json"
OVERRIDES = PIPELINE_DIR / "config" / "building_overrides.json"
DEFAULTS = {"crop_buffer_m": 1.2, "core_inset_m": 1.0, "accept_inlier_fraction": 0.2,
            "accept_rms_m": 0.6, "accept_peak_ratio": 1.15, "scale_range": [0.6, 1.4], "max_height_m": 30.0, "scale_from_passage": True, "inner_band_m": 2.0}


def _load_atlas(ws):
    import trimesh
    cams = json.loads((ws / "atlas_cameras.json").read_text())
    P = np.array([c["extrinsics"]["position"] for c in cams])
    scene = trimesh.load(ws / "atlas_mesh.glb")
    geom = list(scene.geometry.values())[0].copy()
    geom.apply_transform(scene.graph.get(scene.graph.nodes_geometry[0])[0])
    return P, geom


def _walker_ground(P, V):
    t = cKDTree(V[:, [0, 2]])
    g = []
    for p in P:
        y = V[t.query_ball_point(p[[0, 2]], 1.0), 1]
        y = y[y < p[1]]
        g.append(float(np.median(y)) if len(y) else np.nan)
    g = np.array(g)
    ok = np.isfinite(g)
    g[~ok] = np.interp(np.nonzero(~ok)[0], np.nonzero(ok)[0], g[ok]) if (~ok).any() else g[~ok]
    return g


def _rot(a):
    return np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])


def _search(fac, cams, end, targets, others, court, angles, scales, res, window, corridor=None):
    x0, z0, x1, z1 = window
    nc, nr = int((x1 - x0) / res), int((z1 - z0) / res)
    def raster(polys, fill=True):
        im = Image.new("L", (nc, nr), 0)
        d = ImageDraw.Draw(im)
        for p in polys:
            pts = [((x - x0) / res, (z - z0) / res) for x, z in p.exterior.coords]
            d.polygon(pts, fill=1) if fill else d.line(pts, fill=1, width=1)
        return np.array(im, bool)
    edge = raster(targets, fill=False)
    score = np.exp(-((ndimage.distance_transform_edt(~edge) * res) / 0.75) ** 2)
    inside = raster(targets + others).astype(float)
    cs = np.exp(-((ndimage.distance_transform_edt(~raster([court])) * res) / 4.0) ** 2) if court else None
    if corridor is not None:   # reward cameras near the passage centre line
        cl = np.zeros((nr, nc), bool)
        for x, z in np.array(corridor.segmentize(res).coords):
            c_, r_ = int((x - x0) / res), int((z - z0) / res)
            if 0 <= c_ < nc and 0 <= r_ < nr:
                cl[r_, c_] = True
        Fk = np.fft.rfft2(np.exp(-((ndimage.distance_transform_edt(~cl) * res) / 3.0) ** 2))
    else:
        Fk = None
    Fs, Fi = np.fft.rfft2(score), np.fft.rfft2(inside)
    Fc = np.fft.rfft2(cs) if cs is not None else None
    cen = fac.mean(0)
    A, C, E = fac - cen, cams - cen, end - cen
    out = []
    for ang in angles:
        R = _rot(math.radians(ang))
        for sc in scales:
            q, c, e = (A @ R.T) * sc / res, (C @ R.T) * sc / res, (E @ R.T) * sc / res
            allp = np.vstack([q, c])
            mn, span = allp.min(0), np.ptp(allp, axis=0)
            if span[0] >= nc - 2 or span[1] >= nr - 2:
                continue
            def F(pts):
                o = np.zeros((nr, nc))
                ii = np.floor(pts - mn).astype(int)
                np.add.at(o, (ii[:, 1], ii[:, 0]), 1)
                return np.conj(np.fft.rfft2(o))
            tot = np.fft.irfft2(Fs * F(q), s=(nr, nc)) / len(q) - np.fft.irfft2(Fi * F(c), s=(nr, nc)) / len(c)
            if Fc is not None:
                tot += 0.3 * np.fft.irfft2(Fc * F(e), s=(nr, nc)) / len(e)
            if Fk is not None:
                tot += 0.5 * np.fft.irfft2(Fk * F(c), s=(nr, nc)) / len(c)
            sub = tot[: nr - int(span[1]) - 1, : nc - int(span[0]) - 1]
            r, cc = np.unravel_index(np.argmax(sub), sub.shape)
            off = np.array([x0 + (cc - mn[0]) * res, z0 + (r - mn[1]) * res])
            out.append((float(sub[r, cc]), ang, float(sc), off))
    out.sort(key=lambda x: -x[0])
    return out, cen


def _passage(targets, half_length_m=35.0):
    """Centre line of the gap between the first two identified footprints (None if one)."""
    if len(targets) < 2:
        return None
    from shapely.ops import nearest_points
    a, b = nearest_points(targets[0], targets[1])
    mid = np.array([(a.x + b.x) / 2, (a.y + b.y) / 2])
    n = np.array([b.x - a.x, b.y - a.y])
    n /= np.linalg.norm(n)
    ax = np.array([-n[1], n[0]])
    return LineString([mid - ax * half_length_m, mid + ax * half_length_m])


def _passage_scale(C, pts, nrm, targets):
    """Scale prior from the passage width: walls parallel to the path on both sides of each camera."""
    if len(targets) < 2 or len(pts) < 50:
        return None
    d, i = cKDTree(C).query(pts)
    dirs = np.gradient(C, axis=0)
    dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
    nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
    rel = pts - C[i]
    side = np.sign(dirs[i, 0] * rel[:, 1] - dirs[i, 1] * rel[:, 0])
    par = (np.abs((nrm * dirs[i]).sum(1)) < 0.3) & (d < 9)
    gaps = []
    for k in range(len(C)):
        near = (i == k) & par
        l, r = d[near & (side > 0)], d[near & (side < 0)]
        if len(l) > 5 and len(r) > 5:
            gaps.append(np.percentile(l, 20) + np.percentile(r, 20))
    if len(gaps) < 3:
        return None
    osm_gap = float(targets[0].distance(targets[1]))
    g = float(np.median(gaps))
    return {"osm_gap_m": osm_gap, "atlas_gap": g, "samples": len(gaps), "scale": osm_gap / g}


def register(P, geom, targets, others, court, p):
    V = np.asarray(geom.vertices)
    g = _walker_ground(P, V)
    # wall faces only: vertical normals, 1.5-14 m above the walker's ground, near the path.
    # (tree crowns and splat blobs have random normals and mostly drop out)
    fc, fn = geom.triangles_center, geom.face_normals
    d, ci = cKDTree(P[:, [0, 2]]).query(fc[:, [0, 2]])
    h = fc[:, 1] - g[ci]
    wall = (np.abs(fn[:, 1]) < 0.2) & (h > 1.5) & (h < 14) & (d < 18)
    scale_prior = _passage_scale(P[:, [0, 2]], fc[wall][:, [0, 2]], fn[wall][:, [0, 2]], targets)
    fac = fc[wall][:, [0, 2]]
    _, ui = np.unique(np.floor(fac / 0.3).astype(int), axis=0, return_index=True)
    fac = fac[ui]
    allp = np.vstack([np.array(t.exterior.coords) for t in targets])
    m = 70
    window = (allp[:, 0].min() - m, allp[:, 1].min() - m, allp[:, 0].max() + m, allp[:, 1].max() + m)
    cams, end = P[:, [0, 2]], P[-3:, [0, 2]]
    s0, s1 = p["scale_range"]
    fixed_scale = None
    if scale_prior and p.get("scale_from_passage", True):
        # Audit 2026-12-13: free scale drifted to 0.73 (cameras 0.97 m high, 0.97 m/s walk) although
        # 0.80-0.86 fits the outlines equally well; the measured passage width fixes the scale.
        fixed_scale = scale_prior["scale"]
        s0 = s1 = fixed_scale
    corridor = _passage(targets)
    coarse, cen = _search(fac, cams, end, targets, others, court, np.arange(0, 360, 2.0),
                          [fixed_scale] if fixed_scale else np.arange(s0, s1 + 1e-9, 0.04), 0.5, window, corridor)
    # distinct runner-up (camera centroid > 10 m away or > 15 deg different)
    def cam_c(r):
        return ((cams - cen) @ _rot(math.radians(r[1])).T * r[2] + r[3]).mean(0)
    best = coarse[0]
    second = next((r for r in coarse[1:] if np.linalg.norm(cam_c(r) - cam_c(best)) > 10
                   or abs((r[1] - best[1] + 180) % 360 - 180) > 15), None)
    fine, _ = _search(fac, cams, end, targets, others, court, np.arange(best[1] - 2, best[1] + 2.01, 0.5),
                      [fixed_scale] if fixed_scale else np.arange(best[2] - 0.04, best[2] + 0.0401, 0.01),
                      0.25, window, corridor)
    _, ang, sc, off = fine[0]
    R = _rot(math.radians(ang))
    # ICP (2D similarity) on facade points near the identified outlines
    outline = np.vstack([np.array(LineString(t.exterior.coords).segmentize(0.25).coords) for t in targets])
    tree = cKDTree(outline)
    src = fac - cen
    W = (src @ R.T) * sc + off
    for it in range(40):
        dd, ii = tree.query(W)
        msk = dd < (1.5 if it < 20 else 1.0)
        a, b = src[msk], outline[ii[msk]]
        ma, mb = a.mean(0), b.mean(0)
        U, S, Vt = np.linalg.svd((b - mb).T @ (a - ma) / len(a))
        D = np.diag([1, np.sign(np.linalg.det(U @ Vt))])
        R = U @ D @ Vt
        off = mb - sc * R @ ma
        W = (src @ R.T) * sc + off
    dd, _ = tree.query(W)
    inl = dd < 1.0
    theta = math.atan2(R[1, 0], R[0, 0])
    return {"theta_rad": theta, "scale": sc, "translation_xz": (off - sc * R @ cen).tolist(),
            "inlier_fraction": float(inl.mean()), "rms_inliers_m": float(np.sqrt((dd[inl] ** 2).mean())),
            "peak": best[0], "peak_second": second[0] if second else 0.0,
            "peak_ratio": best[0] / max(second[0], 1e-9) if second else float("inf"),
            "facade_points": int(len(fac)), "scale_prior": scale_prior, "walker_ground_atlas": g.tolist()}


def to_local(xyz, reg, ty):
    R = _rot(reg["theta_rad"])
    xz = (xyz[:, [0, 2]] @ R.T) * reg["scale"] + np.array(reg["translation_xz"])
    return np.column_stack([xz[:, 0], xyz[:, 1] * reg["scale"] + ty, xz[:, 1]])


def integrate(group: str | None = None) -> int:
    import trimesh
    from generation.meshes import extrude_footprint, pbr, with_material
    from geospatial.scene import load_scene
    cfg = read_json(CONFIG)
    entries = [e for e in cfg["reconstructions"] if group in (None, e["group"])]
    if not entries:
        raise SystemExit(f"no entry for {group} in {CONFIG}")
    e = entries[0]
    p = {**DEFAULTS, **e.get("params", {})}
    ws = RECON_DIR / e["group"]
    scene, hf = load_scene()
    B = {b["id"]: b for b in scene["buildings"]}
    targets = [Polygon(B[i]["footprint"]) for i in e["buildings"]]
    near = Polygon(np.vstack([t.exterior.coords for t in targets])).convex_hull.buffer(60)
    others = [Polygon(b["footprint"]) for b in scene["buildings"]
              if b["id"] not in e["buildings"] and Polygon(b["footprint"]).intersects(near)]
    areas = {a["id"]: a for a in scene["areas"]}
    court = next((Polygon(areas[i]["exterior"]) for i in e.get("control_areas", {}) if i in areas), None)
    P, geom = _load_atlas(ws)
    V = np.asarray(geom.vertices)
    log.info("Registering %s to %s", e["group"], list(e["buildings"].values()))
    reg = register(P, geom, targets, others, court, p)
    # vertical: terrain at each camera's local position vs scaled Atlas ground
    loc = to_local(np.column_stack([P[:, 0], np.array(reg["walker_ground_atlas"]), P[:, 2]]), reg, 0.0)
    terr = np.array([float(hf.sample(x, z)) for x, z in loc[:, [0, 2]]])
    dy = terr - loc[:, 1]
    ty = float(np.median(dy))
    reg.update(ty=ty, vertical_residual_m=float(np.median(np.abs(dy - ty))),
               camera_height_m=float(np.median(P[:, 1] - np.array(reg["walker_ground_atlas"])) * reg["scale"]))
    accepted = (reg["inlier_fraction"] >= p["accept_inlier_fraction"] and reg["rms_inliers_m"] <= p["accept_rms_m"]
                and reg["peak_ratio"] >= p["accept_peak_ratio"])
    reg["accepted"] = bool(accepted)
    reg["at"] = now_iso()
    write_json(ws / "georef.json", {k: v for k, v in reg.items() if k != "walker_ground_atlas"})
    log.info("Registration: scale %.3f, rot %.1f deg, inliers %.0f %%, rms %.2f m, peak ratio %.2f, "
             "vertical residual %.2f m, camera height %.2f m -> %s", reg["scale"], math.degrees(reg["theta_rad"]),
             100 * reg["inlier_fraction"], reg["rms_inliers_m"], reg["peak_ratio"], reg["vertical_residual_m"],
             reg["camera_height_m"], "ACCEPTED" if accepted else "REJECTED")
    if not accepted:
        return 1
    # walker-ground samples (mesh ground within 6 m of the path, 1 m grid) for terrain conforming
    gw = np.array(reg["walker_ground_atlas"])
    dg, cg = cKDTree(P[:, [0, 2]]).query(V[:, [0, 2]])
    gm = (dg < 6) & (np.abs(V[:, 1] - gw[cg]) < 0.25)
    G = to_local(V[gm], reg, ty)
    _, ui = np.unique(np.floor(G[:, [0, 2]]).astype(int), axis=0, return_index=True)
    G = G[ui]
    inside = np.array([any(t.contains(Point(x, z)) for t in targets) for x, _, z in G], bool)
    G = G[~inside]
    write_json(ws / "ground_samples.json", {"status": "estimated", "full_m": 4.0, "fade_m": 14.0,
               "source": f"Atlas mesh ground along the walk, aligned via georef.json ({e['plan']})",
               "samples": [[round(float(a), 2), round(float(b), 2), round(float(c), 2)] for a, b, c in G]})

    # --- crop to the identified buildings --------------------------------------------------
    VL = to_local(V, reg, ty)
    F = np.asarray(geom.faces)
    fc = VL[F].mean(1)
    keep = np.zeros(len(F), bool)
    heights = {}
    for bid, poly in zip(e["buildings"], targets):
        buf = poly.buffer(p["crop_buffer_m"])
        bb = buf.bounds
        cand = np.nonzero((fc[:, 0] > bb[0]) & (fc[:, 0] < bb[2]) & (fc[:, 2] > bb[1]) & (fc[:, 2] < bb[3]))[0]
        # keep a band around the outline: up to crop_buffer_m outside and inner_band_m inside.
        # Deeper inside lies only roof/interior geometry the street-level walk never saw
        # (sky-coloured splat blobs); the procedural core covers it.
        ring = poly.exterior
        inb = np.array([buf.contains(pt) and not (poly.contains(pt) and ring.distance(pt) > p["inner_band_m"])
                        for pt in (Point(fc[i, 0], fc[i, 2]) for i in cand)], bool)
        cand = cand[inb]
        base = float(B[bid]["baseY"])
        ground = np.array([float(hf.sample(x, z)) for x, z in fc[cand][:, [0, 2]]])
        # above the terrain, below max_height_m (drops the splat's sky shell above the roofs)
        cand = cand[(fc[cand, 1] > ground + 0.15) & (fc[cand, 1] < base + p["max_height_m"])]
        keep[cand] = True
        hrel = fc[cand, 1] - base
        heights[bid] = {"top_p99_m": round(float(np.percentile(hrel, 99)), 1),
                        "eave_p90_m": round(float(np.percentile(hrel, 90)), 1),
                        "faces": int(len(cand))}
    sub = geom.submesh([np.nonzero(keep)[0]], append=True)
    sub.vertices = to_local(np.asarray(sub.vertices), reg, ty)
    sub.fix_normals()
    anchor = np.array([np.mean([t.centroid.x for t in targets]), 0.0, np.mean([t.centroid.y for t in targets])])
    anchor[1] = min(float(B[i]["baseY"]) for i in e["buildings"])
    sub.vertices = np.asarray(sub.vertices) - anchor
    parts = {"atlas_facades": sub}
    # procedural core (inset footprints) to fill unseen facades; collider = full footprints
    # core colour = median facade colour sampled from the photographic texture (wall faces only)
    rgb = [150, 140, 125]
    try:
        tex = np.asarray(sub.visual.material.baseColorTexture.convert("RGB"))
        wf = np.abs(sub.face_normals[:, 1]) < 0.2
        uv = sub.visual.uv[sub.faces[wf]].mean(1)
        hh, ww = tex.shape[:2]
        cols = tex[np.clip(((1 - uv[:, 1]) * hh).astype(int), 0, hh - 1), np.clip((uv[:, 0] * ww).astype(int), 0, ww - 1)]
        rgb = [int(v) for v in np.median(cols, axis=0)]
    except Exception as ex:  # noqa: BLE001 - keep default colour
        log.warning("core colour fallback: %s", ex)
    stone = pbr("recon_core_stone", [*rgb, 255], roughness=0.95)
    colliders = []
    for bid, poly in zip(e["buildings"], targets):
        top = heights[bid]["top_p99_m"]
        base = float(B[bid]["baseY"]) - anchor[1]
        core = poly.buffer(-p["core_inset_m"], join_style=2)
        if not core.is_empty:
            cm = extrude_footprint([[x - anchor[0], z - anchor[2]] for x, z in core.exterior.coords[:-1]], [],
                                   base - 1.0, base + heights[bid]["eave_p90_m"])
            parts[f"core_{bid}"] = with_material(cm, stone)
        colliders.append(extrude_footprint([[x - anchor[0], z - anchor[2]] for x, z in poly.exterior.coords[:-1]], [],
                                           base - 2.0, base + top))
    out_dir = CAMPUS_DIR / "models" / "reconstructions"
    out_dir.mkdir(parents=True, exist_ok=True)
    name = e["group"]
    vis = out_dir / f"{name}.glb"
    col = out_dir / f"{name}_collider.glb"
    trimesh.Scene(parts).export(vis)
    trimesh.Scene({f"c{i}": c for i, c in enumerate(colliders)}).export(col)
    aid = f"recon-{name}"
    replaces = [f"bldg-{bid}" for bid in e["buildings"]]
    reg_path = PROCESSED_DIR / "reconstruction_assets.json"
    rr = read_json(reg_path) if reg_path.exists() else {"campusAssets": [], "metadata": {}}
    rr["campusAssets"] = [a for a in rr.get("campusAssets", []) if a["id"] != aid] + [{
        "id": aid, "type": "reconstruction", "url": f"models/reconstructions/{name}.glb",
        "position": [round(float(v), 3) for v in anchor], "rotation": [0, 0, 0], "scale": [1, 1, 1],
        "colliderUrl": f"models/reconstructions/{name}_collider.glb"}]
    rr["replacesAssets"] = sorted(set(rr.get("replacesAssets", [])) | set(replaces))
    rr.setdefault("metadata", {})[aid] = {
        "status": "estimated", "method": "World Labs Atlas images2PosedRGBD + posedImages2Splats (draft) + "
        "splats2Mesh, aligned to OSM footprints (rotation about Y, scale, translation) and DEM terrain",
        "buildings": e["buildings"], "identifiedBy": e["identified_by"], "sourceVideo": e["source_video"],
        "videoWindowS": e["video_window_s"], "atlasPlan": e["plan"], "georef": f"data/reconstructions/{name}/georef.json",
        "alignment": {k: reg[k] for k in ("scale", "inlier_fraction", "rms_inliers_m", "peak_ratio", "vertical_residual_m")},
        "measuredHeights": heights, "textures": "photographic (Atlas splat-to-mesh bake from the video frames)",
        "core": "procedural core (median facade colour) inset by %.1f m fills facades not seen in the video" % p["core_inset_m"],
        "collider": "OSM footprints extruded to the measured roof top", "reviewRequired": True,
        "replaces": replaces}
    write_json(reg_path, rr)
    ov = read_json(OVERRIDES)
    for bid in e["buildings"]:
        ov["buildings"][bid] = {"height": heights[bid]["top_p99_m"], "status": "estimated", "confidence": "medium",
                                "source": f"Atlas reconstruction {e['plan']} aligned to OSM (see {aid}); provisional "
                                          f"until verified in game"}
    write_json(OVERRIDES, ov)
    log.info("Integrated %s: heights %s; replaces %s", aid, heights, replaces)
    return 0
