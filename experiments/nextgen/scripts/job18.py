"""Blender bake job for Step 18A: the 17A building lightmap layouts (geometry unchanged, published v17 GLBs) plus the
v18 support-conformed ground, lit like the app's production-daylight-v1: sun-suppressed environment x 1.15 (sky18.py),
directional sun 2.8 colour #fff3df for the bounce pass. Hemisphere fill is not baked (the lightmap replaces all
diffuse ambient at runtime, hemisphere included). usage: job18.py tag"""
import json, sys
from common_ng import NG
import job17 as J
B17 = NG / "work/bake17"; B18 = NG / "work/bake18"
lin = J.lin


def main(tag, only=None):
    sky = json.load(open(B18 / "sky.json"))
    targets = only or ["BSC-021", "BSC-018", "BSC-057", "BSC-050", "BSC-053", "BSC-041", "BSC-048", "ground"]
    J.B = B17
    J.build("tmp18", targets)
    job = json.load(open(B17 / "job17_tmp18.json")); (B17 / "job17_tmp18.json").unlink()
    for t in job["targets"]:
        if t["group"] == "ground":
            t["npz"] = str(B18 / f"{t['name']}_lm.npz")
    job.update({"sky": str(B18 / "sky_sunfree_blender.hdr"), "env_strength": 1.15, "sun_strength": 2.8, "sun_color": [lin(255), lin(243), lin(223)],
                "sun_dir_blender": sky["sun_dir_blender"], "out": str(B18)})
    json.dump(job, open(B18 / f"job18_{tag}.json", "w"), indent=1)
    print(len(job["targets"]), "targets", len(job["glb_occluders"]), "occluders")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2].split(",") if len(sys.argv) > 2 else None)
