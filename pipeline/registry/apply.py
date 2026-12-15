"""Apply the building registry to the runtime building list (called from `process`).

Policy (config/registry_integration.json):
  * names    every runtime building matched to a registry entry gets the official name
             (English if published, else Turkish) and its permanent registry id; the
             previous OSM name is kept as an alias.
  * geometry footprints flagged `footprint_differs` in the registry are replaced by the
             university GIS polygon, unless the building is protected (aligned
             reconstruction) or the new polygon would overlap another building or
             cut a pedestrian path that the old one did not. Rejections are reported.
  * missing  official GIS buildings with no runtime counterpart are added after checking
             for overlap with existing geometry (unnamed OSM building -> relabel it;
             building already claimed by another registry entry -> subdivision, skip).
             Heights of added buildings are defaults with status "estimated".
  * nothing else changes: non-university buildings keep OSM geometry, terrain is untouched.
Every decision goes to data/processed/registry_integration_report.json.
"""
from __future__ import annotations

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.strtree import STRtree

from common import PIPELINE_DIR, PROCESSED_DIR, log, now_iso, read_json, write_json

CFG = PIPELINE_DIR / "config" / "registry_integration.json"
REPORT = PROCESSED_DIR / "registry_integration_report.json"
PED = {"footway", "path", "steps", "pedestrian", "living_street", "service", "track", "cycleway", "residential",
       "unclassified", "tertiary", "secondary", "primary"}


def _ring(poly):
    return [[round(float(x), 3), round(float(z), 3)] for x, z in list(poly.exterior.coords)[:-1]]


def _path_lines(paths):
    out = []
    for p in paths:
        if p.get("highway") not in PED or p.get("tunnel") or p.get("bridge") or (p.get("layer") or 0) != 0:
            continue
        pts = [(q[0], q[2]) for q in p["points"]]
        if len(pts) > 1:
            out.append((p["id"], p.get("highway"), LineString(pts)))
    return out


def _cut(poly, lines, inset=0.3):
    """Metres of pedestrian centre line inside the polygon (shrunk by `inset` to ignore grazing)."""
    core = poly.buffer(-inset)
    if core.is_empty:
        return 0.0, []
    tot, which = 0.0, []
    for pid, hw, ln in lines:
        if ln.intersects(core):
            L = ln.intersection(core).length
            if L > 0.05:
                tot += L
                which.append({"path": pid, "kind": hw, "inside_m": round(L, 2)})
    return tot, which


