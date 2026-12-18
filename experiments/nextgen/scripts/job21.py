"""Step 21A bake job: indirect lightmaps for the v21 paving (regenerated on the 20B support), lit exactly like the 18A-20A
bakes. Occluders: the 20A job's set, with the two 20A-rebuilt buildings (v20 LOD1) added back as occluders, plus the
21A Anderson garden (seating, cheek walls, railing). Vegetation is not baked (runtime shadows), as before.
usage: BAKE_OUT=work/bake21 lm_uv.py --base=v21 ground:0 ground:1; job21.py; blender -b -P bake17_blender.py -- work/bake21/job21_ground.json; BAKE_OUT=work/bake21 post17.py guney_ground_lod0 guney_ground_lod1"""
import json, glob
from common_ng import NG, CAMPUS
B20 = NG / "work/bake20"; B21 = NG / "work/bake21"
job = json.load(open(sorted(glob.glob(str(B20 / "job20_*.json")))[-1]))
man = json.load(open(CAMPUS / "production/manifest.json", encoding="utf-8"))
pos = {b["assetId"].replace("arch-", ""): b["position"] for b in man["buildings"]}
occ = [o for o in job["glb_occluders"] if "guney_ground" not in o["path"] and "BSC-050_lod1" not in o["path"] and "BSC-018_lod1" not in o["path"]]
for o in occ:
    if o["path"].replace("/", "\\").endswith("guney\\hardscape.glb"): o["path"] = str(NG / "work/v21/garden/hardscape_qa.glb")   # Stepler boxes replaced by the garden
for b in ("BSC-050", "BSC-018"):
    occ.append({"path": str(CAMPUS / f"production/buildings/v20/{b}_lod1.glb"), "position": pos[b]})
occ.append({"path": str(NG / "work/v21/garden/anderson_garden.glb"), "position": [0, 0, 0]})
job["glb_occluders"] = occ
job["targets"] = [{"name": f"guney_ground_lod{l}", "npz": str(B21 / f"guney_ground_lod{l}_lm.npz"), "res": {0: 2048, 1: 1024}[l], "group": "ground"} for l in (0, 1)]
job["out"] = str(B21)
json.dump(job, open(B21 / "job21_ground.json", "w"), indent=1)
print(len(job["targets"]), "targets", len(occ), "occluders")

# --- Theodorus (BSC-014) v21: same lighting, occluders = the ground job's set without Theodorus, plus the v21 paving
jt = json.load(open(B21 / "job21_ground.json"))
jt["glb_occluders"] = [o for o in jt["glb_occluders"] if "BSC-014_lod" not in o["path"]] + [{"path": str(B21 / "guney_ground_lod1_lm.glb"), "position": [0, 0, 0]}]
jt["targets"] = [{"name": f"BSC-014_lod{l}", "npz": str(B21 / f"BSC-014_lod{l}_lm.npz"), "res": {0: 2048, 1: 1024}[l], "group": "BSC-014"} for l in (0, 1)]
json.dump(jt, open(B21 / "job21_BSC-014.json", "w"), indent=1)
print("BSC-014 job:", len(jt["glb_occluders"]), "occluders")
