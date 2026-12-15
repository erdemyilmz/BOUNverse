"""Candidate v2 (2026-12-14): the refined hybrid re-packaged against the corrected terrain and the GIS colliders.

hybrid.spz            unchanged photographic geometry (W frame, GIS registration). Composition:
                      C2 (refined Atlas, v2 masks) everywhere, except splats nearest to the walk after 452 s and within
                      20 m of it, which come from the CLEANED ORIGINAL reconstruction (B_clean) - i.e. Güney Meydan from C2,
                      the Hamlin-Washburn passage and court from the cleaned original. C1 is NOT used.
hybrid_conformed.spz  hybrid with the remaining photographic-ground vs terrain residual removed (now small, because the
                      terrain was corrected to the photographed ground instead of bending the splat by up to 4.4 m).
Previous v1 package kept in candidate/previous_v1_20261214/.
"""
from __future__ import annotations

import json
import shutil

import numpy as np

from common import CAMPUS_DIR, DATA_DIR, read_json, write_json
from atlas_refined import export as X, geometry as g

OUT = DATA_DIR / "atlas_refined"
CAND = OUT / "candidate"
PREV = CAND / "previous_v1_20261214"
WORK = OUT / "work"
COMPOSITION = {
    "rule": "per splat: nearest walk time t* (dense camera path 385-500 s) and plan distance d to the walk after the seam; "
            "source = cleaned original (B_clean) if t* >= 452 s and d < 20 m, else refined C2",
    "seam_walk_time_s": 452.0, "passage_corridor_m": 20.0,
    "guney_meydan": "C2: refined Atlas posedImages2Splats (op aadcfba6, asset 2810671f), v2 masks, cleaned (work/C2_clean.spz)",
    "passage_and_court": "B_clean: the ORIGINAL 2026-12-13 Atlas reconstruction (asset c4b7145d), moved into W and cleaned "
                         "(work/B_clean.spz)",
    "not_used": "C1 (op f15f89d3, v1 masks) is NOT part of either hybrid; it is kept only in original/ for comparison",
    "counts": {"C2": 1081573, "B_clean": 321351, "total": 1402924},
}


def backup():
    if PREV.exists():
        return
    PREV.mkdir(parents=True)
    for f in CAND.iterdir():
        if f.is_file():
            shutil.copy2(f, PREV / f.name)


