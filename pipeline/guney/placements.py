"""Güney Meydan placements: trees, shrubs and street furniture with their evidence.

Status values
  measured   located by intersecting bearings from several calibrated frames (TMsyf4WBJ9Q 385-448 s,
             guney.tmreg), residual given;
  observed   single calibrated frame, trunk base or foot on the ground within about 25 m (ground
             intersection; typically +/-1-3 m);
  bearing    direction from a calibrated frame, distance fixed at the mapped lawn edge it stands behind;
  estimated  seen in an uncalibrated frame or photograph (source named); position approximate (+/-5 m).
Kinds map to models: 'veg:*' are campus vegetation records drawn by the frontend's tree renderer; the rest are
pipeline models in guney.models."""
import json
import math

from common import DATA_DIR

TM = "TMsyf4WBJ9Q"
P = []


def add(kind, x, z, status, src, **kw):
    P.append({"id": f"gm-{len(P) + 1:03d}", "kind": kind, "xz": [round(x, 2), round(z, 2)], "status": status, "source": src, **kw})


# ---- measured (multi-view)
add("weeping_tree", 102.1, 58.1, "measured", f"{TM} 385 s + 396 s bearings; trunk at the north edge of the west lawn", residual_m=0.5)
add("veg:tree_broadleaf_plane", 165.2, 61.7, "measured", f"{TM} 414-440 s, 5 bearings", residual_m=0.4)
add("veg:tree_conifer_cedar", 172.6, 53.4, "measured", f"{TM} 414-433 s, 4 bearings", residual_m=1.2)
add("veg:tree_conifer_cedar", 166.2, 58.5, "measured", f"{TM} 420 s + 433 s bearings", residual_m=1.5)
add("veg:tree_broadleaf_plane", 163.3, 74.0, "measured", f"{TM} 433 s + 440 s bearings and ground point", residual_m=1.0)
# ---- observed (single calibrated frame, near)
add("veg:tree_broadleaf_plane", 97.1, 46.4, "observed", f"{TM} 385 s, 11 m")
add("veg:tree_broadleaf_plane", 102.5, 40.8, "observed", f"{TM} 390 s, 12 m")
add("veg:tree_broadleaf_small", 104.8, 48.1, "observed", f"{TM} 385 s and 390 s agree (0.0 m)")
add("veg:tree_conifer_small", 104.1, 45.3, "observed", f"{TM} 390 s, 10 m")
add("veg:tree_broadleaf_birch", 108.3, 40.9, "observed", f"{TM} 390 s, 16 m")
add("veg:tree_umbrella_pine", 145.9, 50.3, "observed", f"{TM} 420 s, 19 m")
for x, z, d in [(147.1, 42.9, 50), (149.6, 38.3, 54), (150.1, 32.3, 63), (156.3, 29.9, 63)]:
    add("veg:tree_umbrella_pine", x, z, "observed", f"{TM} 385-390 s, row of stone pines in front of the Dodge/Student Activities buildings, {d} m away (+/-5 m)")
# ---- bearing to the far edge of the south-west lawn (trees in front of the Rectorate)
for (x, z), kind, u in [((122.3, 90.0), "cypress", 610), ((120.2, 92.4), "veg:tree_conifer_cedar", 650), ((117.4, 95.7), "veg:tree_conifer_cedar", 700),
                        ((111.6, 102.6), "veg:tree_conifer_pine", 790), ((108.6, 106.1), "veg:tree_conifer_pine", 830), ((104.5, 103.3), "veg:tree_conifer_pine", 880),
                        ((100.4, 99.4), "veg:tree_conifer_pine", 940), ((97.1, 96.3), "veg:tree_conifer_cedar", 1000), ((93.2, 92.6), "cypress", 1090)]:
    add(kind, x, z, "bearing", f"{TM} 399 s column {u}; distance set at the lawn's far edge")
# ---- estimated (uncalibrated frames / photographs)
add("weeping_tree", 88.5, 69.0, "estimated", "HWS0S5J4CrM (snow) frame used in data/frames/_survey/flag_vs_rectorate.jpg: two weeping trees along the road edge of the west lawn")
add("weeping_tree", 85.0, 75.5, "estimated", "same frame as the previous weeping tree")
add("cypress", 70.0, 90.5, "estimated", "same frame: tall cypress beside the Rectorate's north-east front")
add("cypress", 89.0, 106.5, "estimated", "same frame: cypress at the Rectorate's east corner")
add("flagpole", 82.6, 94.4, "estimated", "same frame: Turkish flag on a pole in front of the Rectorate's north-east front; HWS0S5J4CrM 600 s and 762 s")
# ---- clipped shrubs and hedges (observed)
for x, z, src in [(122.4, 47.8, "385 s + 390 s"), (133.5, 55.2, "414 s"), (140.6, 57.3, "410-420 s, 3 frames"), (146.6, 56.2, "385-423 s, 4 frames"),
                  (142.7, 51.7, "385 s + 390 s"), (152.3, 63.8, "433 s, 4 m")]:
    add("shrub_ball", x, z, "observed", f"{TM} {src}")