def apply_registry(buildings, paths, hf, frame, bc_cfg) -> list:
    reg_path = PROCESSED_DIR / "building_registry.json"
    if not reg_path.exists() or not CFG.exists():
        return buildings
    cfg = read_json(CFG)
    if not cfg.get("enabled", True):
        return buildings
    reg = read_json(reg_path)["buildings"]
    mism = read_json(PROCESSED_DIR / "building_registry_mismatches.json")["mismatches"]
    flagged = {m["id"] for m in mism if m["type"] == "footprint_differs"}
    forced = set(cfg.get("adopt_official_footprint_for", []))   # e.g. buildings rebuilt from the official polygon
    flagged |= forced
    from registry.build import OFFICIAL
    from shapely.geometry import shape
    gis = {}
    for f in read_json(OFFICIAL / "ykr_yapi.geojson")["features"]:
        if (f["properties"].get("kampus_adi") or "").startswith("GÜNEY"):
            g = shape(f["geometry"])
            if g.geom_type == "MultiPolygon":
                g = max(g.geoms, key=lambda p: p.area)
            gis[f["properties"]["objectid"]] = frame.geom_to_xz(g)
    protected = set(cfg.get("protected_buildings", []))
    for r in read_json(PIPELINE_DIR / "config" / "reconstructions.json")["reconstructions"]:
        protected |= set(r["buildings"])
    lines = _path_lines(paths)
    by_osm = {b["osm"]: b for b in buildings}
    changes = []

    def polys_except(skip_ids):
        return [(b["id"], Polygon(b["footprint"])) for b in buildings if b["id"] not in skip_ids]

    def overlap(poly, skip_ids):
        hits = []
        for bid, p in polys_except(skip_ids):
            if p.intersects(poly):
                a = p.intersection(poly).area
                if a > cfg["max_overlap_m2"]:
                    hits.append({"building": bid, "overlap_m2": round(a, 1)})
        return hits

    def name_for(r):
        return r["names"]["en"] or r["names"]["tr"]

    def annotate(b, r):
        from registry.build import norm
        old = b["name"]
        new = name_for(r)
        if old and new and norm(old) == norm(new):
            new = old   # same official name; keep the existing (mixed-case) spelling
        b["registryId"] = r["id"]
        b["nameTr"] = r["names"]["tr"]
        b["nameEn"] = r["names"]["en"]
        b["nameStatus"] = r["names"]["status"]
        b.setdefault("aliases", [])
        if old and old != new:
            b["aliases"].append(old)
        if new and new != old:
            b["name"] = new
            changes.append({"type": "rename", "registryId": r["id"], "runtimeId": b["id"], "before": old, "after": new,
                            "reason": "official name" + (" (resolves registry name conflict)" if r["names"]["osm_name_conflict"] else ""),
                            "aliases_kept": [a for a in b["aliases"]]})
        elif not changes or changes[-1].get("runtimeId") != b["id"]:
            changes.append({"type": "registry_id", "registryId": r["id"], "runtimeId": b["id"], "name": b["name"]})

    def restamp(b, poly):
        b.setdefault("footprintOsm", b["footprint"])
        ext = list(poly.exterior.coords)
        ys = hf.sample([p[0] for p in ext], [p[1] for p in ext])
        b["footprint"] = _ring(poly)
        b["holes"] = [[[round(x, 3), round(z, 3)] for x, z in h.coords] for h in poly.interiors]
        b["centroid"] = [round(poly.centroid.x, 3), round(poly.centroid.y, 3)]
        b["area_m2"] = round(poly.area, 1)
        b["baseY"] = round(float(np.min(ys)), 3)
        b["groundRangeM"] = round(float(np.max(ys) - np.min(ys)), 2)

    claimed = {}
    for r in reg:
        osm_key = r["sources"]["osm"]
        b = by_osm.get(osm_key) if osm_key else None
        if b is None:
            continue
        claimed[b["id"]] = r["id"]
        annotate(b, r)
        gid = r["sources"]["gis_objectid"]
        if r["id"] not in flagged or gid not in gis or not cfg.get("adopt_official_footprints", True):
            continue
        old = Polygon(b["footprint"])
        new = gis[gid].simplify(bc_cfg["simplify_tolerance_m"], preserve_topology=True)
        entry = {"type": "footprint", "registryId": r["id"], "runtimeId": b["id"], "name": b["name"],
                 "before": {"area_m2": round(old.area, 1), "centroid": [round(old.centroid.x, 2), round(old.centroid.y, 2)]},
                 "after": {"area_m2": round(new.area, 1), "centroid": [round(new.centroid.x, 2), round(new.centroid.y, 2)]},
                 "iou_before_after": round(old.intersection(new).area / old.union(new).area, 3),
                 "centroid_shift_m": round(old.centroid.distance(new.centroid), 2)}
        release = cfg.get("release_protection_for_official_footprint", {})
        if b["id"] in protected and r["id"] not in release:
            entry.update(applied=False, reason="protected: aligned Atlas reconstruction (audited transform and colliders)")
            changes.append(entry)
            continue
        ov = overlap(new, {b["id"]})
        cut_old, _ = _cut(old, lines)
        cut_new, which = _cut(new, lines)
        entry["overlaps"] = ov
        entry["path_inside_m"] = {"before": round(cut_old, 2), "after": round(cut_new, 2), "paths": which}
        if ov:
            entry.update(applied=False, reason="official polygon overlaps another runtime building")
        elif cut_new > cut_old + cfg["max_new_path_cut_m"]:
            entry.update(applied=False, reason="official polygon would cover more pedestrian path than the current one")
        else:
            restamp(b, new)
            b["footprintSource"] = "university GIS (cbs.bogazici.edu.tr ykr_yapi)"
            b["footprintStatus"] = "official"
            entry.update(applied=True, reason=(release[r["id"]]["reason"] if r["id"] in release else
                                               "official GIS polygon adopted for the architectural reconstruction"
                                               if r["id"] in forced else "registry footprint_differs; official GIS polygon adopted"))
        changes.append(entry)

    # ---- missing official buildings ---------------------------------------------------------
    ext = hf.extent
    nxt = []
    for r in (reg if cfg.get("add_missing_official_buildings", True) else []):
        if r["sources"]["osm"] or not r["sources"]["gis_objectid"]:
            continue
        gid = r["sources"]["gis_objectid"]
        poly = gis[gid].simplify(bc_cfg["simplify_tolerance_m"], preserve_topology=True)
        entry = {"type": "add", "registryId": r["id"], "name": name_for(r), "gis_objectid": gid, "area_m2": round(poly.area, 1)}
        c = poly.centroid
        if not (ext[0] + 5 < c.x < ext[2] - 5 and ext[1] + 5 < c.y < ext[3] - 5):
            entry.update(applied=False, reason="outside the playable terrain extent")
            changes.append(entry)
            continue
        if poly.area < cfg["min_area_m2"]:
            entry.update(applied=False, reason=f"smaller than {cfg['min_area_m2']} m² (kiosk/booth); kept in registry only")
            changes.append(entry)
            continue
        hits = []
        for b in buildings:
            p = Polygon(b["footprint"])
            if p.intersects(poly):
                a = p.intersection(poly).area
                if a > 0.1 * min(p.area, poly.area):
                    hits.append((a, b))
        if hits:
            a, b = max(hits, key=lambda t: t[0])
            if b["id"] in claimed:
                entry.update(applied=False, reason=f"subdivision/duplicate of {b['id']} already linked to {claimed[b['id']]}",
                             overlap_m2=round(a, 1))
            else:
                claimed[b["id"]] = r["id"]
                annotate(b, r)
                entry.update(applied=True, reason=f"existing unnamed/unlinked geometry {b['id']} relabelled (overlap {a:.0f} m²)",
                             runtimeId=b["id"])
            changes.append(entry)
            continue
        cut, which = _cut(poly, lines)
        if cut > cfg["max_new_path_cut_m"]:
            entry.update(applied=False, reason="official polygon covers a pedestrian path", paths=which)
            changes.append(entry)
            continue
        btype = "yes"
        for word, t in cfg.get("type_from_official_name", {}).items():
            if not word.startswith("_") and word in (r["names"]["tr"] or "").upper():
                btype = t
                break
        if btype == "skip":
            entry.update(applied=False, reason="open-air structure (official name); kept in registry, not extruded as a building")
            changes.append(entry)
            continue
        h = bc_cfg["default_height_by_type"].get(btype, bc_cfg["default_height_m"])
        ring = list(poly.exterior.coords)
        ys = hf.sample([p[0] for p in ring], [p[1] for p in ring])
        nb = {"id": f"gis-yapi-{gid}", "osm": None, "name": name_for(r), "nameEn": r["names"]["en"], "nameTr": r["names"]["tr"],
              "nameStatus": r["names"]["status"], "registryId": r["id"], "aliases": [], "buildingType": btype,
              "footprint": _ring(poly), "holes": [], "centroid": [round(c.x, 3), round(c.y, 3)], "area_m2": round(poly.area, 1),
              "height": float(h), "minHeight": 0.0, "levels": None, "heightSource": "default", "heightStatus": "estimated",
              "heightConfidence": "low", "heightNote": f"no height in any source; default for building={btype} (type inferred from official name)",
              "roofShape": "flat", "roofShapeStatus": "estimated", "baseY": round(float(np.min(ys)), 3),
              "groundRangeM": round(float(np.max(ys) - np.min(ys)), 2), "insideCampus": bool(r["location"]["inside_osm_campus_boundary"]),
              "footprintSource": "university GIS (cbs.bogazici.edu.tr ykr_yapi)", "footprintStatus": "official", "tags": {}}
        nxt.append(nb)
        entry.update(applied=True, reason="official building absent from runtime; added from GIS", runtimeId=nb["id"], height_m=h,
                     height_status="estimated (default)")
        changes.append(entry)
    buildings = buildings + nxt

    # ---- final validation: overlaps and path cuts across all changed/added buildings -------------
    touched = {c.get("runtimeId") for c in changes if c.get("applied") and c["type"] in ("footprint", "add")}
    val = []
    for b in buildings:
        if b["id"] not in touched:
            continue
        p = Polygon(b["footprint"])
        val.append({"runtimeId": b["id"], "overlaps": overlap(p, {b["id"]}), "path_inside_m": round(_cut(p, lines)[0], 2)})
    write_json(REPORT, {"generated_at": now_iso(), "policy": cfg, "protected": sorted(protected),
                        "summary": {t: sum(1 for c in changes if c["type"] == t and c.get("applied", True))
                                    for t in ("rename", "registry_id", "footprint", "add")},
                        "rejected": [c for c in changes if c.get("applied") is False],
                        "changes": changes, "validation": val})
    log.info("Registry applied: %s", {t: sum(1 for c in changes if c["type"] == t and c.get("applied", True))
                                      for t in ("rename", "registry_id", "footprint", "add")})
    return buildings
