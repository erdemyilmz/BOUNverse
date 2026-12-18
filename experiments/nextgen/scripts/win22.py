"""Step 22A: Hamlin (BSC-021) windows against the owner's lawn photograph (data/references/hamlin22/owner_hamlin_lawn.webp).

observed (photo, NW lawn face):
  * window frames and sashes are white-painted timber, not dark stained wood  -> frame material off-white paint
  * only the upper (rectangular) row has balconettes, low and light-coloured; the arched middle row and the ground
    row have none                                                              -> NW-face railings below 10 m removed
  * the glazing reads light and reflective (sky reflections), interiors only faintly visible
                                                                               -> glass: darker interior backing,
                                                                                  lower roughness (more reflection)
inferred: the other three faces keep their railings (not photographed), but get the same paint colour; the same
glass change is recommended for every building (runtime material classifier, see the 22A handoff).
input : work/bake22/BSC-021_lod{0,1}_lm.glb (merged 22A model with its 22A lightmap UVs)
output: work/v22/final/BSC-021_lod{0,1}.glb       usage: win22.py"""
import numpy as np

from common_ng import NG
from glb_io import Doc, rewrite

B = "BSC-021"
POS = np.array([191.833, -17.851, 102.904])
NW_A, NW_B = np.array([191.3, 79.4]), np.array([168.6, 105.1])     # GIS corner tips N and W (world x, z)
OUT = NG / "work/v22/final"
PAINT = {"name": f"{B}_frame_paint", "pbrMetallicRoughness": {"baseColorFactor": [0.80, 0.785, 0.74, 1.0], "metallicFactor": 0.0,
                                                               "roughnessFactor": 0.55},
         "extras": {"step22": "observed (owner photo): white-painted timber frames"}}
IRON = {"name": f"{B}_iron_paint", "pbrMetallicRoughness": {"baseColorFactor": [0.55, 0.56, 0.55, 1.0], "metallicFactor": 0.0,
                                                           "roughnessFactor": 0.5},
        "extras": {"step22": "observed (owner photo, NW face): light painted balconettes on the upper row only"}}


def nw_dist(P):
    """signed distance (m) of local points from the NW face line, + = outside"""
    w = P[:, [0, 2]] + POS[[0, 2]]
    d = NW_B - NW_A; n = np.array([d[1], -d[0]]) / np.linalg.norm(d)      # outward normal (points NW)
    if np.dot(n, np.array([-1.0, -1.0])) < 0:
        n = -n
    return (w - NW_A) @ n


def run(lod):
    doc = Doc(NG / f"work/bake22/{B}_lod{lod}_lm.glb")
    mats = doc.j["materials"]; nm = len(mats)
    out, removed = [], 0
    for p in doc.prims():
        k = mats[p["material"]]["name"]
        if "frame" in k:
            p = dict(p, material=nm)
        elif "iron" in k:
            c = p["pos"][p["idx"]].mean(1)
            drop = (np.abs(nw_dist(c)) < 2.0) & (c[:, 1] < 10.0)
            removed += int(drop.sum())
            p = dict(p, idx=p["idx"][~drop], material=nm + 1)
        elif "glass" in k:
            m = mats[p["material"]]
            m["pbrMetallicRoughness"]["baseColorFactor"] = [0.42, 0.43, 0.45, 1.0]   # darker interior backing
            m["pbrMetallicRoughness"]["roughnessFactor"] = 0.35                      # x ORM.g smudges -> ~0.03-0.12
            m.setdefault("extras", {})["step22"] = "observed (owner photo): reflective glazing, faint interiors"
        out.append(p)
    OUT.mkdir(parents=True, exist_ok=True)
    size = rewrite(doc, out, OUT / f"{B}_lod{lod}.glb", extra_materials=[PAINT, IRON],
                   root_extras={"step": "22A", "registryId": B, "windows": "white painted frames, NW-face railings below 10 m removed, reflective glass"})
    print(f"{B}_lod{lod}: {removed} railing triangles removed, {size / 1e6:.1f} MB")


if __name__ == "__main__":
    for lod in (0, 1):
        run(lod)
