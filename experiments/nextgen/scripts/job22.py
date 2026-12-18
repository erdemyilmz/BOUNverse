"""Step 22A bake job: Hamlin (BSC-021) v22 (new roof zone), same lighting as 17A-21A.
Occluders: the 21A Theodorus job's set without Hamlin's 17A model, plus Theodorus v21 (21A bake glb).
usage: BAKE_OUT=work/bake22 lm_uv.py --base=v22/bldg BSC-021:0 BSC-021:1; job22.py; blender -b -P bake17_blender.py -- work/bake22/job22_BSC-021.json;
       BAKE_OUT=work/bake22 post17.py BSC-021_lod0 BSC-021_lod1"""
import json
from common_ng import NG, CAMPUS
B21 = NG / "work/bake21"; B22 = NG / "work/bake22"
man = json.load(open(CAMPUS / "production/manifest.json", encoding="utf-8"))
pos = {(b.get("registryId") or b["assetId"].replace("arch-", "")): b["position"] for b in man["buildings"]}
j = json.load(open(B21 / "job21_BSC-014.json"))
occ = [o for o in j["glb_occluders"] if "BSC-021" not in o["path"]]
occ.append({"path": str(B21 / "BSC-014_lod1_lm.glb"), "position": pos["BSC-014"]})
j["glb_occluders"] = occ
j["targets"] = [{"name": f"BSC-021_lod{l}", "npz": str(B22 / f"BSC-021_lod{l}_lm.npz"), "res": {0: 2048, 1: 1024}[l], "group": "BSC-021"} for l in (0, 1)]
j["out"] = str(B22)
json.dump(j, open(B22 / "job22_BSC-021.json", "w"), indent=1)
print(len(occ), "occluders", [o["path"].split("\\")[-1].split("/")[-1] for o in occ])
