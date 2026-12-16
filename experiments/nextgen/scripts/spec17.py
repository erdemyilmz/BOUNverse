"""Step 17A building specs for the placeholders around Guney Meydan (pipeline/config/architecture/BSC-0xx.json).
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
         "photo_facades": [], "sources": sources, "step": "17A",
         "detail": {"_doc": doc, "materials": mats_v2, "tiles_m": tiles, "plinth": {"top_m": plinth, "out_m": .06},
                    "string_courses": [{"y": c, "h": .18, "out": .07} for c in courses], "cornice": {"modillion_spacing_m": 0}, "quoins": {},
                    "faces": [], "inferred": {"status": "inferred", "bay_m": bay, "edge_m": 1.4, "min_wall_m": 3.5, "storeys": det}}}
    if notes:
        s["notes"] = notes
    json.dump(s, open(OUT / f"{bsc}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(bsc, name)


rgb = lambda r, g, b, st, src: {"rgb": [r, g, b], "status": st, "source": src}
FRAME_ROOT = "runtime footprint (OpenStreetMap) long side"

# ---------------------------------------------------------------- Van Millingen Hall (Rectorate), BSC-053
spec("BSC-053", "osm-way-162852672", "Van Millingen Hall (Rectorate)",
     "inferred massing on the runtime footprint; facade style read from photographs (plaster, timber sash windows, dressed surrounds); no photographic texture",
     {"origin_xz": [53.4, 115.7], "u_dir_xz": [72.4 - 53.4, 92.4 - 115.7], "source": FRAME_ROOT},
     [{"id": "main", "rect_uv": [0, 0, 30.1, 18.1], "eave_m": 12.4, "roof": {"type": "hip", "ridge_axis": "u", "ridge_m": 16.6, "overhang": .6},
       "status": "inferred", "source": "three storeys over the 2.5 m slope (two full storeys and a third behind the ivy in the Commons photo); hipped clay roof as in Commons 'South Campus Detail' (identification of that building as the Rectorate is probable, not certain)"},
      {"id": "rest", "is_rest": True, "rect_uv": [0, 0, 0, 0], "eave_m": 12.4, "roof": {"type": "flat"}, "status": "inferred", "source": "remainder"}],
     {"stone": rgb(206, 196, 172, "observed (photo)", "plaster between the ivy"), "trim": rgb(222, 220, 212, "observed (photo)", "white surrounds"),
      "window": rgb(88, 56, 40, "observed (photo)", "timber sash frames"), "roof": rgb(126, 65, 55, "observed (photo, probable)", "clay tiles")},
     {"stone": "p17_plaster_cream", "trim": "p17_trim_white", "roof": "and_roof", "frame": "p17_frame_brown", "glass": "alh_glass", "recess": "dark_recess", "fascia": "p17_trim_white", "clock": "alh_clock"},
     {"stone": 4.0, "trim": 2.0, "roof": 4.0, "frame": 1.0, "glass": 1.0, "recess": 1.0, "fascia": 1.0},
     [(1.3, 3.6), (5.0, 7.5), (8.9, 11.2)], 1.35, 3.6, (2, 6), .9, [4.4],
     "Van Millingen Hall, the Rectorate (sign 'Alexander Van Millingen Hall' in the Commons photo). The photo shows the entrance front only: off-white plaster largely covered by Boston ivy, timber sash windows with glazing bars (iron grilles on the ground floor), white dressed surrounds, a panelled timber double door with a fanlight. Storey heights, window spacing on the other fronts, the roof and the plinth are inferred. The ivy is not modelled (seasonal vegetation that would hide the facade).",
     [{"kind": "photo", "id": "Commons: South Campus Rectorate Building .jpg (Ks2754, CC BY-SA 4.0)", "use": "facade style and colours; not used as texture"},
      {"kind": "photo", "id": "Commons: Boğaziçi University South Campus Detail.jpg (Ks2754, CC BY-SA 4.0)", "use": "probable roof form and colour"},
      {"kind": "footprint", "id": "OpenStreetMap way 162852672", "use": "plan geometry"},
      {"kind": "texture", "id": "Poly Haven white_plaster_rough_02 (CC0)", "use": "plaster micro texture"}])

# ---------------------------------------------------------------- Henrietta Washburn Hall + Dodge Hall, BSC-041 (+ BSC-074)
spec("BSC-041", "osm-way-162852671", "Henrietta Washburn Hall and Dodge Hall (Student Activities Building)",
     "inferred massing on the runtime footprint, split into the Dodge Hall wing (its own OSM way 350966143 lies inside this footprint) and the main hall; facade materials read from the university photo of the Orta Kantin entrance in this building",
     {"origin_xz": [162.7, 0.8], "u_dir_xz": [21.7, 19.8], "source": "Dodge Hall south corner; u along the long side of the complex"},
     [{"id": "dodge_hall", "registryId": "BSC-074", "rect_uv": [-0.5, -0.5, 29.7, 16.4], "eave_m": 15.0, "roof": {"type": "hip", "ridge_axis": "u", "ridge_m": 18.2, "overhang": .5},
       "status": "inferred", "source": "OSM way 350966143 (Dodge Hall, the gymnasium wing); height and roof not observed"},
      {"id": "centre", "rect_uv": [29.7, -3.3, 45.05, 19.4], "eave_m": 16.6, "roof": {"type": "hip", "ridge_axis": "v", "ridge_m": 20.2, "overhang": .5},
       "status": "inferred", "source": "central range with the projecting bays of the footprint; inferred tallest part"},
      {"id": "rest", "is_rest": True, "rect_uv": [0, 0, 0, 0], "eave_m": 14.6, "roof": {"type": "hip", "ridge_axis": "v", "ridge_m": 17.4, "overhang": .5},
       "status": "inferred", "source": "eastern range"}],
     {"stone": rgb(161, 147, 132, "observed (photo)", "grey rubble stone, as Washburn Hall"), "trim": rgb(218, 210, 198, "observed (photo)", "pale dressed stone surrounds"),
      "window": rgb(70, 52, 46, "inferred", "dark timber frames"), "roof": rgb(126, 65, 55, "inferred", "clay tiles, as the neighbouring stone halls in the official aerial photo")},
     {"stone": "wash_stone", "trim": "wash_trim", "roof": "and_roof", "frame": "gates_frame", "glass": "alh_glass", "recess": "dark_recess", "fascia": "wash_trim", "clock": "alh_clock"},
     {"stone": 16.0, "trim": 4.0, "roof": 4.0, "frame": 1.0, "glass": 1.0, "recess": 1.0, "fascia": 1.0},
     [(1.4, 3.6), (5.6, 7.9), (9.8, 12.1), (13.6, 15.4)], 1.45, 3.8, (3, 3), 1.0, [4.6, 8.8, 13.0],
     "Henrietta Washburn Hall (Student Activities Building) with Dodge Hall. The university photo of the Orta Kantin (geopoi/51/77), which the POI places inside this footprint, shows grey rubble stone with pale dressed surrounds, a segmental-arched timber door and barred rectangular windows. Everything else (storeys, heights, roofs, the split between Dodge Hall and the main hall) is inferred. The footprint falls 7.5 m across the site, so the downhill fronts show four storeys and the uphill fronts two.",
     [{"kind": "photo", "id": GIS + " geopoi/51/77 (Orta Kantin)", "use": "wall and surround materials; not used as texture"},
      {"kind": "photo", "id": GIS + " geopoi/167/167 (aerial)", "use": "roof material of the stone halls around the square"},
      {"kind": "footprint", "id": "OpenStreetMap ways 162852671 and 350966143", "use": "plan geometry and the Dodge Hall wing"}],
     notes={"replaces": ["bldg-osm-way-162852671", "bldg-osm-way-350966143"], "dodge_hall": "block 'dodge_hall' is Dodge Hall (BSC-074)"})

# ---------------------------------------------------------------- Infirmary (Revir), BSC-048
spec("BSC-048", "osm-way-162852660", "Infirmary (Revir)",
     "inferred massing on the runtime footprint; facade style read from the university photo (light grey render, white frames, plain flat roof with a projecting edge)",
     {"origin_xz": [181.3, 5.9], "u_dir_xz": [224.0 - 181.3, 12.4 - 5.9], "source": FRAME_ROOT},
     [{"id": "main", "rect_uv": [0, 0, 43.1, 9.1], "eave_m": 9.6, "roof": {"type": "flat", "overhang": .7}, "status": "inferred",
       "source": "one storey seen above a plinth from the uphill side (photo); the site falls 6 m, so the lower storeys are inferred"},
      {"id": "rest", "is_rest": True, "rect_uv": [0, 0, 0, 0], "eave_m": 9.6, "roof": {"type": "flat"}, "status": "inferred", "source": "remainder"}],
     {"stone": rgb(176, 180, 182, "observed (photo)", "light grey render"), "trim": rgb(200, 202, 202, "inferred", "render bands"),
      "window": rgb(226, 228, 226, "observed (photo)", "white frames"), "roof": rgb(150, 150, 148, "inferred", "flat roof")},
     {"stone": "p17_plaster_grey", "trim": "p17_plaster_grey", "roof": "gates_trim", "frame": "p17_frame_white", "glass": "alh_glass", "recess": "dark_recess", "fascia": "p17_frame_white", "clock": "alh_clock"},
     {"stone": 4.0, "trim": 4.0, "roof": 4.0, "frame": 1.0, "glass": 1.0, "recess": 1.0, "fascia": 1.0},
     [(.9, 2.9), (4.0, 6.0), (7.1, 8.9)], 1.5, 3.4, (1, 2), .6, [],
     "Infirmary (Revir). The university photo shows a light grey rendered block with white two-light windows, a plinth and a flat roof with a projecting edge. Storey count downhill and all dimensions are inferred.",
     [{"kind": "photo", "id": GIS + " geopoi/73/126 (Revir)", "use": "facade style and colours; not used as texture"},
      {"kind": "footprint", "id": "OpenStreetMap way 162852660", "use": "plan geometry"},
      {"kind": "texture", "id": "Poly Haven white_plaster_rough_02 (CC0)", "use": "render micro texture"}], surround=.0)
