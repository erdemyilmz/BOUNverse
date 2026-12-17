"""Step 19A building specs (same writer as spec17.py) for the placeholders around Guney Meydan (pipeline/config/architecture/BSC-0xx.json).
Massing and facades are inferred unless a field says observed; sources per spec."""
import json
from common_ng import NG
W = NG.parent.parent
OUT = W / "pipeline/config/architecture"
GIS = "university GIS (cbs.bogazici.edu.tr) POI photo"


def storeys(levels, w, bars=(2, 3), surround=.18, arched=False):
    pf, det = [], []
    for sill, head in levels:
        pf.append({"sill_m": sill, "head_m": head, "windows_per_bay": 1, "window_w_m": w, "arched": arched})
        det.append({"top_m": head, "lights": [[0.0, w]], "parts": [{"y0": sill, "y1": head, "bars": list(bars)}], "surround": surround, "teeth": False})
    return pf, det


def spec(bsc, rid, name, method, frame, blocks, mats_v1, mats_v2, tiles, levels, win_w, bay, bars, plinth, courses, doc, sources, surround=.18, notes=None):
    pf, det = storeys(levels, win_w, bars, surround)
    s = {"_doc": doc, "registryId": bsc, "runtimeId": rid, "name": name, "method": method, "frame": frame, "texture_ppm": 32,
         "foundation_extra_m": .6, "blocks": blocks, "extras": [], "materials": mats_v1,
         "procedural_facade": {"bay_m": bay, "plinth_m": plinth, "string_courses_m": [c for c in courses], "storeys": pf, "status": "inferred"},
         "photo_facades": [], "sources": sources, "step": "19A",
         "detail": {"_doc": doc, "materials": mats_v2, "tiles_m": tiles, "plinth": {"top_m": plinth, "out_m": .06},
                    "string_courses": [{"y": c, "h": .18, "out": .07} for c in courses], "cornice": {"modillion_spacing_m": 0}, "quoins": {},
                    "faces": [], "inferred": {"status": "inferred", "bay_m": bay, "edge_m": 1.4, "min_wall_m": 3.5, "storeys": det}}}
    if notes:
        s["notes"] = notes
    json.dump(s, open(OUT / f"{bsc}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(bsc, name)


rgb = lambda r, g, b, st, src: {"rgb": [r, g, b], "status": st, "source": src}
FRAME_ROOT = "runtime footprint (OpenStreetMap) long side"


# ---------------------------------------------------------------- Theodorus Hall, BSC-014
spec("BSC-014", "osm-way-162852683", "Theodorus Hall",
     "inferred massing on the runtime footprint; wall material, window type, gables and entrance read from the university photo and a Commons photograph",
     {"origin_xz": [67.229, -11.622], "u_dir_xz": [103.352 - 67.229, -6.536 + 11.622], "source": FRAME_ROOT},
     [{"id": "main", "rect_uv": [0, 0, 36.5, 21.8], "eave_m": 11.6, "roof": {"type": "gable", "ridge_axis": "u", "ridge_m": 16.4, "overhang": .35},
       "status": "inferred", "source": "three storeys of ashlar with gabled bays (photos); pitch, ridge height and roof material inferred"},
      {"id": "rest", "is_rest": True, "rect_uv": [0, 0, 0, 0], "eave_m": 11.6, "roof": {"type": "flat"}, "status": "inferred", "source": "remainder"}],
     {"stone": rgb(196, 186, 160, "observed (photo)", "light buff ashlar, coursed (geopoi/54/49)"), "trim": rgb(214, 206, 186, "observed (photo)", "dressed stone mullions and surrounds"),
      "window": rgb(110, 70, 40, "observed (photo)", "timber frames, red-brown door"), "roof": rgb(92, 92, 96, "inferred", "grey slate, as Hamlin/Washburn")},
     {"stone": "thd_stone", "trim": "thd_trim", "roof": "hw_slate", "frame": "p17_frame_brown", "glass": "alh_glass", "recess": "dark_recess", "fascia": "thd_trim", "clock": "alh_clock"},
     {"stone": 4.0, "trim": 2.0, "roof": 4.0, "frame": 1.0, "glass": 1.0, "recess": 1.0, "fascia": 1.0},
     [(1.4, 3.3), (4.9, 6.8), (8.4, 10.3)], 1.25, 3.4, (2, 2), .8, [4.3, 7.8],
     "Theodorus Hall (dormitory). The university POI photo (geopoi/54/49) shows the entrance front: light buff coursed ashlar, rectangular timber windows in dressed stone surrounds with mullions, a pointed-arch red timber double door in a stone surround, gabled bays rising above the eaves, an iron railing and gate. The Commons film photograph (CC BY-SA 4.0) shows three storeys and steep gables. Roof pitch and material, rear fronts and the window count are inferred.",
     [{"kind": "photo", "id": GIS + " geopoi/54/49 (Theodorus Hall Yurdu)", "use": "materials, window and door type; not used as texture"},
      {"kind": "photo", "id": "Commons: Theodorus Hall (film photograph, CC BY-SA 4.0)", "use": "storey count and gables"},
      {"kind": "footprint", "id": "OpenStreetMap way 162852683", "use": "plan geometry"}],
     notes={"replaces": ["bldg-osm-way-162852683"]})

# ---------------------------------------------------------------- small structures: conservative one-storey buildings
def hut(bsc, rid, name, fp, eave, doc, src):
    o = fp[0]; u = [fp[1][0] - o[0], fp[1][1] - o[1]]
    spec(bsc, rid, name, "conservative inferred exterior: one storey, flat roof, render; height chosen from the footprint use, not observed",
         {"origin_xz": o, "u_dir_xz": u, "source": FRAME_ROOT},
         [{"id": "rest", "is_rest": True, "rect_uv": [0, 0, 0, 0], "eave_m": eave, "roof": {"type": "flat", "overhang": .3}, "status": "inferred", "source": "whole footprint"}],
         {"stone": rgb(186, 182, 172, "inferred", "grey render, as the infirmary"), "trim": rgb(210, 208, 200, "inferred", ""),
          "window": rgb(80, 80, 80, "inferred", ""), "roof": rgb(110, 110, 110, "inferred", "")},
         {"stone": "p17_plaster_grey", "trim": "p17_trim_white", "roof": "and_roof", "frame": "p17_frame_brown", "glass": "alh_glass", "recess": "dark_recess", "fascia": "p17_trim_white", "clock": "alh_clock"},
         {"stone": 3.0, "trim": 2.0, "roof": 4.0, "frame": 1.0, "glass": 1.0, "recess": 1.0, "fascia": 1.0},
         [(1.0, 2.2)], 1.0, 2.6, (2, 2), .4, [], doc, [{"kind": "footprint", "id": src, "use": "plan geometry"}], notes={"replaces": ["bldg-" + rid]})

hut("BSC-064", "osm-way-746783197", "service building (unnamed)", [[76.1, 24.2], [83.7, 24.8], [83.5, 28.0], [75.8, 27.4]], 3.2,
    "Unnamed 25 m2 OSM building between Theodorus Hall and the square; previously drawn as a 9 m tower (default height). No photograph found; modelled as a single-storey rendered service building.",
    "OpenStreetMap way 746783197")
hut("BSC-066", "osm-way-746788644", "service building (unnamed)", [[102.8, 142.7], [105.5, 139.4], [108.7, 142.0], [106.0, 145.3]], 3.0,
    "Unnamed 18 m2 OSM building north of the square; previously a 12 m tower (default height). No photograph found; single storey assumed.", "OpenStreetMap way 746788644")
hut("BSC-008", "gis-yapi-108", "Güney Meydan security kiosk", [[70.668, 88.972], [71.367, 87.055], [72.351, 87.384], [73.744, 86.719], [74.755, 87.758], [74.18, 89.124], [75.282, 90.292], [73.896, 91.527]], 3.0,
    "Security kiosk (university GIS building 108, 'Güney Meydan Güvenlik Kulübesi'), height 3.5 m in the GIS; single storey.", "university GIS building layer, yapi 108")


# ---------------------------------------------------------------- further visible placeholders: plain inferred exteriors (no photograph used)
def plain(bsc, rid, name, fp, eave, levels, roof, doc, src, stone="p17_plaster_cream", rgbs=(206, 196, 172)):
    o = fp[0]; u = [fp[1][0] - o[0], fp[1][1] - o[1]]
    spec(bsc, rid, name, "conservative inferred exterior: storeys, openings, render colour and roof form are inferred; only the footprint and GIS height are data",
         {"origin_xz": o, "u_dir_xz": u, "source": FRAME_ROOT},
         [{"id": "rest", "is_rest": True, "rect_uv": [0, 0, 0, 0], "eave_m": eave, "roof": roof, "status": "inferred", "source": "whole footprint"}],
         {"stone": rgb(*rgbs, "inferred", "render"), "trim": rgb(222, 220, 212, "inferred", ""), "window": rgb(88, 56, 40, "inferred", ""), "roof": rgb(126, 65, 55, "inferred", "")},
         {"stone": stone, "trim": "p17_trim_white", "roof": "and_roof", "frame": "p17_frame_brown", "glass": "alh_glass", "recess": "dark_recess", "fascia": "p17_trim_white", "clock": "alh_clock"},
         {"stone": 4.0, "trim": 2.0, "roof": 4.0, "frame": 1.0, "glass": 1.0, "recess": 1.0, "fascia": 1.0},
         levels, 1.3, 3.4, (2, 2), .8, [], doc, [{"kind": "footprint", "id": src, "use": "plan geometry and height"}], notes={"replaces": ["bldg-" + rid]})

plain("BSC-022", "osm-way-167449861", "Institute of Social Sciences", [[119.6, 148.0], [123.0, 140.4], [147.5, 151.4], [144.0, 159.1]], 8.4,
      [(1.2, 3.2), (4.8, 6.9)], {"type": "hip", "ridge_axis": "v", "ridge_m": 11.2, "overhang": .5},
      "Institute of Social Sciences (OSM name), 9 m in the runtime data. No photograph used: two rendered storeys with a hipped clay roof, the commonest form around the square. Fully inferred.", "OpenStreetMap way 167449861")
plain("BSC-010", "osm-way-162852688", "John Freely Hall", [[27.8, 3.6], [46.3, 6.6], [48.6, -7.8], [44.3, -8.5], [46.0, -19.1], [58.6, -17.1], [61.5, -35.5], [26.3, -41.1], [23.2, -21.9], [39.7, -19.3], [39.4, -17.6], [34.8, -18.3], [34.0, -13.3], [38.9, -12.5], [38.5, -9.7], [30.2, -11.0]],
      11.6, [(1.2, 3.2), (4.8, 6.9), (8.4, 10.5)], {"type": "flat", "overhang": .3},
      "John Freely Hall (OSM name), 12 m in the runtime data, seen from the west end of the square. No photograph used: three rendered storeys, flat roof. Fully inferred.", "OpenStreetMap way 162852688",
      stone="p17_plaster_grey", rgbs=(186, 182, 172))
plain("BSC-037", "osm-way-162852658", "Institute of Data Science and Artificial Intelligence", [[-67.3, 90.5], [-62.8, 67.3], [-55.4, 68.7], [-54.6, 64.6], [-36.7, 68.0], [-37.4, 71.5], [-31.8, 72.5], [-36.5, 96.4]],
      11.6, [(1.2, 3.2), (4.8, 6.9), (8.4, 10.5)], {"type": "flat", "overhang": .3},
      "Veri Bilimi ve Yapay Zeka Enstitüsü (OSM name), 12 m in the runtime data, at the west edge of the view from the Rectorate. No photograph used: three rendered storeys, flat roof. Fully inferred.", "OpenStreetMap way 162852658")
