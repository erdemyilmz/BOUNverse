"""Publish the local (zero-API-cost) splat candidate for the experimental photographic mode, next to the Atlas
candidate and without replacing it: frontend/public/campus/local_pilot/{local_pilot_compact.spz, manifest.json}.
The full-quality SPZ (SH degree 3) stays in data/local_reconstruction/candidate/."""
import hashlib
import json
import shutil
from datetime import datetime, timezone

from common import CAMPUS_DIR, DATA_DIR, read_json, write_json
from atlas_refined import geometry as g

LR = DATA_DIR / "local_reconstruction"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    cand = LR / "candidate"
    web = CAMPUS_DIR / "local_pilot"
    web.mkdir(parents=True, exist_ok=True)
    shutil.copy2(cand / "local_pilot_compact.spz", web / "local_pilot_compact.spz")
    met = read_json(LR / "eval/metrics.json")
    ds = read_json(LR / "datasets/dense269_alpha_cp/dataset.json")
    pick = lambda k: {"heldout": {s: met[k]["heldout"][s] for s in ("all", "guney_meydan", "passage")},
                      "sweep": met[k]["sweep"]["summary"],
                      "geometry": {x: met[k]["geometry"][x] for x in ("wall_alignment_vs_gis", "ground_minus_terrain_m_p5_50_95",
                                                                     "walked_tube_opaque_splats", "within_1m_of_cameras", "splats", "file_bytes", "sh_degree")}}
    man = {
        "version": 1, "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": "experimental, not validated for default use",
        "zone": "Güney Meydan + Hamlin-Washburn passage (TMsyf4WBJ9Q 385-500 s)",
        "method": "Brush v0.3.0 Gaussian splatting, trained locally (RTX 4080 Laptop), no paid API",
        "files": {
            "compact": {"path": "local_pilot_compact.spz", "sha256": sha(web / "local_pilot_compact.spz"),
                        "bytes": (web / "local_pilot_compact.spz").stat().st_size, "sh_degree": 1},
            "full_quality_offline": {"path": "data/local_reconstruction/candidate/local_pilot.spz",
                                     "sha256": sha(cand / "local_pilot.spz"), "bytes": (cand / "local_pilot.spz").stat().st_size, "sh_degree": 3}},
        "frame": "W = GIS-corrected campus local - OFFSET (metric, y-up); identical to atlas_pilot hybrid*.spz",
        "transform": {"position": g.OFFSET.tolist(), "rotation": [0, 0, 0], "scale": 1},
        "registration": "trained directly on the calibrated COLMAP poses mapped into W (atlas_refined/geometry.py; "
                        "GIS control fit, corner rms 0.05 m); no post-alignment. Same registration metadata as "
                        "atlas_pilot/control_points_xyz.json and viewing_regions.json applies.",
        "viewing_regions": "/campus/atlas_pilot/viewing_regions.json (verified 3 m / supported 8 m / degraded 15 m around the walk). "
                           "Reverse and strongly oblique views are worse than the Atlas hybrid: keep forward-facing headings.",
        "training": {"frames": ds["frames"], "held_out_excluded": ds["held_out_excluded"],
                     "inputs": "144 Atlas training frames + 125 more calibrated frames >= 0.667 s from any held-out frame",
                     "sky": "transparent (alpha from sky masks)", "transients": "people/vehicles replaced by clean plates",
                     "steps": 30000, "wall_time_s": read_json(LR / "experiments/f30k_269_alpha_cp/timing.json")["wall_s"],
                     "floaters": json.loads((LR / "experiments/f30k_269_alpha_cp/floaters.json").read_text()) if (LR / "experiments/f30k_269_alpha_cp/floaters.json").exists() else None},
        "metrics": {"local_pilot_full": pick("f30k_269_clean"), "local_pilot_compact": pick("local_pilot_compact"),
                    "atlas_C2_clean": pick("atlas_C2_clean"), "atlas_hybrid_v2": pick("atlas_hybrid_v2"),
                    "atlas_B_original": pick("atlas_B_original")},
        "licences": {"Brush": "Apache-2.0", "Spark renderer": "MIT", "SPZ format": "MIT",
                     "torchvision Mask R-CNN (mask generation only, not shipped)": "BSD-3-Clause code; COCO-trained weights",
                     "output": "derived from project video frames; no third-party model weights in the splat"},
        "report": "data/processed/LOCAL_RECONSTRUCTION_PILOT.md",
    }
    write_json(web / "manifest.json", man)
    write_json(cand / "manifest.json", man)
    return man


if __name__ == "__main__":
    m = main()
    print(m["files"])
