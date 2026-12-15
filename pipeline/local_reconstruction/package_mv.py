"""Publish the multi-view local candidate (pilot walk + registered frames of two more videos) as a separate
experimental candidate next to local_pilot and the Atlas candidates, without replacing any of them:
  frontend/public/campus/local_multiview/{local_multiview_compact.spz, manifest.json, viewing_regions.json}
The full-quality SPZ (SH 3) stays in data/local_reconstruction/candidate_mv/ (same frame, same transform).

viewing_regions.json: direction-dependent coverage along the training cameras. For path points every 2 m along
all training cameras (pilot + other videos), each of 8 heading sectors (45 deg, compass, direction the viewer
looks) is 'verified' when >= 3 training views within 3 m look into it, 'supported' with 1-2 such views or >= 3
within 8 m, otherwise 'unobserved'. Heading convention: 0 = north (-z), 90 = east (+x), campus local.
"""
import hashlib
from datetime import datetime, timezone

import numpy as np

from common import CAMPUS_DIR, DATA_DIR, read_json, write_json
from atlas_refined import geometry as g

LR = DATA_DIR / "local_reconstruction"
DS = "mv_khw_v"
EXP = "m30k_khw_v"
SECT = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def train_cameras():
    """(centre in campus local, viewing heading deg, source) for every training image of the dataset."""
    from scipy.spatial.transform import Rotation
    out = []
    lines = [l for l in (LR / "datasets" / DS / "sparse/0/images.txt").read_text().splitlines() if l]
    for l in lines:
        p = l.split()
        qw, qx, qy, qz = map(float, p[1:5])
        R = Rotation.from_quat([qx, qy, qz, qw]).as_matrix()
        C = -R.T @ np.array(list(map(float, p[5:8]))) + g.OFFSET
        f = R[2]
        hd = (np.degrees(np.arctan2(f[0], -f[2])) + 360) % 360
        src = "kmAyQmmXuNQ" if p[9].startswith("KM") else "HWS0S5J4CrM" if p[9].startswith("HW") else "TMsyf4WBJ9Q"
        out.append((C, hd, src))
    return out