add("hedge", 121.7, 50.2, "observed", f"{TM} 407 s: clipped privet hedge beside the path", to=[125.2, 54.0])
add("hedge", 128.7, 44.4, "observed", f"{TM} 410 s: hedge continues along the north lawn", to=[133.2, 52.3])
add("hedge", 141.3, 48.5, "observed", f"{TM} 385 s: hedge group at 50 m (+/-4 m)", to=[143.0, 52.6])
add("juniper_bed", 147.4, 65.4, "observed", f"{TM} 420-423 s: low spreading junipers south of the central plaza", to=[145.0, 75.0])
# ---- street furniture (observed)
add("lamp_banner", 99.8, 46.0, "observed", f"{TM} 385 s + 390 s (1.9 m apart): tall lamp post with a blue university banner; also HWS0S5J4CrM 666 s")
for x, z in [(105.7, 46.3), (110.1, 47.0), (103.3, 48.1), (140.1, 69.6), (143.3, 70.0)]:
    add("bollard_light", x, z, "observed", f"{TM} 385-423 s: short path light")
for x, z in [(100.8, 52.9), (123.6, 54.3), (142.5, 58.2), (141.8, 66.8), (152.4, 60.3), (163.8, 70.2), (146.2, 69.0)]:
    add("bin", x, z, "observed", f"{TM} 385-440 s: green litter bin on a post")
for x, z, yaw_to in [(141.8, 49.3, (142, 56)), (164.2, 65.5, (160, 60)), (167.8, 63.7, (163, 59))]:
    add("bench", x, z, "observed", f"{TM} 414-440 s: wooden slat bench on cast-iron legs", face=list(yaw_to))

# ---- head of the passage stairs, cobbled terrace (TMsyf4WBJ9Q 452.3 s, frame 166, ground intersections 10-13 m)
add("bench", 186.2, 68.1, "observed", f"{TM} 452 s: slat bench at the edge of the cobbled terrace", face=[178, 66])
add("bench", 182.9, 71.5, "observed", f"{TM} 452 s: second bench", face=[176, 68])
add("picnic_table", 185.9, 70.7, "observed", f"{TM} 452-455 s: wooden picnic table with attached benches", face=[175, 70])
add("picnic_table", 185.8, 72.9, "observed", f"{TM} 452 s: second picnic table", face=[175, 72])
# ---- café terrace along Hamlin's north-east facade and the basketball court (TMsyf4WBJ9Q 476-482 s, frame 254)
_A, _D = (189.8, 77.0), (0.7547, 0.6560)       # Hamlin NE facade start and direction (campus footprint)
_N = (0.6560, -0.7547)                         # outward normal
for k, s in enumerate((19.5, 22.0, 24.5, 27.0, 29.5)):
    add("cafe_set", _A[0] + _D[0] * s + _N[0] * 1.6, _A[1] + _D[1] * s + _N[1] * 1.6, "observed" if k in (1, 4) else "estimated",
        f"{TM} 479-482 s: row of café tables and chairs against the facade from about 20 m to 31 m along it; spacing estimated",
        face=[_A[0] + _D[0] * s, _A[1] + _D[1] * s])
add("dumpster", 211.1, 86.1, "observed", f"{TM} 481.7 s, 8.5 m: green wheeled container beside the court fence", face=[223, 94])
add("dumpster", 209.9, 84.8, "observed", f"{TM} 481.7 s, 8.0 m: second container", face=[222, 93])

# ---- south side of the quad, in front of Albert Long (uncalibrated photographs; positions estimated +/-5 m)
_AL = "Commons: 'Quidditch match in front of Albert Long Hall' (Jwslubbock, CC BY-SA 3.0)"
_AL2 = "Commons: 'Albert Long Hall, February 2017' (MHIRM, CC BY 3.0)"
add("veg:tree_conifer_spruce", 142.5, 108.5, "estimated", f"{_AL}: tall spruce before the hall's north-west front")
for x, z in [(149.5, 107.0), (152.5, 105.0), (139.0, 111.5)]:
    add("shrub_ball", x, z, "estimated", f"{_AL}: clipped round shrubs along the path at the hall's front")
add("weeping_tree", 133.0, 103.0, "estimated", f"{_AL2}: small weeping tree on the lawn north-west of the hall", small=True)
add("weeping_tree", 127.5, 106.5, "estimated", f"{_AL2}: second small weeping tree", small=True)
add("bench", 146.0, 104.0, "estimated", f"{_AL}: bench at the edge of the lawn", face=[140, 98])
# ---- white globe lamps along the road below Anderson (Commons: 'Anderson Hall, Bogazici University'; HWS0S5J4CrM 600-700 s)
for x, z in [(79.5, 63.0), (76.5, 71.0), (81.0, 79.5), (88.0, 86.5)]:
    add("globe_lamp", x, z, "estimated", "Commons 'Anderson Hall, Bogazici University' (CC BY-SA): white globe lamps along the road edge; spacing estimated")

OUT = DATA_DIR / "guney_meydan/placements.json"


def write():
    OUT.write_text(json.dumps({"_doc": __doc__, "frame": "campus local metres (X east, Z south)", "items": P}, indent=1, ensure_ascii=False), encoding="utf-8")
    return P


if __name__ == "__main__":
    print(len(write()))
