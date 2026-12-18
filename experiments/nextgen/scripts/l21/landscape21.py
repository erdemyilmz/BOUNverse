"""Step 21A landscape placement contract (bounverse.landscape.v1) for the Anderson Hall garden.
Positions are given in the Anderson facade frame (u along the east facade from the NE corner southwards, v outwards
from the facade, metres) and converted to campus x/z. Each item carries an evidence status:
  observed  - visible in a registered photograph; position from its photo bearing and a facade distance checked by
              re-projection into the solved cameras (gece, owner night, December 2016)
  estimated - visible, but the distance from the facade is a judgement (occluded base); +-2 m
  inferred  - not visible in any reference; added for continuity (labelled, conservative)
Heights come from the crown-top rows in the gece photo through the solved camera."""
import json, sys, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common21 import W21, sy

O = np.array([55.76, 27.82]); U = np.array([-7.19, 40.87]) / np.hypot(-7.19, 40.87); N = np.array([U[1], -U[0]])
if N[0] < 0: N = -N
def xz(u, v): p = O + U * u + N * v; return [round(float(p[0]), 2), round(float(p[1]), 2)]

LIB = "/experiments/nextgen/work/v21/library/"
TREES = json.load(open(W21 / "library/trees21.json")); SHR = json.load(open(W21 / "library/shrubs21.json"))
ASSETS = {k: {"qa_url": LIB + v["lods"]["lod0"]["file"], "lod1": LIB + v["lods"]["lod1"]["file"], "native_height_m": v["height_m"]} for k, v in {**TREES, **SHR}.items()}

PLANTS = [  # id, asset, xz, height, yaw(deg), status, note.  xz: photo bearing (gece) placed on the app's own garden
            # geometry (stairs/tiers/banks) - the app's flights are wider apart than the real ones (see handoff), so
            # plants keep their topology (which bank, which end of the seating) rather than the raw ray intersection
    ("and-n2", "terrace21_c", (66.9, 28.2), 15.0, 200, "observed", "gece far right: large tree beyond the north stair, autumn colour (trunk px 1556, top row 300 -> 14.9 m)"),
    ("and-behind-lamp", "ovoid21_b", (60.9, 30.3), 4.5, 0, "estimated", "gece: small tree behind the north lamp (px 1350), base hidden; height >= 3.7 m"),
    ("and-ball-n", "topiary_ball21", (70.0, 35.9), 1.6, 0, "observed", "gece: clipped ball on the bank north of the north stair (px 1331-1425)"),
    ("and-bank-n1", "shrub_informal21", (72.0, 37.4), 1.4, 0, "estimated", "December 2016: loose shrubs on the bank north of the north stair"),
    ("and-n1", "terrace21_a", (71.5, 43.2), 11.0, 160, "observed", "gece: leaning tree rooted at the north end of the stepped seating (trunk px 1150, rows 750-880; top row 410 -> 10.1 m), crown leans south over the tiers"),
    ("and-column", "topiary_column21", (75.4, 43.3), 2.2, 0, "observed", "gece: clipped column at the north foot of the seating (px 1160-1225, base row 890)"),
    ("and-c2", "terrace21_b", (58.7, 45.9), 12.4, 120, "observed", "gece: large dark tree behind the tiers with the green crown floodlight (crown px 730-980, top row 450 -> 12.4 m)"),
    ("and-c1", "ovoid21_a", (58.7, 51.7), 7.1, 0, "observed", "gece: dense smaller tree, trunk at the hedge line (px 575-730, trunk px 675, top row 595 -> 7.1 m)"),
    ("and-s1", "multistem21_a", (55.2, 58.6), 8.0, 0, "observed", "gece: lit tree behind the south stair top (px 380-515, top row 590 -> 8.0 m)"),
    ("and-cedar-s", "cedar_b", (60.0, 62.0), 9.0, 30, "observed", "gece + owner night photo: lit deodar-type cedar beside the south stair top and lamp (lit part from 3.5 m; full height estimated)"),
    ("and-south-mass", "spreading21_b", (60.0, 66.9), 15.0, 0, "estimated", "gece left edge: dark broad crown south of the south stair (px 0-230, top row 280 -> ~16 m)"),
    ("and-bank-s1", "shrub_informal21", (68.5, 58.5), 1.5, 40, "observed", "gece: shrubs on the grass bank between the seating and the south stair (by the bin, px 542,891)"),
    ("and-bank-s2", "shrub_informal21", (65.6, 58.3), 1.2, 200, "estimated", "gece: second shrub on the same bank"),
    ("and-bed-sfoot", "shrub_bed21", (74.3, 66.2), .8, 75, "observed", "gece: low planted bed beside the foot of the south stair (px 100-285, rows 852-935)"),
]
HEDGE = {"id": "and-terrace-hedge", "asset": "hedge_box21", "from_xz": (61.6, 43.3), "to_xz": (61.6, 56.7), "module_m": 2.0, "height_m": 1.1,
         "status": "observed", "note": "gece: clipped hedge band along the top of the stepped seating (rows 720-780, px 500-1100); same line as placements gm-hedge-stepler"}