def viewing_regions(cams, step=2.0):
    C = np.array([c[0] for c in cams]); hd = np.array([c[1] for c in cams]); src = [c[2] for c in cams]
    order = np.argsort([0 if s == "TMsyf4WBJ9Q" else 1 for s in src], kind="stable")
    pts = []
    for i in order:                                  # greedy 2 m thinning over all camera centres
        if all(np.linalg.norm(C[i, [0, 2]] - q[[0, 2]]) >= step for q in pts):
            pts.append(C[i])
    sec = (((hd + 22.5) % 360) // 45).astype(int)
    rows = []
    for q in pts:
        d = np.linalg.norm(C[:, [0, 2]] - q[[0, 2]], axis=1)
        s = {}
        for k, name in enumerate(SECT):
            n3 = int(((d < 3) & (sec == k)).sum()); n8 = int(((d < 8) & (sec == k)).sum())
            s[name] = "verified" if n3 >= 3 else "supported" if (n3 >= 1 or n8 >= 3) else "unobserved"
        srcs = sorted({src[j] for j in np.where(d < 3)[0]})
        rows.append({"position": [round(float(x), 2) for x in q], "sectors": s, "sources_within_3m": srcs})
    return {"frame": "campus local metres (X east, Y up, Z south); position = camera eye",
            "heading_convention": "direction the viewer looks; 0 = north (-z), 90 = east (+x); 8 sectors of 45 deg",
            "rule": "verified: >= 3 training views within 3 m in that sector; supported: 1-2 within 3 m or >= 3 within 8 m",
            "lateral_tolerance_m": {"verified": 3, "supported": 8, "degraded": 15},
            "points": rows,
            "summary": {k: int(sum(1 for r in rows for v in r["sectors"].values() if v == k)) for k in ("verified", "supported", "unobserved")}}


def main():
    cand = LR / "candidate_mv"
    web = CAMPUS_DIR / "local_multiview"
    web.mkdir(parents=True, exist_ok=True)
    import shutil
    shutil.copy2(cand / "local_multiview_compact.spz", web / "local_multiview_compact.spz")
    met = read_json(LR / "eval/metrics.json")
    ds = read_json(LR / "datasets" / DS / "dataset.json")
    cams = train_cameras()
    vr = viewing_regions(cams)
    write_json(web / "viewing_regions.json", vr)
    write_json(cand / "viewing_regions.json", vr)
    cov = read_json(LR / "coverage/coverage.json")
    pick = lambda k: {"heldout": {s: met[k]["heldout"][s] for s in ("all", "guney_meydan", "passage")},
                      "independent_other_videos": {s: met[k]["extraval"][s] for s in ("forward_lt30", "oblique_30_90", "reverse_ge90")},
                      "route": met[k].get("route"), "sweep": met[k]["sweep"]["summary"] if "sweep" in met[k] else None,
                      "geometry": {x: met[k]["geometry"][x] for x in ("wall_alignment_vs_gis", "ground_minus_terrain_m_p5_50_95",
                                   "walked_tube_opaque_splats", "within_1m_of_cameras", "splats", "file_bytes", "sh_degree")}
                      if "geometry" in met[k] else None}
    reg = read_json(LR / "extra/colmap/km_hw/registration_extend.json")
    extra = ds["extra_frames"]
    timing = read_json(LR / "experiments" / EXP / "timing.json")
    man = {
        "version": 1, "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": "experimental, not validated for default use; separate from local_pilot and the Atlas candidates",
        "zone": "Güney Meydan + Hamlin-Washburn passage + café terrace stairs (pilot walk TMsyf4WBJ9Q 385-500 s)",
        "method": "Brush v0.3.0 Gaussian splatting trained locally (RTX 4080 Laptop) on the pilot walk plus frames "
                  "of two more campus videos registered into the calibrated frame with COLMAP 4.2.1; no paid API",
        "files": {
            "compact": {"path": "local_multiview_compact.spz", "sha256": sha(web / "local_multiview_compact.spz"),
                        "bytes": (web / "local_multiview_compact.spz").stat().st_size, "sh_degree": 1,
                        "note": "alpha > 0.02, SH degree 1"},
            "full_quality_offline": {"path": "data/local_reconstruction/candidate_mv/local_multiview.spz",
                                     "sha256": sha(cand / "local_multiview.spz"),
                                     "bytes": (cand / "local_multiview.spz").stat().st_size, "sh_degree": 3}},
        "frame": "W = GIS-corrected campus local - OFFSET (metric, y-up); identical to local_pilot and atlas_pilot hybrid*.spz",
        "transform": {"position": g.OFFSET.tolist(), "rotation": [0, 0, 0], "scale": 1},
        "alignment": {
            "pilot_poses": "calibrated COLMAP model mapped into W by the GIS control fit (corner rms 0.05 m); unchanged",
            "other_videos": "registered into the same COLMAP model with the pilot frames held fixed "
                            "(mapper --Mapper.fix_existing_frames 1); pilot camera centres moved < 1e-12 m",
            "registration_median_reprojection_px": round(float(np.median([f["reproj_med_px"] for f in extra])), 3),
            "registered_frames": reg["registered_new"], "frames_offered": reg["frames_per_dir"],
            "wall_offset_vs_gis_footprints_median_abs_m": {k: v["abs_offset_median_m"] for k, v in
                                                          met["local_mv"]["geometry"]["wall_alignment_vs_gis"].items()},
            "ground_minus_terrain_m_p5_50_95": met["local_mv"]["geometry"]["ground_minus_terrain_m_p5_50_95"]},
        "viewing_regions": {"file": "viewing_regions.json", "summary": vr["summary"],
                            "advice": "Forward and lateral (<= 8 m) views along the pilot walk are supported. New "
                                      "oblique and reverse coverage exists only on the passage stairs / café terrace "
                                      "(winter video) and along the passage 3 m off the walk (summer video). Reverse "
                                      "views on the lawn and from the basketball court remain unobserved."},
        "direction_coverage_by_facade": {k: {"name": b["name"], "faces_by_video": b["faces_by_video"]}
                                         for k, b in cov["buildings"].items()},
        "provenance": {
            "videos": {"TMsyf4WBJ9Q": "385-500 s, spring, 1280x720 (pilot walk)",
                       "kmAyQmmXuNQ": "1454-1539 s, summer, 640x360 (passage walk; lawn segment 1140-1454 s could not be linked)",
                       "HWS0S5J4CrM": "1095-1139 s, winter with snow, 1280x720 (passage stairs, café terrace, court end)"},
            "permission": "per pipeline/config/videos.json (stated by the project owner 2026-12-13)",
            "training_frames": {"TMsyf4WBJ9Q": ds["frames"], "kmAyQmmXuNQ": sum(1 for f in extra if f["split"] == "train" and f["video"] == "kmAyQmmXuNQ"),
                                "HWS0S5J4CrM": sum(1 for f in extra if f["split"] == "train" and f["video"] == "HWS0S5J4CrM")},
            "held_out": {"pilot_photographs": ds["held_out_excluded"],
                         "other_video_validation": [f["image"] for f in extra if f["split"] == "val"],
                         "rule": "validation frames and their +-2 neighbours never enter training, plates or colour fits"},
            "masks": "people/vehicles (torchvision Mask R-CNN), sky (alpha on pilot frames, ignored on other videos), "
                     "snow/glare, seasonal vegetation, undistortion border",
            "colour": {"per_video_gain_rgb_order_bgr": ds["colour_video_median"],
                       "reference": "local_pilot.spz renders, only views within 30 deg of a pilot view"}},
        "training": {"steps": 30000, "wall_time_s": timing["wall_s"], "peak_gpu_mib_total": 7939,
                     "gpu_mib_before_training": 2386, "splats_before_cleanup": 2713627,
                     "floaters": read_json(LR / "experiments" / EXP / "floaters.json") if (LR / "experiments" / EXP / "floaters.json").exists() else None},
        "metrics": {"local_multiview_full": pick("local_mv"), "local_multiview_compact": pick("local_mv_compact"),
                    "local_pilot_full": pick("f30k_269_clean"), "local_pilot_compact": pick("local_pilot_compact")},
        "licences": {"Brush": "Apache-2.0", "COLMAP": "BSD-3-Clause", "Spark renderer": "MIT", "SPZ format": "MIT",
                     "torchvision Mask R-CNN (mask generation only, not shipped)": "BSD-3-Clause code; COCO-trained weights",
                     "output": "derived from project video frames; no third-party model weights in the splat"},
        "report": "data/processed/LOCAL_MULTIVIEW_RECONSTRUCTION.md",
    }
    write_json(web / "manifest.json", man)
    write_json(cand / "manifest.json", man)
    return man


if __name__ == "__main__":
    m = main()
    print(m["files"], m["viewing_regions"]["summary"])
