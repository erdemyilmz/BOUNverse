"""Candidate package of the refined Atlas pilot for an experimental photographic mode.

Everything here is additive: nothing in campus.json, the architectural models, the terrain or the colliders changes.
Outputs (data/atlas_refined/candidate/, web copies in frontend/public/campus/atlas_pilot/):
  ground_field.npz/json  vertical offset field: reconstruction ground minus refined terrain (from COLMAP ground points)
  conform()              a terrain-conformed copy of a splat (y shifted by -field) so it sits on today's physics ground
  transform.json         W -> campus local, the GIS control-point fit and its residuals, the OSM alternative
  viewing_regions.json   where the camera may go and how far the photographs support it
  bounds.json            regionOfInterest boxes (campus local) and the splat extents
  physics_refs.json      the physical geometry the visual layer must defer to, with per-face offsets
  sources.json           observed / held-out / inferred frames, Atlas operations and their cost
"""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from shapely.geometry import LineString, MultiPoint, Point
from shapely.ops import unary_union

from common import CAMPUS_DIR, DATA_DIR, PROCESSED_DIR, log, read_json, write_json
from atlas_refined import compare as C, geometry as g, splat_step, spz
from atlas_refined.select import OUT, t_of

CAND = OUT / "candidate"
WEB = CAMPUS_DIR / "atlas_pilot"
STEP = 2.0


def _cams_local():
    v = g.views()
    names = v.names
    C_ = np.array([g.cam_matrices(n)[1] for n in names]) + g.OFFSET
    fwd = np.array([g.cam_matrices(n)[0][2] for n in names])           # RDF +z in W = viewing direction
    return names, C_, fwd


# ---------------------------------------------------------------- ground
def ground_points():
    """Reconstructed ground under the walk: COLMAP points within 6 m (plan) of a camera, 0.7-3 m below it."""
    _, cams, _ = _cams_local()
    ids, X, err, tl = g.points3d()
    X = X[(err < 1.5) & (tl >= 3)] + g.OFFSET
    d, i = cKDTree(cams[:, [0, 2]]).query(X[:, [0, 2]])
    rel = X[:, 1] - cams[i, 1]
    gp = X[(d < 6) & (rel < -0.7) & (rel > -3)]
    return gp


def ground_field(save=True) -> dict:
    gp = ground_points()
    r = gp[:, 1] - C.terrain_y(gp[:, 0], gp[:, 2])
    x0, z0 = np.floor(gp[:, [0, 2]].min(0) / STEP) * STEP - 80
    x1, z1 = np.ceil(gp[:, [0, 2]].max(0) / STEP) * STEP + 80
    nx, nz = int((x1 - x0) / STEP) + 1, int((z1 - z0) / STEP) + 1
    S = np.zeros((nz, nx))
    Wt = np.zeros((nz, nx))
    ix = np.clip(np.round((gp[:, 0] - x0) / STEP).astype(int), 0, nx - 1)
    iz = np.clip(np.round((gp[:, 2] - z0) / STEP).astype(int), 0, nz - 1)
    # robust per-cell median first, then smooth
    cell = {}
    for a, b, v in zip(iz, ix, r):
        cell.setdefault((a, b), []).append(v)
    for (a, b), vs in cell.items():
        S[a, b] = np.median(vs) * len(vs)
        Wt[a, b] = len(vs)
    sig = 4.0 / STEP
    num, den = gaussian_filter(S, sig), gaussian_filter(Wt, sig)
    numw, denw = gaussian_filter(S, 25 / STEP), gaussian_filter(Wt, 25 / STEP)
    near = np.where(den > 1e-6, num / np.maximum(den, 1e-12), 0)
    wide = np.where(denw > 1e-9, numw / np.maximum(denw, 1e-12), np.median(r))
    a = np.clip(den / (den.max() * 0.02), 0, 1)
    F = a * near + (1 - a) * wide
    conf = np.clip(den / (den.max() * 0.02), 0, 1)
    out = {"x0": float(x0), "z0": float(z0), "step": STEP, "dy": F.astype(np.float32), "confidence": conf.astype(np.float32),
           "points": len(gp), "residual_percentiles_m": np.percentile(r, [5, 25, 50, 75, 95]).round(2).tolist()}
    if save:
        CAND.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(CAND / "ground_field.npz", **{k: v for k, v in out.items() if isinstance(v, np.ndarray)},
                            x0=out["x0"], z0=out["z0"], step=STEP)
        write_json(CAND / "ground_field.json", {
            "meaning": "dy(x,z) = reconstructed (photographic) ground height minus refined terrain height, campus "
                       "local metres, on a regular grid (row = z, column = x). Positive: the photographs put the "
                       "ground higher than the terrain. conform() subtracts it from a splat so the visual ground "
                       "lies on today's physics terrain. Since 2026-12-14 the terrain itself was corrected to the "
                       "photographed ground where the evidence supports it (config/terrain_corrections.json), so dy is "
                       "now a small residual.",
            "dy_rows": np.round(F, 2).tolist(), "confidence_rows": np.round(conf, 2).tolist(),
            "x0": out["x0"], "z0": out["z0"], "step": STEP, "shape": list(F.shape),
            "ground_points": len(gp), "residual_percentiles_m_p5_25_50_75_95": out["residual_percentiles_m"],
            "file": "ground_field.npz (arrays dy, confidence)"})
    return out