RAIL = {"id": "and-areaway-railing", "status": "observed (position estimated)", "note": "gece: iron railing in front of the ground storey (row ~705, px 450-1050), set 2.2 m off the facade"}
HIDES = ["gm-hedge-stepler", "gm-036", "gm-037", "gm-038"]
# Güney Meydan hedges (19A placements) re-laid with the 21A clipped hedge module (r04_path_hedges_hamlin: dense clipped
# box-like hedges ~1.2 m; the 18A card hedge read as a flat textured box)
MEYDAN_HEDGES = [("gm-036", (121.7, 50.2), (125.2, 54.0)), ("gm-037", (128.7, 44.4), (133.2, 52.3)), ("gm-038", (141.3, 48.5), (143.0, 52.6))]
# stone pines beyond the basketball court (r09_cafe_terrace, r10_cafe_summer: umbrella crowns above and behind the court
# fence); bearings from the registered frames, distance not measurable -> estimated
COURT_PINES = [("court-pine-1", "stonepine_a", (249.0, 77.0), 13.0), ("court-pine-2", "stonepine_c", (242.0, 90.0), 14.0),
               ("court-pine-3", "stonepine_b", (234.5, 101.0), 12.0), ("court-pine-4", "stonepine_a", (252.0, 64.0), 12.5)]
CODEX_INFERRED_TO_RETIRE = ["anderson-crown-i (5 broadleaf_young)", "anderson-hedge-row-k (hedge_procedural rows)"]


def build():
    pl = []
    uv = lambda x, z: [round(float((np.array([x, z]) - O) @ U), 2), round(float((np.array([x, z]) - O) @ N), 2)]
    for pid, a, (x, z), h, yaw, st, note in PLANTS:
        pl.append({"id": pid, "asset": a, "xz": [x, z], "y_support": round(float(sy(x, z)), 3), "height_m": h, "yaw": round(np.deg2rad(yaw), 3), "status": st, "evidence": note, "facade_uv": uv(x, z)})
    def hedge(hid, a, b, h, st, note):
        p0, p1 = np.array(a), np.array(b); L = float(np.linalg.norm(p1 - p0)); n = max(1, int(np.ceil(L / 2.0)))
        dd = (p1 - p0) / L; yaw_h = float(np.arctan2(-dd[1], dd[0]))      # module local +X along the hedge line
        for k in range(n):
            x, z = p0 + dd * (k + .5) * L / n
            pl.append({"id": f"{hid}-{k:02d}", "asset": "hedge_box21", "xz": [round(float(x), 2), round(float(z), 2)], "y_support": round(float(sy(x, z)), 3), "height_m": h,
                       "yaw": round(yaw_h, 4), "length_scale": round(L / n / 2.0 * 1.04, 3), "status": st, "evidence": note})
    hedge(HEDGE["id"], HEDGE["from_xz"], HEDGE["to_xz"], HEDGE["height_m"], HEDGE["status"], HEDGE["note"])
    for hid, a, b in MEYDAN_HEDGES:
        hedge(hid + "-21", a, b, 1.2, "observed (19A position)", "r04_path_hedges_hamlin: clipped hedges along the Hamlin path; 19A placement line, 21A module")
    for pid, a, (x, z), h in COURT_PINES:
        pl.append({"id": pid, "asset": a, "xz": [x, z], "y_support": round(float(sy(x, z)), 3), "height_m": h, "yaw": 0.0, "status": "estimated",
                   "evidence": "r09_cafe_terrace / r10_cafe_summer: stone-pine crowns beyond the court fence (bearing observed, distance estimated)"})
    L = {"schema": "bounverse.landscape.v1", "step": "21A", "frame": "campus x/z metres; y from the 20B support surface at xz (y_support given for checking); yaw radians about +Y",
         "facade_frame": {"origin_xz": O.tolist(), "u_axis": U.round(5).tolist(), "v_axis": N.round(5).tolist(), "note": "Anderson east facade, NE corner origin"},
         "assets": ASSETS, "placements": pl, "hides": HIDES, "codex_inferred_plants_to_retire": CODEX_INFERRED_TO_RETIRE,
         "railing": RAIL,
         "groundcover": json.load(open(W21 / "garden/bank_scatter.json"))["items"], "groundcover_status": "inferred density; kinds seen on the banks in the December 2016 photo",
         "meshes": [{"id": "anderson-garden", "qa_url": "/experiments/nextgen/work/v21/garden/anderson_garden.glb", "position": [0, 0, 0]},
                    {"id": "court-fence", "qa_url": "/experiments/nextgen/work/v21/garden/court_fence.glb", "position": [0, 0, 0]},
                    {"id": "washburn-climber", "qa_url": "/experiments/nextgen/work/v21/garden/washburn_climber_lod0.glb", "position": [0, 0, 0]},
                    {"id": "anderson-banks", "qa_url": "/experiments/nextgen/work/v21/garden/anderson_banks_lod0.glb", "position": [0, 0, 0]}],
         "qa_skip_assets": ["guney-hardscape"],
         "qa_replace": {"/experiments/nextgen/work/v19/plants_qa.glb": "/experiments/nextgen/work/v21/garden/plants_qa21.glb"},
         "qa_meshes": [{"url": "/experiments/nextgen/work/v21/garden/hardscape_qa.glb", "position": [140.0, -13.892, 65.0]}]}
    json.dump(L, open(W21 / "landscape21.json", "w"), indent=1)
    json.dump(L, open(Path(__file__).parent / "land_v1.json", "w"), indent=1)
    print(len(pl), "placements")


if __name__ == "__main__":
    build()
