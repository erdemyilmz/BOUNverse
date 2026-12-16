"""Write a Blender bake job (job17_<tag>.json). usage: job17.py tag target[,target...]   target = BSC-021 | BSC-018 | ground | ...
Occluders: terrain, every other production building (LOD1), the campus building models within 230 m that the
production set does not replace, and the Guney hardscape. Vegetation is not baked (it is placed and shadowed at runtime)."""
import json, math, sys
from common_ng import NG, CAMPUS
W = NG.parent.parent
B = NG / "work/bake17"
sky = json.load(open(B / "sky.json"))
NEW = {"BSC-053": ["bldg-osm-way-162852672"], "BSC-041": ["bldg-osm-way-162852671", "bldg-osm-way-350966143"], "BSC-048": ["bldg-osm-way-162852660"]}
lin = lambda c: (c / 255 / 12.92) if c / 255 <= .04045 else ((c / 255 + .055) / 1.055) ** 2.4


def build(tag, targets, centre=(200, 80), radius=230, extra_occluders=(), replaced=()):
    camp = json.load(open(CAMPUS / "campus.json", encoding="utf-8"))
    prod_dir = NG / "work/prod"
    ts = []
    for t in targets:
        for lod, res in ((0, 2048), (1, 1024)):
            stem = f"guney_ground_lod{lod}" if t == "ground" else f"{t}_lod{lod}"
            ts.append({"name": stem, "npz": str(B / f"{stem}_lm.npz"), "res": res, "group": t})
    occ = [{"path": str(CAMPUS / camp["terrain"]["modelUrl"]), "position": [0, 0, 0]}]
    prodb = {"BSC-021", "BSC-018", "BSC-057", "BSC-050"} | set(NEW)
    for b in sorted(prodb - set(targets)):
        p = NG / f"work/v17/{b}/{b}_lod1.glb"
        if not p.exists():
            p = prod_dir / b / f"{b}_lod1.glb"
        pos = __import__("realism17").bpos(b)
        occ.append({"path": str(p), "position": pos})
    skip = {f"arch-{b}" for b in prodb} | {x for v in NEW.values() for x in v}
    for a in camp["assets"]:
        x, _, z = a["position"]
        if a["id"] in skip or math.hypot(x - centre[0], z - centre[1]) > radius:
            continue
        if a.get("type") == "building" or a["id"] == "guney-hardscape":
            occ.append({"path": str(CAMPUS / a["url"]), "position": a["position"]})
    if "ground" not in targets:                 # the paving bounces light onto the facades
        occ.append({"path": str(NG / "work/v17/ground/guney_ground_lod1.glb"), "position": [0, 0, 0]})
    occ += list(extra_occluders)
    job = {"targets": ts, "glb_occluders": occ, "sky": str(B / "sky_nosun_blender.hdr"), "env_strength": .95, "sun_strength": 3.0,
           "sun_color": [lin(255), lin(246), lin(238)], "sun_dir_blender": sky["sun_dir_blender"], "spp_sky": 512, "spp_bounce": 1024, "ao_distance": 0.6, "spp_ao": 256, "out": str(B)}
    json.dump(job, open(B / f"job17_{tag}.json", "w"), indent=1)
    print(tag, len(ts), "targets", len(occ), "occluders")


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2].split(","))