def sample_field(F: dict, x, z):
    fx, fz = (np.asarray(x) - F["x0"]) / F["step"], (np.asarray(z) - F["z0"]) / F["step"]
    nz, nx = F["dy"].shape
    fx, fz = np.clip(fx, 0, nx - 1.001), np.clip(fz, 0, nz - 1.001)
    ix, iz = np.floor(fx).astype(int), np.floor(fz).astype(int)
    ax, az = fx - ix, fz - iz
    Y = F["dy"]
    return (Y[iz, ix] * (1 - ax) * (1 - az) + Y[iz, ix + 1] * ax * (1 - az) + Y[iz + 1, ix] * (1 - ax) * az
            + Y[iz + 1, ix + 1] * ax * az)


def conform(src: Path, dst: Path, F: dict | None = None) -> dict:
    """Shift every splat (W frame) vertically by -dy so the photographic ground meets the physics terrain."""
    F = F or ground_field(save=False)
    sp = spz.read(src)
    L = sp.xyz + g.OFFSET
    dy = sample_field(F, L[:, 0], L[:, 2])
    sp.xyz = sp.xyz - np.column_stack([np.zeros_like(dy), dy, np.zeros_like(dy)])
    spz.write(sp, dst)
    return {"shift_m_p5_50_95": np.percentile(dy, [5, 50, 95]).round(2).tolist()}


# ---------------------------------------------------------------- geography
def transform() -> dict:
    cp = read_json(OUT / "alignment/control_points.json")
    w = g.world()
    return {
        "splat_frame": "W: metric, y-up, right-handed (x east-ish, z south-ish as campus local). Splat files are in W.",
        "W_to_campus_local": {"translation": g.OFFSET.tolist(), "rotation_quaternion_xyzw": [0, 0, 0, 1], "scale": 1.0,
                              "spark_transform": {"position": g.OFFSET.tolist(), "quaternion": [0, 0, 0, 1], "scale": 1}},
        "campus_local": "frontend/public/campus/campus.json origin (lat/lon/elevation) as shipped; x east, y up, z south",
        "how_W_was_made": "COLMAP model (310 calibrated frames) -> original Atlas frame -> old georef (georef.json, scale "
                          "0.857) -> GIS control-point correction (similarity in plan, s*y + ty vertically) -> minus "
                          "offset. COLMAP->W is a similarity with scale %.5f." % w["scale"],
        "control_point_fit_gis": cp["gis"],
        "alternative_fit_osm": cp["osm"],
        "independent_scale_cues": cp["independent_scale_cues"],
        "vertical": {"ty_m": g.TY, "note": "ty = median offset of reconstructed ground points to the refined terrain "
                     "in the passage section (2026-12-13). On 2026-12-14 the terrain was corrected to the photographed "
                     "ground (Güney Meydan was 2.5-4.4 m too low in the 30 m DEM); ground_field.json holds the residual. "
                     "The absolute vertical datum stays uncertain by about 1 m (DEM-based)."},
        "residual_summary": {
            "plan_corner_rms_m": float(np.sqrt(np.mean(np.square(list(cp["gis"]["corner_residuals_m"].values()))))),
            "plan_leave_one_out_m": cp["gis"].get("leave_one_out"),
            "osm_footprint_corner_residuals_m": cp["osm"]["corner_residuals_m"]},
    }


