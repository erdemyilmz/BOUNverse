"""Step 20A bake job: lightmaps for the rebuilt historic buildings, lit exactly like the 18A / 19A bakes (sun-suppressed sky
x 1.15, sun 2.8 #fff3df for the bounce pass). Starts from the 19A job's occluders, drops the 17A models of the buildings
rebuilt here (they become targets) and adds the seven 19A buildings (published v19 LOD1) as occluders.
usage: BAKE_OUT=work/bake20 lm_uv.py --base=v20/bldg B:0 B:1 ...; job20.py tag B ...; blender ... bake17_blender.py -- job; post17.py names"""
import json, sys
from common_ng import NG, CAMPUS

B19 = NG / "work/bake19"; B20 = NG / "work/bake20"
NEW19 = ["BSC-014", "BSC-064", "BSC-066", "BSC-008", "BSC-022", "BSC-010", "BSC-037"]
RES = {0: 2048, 1: 1024}


def main(tag, blds):
    job = json.load(open(B19 / "job19_a.json"))
    man = json.load(open(CAMPUS / "production/manifest.json", encoding="utf-8"))
    pos = {b.get("registryId"): b["position"] for b in man["buildings"]}
    occ = [o for o in job["glb_occluders"] if not any(f"\\{b}_lod" in o["path"] or f"/{b}_lod" in o["path"] for b in blds)]
    for b in NEW19:
        if b not in blds:
            occ.append({"path": str(CAMPUS / f"production/buildings/v19/{b}_lod1.glb"), "position": pos[b]})
    job["glb_occluders"] = occ
    job["targets"] = [{"name": f"{b}_lod{l}", "npz": str(B20 / f"{b}_lod{l}_lm.npz"), "res": RES[l], "group": b} for b in blds for l in (0, 1)]
    job["out"] = str(B20)
    json.dump(job, open(B20 / f"job20_{tag}.json", "w"), indent=1)
    print(len(job["targets"]), "targets", len(occ), "occluders")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
