"""Step 19A bake job: lightmaps for the seven buildings that replace white placeholders, lit exactly like the 18A bake
(job18.py: sun-suppressed sky x 1.15, sun 2.8 #fff3df for the bounce pass). Occluders: as job17/job18, minus the
placeholder boxes these buildings replace, the other new buildings occlude as targets. The 18A ground lightmap is kept:
the placeholders were already occluders in that bake with the same footprints; only the three service buildings got
lower (9-12 m boxes -> 3 m), which changes ground irradiance only in a few square metres beside them.
usage: (BAKE_OUT=work/bake19) lm_uv.py --base=v17 B:0 B:1 ...; job19.py tag; blender ... bake17_blender.py -- job; post17.py names"""
import json
import sys

from common_ng import NG
import job17 as J

B18 = NG / "work/bake18"; B19 = NG / "work/bake19"
NEW = {"BSC-014": "osm-way-162852683", "BSC-064": "osm-way-746783197", "BSC-066": "osm-way-746788644", "BSC-008": "gis-yapi-108",
       "BSC-022": "osm-way-167449861", "BSC-010": "osm-way-162852688", "BSC-037": "osm-way-162852658"}


def main(tag):
    sky = json.load(open(B18 / "sky.json"))
    J.B = B19; B19.mkdir(parents=True, exist_ok=True)
    J.build("tmp19", list(NEW))
    job = json.load(open(B19 / "job17_tmp19.json")); (B19 / "job17_tmp19.json").unlink()
    occ = [o for o in job["glb_occluders"] if not any(rid in o["path"] for rid in NEW.values())]
    removed = len(job["glb_occluders"]) - len(occ)
    # the new buildings occlude each other as bake targets (bake17_blender hides only other LODs of the same group)
    job["glb_occluders"] = occ
    job.update({"sky": str(B18 / "sky_sunfree_blender.hdr"), "env_strength": 1.15, "sun_strength": 2.8, "sun_color": [J.lin(255), J.lin(243), J.lin(223)],
                "sun_dir_blender": sky["sun_dir_blender"], "out": str(B19)})
    json.dump(job, open(B19 / f"job19_{tag}.json", "w"), indent=1)
    print(len(job["targets"]), "targets", len(occ), "occluders", removed, "placeholders removed")


if __name__ == "__main__":
    main(sys.argv[1])
