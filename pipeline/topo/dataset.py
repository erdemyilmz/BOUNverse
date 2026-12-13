"""Terrain features the runtime schema cannot carry yet, as one GeoJSON for later integration.

Written to data/processed/topo_features.geojson (WGS84 geometry; local metres in properties).
Every feature has `status`: measured | estimated | inferred | unknown | unresolved, and `evidence`."""
from __future__ import annotations

import numpy as np
from shapely.geometry import LineString, Point, Polygon, mapping

from common import PROCESSED_DIR, RAW_DIR, read_json, write_json

VIDEO_EVIDENCE = [
    {"video": "TMsyf4WBJ9Q", "t_s": 451.0, "frame": "frontend/public/campus/review/frames/TMsyf4WBJ9Q_451_000.jpg",
     "observation": "cobbled forecourt west of Washburn Hall with a railing along its downhill edge (a terrace edge)", "status": "observed"},
    {"video": "TMsyf4WBJ9Q", "t_s": 465.3, "frame": "frontend/public/campus/review/frames/TMsyf4WBJ9Q_465_333.jpg",
     "observation": "the Hamlin-Washburn passage steps down eastwards: railings and a short flight beside Washburn Hall", "status": "observed"},
    {"video": "TMsyf4WBJ9Q", "t_s": 471.7, "frame": "frontend/public/campus/review/frames/TMsyf4WBJ9Q_471_666.jpg",
     "observation": "stair with handrails descending east at the end of the passage; Bosphorus visible below", "status": "observed"},
    {"video": "TMsyf4WBJ9Q", "t_s": 481.0, "frame": "frontend/public/campus/review/frames/TMsyf4WBJ9Q_481_000.jpg",
     "observation": "fenced basketball court beside the cafe walkway along Hamlin Hall, at about the walkway level; tree crowns "
                    "beyond the court at eye level, so the ground falls away east of the court (terrace edge)", "status": "observed"},
]


def _ll(frame, geom):
    from shapely.ops import transform
    return transform(lambda x, z, *_: frame.xz_to_lonlat(np.asarray(x), np.asarray(z)), geom)


def build(scene, frame):
    rep = read_json(PROCESSED_DIR / "terrain_refinement_report.json")
    feats = []
    paths = {p["id"]: p for p in scene["paths"]}
    x0, z0, x1, z1 = rep["extent_xz"]
    for c in rep["corridors"]:
        if c["highway"] != "steps":
            continue
        p = paths.get(c["id"])
        if not p:
            continue
        P = np.asarray(p["points"], float)
        line = LineString(P[:, [0, 2]])
        rise = float(P[-1, 1] - P[0, 1])
        props = {"kind": "stair_flight", "id": p["id"], "osm": p["osm"], "width_m": p["width"], "width_status": p.get("widthStatus"),
                 "length_m": round(line.length, 1), "rise_m": round(rise, 2), "rise_status": "inferred (difference of the 30 m terrain model at the ends)",
                 "step_count": p.get("stepCount"), "step_count_status": "osm" if p.get("stepCount") else "estimated (rise / 0.16 m riser)",
                 "estimated_steps": int(round(abs(rise) / 0.16)) if not p.get("stepCount") else None,
                 "landings": None, "landings_status": "unknown (no source records landing positions)",
                 "incline": p.get("incline"), "handrail": None, "geometry_adjusted": p.get("geometryAdjusted"),
                 "start_xyz": [round(v, 2) for v in P[0]], "end_xyz": [round(v, 2) for v in P[-1]], "status": "inferred",
                 "evidence": "OSM highway=steps centre line; flight profile straight between DEM end heights"}
        feats.append({"type": "Feature", "geometry": mapping(_ll(frame, line)), "properties": props})
    areas = {a["id"]: a for a in scene["areas"]}
    for f in rep["level_areas"]:
        a = areas.get(f["id"])
        if not a:
            continue
        props = {"kind": "level_area", "subtype": a["class"], **f, "status": ("estimated" if "photogrammetric" in f.get("level_source", "") else
                                                                            "inferred" if f.get("applied") else "unresolved"),
                 "evidence": "OSM leisure=pitch polygon (pitches are level by construction)" +
                             ("; level from Atlas reconstruction ground; video TMsyf4WBJ9Q 481 s shows the court at walkway level" if "photogrammetric" in f.get("level_source", "") else "")}
        feats.append({"type": "Feature", "geometry": mapping(_ll(frame, Polygon(a["exterior"]))), "properties": props})
    for w in rep["level_changes"]:
        props = {"kind": "level_change", "subtype": "retaining_wall_or_steep_bank", **{k: v for k, v in w.items() if k != "band_xz"}}
        feats.append({"type": "Feature", "geometry": mapping(_ll(frame, Polygon(w["band_xz"]))), "properties": props})
    # OSM vertical connections and walls
    ov = RAW_DIR / "osm" / "terrain" / "overpass_terrain.json"
    if ov.exists():
        for e in read_json(ov)["elements"]:
            t = e.get("tags", {})
            if t.get("highway") == "elevator" and e["type"] == "node":
                feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [e["lon"], e["lat"]]},
                              "properties": {"kind": "elevator", "osm": f"node/{e['id']}", "level": t.get("level"), "status": "reported (OSM)",
                                             "evidence": "OSM highway=elevator: a vertical connection between levels; level heights unknown"}})
            if t.get("barrier") == "wall" and e["type"] == "way" and e.get("geometry"):
                coords = [[g["lon"], g["lat"]] for g in e["geometry"]]
                feats.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": coords},
                              "properties": {"kind": "wall", "osm": f"way/{e['id']}", "height": t.get("height"), "status": "reported (OSM)",
                                             "evidence": "OSM barrier=wall; free-standing or retaining is not recorded; height unknown"}})
    for v in VIDEO_EVIDENCE:
        feats.append({"type": "Feature", "geometry": None, "properties": {"kind": "video_observation", **v}})
    out = {"type": "FeatureCollection", "name": "south_campus_topography_features",
           "meta": {"detail_terrain": "data/processed/terrain_detail.npz (1 m grid: y, y_dem, provenance 0-4)",
                    "provenance_codes": {"0": "dem_interpolated", "1": "photogrammetric", "2": "constructed_level", "3": "bank", "4": "level_change"},
                    "patch_extent_xz": rep["extent_xz"], "frame": scene["frame"],
                    "note": "Absolute heights derive from the 30 m GEDTM30 terrain model (accuracy several metres). Nothing here is survey data."},
           "features": feats}
    write_json(PROCESSED_DIR / "topo_features.geojson", out)
    return out
