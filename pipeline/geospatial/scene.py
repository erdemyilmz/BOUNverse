"""`process` stage: raw OSM + DEM -> a classified scene in local metric coordinates.

Output: data/processed/scene.json and data/processed/heightfield.npz.
Every derived value records its provenance:
  source  = "osm" | "overture" | "override" | "default" | "procedural" | "dem"
  status  = "measured" (taken from a dataset) | "estimated" (rule/default based)
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box, mapping
from shapely.ops import unary_union
from shapely.prepared import prep
from shapely.strtree import STRtree

from acquisition import dem as dem_mod
from acquisition import overpass, overture
from common import DATA_DIR, PIPELINE_DIR, ensure_dirs, PROCESSED_DIR, log, now_iso, read_json, write_json
from geospatial.osm_parse import Feature, boundary_polygon, parse_elements
from geospatial.projection import LocalFrame
from geospatial.terrain import Heightfield, build_heightfield

OVERRIDES_PATH = PIPELINE_DIR / "config" / "building_overrides.json"
SCENE_PATH = PROCESSED_DIR / "scene.json"
HEIGHTFIELD_PATH = PROCESSED_DIR / "heightfield.npz"

PATH_TYPES = {
    "motorway": "road", "trunk": "road", "primary": "road", "secondary": "road",
    "tertiary": "road", "residential": "road", "unclassified": "road",
    "motorway_link": "road", "trunk_link": "road", "primary_link": "road",
    "secondary_link": "road", "tertiary_link": "road", "living_street": "road",
    "service": "service", "pedestrian": "pedestrian", "footway": "footway",
    "path": "path", "steps": "steps", "cycleway": "cycleway", "track": "track",
    "corridor": "footway", "bridleway": "path",
}

LANDCOVER_RULES = [  # (class, predicate) evaluated in order; first match wins
    ("water", lambda t: t.get("natural") == "water" or t.get("leisure") == "swimming_pool"
     or "waterway" in t and t.get("waterway") in ("riverbank", "dock")),
    ("forest", lambda t: t.get("landuse") == "forest" or t.get("natural") == "wood"),
    ("scrub", lambda t: t.get("natural") in ("scrub", "heath")),
    ("pitch", lambda t: t.get("leisure") in ("pitch", "track", "sports_centre", "stadium")),
    ("paved", lambda t: t.get("highway") == "pedestrian" or "area:highway" in t
     or t.get("amenity") in ("parking", "marketplace") or t.get("place") == "square"
     or t.get("leisure") == "playground"),
    ("grass", lambda t: t.get("landuse") in ("grass", "meadow", "recreation_ground",
                                             "village_green", "cemetery", "orchard")
     or t.get("leisure") in ("park", "garden") or t.get("natural") == "grassland"),
    ("beach", lambda t: t.get("natural") in ("beach", "sand", "bare_rock")),
    ("built", lambda t: t.get("landuse") in ("residential", "commercial", "retail",
                                             "education", "railway", "religious",
                                             "construction", "industrial")
     or t.get("amenity") in ("university", "school", "college", "kindergarten")),
]

LANDMARK_KEYS = ("amenity", "historic", "tourism", "memorial", "man_made", "leisure",
                 "entrance", "barrier", "natural")
LANDMARK_SKIP_AMENITY = {"bench", "waste_basket", "parking_entrance", "vending_machine",
                         "bicycle_parking", "atm", "telephone", "ticket_validator",
                         "recycling", "waste_disposal", "drinking_water"}


def RECON_DIR_GLOB():
    from common import RECON_DIR
    return RECON_DIR.glob("*/ground_samples.json")


def _refine_terrain(hf, paths, areas, buildings, cfg):
    """Stair clearance (QA-03), 1 m detail terrain in the focus areas, then re-drape paths and re-seat
    buildings on the refined surface. Returns the detail-aware heightfield and a summary."""
    from common import RECON_DIR
    from topo.refine import refine
    from topo.stairs_fix import clear_stairs
    stair_fixes = clear_stairs(paths, buildings)
    from topo.corrections import ground_sample_files
    samples = []
    for f in ground_sample_files(RECON_DIR):
        samples += read_json(f)["samples"]
    hd, det, rep = refine(hf, {"paths": paths, "areas": areas, "buildings": buildings}, samples)
    if det is None:
        return hf, {"enabled": False, "stair_fixes": stair_fixes}
    off = cfg["paths"]["height_offset_m"]
    cut = read_json(PIPELINE_DIR / "config" / "topo_refinement.json")["corridors"]["steps_cut_m"]
    x0d, z0d, x1d, z1d = det.extent
    for p in paths:
        P = np.asarray(p["points"], float)
        ys = hd.sample(P[:, 0], P[:, 2]) + off
        if p.get("highway") == "steps":   # the flight stands on its cut: step tops follow the uncut flight line
            ins = (P[:, 0] > x0d) & (P[:, 0] < x1d) & (P[:, 2] > z0d) & (P[:, 2] < z1d)
            ys = ys + np.where(ins, cut, 0.0)
        p["points"] = [[round(float(x), 3), round(float(y), 3), round(float(z), 3)] for (x, _, z), y in zip(P, ys)]
    protected = set()
    for r in read_json(PIPELINE_DIR / "config" / "reconstructions.json")["reconstructions"]:
        protected |= set(r["buildings"])
    x0, z0, x1, z1 = det.extent
    reseated = 0
    for b in buildings:
        poly = Polygon(b["footprint"])
        if b["id"] in protected or not poly.intersects(box(x0, z0, x1, z1)):
            continue
        # foundation: lowest terrain along the walls (0.5 m spacing) and at interior points, so no wall floats
        ring = LineString(list(poly.exterior.coords))
        pts = [ring.interpolate(v).coords[0] for v in np.arange(0, ring.length, 0.5)] + [poly.representative_point().coords[0]]
        P = np.asarray(pts)
        ys = hd.sample(P[:, 0], P[:, 1])
        old = b["baseY"]
        b["baseY"] = round(float(np.min(ys)), 3)
        b["groundRangeM"] = round(float(np.max(ys) - np.min(ys)), 2)
        b["baseYMethod"] = "min of refined terrain along walls at 0.5 m (estimated)"
        reseated += abs(b["baseY"] - old) > 0.01
    rep["stair_fixes"] = stair_fixes
    rep["buildings_reseated"] = reseated
    from common import write_json as _wj
    from topo.refine import REPORT_PATH
    _wj(REPORT_PATH, rep)
    return hd, {"file": "data/processed/terrain_detail.npz", "extent_xz": rep["extent_xz"], "step_m": rep["step_m"],
                "status": "inferred refinement of the 30 m terrain model; not survey data",
                "stair_fixes": len(stair_fixes), "buildings_reseated": reseated}


def _conform_reconstructed_ground(hf) -> list:
    """Walker-ground samples written by `integrate` (status estimated) refine the coarse DEM locally."""
    from common import RECON_DIR, read_json
    from geospatial.terrain import conform_to_ground_samples
    from topo.corrections import ground_sample_files
    used = []
    for f in ground_sample_files(RECON_DIR):
        g = read_json(f)
        n = conform_to_ground_samples(hf, g["samples"], g.get("full_m", 4.0), g.get("fade_m", 14.0))
        log.info("Terrain conformed to %d reconstructed ground samples from %s (%d cells)",
                 len(g["samples"]), f, n)
        used.append({"file": str(f.relative_to(DATA_DIR.parent)).replace("\\", "/"),
                     "samples": len(g["samples"]), "cells": n, "status": "estimated"})
    return used


def _num(v) -> float | None:
    if v is None:
        return None
    m = re.match(r"^\s*(-?\d+(?:[.,]\d+)?)\s*(m|meter|metre|meters|metres)?\s*$", str(v))
    if not m:
        return None
    return float(m.group(1).replace(",", "."))


def _fid(f: Feature) -> str:
    return f"osm-{f.osm_type}-{f.osm_id}"


def _polys(g) -> list[Polygon]:
    if isinstance(g, Polygon):
        return [g]
    if isinstance(g, MultiPolygon):
        return list(g.geoms)
    if hasattr(g, "geoms"):
        return [p for p in g.geoms if isinstance(p, Polygon)]
    return []


def _ring_xz(coords) -> list[list[float]]:
    pts = [[round(float(x), 3), round(float(z), 3)] for x, z in coords]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    return pts


def _densify(line: LineString, step: float) -> np.ndarray:
    n = max(2, int(math.ceil(line.length / step)) + 1)
    d = np.linspace(0, line.length, n)
    return np.array([line.interpolate(v).coords[0] for v in d])


# ---------------------------------------------------------------------------
def acquire(cfg: dict, refresh: bool = False) -> dict:
    """Acquire all raw datasets; returns bbox info."""
    b_el = overpass.fetch_boundary(cfg, refresh)
    boundary_ll = boundary_polygon(b_el)
    lat_c = boundary_ll.centroid.y
    m_deg_lat = 1 / 111_320
    m_deg_lon = 1 / (111_320 * math.cos(math.radians(lat_c)))
    tm = cfg["region"]["terrain_margin_m"]
    w, s, e, n = boundary_ll.bounds
    bbox = (s - tm * m_deg_lat, w - tm * m_deg_lon, n + tm * m_deg_lat, e + tm * m_deg_lon)
    overpass.fetch_features(bbox, cfg, refresh)
    dem_mod.fetch_tiles(bbox, cfg)
    overture.fetch_buildings(bbox, cfg, refresh)
    return {"boundary_element": b_el, "bbox": bbox}


def process(cfg: dict) -> dict:
    ensure_dirs()
    acq = acquire(cfg)  # served from cache unless missing
    b_el, bbox = acq["boundary_element"], acq["bbox"]
    boundary_ll = boundary_polygon(b_el)
    osm_data = overpass.fetch_features(bbox, cfg)
    feats = parse_elements(osm_data)
    dem, dem_paths = dem_mod.load_dem(bbox, cfg)

    # --- local frame ---------------------------------------------------------
    c = boundary_ll.centroid
    elev0 = float(dem.sample(c.y, c.x))
    frame = LocalFrame(c.y, c.x, elev0)
    boundary = frame.geom_to_xz(boundary_ll)
    s, w, n, e = bbox
    corners_x, corners_z = frame.lonlat_to_xz([w, e, e, w], [s, s, n, n])
    terrain_ext = (float(np.max(corners_x[[0, 3]])), float(np.max(corners_z[[2, 3]])),
                   float(np.min(corners_x[[1, 2]])), float(np.min(corners_z[[0, 1]])))
    hf = build_heightfield(dem, frame, terrain_ext, cfg)
    from topo.corrections import apply_dem_patches
    dem_patches = apply_dem_patches(hf, frame)
    ground_sources = _conform_reconstructed_ground(hf)
    hf.to_npz(HEIGHTFIELD_PATH)
    log.info("Origin %.6f, %.6f elev %.1f m; terrain grid %dx%d @ %.1fm",
             c.y, c.x, elev0, hf.nx, hf.nz, hf.step)

    margin = cfg["region"]["context_margin_m"]
    context_area = boundary.buffer(margin)
    terrain_box = box(*terrain_ext)
    in_campus = prep(boundary)
    in_context = prep(context_area)

    # project every feature once
    for f in feats:
        f.extra["xz"] = frame.geom_to_xz(f.geom)

    buildings = _buildings(feats, cfg, hf, in_campus, in_context, frame, bbox)
    paths = _paths(feats, cfg, hf, in_campus, context_area)
    from registry.apply import apply_registry   # official names, ids, footprints (see config/registry_integration.json)
    buildings = apply_registry(buildings, paths, hf, frame, cfg["buildings"])
    bldg_union = unary_union([Polygon(b["footprint"]) for b in buildings]) if buildings else None
    areas = _areas(feats, terrain_box)
    # --- local 1 m terrain refinement (topo/): stair clearance, constructed levels, foundations ---------
    hf, topo_info = _refine_terrain(hf, paths, areas, buildings, cfg)
    vegetation = _vegetation(feats, cfg, hf, boundary, context_area, bldg_union, paths, areas)
    landmarks = _landmarks(feats, buildings, hf, in_campus)
    coast = [[[round(x, 2), round(z, 2)] for x, z in f.extra["xz"].coords]
             for f in feats if f.tags.get("natural") == "coastline"
             and isinstance(f.extra["xz"], LineString)]
    spawn = _spawn(cfg, landmarks, paths, buildings, boundary, hf)

    scene = {
        "generated_at": now_iso(),
        "region": {k: v for k, v in cfg["region"].items()},
        "frame": {**frame.as_dict(), "proj": frame.proj_string,
                  "elevation_source": f"{dem.info['name']} sample at origin"},
        "bbox_wgs84": {"south": s, "west": w, "north": n, "east": e},
        "terrain_extent_xz": terrain_ext,
        "boundary": {
            "osm": f"{b_el['type']}/{b_el['id']}",
            "name": b_el.get("tags", {}).get("name"),
            "xz": _ring_xz(boundary.exterior.coords),
            "lonlat": [[round(x, 7), round(y, 7)] for x, y in boundary_ll.exterior.coords],
            "area_m2": round(boundary.area, 1),
        },
        "sources": {
            "osm_features": osm_data.get("_cache_file"),
            "osm_base_timestamp": osm_data.get("osm3s", {}).get("timestamp_osm_base"),
            "dem": [p.name for p in dem_paths],
            "dem_dataset": {k: v for k, v in dem.info.items()},
            "terrain_ground_samples": ground_sources,
            "terrain_corrections": dem_patches,
            "terrain_detail": topo_info,
        },
        "buildings": buildings,
        "paths": paths,
        "areas": areas,
        "vegetation": vegetation,
        "landmarks": landmarks,
        "coastline": coast,
        "spawn": spawn,
    }
    write_json(SCENE_PATH, scene, indent=None)
    if topo_info.get("file"):
        from topo import dataset as topo_dataset, report as topo_report
        topo_dataset.build(scene, frame)
        topo_report.draw(scene, Heightfield.from_npz(HEIGHTFIELD_PATH),
                         recon_samples=[q for f in sorted(RECON_DIR_GLOB()) for q in read_json(f)["samples"]])
    log.info("Scene: %d buildings (%d campus), %d paths, %d areas, %d vegetation, %d landmarks",
             len(buildings), sum(b["insideCampus"] for b in buildings), len(paths), len(areas),
             len(vegetation), len(landmarks))
    return scene


# ---------------------------------------------------------------------------
def _buildings(feats, cfg, hf: Heightfield, in_campus, in_context, frame, bbox):
    bc = cfg["buildings"]
    overrides = read_json(OVERRIDES_PATH).get("buildings", {}) if OVERRIDES_PATH.exists() else {}
    ov_feats = overture.fetch_buildings(bbox, cfg) or []
    ov_index = None
    if ov_feats:
        from shapely.geometry import shape
        ov_geoms = [frame.geom_to_xz(shape(o["geometry"])) for o in ov_feats]
        ov_index = STRtree(ov_geoms)

    out = []
    for f in feats:
        t = f.tags
        if "building" not in t or t.get("building") == "no":
            continue
        g = f.extra["xz"]
        polys = _polys(g)
        if not polys:
            continue
        if not in_context.intersects(g):
            continue
        for pi, poly in enumerate(polys):
            poly = poly.simplify(bc["simplify_tolerance_m"], preserve_topology=True)
            if poly.is_empty or poly.area < 4:
                continue
            bid = _fid(f) + (f"-{pi}" if len(polys) > 1 else "")
            btype = t.get("building", "yes")
            h, h_src, conf, note = None, None, None, None
            levels = _num(t.get("building:levels"))
            roof_levels = _num(t.get("roof:levels")) or 0
            min_h = _num(t.get("min_height")) or 0.0
            ov = overrides.get(bid)
            if ov and ov.get("height"):
                h, h_src, conf, note = ov["height"], "override", ov.get("confidence", "high"), ov.get("source")
            elif _num(t.get("height")):
                h, h_src, conf = _num(t.get("height")), "osm:height", "medium"
            elif levels:
                h = levels * bc["meters_per_level"] + roof_levels * bc["meters_per_level"] * 0.6
                h_src, conf = "osm:building:levels", "medium"
                note = f"{levels:g} levels x {bc['meters_per_level']} m"
            elif ov_index is not None:
                best, best_iou = None, 0.0
                for idx in ov_index.query(poly):
                    og = ov_index.geometries[idx]
                    inter = poly.intersection(og).area
                    iou = inter / max(poly.union(og).area, 1e-6)
                    if iou > best_iou:
                        best, best_iou = ov_feats[idx], iou
                if best and best_iou > 0.5 and (best.get("height") or best.get("num_floors")):
                    if best.get("height"):
                        h = float(best["height"])
                    else:
                        h = float(best["num_floors"]) * bc["meters_per_level"]
                    h_src, conf = "overture", "low-medium"
                    note = f"Overture {best['id']} IoU {best_iou:.2f}; sources {best.get('sources')}"
            if h is None:
                h = bc["default_height_by_type"].get(btype, bc["default_height_m"])
                h_src, conf = "default", "low"
                note = f"default for building={btype}"
            ext = list(poly.exterior.coords)
            ys = hf.sample([p[0] for p in ext], [p[1] for p in ext])
            roof_shape = (ov or {}).get("roofShape") or t.get("roof:shape", "flat")
            out.append({
                "id": bid,
                "osm": f.key,
                "name": t.get("name") or t.get("name:en") or "",
                "nameEn": t.get("name:en"),
                "buildingType": btype,
                "footprint": _ring_xz(ext),
                "holes": [_ring_xz(r.coords) for r in poly.interiors],
                "centroid": [round(poly.centroid.x, 3), round(poly.centroid.y, 3)],
                "area_m2": round(poly.area, 1),
                "height": round(float(h), 2),
                "minHeight": min_h,
                "levels": levels,
                "heightSource": h_src,
                # OSM height tags are community-reported; heights from levels are estimates
                "heightStatus": (ov.get("status", "estimated") if h_src == "override" and ov else
                                 "reported" if h_src == "osm:height" else "estimated"),
                "heightConfidence": conf,
                "heightNote": note,
                "roofShape": roof_shape,
                "roofShapeStatus": "measured" if "roof:shape" in t else "estimated",
                "baseY": round(float(np.min(ys)), 3),
                "groundRangeM": round(float(np.max(ys) - np.min(ys)), 2),
                "insideCampus": bool(in_campus.intersects(poly.representative_point())),
                "tags": {k: v for k, v in t.items() if k.startswith(("building", "roof", "height",
                                                                     "name", "architect", "start_date",
                                                                     "wikidata", "wikipedia", "historic",
                                                                     "amenity", "levels"))},
            })
    return out


def _parse_width(t, cfg):
    w = _num(t.get("width")) or _num(t.get("est_width"))
    if w:
        return w, "osm:width", "measured"
    lanes = _num(t.get("lanes"))
    hw = t.get("highway")
    if lanes and PATH_TYPES.get(hw) == "road":
        return lanes * 3.0 + 1.0, "osm:lanes", "estimated"
    return cfg["paths"]["default_width_m"].get(hw, 3.0), "default", "estimated"


def _paths(feats, cfg, hf, in_campus, context_area):
    pc = cfg["paths"]
    out = []
    for f in feats:
        t = f.tags
        hw = t.get("highway")
        if hw not in PATH_TYPES or t.get("area") == "yes":
            continue
        g = f.extra["xz"]
        if not isinstance(g, LineString):
            continue
        g = g.intersection(context_area)
        lines = [g] if isinstance(g, LineString) else [x for x in getattr(g, "geoms", [])
                                                         if isinstance(x, LineString)]
        width, wsrc, wstat = _parse_width(t, cfg)
        for li, line in enumerate(lines):
            if line.length < 1.0:
                continue
            pts = _densify(line, pc["densify_m"])
            ys = hf.sample(pts[:, 0], pts[:, 1]) + pc["height_offset_m"]
            out.append({
                "id": _fid(f) + (f"-{li}" if len(lines) > 1 else ""),
                "osm": f.key,
                "type": PATH_TYPES[hw],
                "highway": hw,
                "name": t.get("name", ""),
                "points": [[round(float(x), 3), round(float(y), 3), round(float(z), 3)]
                           for (x, z), y in zip(pts, ys)],
                "width": round(float(width), 2),
                "widthSource": wsrc,
                "widthStatus": wstat,
                "surface": t.get("surface"),
                "stepCount": _num(t.get("step_count")),
                "incline": t.get("incline"),
                "layer": _num(t.get("layer")) or 0,
                "tunnel": t.get("tunnel") not in (None, "no"),
                "bridge": t.get("bridge") not in (None, "no"),
                "insideCampus": bool(in_campus.intersects(line)),
            })
    return out


def _areas(feats, terrain_box):
    out = []
    for f in feats:
        g = f.extra["xz"]
        polys = _polys(g)
        if not polys or "building" in f.tags:
            continue
        cls = next((c for c, pred in LANDCOVER_RULES if pred(f.tags)), None)
        if cls is None:
            continue
        for pi, p in enumerate(polys):
            p = p.intersection(terrain_box)
            for q in _polys(p):
                if q.area < 2:
                    continue
                out.append({"id": _fid(f) + (f"-{pi}" if len(polys) > 1 else ""), "osm": f.key,
                            "class": cls, "name": f.tags.get("name", ""),
                            "exterior": _ring_xz(q.exterior.coords),
                            "holes": [_ring_xz(r.coords) for r in q.interiors],
                            "area_m2": round(q.area, 1)})
    return out


def _vegetation(feats, cfg, hf, boundary, context_area, bldg_union, paths, areas):
    vc = cfg["vegetation"]
    rng = np.random.default_rng(vc["seed"])
    out = []

    def leaf_type(t):
        lt = t.get("leaf_type")
        return {"broadleaved": "broadleaf", "needleleaved": "pine"}.get(lt, "tree")

    # measured: individual trees and tree rows
    for f in feats:
        t = f.tags
        g = f.extra["xz"]
        if t.get("natural") == "tree" and isinstance(g, Point) and context_area.contains(g):
            y = float(hf.sample(g.x, g.y))
            out.append({"id": _fid(f), "position": [round(g.x, 2), round(y, 2), round(g.y, 2)],
                        "type": leaf_type(t), "source": "osm", "status": "measured",
                        "species": t.get("species") or t.get("genus"),
                        "height": _num(t.get("height"))})
        elif t.get("natural") == "tree_row" and isinstance(g, LineString):
            g2 = g.intersection(context_area)
            for li, line in enumerate(getattr(g2, "geoms", [g2])):
                if not isinstance(line, LineString) or line.length < 1:
                    continue
                pts = _densify(line, vc["tree_row_spacing_m"])
                for k, (x, z) in enumerate(pts):
                    out.append({"id": f"{_fid(f)}-{li}-{k}",
                                "position": [round(x, 2), round(float(hf.sample(x, z)), 2), round(z, 2)],
                                "type": leaf_type(t), "source": "osm:tree_row",
                                "status": "position_estimated_along_mapped_row"})

    # procedural: wooded / scrub areas inside the campus+context area
    obstacles = []
    if bldg_union is not None:
        obstacles.append(bldg_union.buffer(vc["clearance_from_buildings_m"]))
    path_geoms = [LineString([(p[0], p[2]) for p in pa["points"]]).buffer(pa["width"] / 2 + vc["clearance_from_paths_m"])
                  for pa in paths if len(pa["points"]) >= 2]
    if path_geoms:
        obstacles.append(unary_union(path_geoms))
    blocked = prep(unary_union(obstacles)) if obstacles else None
    sp = vc["procedural_tree_spacing_m"]
    budget = vc["max_procedural_trees"]
    count = 0
    for a in areas:
        if a["class"] not in ("forest", "scrub"):
            continue
        poly = Polygon(a["exterior"], a["holes"]).intersection(context_area)
        if poly.is_empty:
            continue
        pp = prep(poly)
        x0, z0, x1, z1 = poly.bounds
        for gx in np.arange(x0, x1, sp):
            for gz in np.arange(z0, z1, sp):
                if count >= budget:
                    break
                x = gx + rng.uniform(0.15, 0.85) * sp
                z = gz + rng.uniform(0.15, 0.85) * sp
                pt = Point(x, z)
                if not pp.contains(pt) or (blocked and blocked.contains(pt)):
                    continue
                if hf.sea_mask[int(np.clip((z - hf.z0) / hf.step, 0, hf.nz - 1)),
                               int(np.clip((x - hf.x0) / hf.step, 0, hf.nx - 1))]:
                    continue
                vtype = "shrub" if a["class"] == "scrub" else "tree"
                out.append({"id": f"proc-{a['id']}-{count}",
                            "position": [round(x, 2), round(float(hf.sample(x, z)), 2), round(z, 2)],
                            "type": vtype, "source": "procedural", "status": "estimated",
                            "parentArea": a["osm"]})
                count += 1
    if count >= budget:
        log.warning("Procedural vegetation budget (%d) reached", budget)
    return out


def _landmarks(feats, buildings, hf, in_campus):
    out = []
    seen = set()
    for b in buildings:
        if b["name"] and b["insideCampus"]:
            poly = Polygon(b["footprint"])
            p = poly.representative_point()
            out.append({"id": f"lm-{b['id']}", "name": b["name"], "kind": "building",
                        "buildingId": b["id"], "osm": b["osm"],
                        "position": [round(p.x, 2), round(b["baseY"], 2), round(p.y, 2)]})
            seen.add(b["osm"])
    for f in feats:
        t = f.tags
        if f.key in seen or "building" in t or not t.get("name"):
            continue
        if not any(k in t for k in LANDMARK_KEYS):
            continue
        if t.get("amenity") in LANDMARK_SKIP_AMENITY or t.get("amenity") == "university":
            continue
        if t.get("natural") in ("coastline", "peninsula", "bay", "strait", "wood"):
            continue
        g = f.extra["xz"]
        p = g if isinstance(g, Point) else g.representative_point() if hasattr(g, "representative_point") else g.centroid
        if not in_campus.contains(p):
            continue
        kind = next(f"{k}={t[k]}" for k in LANDMARK_KEYS if k in t)
        out.append({"id": f"lm-{_fid(f)}", "name": t["name"], "kind": kind, "osm": f.key,
                    "position": [round(p.x, 2), round(float(hf.sample(p.x, p.y)), 2), round(p.y, 2)]})
    return out


def _spawn(cfg, landmarks, paths, buildings, boundary, hf):
    walk = [p for p in paths if p["type"] in ("footway", "pedestrian", "path", "service")
            and p["insideCampus"] and not p["tunnel"]]
    target = None
    for needle in cfg["spawn"].get("prefer_landmark_name_contains", []):
        lm = next((l for l in landmarks if needle.lower() in l["name"].lower()), None)
        if lm:
            target = (lm["position"][0], lm["position"][2], f"near landmark '{lm['name']}'")
            break
    if target is None:
        c = boundary.centroid
        target = (c.x, c.y, "nearest walkable point to campus boundary centroid")
    bpolys = prep(unary_union([Polygon(b["footprint"]) for b in buildings])) if buildings else None
    best, bd = None, 1e18
    for p in walk:
        for x, y, z in p["points"]:
            if bpolys and bpolys.contains(Point(x, z)):
                continue
            d = (x - target[0]) ** 2 + (z - target[1]) ** 2
            if d < bd:
                best, bd = (x, y, z, p["id"]), d
    if best is None:
        y = float(hf.sample(target[0], target[1]))
        return {"x": round(target[0], 2), "y": round(y + cfg["spawn"]["feet_offset_m"], 2),
                "z": round(target[1], 2),
                "reason": target[2] + " (no walkable path found)"}
    return {"x": round(best[0], 2), "y": round(best[1] + cfg["spawn"]["feet_offset_m"] - cfg["paths"]["height_offset_m"], 2),
            "z": round(best[2], 2), "reason": f"{target[2]}, on path {best[3]}"}


def load_scene() -> tuple[dict, Heightfield]:
    if not SCENE_PATH.exists():
        raise FileNotFoundError("Run the 'process' stage first")
    from topo.refine import DetailedHeightfield, load_detail
    return read_json(SCENE_PATH), DetailedHeightfield.wrap(Heightfield.from_npz(HEIGHTFIELD_PATH), load_detail())