def control_points() -> dict:
    """XYZ control points with visual (photographic) and physical (collider / terrain / in-game probe) measurements."""
    from atlas_refined import control
    from atlas_refined.terrain_check import after, before
    cp = read_json(OUT / "alignment/control_points.json")["gis"]
    hf, hb = after(), before()
    pts = []
    # 1. plan corners (fit) and leave-one-out
    rc = {k: g.old_local_to_local(np.array([[v[0], 0, v[1]]]))[0] for k, v in cp["reconstruction_corners_old_local"].items()}
    for k, mp in cp["map_corners"].items():
        x, z = mp
        r = rc[k]
        pts.append({"id": f"corner-{k}", "kind": "building corner (used in fit)", "map_xyz": [x, round(float(hf.sample(x, z)), 3), z],
                    "map_source": "official GIS footprint corner (cbs.bogazici.edu.tr ykr_yapi); y = corrected terrain at the corner",
                    "visual_xz": [round(float(r[0]), 3), round(float(r[2]), 3)],
                    "visual_source": "intersection of RANSAC wall lines fitted to COLMAP points (photographed facades)",
                    "residual_plan_m": round(cp["corner_residuals_m"][k], 3),
                    "leave_one_out_m": round(cp["leave_one_out"][k]["residual_m"], 3)})
    # 2. facades: visual (photographed wall) vs physical (collider face = GIS footprint)
    val = read_json(DATA_DIR / "architecture/hw/validation_gis.json")
    for r in val["photographed_walls_vs_runtime_footprints"]:
        a, b = np.array(r["a"]), np.array(r["b"])
        m = (a + b) / 2
        pts.append({"id": f"facade-{r['building']}-e{r['edge']}", "kind": "facade (wall face)",
                    "map_xyz": [round(float(m[0]), 3), round(float(hf.sample(*m)) + 3.0, 3), round(float(m[1]), 3)],
                    "edge_xz": [r["a"], r["b"]], "points": r["points"], "camera_distance_m": r["camera_distance_m"],
                    "visual_minus_physical_m": r["offset_m"], "visual_spread_m": r["spread_m"],
                    "sign": "positive = photographed wall outside the collider face",
                    "physical": f"collider arch-{r['building']} (GIS footprint extruded)"})
    # 3. independent facades (not in the fit)
    ind = read_json(OUT / "alignment/independent_controls.json")["registrations"]["gis"]
    for r in ind["facades_vs_gis"]:
        if r["in_fit"] or r["building"] in ("BSC-021", "BSC-018"):
            continue
        a, b = np.array(r["a"]), np.array(r["b"])
        m = (a + b) / 2
        pts.append({"id": f"independent-{r['building']}-e{r['edge']}", "kind": "facade, independent check (not in fit)",
                    "name": r["name"], "map_xyz": [round(float(m[0]), 3), round(float(hf.sample(*m)) + 3.0, 3), round(float(m[1]), 3)],
                    "points": r["points"], "camera_distance_m": r["camera_distance_m"],
                    "visual_minus_map_m": r["offset_m"], "visual_spread_m": r["spread_m"],
                    "reliability": "low: sparse points at 18-45 m"})
    # 4. ground: photographed ground vs terrain (before / after) vs in-game physics probe
    gs = read_json(OUT / "terrain/ground_samples_gis.json")
    S, T = np.array(gs["samples"]), np.array(gs["walk_time_s"])
    nc = gs["samples_colmap"]
    probe = {}
    pin, pout = OUT / "terrain/probe/meta.json", OUT / "terrain/probe/out.json"
    if pin.exists() and pout.exists():
        for (x, z, y), mm in zip(read_json(pout), read_json(pin)):
            if mm["kind"] == "photo_ground":
                probe[(round(x, 2), round(z, 2))] = y
    for t0 in np.arange(385, 500, 5):
        m = (T[:nc] >= t0) & (T[:nc] < t0 + 5)
        if m.sum() < 3:
            continue
        P = S[:nc][m]
        x, y, z = np.median(P, 0)
        pr = [probe[k] - S[i, 1] for i in np.nonzero(m)[0] for k in [(round(S[i, 0], 2), round(S[i, 2], 2))] if k in probe]
        pts.append({"id": f"ground-t{int(t0)}", "kind": "walker ground", "walk_time_s": [float(t0), float(t0 + 5)],
                    "visual_xyz": [round(float(x), 2), round(float(y), 2), round(float(z), 2)], "samples": int(m.sum()),
                    "terrain_before_minus_visual_m": round(float(np.median(hb.sample(P[:, 0], P[:, 2]) - P[:, 1])), 2),
                    "terrain_after_minus_visual_m": round(float(np.median(hf.sample(P[:, 0], P[:, 2]) - P[:, 1])), 2),
                    "ingame_floor_minus_visual_m": round(float(np.median(pr)), 2) if pr else None,
                    "ingame_probes": len(pr)})
    # 5. constructed levels
    for r in gs.get("level_area_surfaces", []):
        pts.append({"id": f"level-{r['id']}", "kind": "observed level surface (court)", "visual_y": r["floor_y_median"],
                    "spread_m": r["spread_p10_p90_m"], "points": r["floor_points"], "applied_to_terrain": r["accepted"]})
    camp = read_json(CAMPUS_DIR / "campus.json")
    for c in camp["connections"]:
        if c["kind"] != "staircase":
            continue
        P = np.array(c["points"])
        if not (np.any((P[:, 0] > 160) & (P[:, 0] < 225) & (P[:, 2] > 55) & (P[:, 2] < 100))):
            continue
        d = np.hypot(S[:nc, 0][:, None] - P[[0, -1], 0], S[:nc, 2][:, None] - P[[0, -1], 2])
        ends = []
        for j in (0, 1):
            k = d[:, j] < 2.0
            ends.append({"xyz_physical": P[[0, -1][j]].round(3).tolist(),
                         "visual_ground_y": round(float(np.median(S[:nc][k, 1])), 2) if k.sum() >= 2 else None})
        pts.append({"id": c["id"], "kind": "staircase ends", "ends": ends, "stepCount": c.get("stepCount"),
                    "rise_physical_m": round(float(P[-1, 1] - P[0, 1]), 2)})
    rp = read_json(CAND / "recorded_passage_gis.json")
    out = {"_doc": "XYZ control points (campus local metres, x east, y up, z south). visual = photographic evidence "
                   "(calibrated COLMAP model of TMsyf4WBJ9Q 385-500 s in the GIS registration); map = official GIS / OSM; "
                   "physical = terrain, colliders and in-game physics probes after the 2026-12-14 correction.",
           "registration": {"plan_scale_relative_to_old_georef": cp["scale_relative_to_old_georef"], "rotation_deg": cp["rotation_deg"],
                            "translation_xz": cp["translation"], "ty_m": g.TY, "corner_rms_m": cp["corner_rms_m"],
                            "W_to_campus_offset": g.OFFSET.tolist()},
           "camera_height_m": {"median": rp["camera_height_m_median"], "p10_p90": rp["camera_height_m_p10_p90"]},
           "points": pts}
    write_json(CAND / "control_points_xyz.json", out)
    return out