def face_offsets() -> dict:
    """Signed plan offset of each reconstructed (GIS-aligned) facade line from the runtime collider footprint."""
    from atlas_refined import control
    fit = read_json(OUT / "alignment/control_points.json")["gis"]
    W = control.walls()[0]
    camp = read_json(CAMPUS_DIR / "campus.json")
    fps = {b["registryId"]: np.array(b["footprint"]) for b in camp["buildings"] if b.get("registryId") in ("BSC-021", "BSC-018")}
    owner = {"W_SW": "BSC-018", "W_NW": "BSC-018", "H_NE": "BSC-021", "H_NW": "BSC-021"}
    out = {}
    for k, wl in W.items():
        c, d = np.asarray(wl["c"]), np.asarray(wl["d"])
        tr = wl["t_range"]
        pts_old = np.array([c + t * d for t in np.linspace(tr[0], tr[1], 9)])
        L = g.old_local_to_local(np.column_stack([pts_old[:, 0], np.zeros(9), pts_old[:, 1]]))[:, [0, 2]]
        poly = fps[owner[k]]
        ring = LineString(np.vstack([poly, poly[:1]]))
        from shapely.geometry import Polygon
        P = Polygon(poly)
        dist = [ring.distance(Point(p)) * (-1 if P.contains(Point(p)) else 1) for p in L]
        out[k] = {"building": owner[k], "offset_m_outside_positive_median": round(float(np.median(dist)), 3),
                  "min_max_m": [round(float(min(dist)), 3), round(float(max(dist)), 3)]}
    return out


def viewing_regions() -> dict:
    names, cams, fwd = _cams_local()
    tr = set(read_json(OUT / "selection.json")["train"])
    line = LineString(cams[:, [0, 2]])
    regions = {}
    for lab, r in (("verified", 3.0), ("supported", 8.0), ("degraded", 15.0)):
        poly = line.buffer(r, quad_segs=8).simplify(0.3)
        regions[lab] = {"radius_m": r, "polygon_xz": [list(map(lambda v: round(v, 2), p)) for p in poly.exterior.coords]}
    heads = []
    for n, c, f in zip(names, cams, fwd):
        if n in tr:
            heads.append({"t": t_of(n), "x": round(float(c[0]), 2), "y": round(float(c[1]), 2), "z": round(float(c[2]), 2),
                          "yaw_deg": round(float(np.degrees(np.arctan2(f[0], -f[2]))), 1)})
    yr = [float(cams[:, 1].min() - 2), float(cams[:, 1].max() + 4)]
    return {"frame": "campus local", "regions": regions, "eye_height_range_m": yr,
            "observed_headings": heads,
            "rules": {"verified": "within 3 m of the recorded walk; views within +-60 deg of an observed heading are "
                                  "photographic; reverse views are reconstructed from far frames and are softer",
                      "supported": "3-8 m off the walk: geometry is constrained but surfaces seen at grazing angles",
                      "degraded": "8-15 m: expect blur, holes and floaters; clamp the camera or fade to the models",
                      "outside": "fall back to the architectural models (representation A)"},
            "path_length_m": round(float(line.length), 1)}


def bounds(splat: Path | None = None) -> dict:
    out = {"frame": "campus local", "regionOfInterest_as_sent_to_atlas": []}
    for b, box in zip(splat_step.BOXES_LOCAL, splat_step.roi()):
        p = np.array(box["frame"]["position"]) + g.OFFSET
        out["regionOfInterest_as_sent_to_atlas"].append({"name": b["name"], "centre": p.round(3).tolist(),
                                                         "quaternion_xyzw": box["frame"]["quaternion"],
                                                         "halfExtents": box["halfExtents"]})
    if splat:
        sp = spz.read(splat)
        L = sp.xyz + g.OFFSET
        out["splat_extent"] = {"min": L.min(0).round(2).tolist(), "max": L.max(0).round(2).tolist(),
                               "p1": np.percentile(L, 1, 0).round(2).tolist(), "p99": np.percentile(L, 99, 0).round(2).tolist(),
                               "splats": len(sp)}
    return out