def build():
    from atlas_refined import hybrid
    backup()
    F = X.ground_field(save=True)
    src = CAND / "hybrid.spz"
    dst = WORK / "C_hybrid_conformed_v2.spz"
    conf = X.conform(src, dst, F)
    shutil.copy2(src, WORK / "C_hybrid_v2.spz")
    cpx = control_points()
    prev_src = read_json(PREV / "sources.json")
    extra = {"inferred": prev_src.get("inferred_frames", []),
             "variants_built": prev_src.get("variants_built"),
             "cleaning": prev_src.get("cleaning"), "rendering_note": prev_src.get("rendering_note"),
             "depth_note": "see depth_report.json",
             "composition": COMPOSITION,
             "variant_notes": {
                 "hybrid_conformed": f"recommended: photographic ground on the corrected physics terrain; residual shift "
                                     f"p5/50/95 {conf['shift_m_p5_50_95']} m (was -0.94/1.6/4.2 m before the terrain correction)",
                 "hybrid": "true photographic geometry in the GIS registration (unchanged file); now within ~0.1-0.4 m of the terrain",
                 "refined_c2_observed": "diagnostic; do not show the passage from it",
                 "composition": "C2 around Güney Meydan + CLEANED ORIGINAL reconstruction in the passage and court; C1 not used"}}
    man = X.package({"hybrid_conformed": dst, "hybrid": WORK / "C_hybrid_v2.spz"},
                    {"B_original_20261213": CAND / "original" / "asset_c4b7145d21669b1da3889d68e19f95ef.spz",
                     "C1_refined_raw": CAND / "original" / "asset_3fb4b38c9903ba81360004a9a6573a4a.spz",
                     "C2_refined_raw": CAND / "original" / "asset_2810671f184f92830f12fae2ca0ce215.spz"},
                    extra, "hybrid_conformed")
    man["version"] = 2
    man["composition"] = COMPOSITION
    man["keeps"] = ("the splat is visual only; collision = campus.json terrain, connections and colliders (Hamlin/Washburn on "
                    "the official GIS footprints since 2026-12-14)")
    man["variant_notes"] = extra["variant_notes"]
    man["render_rules"] = read_json(PREV / "manifest.json").get("render_rules")
    man["registration"] = {"control_points": "atlas_pilot/control_points_xyz.json", "transform": "atlas_pilot/transform.json",
                           "independent_checks": "data/atlas_refined/alignment/independent_controls.json",
                           "terrain_correction": "pipeline/config/terrain_corrections.json"}
    man["files"]["refined_c2_observed"] = read_json(PREV / "manifest.json")["files"].get("refined_c2_observed")
    man["variants"]["refined_c2_observed"] = "candidate/refined_c2_observed.spz (not in the web folder)"
    man["previous_version"] = "candidate/previous_v1_20261214/manifest.json"
    for f in ("control_points_xyz.json", "recorded_passage_gis.json"):
        shutil.copy2(CAND / f, X.WEB / f)
        man["metadata"][f] = f"atlas_pilot/{f}"
    write_json(CAND / "manifest.json", man)
    write_json(X.WEB / "candidate.json", man)
    return {"conform": conf, "control_points": len(cpx["points"]), "ground_field_stats": F.get("stats")}