def physics_refs() -> dict:
    camp = read_json(CAMPUS_DIR / "campus.json")
    assets = {a["id"]: a for a in camp["assets"]}
    ids = ["arch-BSC-021", "arch-BSC-018"]
    return {
        "rule": "The splat is visual only. Collision, walking surface, stairs and building volumes come from these "
                "campus assets, unchanged. Do not derive collision from the splat.",
        "terrain": {"url": camp["terrain"]["modelUrl"], "sha256": camp["topographyBinding"]["terrainSha256"]},
        "buildings": {i: {k: assets[i].get(k) for k in ("url", "colliderUrl", "position")} for i in ids},
        "stairs_and_walkways": [c["id"] for c in camp["connections"]
                                if np.asarray(c["points"]).ndim == 2 and np.any(
                                    (np.asarray(c["points"])[:, 0] > 90) & (np.asarray(c["points"])[:, 0] < 230)
                                    & (np.asarray(c["points"])[:, 2] > 40) & (np.asarray(c["points"])[:, 2] < 110))],
        "structures": [s["id"] for s in camp["structures"]],
        "facade_offsets_splat_vs_collider": face_offsets(),
        "note": "since 2026-12-14 the Hamlin/Washburn colliders use the official GIS footprints, the same outlines the splat "
                "is registered to: photographed facades sit 0.1-0.2 m from the collider faces (positive = splat outside).",
    }


def sources(extra: dict) -> dict:
    sel = read_json(OUT / "selection.json")
    return {"video": "TMsyf4WBJ9Q (authorised walk video), 385-500 s, 30 fps, 1280x720",
            "observed_training_frames": sel["train"], "held_out_validation_frames": sel["validation"],
            "inferred_frames": extra.get("inferred", []),
            "evidence_levels": {"observed": "photographic, posed by COLMAP (0.56-0.78 px median reprojection)",
                                "inferred": "atlasGenerate output: plausible, NOT photographic evidence; never used "
                                            "to judge geometry or appearance"},
            "atlas_operations": read_json(OUT / "spending_log.json")["entries"],
            "depth": read_json(OUT / "depth_report.json") if (OUT / "depth_report.json").exists() else None,
            **{k: v for k, v in extra.items() if k != "inferred"}}


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def package(cands: dict[str, Path], originals: dict[str, Path], extra: dict, default: str) -> dict:
    """cands: label -> splat (W). Copies into candidate/ and the web folder, writes the metadata and a manifest."""
    CAND.mkdir(parents=True, exist_ok=True)
    (CAND / "original").mkdir(exist_ok=True)
    WEB.mkdir(parents=True, exist_ok=True)
    files = {}
    for lab, p in originals.items():
        dst = CAND / "original" / Path(p).name
        if not dst.exists():
            shutil.copy2(p, dst)
        files[f"original/{lab}"] = {"path": str(dst.relative_to(OUT)), "sha256": sha(dst)}
    web = {}
    for lab, p in cands.items():
        dst = CAND / f"{lab}.spz"
        shutil.copy2(p, dst)
        wd = WEB / f"{lab}.spz"
        shutil.copy2(p, wd)
        files[lab] = {"path": dst.name, "sha256": sha(dst), "bytes": dst.stat().st_size}
        web[lab] = {"url": f"atlas_pilot/{lab}.spz", "transform": {"position": g.OFFSET.tolist(), "quaternion": [0, 0, 0, 1], "scale": 1}}
    meta = {"transform.json": transform(), "viewing_regions.json": viewing_regions(),
            "bounds.json": bounds(cands[default]), "physics_refs.json": physics_refs(), "sources.json": sources(extra)}
    for k, v in meta.items():
        write_json(CAND / k, v)
        write_json(WEB / k, v)
    for f in ("ground_field.json", "ground_field.npz"):
        if (CAND / f).exists():
            shutil.copy2(CAND / f, WEB / f)
    manifest = {
        "id": "hamlin-washburn-atlas-refined-pilot",
        "status": "experimental candidate; NOT the default representation",
        "mode": "experimental photorealistic mode only",
        "default_variant": default,
        "variants": web,
        "metadata": {k: f"atlas_pilot/{k}" for k in meta},
        "ground_field": "atlas_pilot/ground_field.json",
        "keeps": "campus.json, architectural models, terrain, stairs and colliders are unchanged and remain the physics",
        "fallback_outside_viewing_regions": "representation A (architectural models)",
        "files": files,
        **{k: v for k, v in extra.items() if k in ("variant_notes",)},
    }
    write_json(CAND / "manifest.json", manifest)
    write_json(WEB / "candidate.json", manifest)
    log.info("packaged %s", list(files))
    return manifest
