"""`registry` stage: South Campus building registry (read-only with respect to the playable campus).

Sources (all cached under data/raw/, refetch with --refresh where supported):
  * official university GIS  data/raw/official/ykr_yapi.geojson, ykr_poi.geojson (cbs.bogazici.edu.tr,
    the backend of harita.bogazici.edu.tr): building polygons, names, POIs with photos
  * official campus pages     config/building_names.json (English names, codes, cited statements)
  * OpenStreetMap             data/processed/scene.json (+ raw tags), Overpass cache
  * Overture Maps buildings   data/raw/overture/buildings_<release>.json
  * GEDTM30 DTM (OpenTopography) for ground elevation
  * Wikidata / Wikimedia Commons, Mapillary (cached), project video observations
  * the integrated Atlas reconstruction (reconstruction_assets.json, georef.json)

Every value carries a status:
  verified  = stated by an official university source (or matched by official code)
  reported  = present in a community dataset (OSM, Overture, Wikidata) but not confirmed officially
  estimated = derived by this pipeline (reconstruction, DTM sampling, geometry)
  unknown   = no source; left null. Nothing is filled with defaults.

Outputs: data/processed/building_registry.json / .csv, building_footprints.geojson,
building_registry_mismatches.json, building_registry_map.png, reconstruction_priority.md.
Persistent ids live in data/processed/building_ids.json and are never reassigned.
"""
from __future__ import annotations

import csv
import json
import math
import re

import numpy as np
from shapely.geometry import Point, Polygon, mapping, shape
from shapely.strtree import STRtree

from common import CAMPUS_DIR, PIPELINE_DIR, PROCESSED_DIR, RAW_DIR, RECON_DIR, log, now_iso, read_json, write_json

OFFICIAL = RAW_DIR / "official"
IDS = PROCESSED_DIR / "building_ids.json"
NAMES = PIPELINE_DIR / "config" / "building_names.json"
VIDEO_OBS = PIPELINE_DIR / "config" / "video_observations.json"
MEYDAN_POIS = ("SHUTTLE-GÜNEY MEYDAN", "GÜNEY MEYDAN BÜFE")
MEYDAN_RADIUS_M = 90.0


# --------------------------------------------------------------------------- helpers
def tr_title(s: str | None) -> str | None:
    """Title-case an upper-case Turkish GIS name with Turkish casing rules (İ->i, I->ı)."""
    if not s:
        return s
    low = s.replace("I", "ı").replace("İ", "i").lower()
    words = []
    for w in re.split(r"(\s+|-)", low):
        if w and w[0].isalpha():
            first = {"i": "İ", "ı": "I"}.get(w[0], w[0].upper())
            w = first + w[1:]
        words.append(w)
    out = "".join(words)
    for keep in ("Ii", "Iı"):
        out = out.replace(keep, keep)
    return out


def norm(s: str | None) -> str:
    if not s:
        return ""
    s = s.replace("İ", "i").replace("I", "ı").lower()
    s = s.translate(str.maketrans("çğıöşüâî", "cgiosuai"))
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def bearing_long_axis(poly: Polygon) -> float:
    """Bearing (deg clockwise from north, 0-180) of the long side of the minimum rotated rectangle.
    Local frame: x east, z south, so north = -z."""
    r = poly.minimum_rotated_rectangle
    c = np.array(r.exterior.coords)[:4]
    e = [c[1] - c[0], c[2] - c[1]]
    v = max(e, key=lambda a: np.hypot(*a))
    return round(math.degrees(math.atan2(v[0], -v[1])) % 180.0, 1)


def iou(a: Polygon, b: Polygon) -> float:
    if not a.intersects(b):
        return 0.0
    i = a.intersection(b).area
    return i / (a.area + b.area - i)


def ll_ring(frame, poly: Polygon):
    xs, zs = zip(*poly.exterior.coords)
    lon, lat = frame.xz_to_lonlat(np.array(xs), np.array(zs))
    return [[round(float(a), 7), round(float(b), 7)] for a, b in zip(lon, lat)]


def project(frame, geom_ll):
    return frame.geom_to_xz(geom_ll)


# --------------------------------------------------------------------------- loading
def load_official(frame):
    y = read_json(OFFICIAL / "ykr_yapi.geojson")
    feats = [f for f in y["features"] if (f["properties"].get("kampus_adi") or "").startswith("GÜNEY")]
    kat = [f["properties"].get("katadedi") for f in feats]
    share2 = sum(1 for k in kat if k == 2) / max(len(kat), 1)
    out = []
    for f in feats:
        g = shape(f["geometry"])
        if g.geom_type == "MultiPolygon":
            g = max(g.geoms, key=lambda p: p.area)
        out.append({"objectid": f["properties"]["objectid"], "props": f["properties"], "ll": g, "xz": project(frame, g)})
    pois = [p for p in read_json(OFFICIAL / "ykr_poi.geojson")["features"] if p["properties"].get("kampus_id") == 2]
    for p in pois:
        p["xz"] = project(frame, shape(p["geometry"]))
    return out, pois, {"katadedi_share_equal_2": round(share2, 3), "records": len(out)}


def load_overture(frame):
    files = sorted((RAW_DIR / "overture").glob("buildings_*.json"))
    if not files:
        return [], None
    o = read_json(files[-1])
    out = []
    for f in o["features"]:
        g = f["geometry"]
        g = shape(json.loads(g) if isinstance(g, str) else g)
        if g.geom_type == "MultiPolygon":
            g = max(g.geoms, key=lambda p: p.area)
        if g.geom_type != "Polygon":
            continue
        out.append({**f, "xz": project(frame, g)})
    return out, {"release": o.get("release"), "license": o.get("license")}


# --------------------------------------------------------------------------- main
def build(refresh: bool = False) -> int:
    from acquisition import dem as dem_mod, wikimedia
    from geospatial.projection import LocalFrame
    from shapely.geometry import shape as _shape  # noqa: F401
    from common import load_config

    cfg = load_config()
    scene = read_json(PROCESSED_DIR / "scene.json")
    fr = scene["frame"]
    frame = LocalFrame(fr["lat"], fr["lon"], fr["elevation"])
    boundary = Polygon(scene["boundary"]["xz"])
    names = read_json(NAMES)
    video_obs = read_json(VIDEO_OBS) if VIDEO_OBS.exists() else {"observations": []}
    campus = read_json(CAMPUS_DIR / "campus.json")
    play_b = {b["id"]: b for b in campus["buildings"]}
    play_assets = {a["id"]: a for a in campus["assets"]}
    rec_assets = read_json(PROCESSED_DIR / "reconstruction_assets.json") if (PROCESSED_DIR / "reconstruction_assets.json").exists() else {}
    rec_meta = rec_assets.get("metadata", {})

    official, pois, gis_stats = load_official(frame)
    overture, ov_info = load_overture(frame)
    # match against the original OSM geometry, not footprints already replaced by `apply`
    osm = [b for b in scene["buildings"] if b.get("osm")]
    osm_poly = [Polygon(b.get("footprintOsm") or b["footprint"]) for b in osm]
    tree = STRtree(osm_poly)

    # ---- match official GIS polygons to OSM footprints (greedy by IoU, one-to-one) --------
    pairs = []
    for oi, o in enumerate(official):
        for j in tree.query(o["xz"]):
            v = iou(o["xz"], osm_poly[j])
            if v > 0.05:
                pairs.append((v, oi, int(j)))
    pairs.sort(reverse=True)
    o2s, s2o = {}, {}
    for v, oi, j in pairs:
        if oi in o2s or j in s2o or v < 0.2:
            continue
        o2s[oi], s2o[j] = (j, v), (oi, v)

    entries = []
    for oi, o in enumerate(official):
        j, v = o2s.get(oi, (None, None))
        entries.append({"gis": o, "osm": j, "iou": v})
    for j, b in enumerate(osm):
        if j in s2o:
            continue
        if b["insideCampus"] or osm_poly[j].intersects(boundary):
            entries.append({"gis": None, "osm": j, "iou": None})

    # ---- persistent ids -------------------------------------------------------------------
    idmap = read_json(IDS) if IDS.exists() else {"_doc": "Persistent registry ids. Keys are source ids; never reassign.",
                                                 "next": 1, "keys": {}}
    for e in entries:
        keys = []
        if e["gis"]:
            keys.append(f"gis:{e['gis']['objectid']}")
        if e["osm"] is not None:
            keys.append(f"osm:{osm[e['osm']]['osm']}")
        bid = next((idmap["keys"][k] for k in keys if k in idmap["keys"]), None)
        if bid is None:
            bid = f"BSC-{idmap['next']:03d}"
            idmap["next"] += 1
        for k in keys:
            idmap["keys"][k] = bid
        e["id"] = bid
    write_json(IDS, idmap)

    # ---- elevation, wikidata, commons, mapillary ----------------------------------------
    bb = scene["bbox_wgs84"]
    dem, _ = dem_mod.load_dem((bb["south"], bb["west"], bb["north"], bb["east"]), cfg)
    qids = [osm[e["osm"]]["tags"].get("wikidata") for e in entries if e["osm"] is not None]
    try:
        wd = wikimedia.wikidata([q for q in qids if q], refresh)
    except Exception as ex:  # noqa: BLE001
        log.warning("Wikidata unavailable: %s", ex)
        wd = {}
    try:
        c = boundary.centroid
        clon, clat = frame.xz_to_lonlat(c.x, c.y)
        commons = wikimedia.commons_geosearch(float(clat), float(clon), 800, refresh)
    except Exception as ex:  # noqa: BLE001
        log.warning("Commons unavailable: %s", ex)
        commons = []
    for f in commons:
        x, z = frame.lonlat_to_xz(f["lon"], f["lat"])
        f["xz"] = Point(float(x), float(z))
    mp = read_json(RAW_DIR / "mapillary" / "selected.json")["images"] if (RAW_DIR / "mapillary" / "selected.json").exists() else {}
    mp = list(mp.values()) if isinstance(mp, dict) else mp

    # Güney Meydan centre from official POIs
    mey = [p["xz"] for p in pois if p["properties"].get("adi") in MEYDAN_POIS]
    meydan = Point(np.mean([p.x for p in mey]), np.mean([p.y for p in mey])) if mey else None

    # overture index
    ov_poly = [o["xz"] for o in overture]
    ov_tree = STRtree(ov_poly) if ov_poly else None
    paths = scene["paths"]
    path_geoms = []
    from shapely.geometry import LineString
    for p in paths:
        pts = [(q[0], q[2]) for q in p["points"]] if p.get("points") and len(p["points"][0]) == 3 else p.get("points")
        try:
            path_geoms.append(LineString(pts))
        except Exception:  # noqa: BLE001
            path_geoms.append(None)
    ptree = STRtree([g for g in path_geoms if g is not None])
    pidx = [i for i, g in enumerate(path_geoms) if g is not None]

    # Commons: a file whose title names a registry building is assigned only to that building;
    # other geotagged files count as candidates only when the title looks like a campus/architecture shot.
    keysets = {}
    for e in entries:
        g_, j_ = e["gis"], e["osm"]
        nm_ = names["buildings"].get(str(g_["objectid"])) if g_ else None
        ks = [nm_.get("name_en"), nm_.get("name_tr")] if nm_ else []   # aliases are too generic for title matching
        if g_:
            ks.append(g_["props"].get("yapi_adi"))
        if j_ is not None:
            ks += [osm[j_]["tags"].get("name"), osm[j_]["tags"].get("name:en")]
        keysets[e["id"]] = {norm(k) for k in ks if k and len(norm(k)) >= 8}
    kw = ("bogazici", "boğaziçi", "university", "universite", "üniversite", "hall", "building", "bina", "campus", "kampus", "kampüs")
    for f in commons:
        tn = norm(f["title"])
        hits = {bid for bid, ks in keysets.items() if any(k in tn for k in ks)}
        if hits:   # keep only the most specific (longest) match
            best = max(len(k) for bid in hits for k in keysets[bid] if k in tn)
            hits = {bid for bid in hits if any(len(k) == best and k in tn for k in keysets[bid])}
        f["_names"] = hits
        f["_campus_kw"] = any(k in f["title"].lower() for k in kw)

    recon_by_osm = {}
    for aid, m in rec_meta.items():
        for bid in m.get("buildings", {}):
            recon_by_osm[bid] = (aid, m)
    reg_out, feats_geo = [], []

    for e in entries:
        g, j = e["gis"], e["osm"]
        sb = osm[j] if j is not None else None
        tags = sb["tags"] if sb else {}
        gp = g["props"] if g else {}
        nm = names["buildings"].get(str(g["objectid"])) if g else None
        poly = g["xz"] if g else osm_poly[j]
        fp_source = "university GIS (cbs.bogazici.edu.tr ykr_yapi)" if g else "OpenStreetMap"
        cen = poly.centroid
        lon, lat = frame.xz_to_lonlat(cen.x, cen.y)
        # names ------------------------------------------------------------------------
        name_tr = nm["name_tr"] if nm else (gp.get("yapi_adi") if g else None)
        name_en = nm.get("name_en") if nm else None
        name_status = ("verified" if nm else "verified_gis_tr_only") if g else ("reported_osm" if tags.get("name") else "unknown")
        alt = []
        if nm:
            alt += nm.get("aliases", [])
        if g and nm:
            alt.append(gp.get("yapi_adi"))
        for k in ("name", "name:en", "name:tr", "alt_name", "old_name", "official_name", "short_name"):
            if tags.get(k):
                alt.append(f"{tags[k]} (OSM {k})")
        if not g and tags.get("name"):
            name_tr = tags.get("name:tr") or tags.get("name")
            name_en = tags.get("name:en")
        alt = list(dict.fromkeys(a for a in alt if a and a not in (name_tr, name_en)))
        name_conflict = None
        if g and tags.get("name"):
            cand = [name_tr, name_en, gp.get("yapi_adi")] + (nm.get("aliases", []) if nm else [])
            on = norm(tags["name"])
            if not any(c and (norm(c) in on or on in norm(c)) for c in cand):
                name_conflict = {"osm_name": tags["name"], "official": name_en or name_tr}
        # geometry ------------------------------------------------------------------------
        geo_cmp = None
        if g and j is not None:
            d = g["xz"].centroid.distance(osm_poly[j].centroid)
            geo_cmp = {"osm_id": sb["osm"], "iou": round(e["iou"], 3), "centroid_offset_m": round(d, 2),
                       "area_gis_m2": round(g["xz"].area, 1), "area_osm_m2": round(osm_poly[j].area, 1),
                       "orientation_gis_deg": bearing_long_axis(g["xz"]), "orientation_osm_deg": bearing_long_axis(osm_poly[j])}
        ring = np.array(poly.exterior.coords)
        rlon, rlat = frame.xz_to_lonlat(ring[:, 0], ring[:, 1])
        el = dem.sample(np.append(rlat, lat), np.append(rlon, lon))
        elev = {"min_m": round(float(el.min()), 1), "mean_m": round(float(el.mean()), 1), "max_m": round(float(el.max()), 1),
                "status": "estimated", "source": f"{dem.info.get('name', 'DTM')} sampled at footprint vertices and centroid",
                "datum": dem.info.get("vertical_datum", "EGM2008"), "note": "30 m bare-earth model; local slopes and terraces are smoothed"}
        # heights / floors ---------------------------------------------------------------
        height = {"value_m": None, "status": "unknown", "source": None}
        floors = {"value": None, "status": "unknown", "source": None}
        candidates = []
        if nm and nm.get("floors"):
            floors = {"value": nm["floors"][0], "status": "verified", "source": names["sources"][nm["floors"][1]], "quote": nm["floors"][2]}
        if tags.get("height"):
            candidates.append(("height", tags["height"], "reported", "OSM height tag"))
        if tags.get("building:levels"):
            candidates.append(("floors", tags["building:levels"], "reported", "OSM building:levels"))
        ov_match = None
        if ov_tree is not None:
            best = max(((iou(poly, ov_poly[k]), k) for k in ov_tree.query(poly)), default=(0, None))
            if best[1] is not None and best[0] > 0.3:
                o = overture[best[1]]
                ov_match = {"id": o["id"], "iou": round(best[0], 3), "sources": [s.get("dataset") for s in o.get("sources") or []]}
                if o.get("height"):
                    candidates.append(("height", o["height"], "reported", "Overture height"))
                if o.get("num_floors"):
                    candidates.append(("floors", o["num_floors"], "reported", "Overture num_floors"))
        wdf = None
        if tags.get("wikidata") and tags["wikidata"] in wd:
            wdf = wikimedia.wikidata_facts(wd[tags["wikidata"]])
            if wdf.get("height"):
                candidates.append(("height", wdf["height"][0], "reported", f"Wikidata {tags['wikidata']} P2048"))
            if wdf.get("floors_above_ground"):
                candidates.append(("floors", wdf["floors_above_ground"][0], "reported", f"Wikidata {tags['wikidata']} P1101"))
        rec = recon_by_osm.get(sb["id"]) if sb else None
        if rec:
            mh = rec[1].get("measuredHeights", {}).get(sb["id"], {})
            if mh:
                height = {"value_m": mh.get("top_p99_m"), "eave_m": mh.get("eave_p90_m"), "status": "estimated",
                          "source": f"Atlas reconstruction {rec[0]} aligned to footprints (passage-width scale)",
                          "confidence": "medium", "note": "provisional until verified in game"}
        for kind, val, st, src in candidates:
            try:
                fv = float(str(val).split()[0].replace(",", "."))
            except ValueError:
                continue
            if kind == "height" and height["status"] == "unknown":
                height = {"value_m": round(fv, 1), "status": st, "source": src}
            if kind == "floors" and floors["status"] == "unknown":
                floors = {"value": fv, "status": st, "source": src}
        if g:
            floors["gis_katadedi"] = gp.get("katadedi")
            floors["gis_katadedi_note"] = (f"GIS floor count is 2 for {gis_stats['katadedi_share_equal_2']*100:.0f} % of South Campus "
                                           "records (Perkins Hall is officially four storeys), so it is treated as a placeholder")
        roof = {"shape": tags.get("roof:shape"), "status": "reported" if tags.get("roof:shape") else "unknown",
                "source": "OSM roof:shape" if tags.get("roof:shape") else None}
        arch = {"facts": [{"text": t, "source": names["sources"][s]} for t, s in (nm.get("facts", []) if nm else [])]}
        if nm and nm.get("built"):
            arch["built"] = {"year": nm["built"][0], "status": "verified", "source": names["sources"][nm["built"][1]]}
        for k in ("start_date", "historic", "heritage", "architect", "building:architecture", "building:material"):
            if tags.get(k):
                arch.setdefault("osm", {})[k] = tags[k]
        if wdf:
            arch["wikidata"] = {"id": tags["wikidata"], **{k: v for k, v in wdf.items() if k not in ("labels", "aliases")}}
        if nm and nm.get("warning"):
            arch["warning"] = nm["warning"]
        # paths --------------------------------------------------------------------------
        near = []
        for k in ptree.query(poly.buffer(12)):
            i = pidx[int(k)]
            p = paths[i]
            dd = path_geoms[i].distance(poly)
            if dd <= 12:
                near.append({"id": p["id"], "kind": p.get("highway") or p.get("type"), "name": p.get("name"),
                             "distance_m": round(dd, 1), "steps": p.get("highway") == "steps"})
        near.sort(key=lambda a: a["distance_m"])
        # photos -------------------------------------------------------------------------
        photos = []
        keyn = [norm(x) for x in (name_en, name_tr, gp.get("yapi_adi"), tags.get("name")) if x]
        keyn += [norm(a) for a in (nm.get("aliases", []) if nm else [])]
        for p in pois:
            pp = p["properties"]
            if p["xz"].distance(poly) <= 15 or (norm(pp.get("adi")) and norm(pp.get("adi")) in keyn):
                for u in {*(pp.get("resimler") or "").split(","), pp.get("fotogaleri") or ""} - {""}:
                    photos.append({"url": u.strip(), "source": "official campus guide POI", "poi": pp.get("adi"),
                                   "match": "location" if p["xz"].distance(poly) <= 15 else "name"})
        for f in commons:
            named = f.get("_names")
            dd = f["xz"].distance(poly)
            if named:
                if e["id"] in named:
                    photos.append({"url": "https://commons.wikimedia.org/wiki/" + f["title"].replace(" ", "_"),
                                   "source": "Wikimedia Commons", "match": "title", "distance_m": round(dd, 1)})
            elif dd <= 20 and f.get("_campus_kw"):
                photos.append({"url": "https://commons.wikimedia.org/wiki/" + f["title"].replace(" ", "_"),
                               "source": "Wikimedia Commons", "match": f"geotag within {dd:.0f} m (candidate; subject unverified)",
                               "distance_m": round(dd, 1)})
        for im in mp:
            try:
                ix, iz = frame.lonlat_to_xz(im["lon"], im["lat"])
            except KeyError:
                continue
            ip = Point(float(ix), float(iz))
            dd = ip.distance(poly)
            ang = im.get("compass_angle")
            if dd <= 80 and ang is not None:
                bc = math.degrees(math.atan2(cen.x - ip.x, -(cen.y - ip.y))) % 360
                if abs((bc - ang + 180) % 360 - 180) <= 35:
                    photos.append({"url": f"https://www.mapillary.com/app/?pKey={im['id']}", "source": "Mapillary (CC-BY-SA)",
                                   "match": f"camera {dd:.0f} m away facing the building", "distance_m": round(dd, 1)})
        if rec:
            photos.append({"url": "frontend/public/campus/review/frames/", "source": "project video frames TMsyf4WBJ9Q 451-481 s",
                           "match": "identified by Erdem"})
        # video observations ----------------------------------------------------------------
        vids = []
        for ob in video_obs.get("observations", []):
            if (g and ob.get("gis_objectid") == g["objectid"]) or (sb and ob.get("osm_id") == sb["id"]):
                vids.append({k: v for k, v in ob.items() if k not in ("gis_objectid", "osm_id")})
        # 3D asset / reconstruction status ------------------------------------------------------
        asset, status = None, "not_in_playable_campus"
        if sb:
            pb = play_b.get(sb["id"])
            if rec:
                a = play_assets.get(rec[0], {})
                asset = {"id": rec[0], "url": a.get("url"), "collider": a.get("colliderUrl"), "kind": "Atlas photogrammetric mesh"}
                status = "reconstructed_atlas_estimated"
            elif f"bldg-{sb['id']}" in play_assets:
                asset = {"id": f"bldg-{sb['id']}", "url": play_assets[f"bldg-{sb['id']}"]["url"], "kind": "procedural extrusion"}
                status = "procedural_placeholder"
            elif pb:
                status = "in_campus_json_no_asset"
        mey_d = round(meydan.distance(poly), 1) if meydan else None
        conf = "high" if (g and nm and nm["match"] in ("exact", "code")) else "medium" if g else "low"
        rec_entry = {
            "id": e["id"],
            "names": {"en": name_en, "tr": name_tr, "status": name_status, "alternative": alt,
                      "official_code": nm.get("code") if nm else None, "osm_name_conflict": name_conflict},
            "identity_confidence": conf,
            "sources": {"gis_objectid": g["objectid"] if g else None, "osm": sb["osm"] if sb else None,
                        "overture": ov_match, "wikidata": tags.get("wikidata"),
                        "gis_parcel": gp.get("adaparsel"), "gis_area_record_m2": gp.get("tasinmaz_yuzolcumu_m2"),
                        "matterport_tour_available": bool(gp.get("matterport_url"))},
            "location": {"lat": round(float(lat), 7), "lon": round(float(lon), 7), "local_xz": [round(cen.x, 2), round(cen.y, 2)],
                         "inside_osm_campus_boundary": bool(boundary.contains(cen)),
                         "near_guney_meydan": mey_d is not None and mey_d <= MEYDAN_RADIUS_M, "distance_to_guney_meydan_m": mey_d},
            "footprint": {"source": fp_source, "area_m2": round(poly.area, 1), "orientation_deg": bearing_long_axis(poly),
                          "orientation_note": "bearing of the long axis, degrees clockwise from north (0-180)",
                          "status": "verified" if g else "reported", "gis_vs_osm": geo_cmp},
            "ground_elevation": elev,
            "height": height, "floors": floors, "roof": roof,
            "architecture": arch,
            "nearby_paths": near[:8],
            "photos": photos[:25], "photo_count": len(photos),
            "videos": vids,
            "asset_3d": asset, "reconstruction_status": status,
            "playable": {"building_id": sb["id"] if sb else None,
                         "height_m": play_b.get(sb["id"], {}).get("height") if sb else None,
                         "height_status": sb.get("heightStatus") if sb else None,
                         "height_source": sb.get("heightSource") if sb else None,
                         "render": play_b.get(sb["id"], {}).get("render") if sb else None},
        }
        reg_out.append(rec_entry)
        feats_geo.append({"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ll_ring(frame, poly)]},
                          "properties": {"id": e["id"], "name_en": name_en, "name_tr": name_tr, "role": "registry",
                                         "footprint_source": fp_source, "status": rec_entry["footprint"]["status"],
                                         "reconstruction_status": status, "identity_confidence": conf}})
        if g and j is not None:
            feats_geo.append({"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ll_ring(frame, osm_poly[j])]},
                              "properties": {"id": e["id"], "role": "osm_playable", "osm": sb["osm"], "iou_with_gis": round(e["iou"], 3)}})

    reg_out.sort(key=lambda r: r["id"])
    meta = {"generated_at": now_iso(), "region": "Boğaziçi University South Campus (Güney Kampüs)",
            "frame": {k: scene["frame"][k] for k in ("lat", "lon", "elevation", "proj")},
            "status_legend": {"verified": "official university source", "reported": "community dataset, not confirmed",
                              "estimated": "derived by this pipeline", "unknown": "no source; left empty"},
            "counts": {"buildings": len(reg_out), "with_gis_polygon": sum(1 for r in reg_out if r["sources"]["gis_objectid"]),
                       "with_osm_polygon": sum(1 for r in reg_out if r["sources"]["osm"]),
                       "official_english_name": sum(1 for r in reg_out if r["names"]["en"] and r["names"]["status"] == "verified"),
                       "height_known": sum(1 for r in reg_out if r["height"]["value_m"] is not None),
                       "floors_known": sum(1 for r in reg_out if r["floors"]["value"] is not None)},
            "gis_stats": gis_stats, "overture": ov_info,
            "guney_meydan": {"local_xz": [round(meydan.x, 1), round(meydan.y, 1)] if meydan else None,
                             "source": f"official POIs {list(MEYDAN_POIS)}", "radius_m": MEYDAN_RADIUS_M},
            "mentioned_without_gis_polygon": names.get("mentioned_without_gis_polygon", []),
            "sources": {**names["sources"], "osm": "© OpenStreetMap contributors (ODbL)", "overture": "Overture Maps Foundation",
                        "dtm": scene["sources"].get("dem_dataset", {}).get("name"), "commons": "Wikimedia Commons (per-file licences)",
                        "mapillary": "Mapillary (CC-BY-SA)"}}
    _link_runtime(reg_out, scene, play_b, play_assets)
    write_json(PROCESSED_DIR / "building_registry.json", {"meta": meta, "buildings": reg_out})
    write_json(PROCESSED_DIR / "building_footprints.geojson", {"type": "FeatureCollection", "name": "south_campus_buildings",
                                                               "features": feats_geo})
    _csv(reg_out)
    mism = _mismatches(reg_out, osm, official, o2s, s2o, boundary)
    _annotate_playable_state(mism)
    write_json(PROCESSED_DIR / "building_registry_mismatches.json", {"generated_at": now_iso(), "mismatches": mism})
    from registry.report import draw_map, priority_report
    draw_map(reg_out, scene, official, osm_poly, o2s, meydan)
    priority_report(reg_out, meta, mism, video_obs)
    log.info("Registry: %s; %d mismatches", meta["counts"], len(mism))
    return 0


def _link_runtime(reg_out, scene, play_b, play_assets):
    """Link registry entries to runtime buildings through the registryId written by registry/apply.py
    (covers buildings added from the GIS, which have no OSM source)."""
    by_reg = {b["registryId"]: b for b in scene["buildings"] if b.get("registryId")}
    for r in reg_out:
        sb = by_reg.get(r["id"])
        if not sb:
            continue
        pl = r["playable"]
        pl.update(building_id=sb["id"], height_m=play_b.get(sb["id"], {}).get("height"), height_status=sb.get("heightStatus"),
                  height_source=sb.get("heightSource"), render=play_b.get(sb["id"], {}).get("render"),
                  name=sb.get("name"), footprint_source=sb.get("footprintSource") or "OpenStreetMap")
        if r["reconstruction_status"] == "not_in_playable_campus" and f"bldg-{sb['id']}" in play_assets:
            r["asset_3d"] = {"id": f"bldg-{sb['id']}", "url": play_assets[f"bldg-{sb['id']}"]["url"], "kind": "procedural extrusion"}
            r["reconstruction_status"] = "procedural_placeholder"


def _annotate_playable_state(mism):
    """Mismatch types describe source disagreements (OSM vs official) and stay stable, because registry/apply.py
    reads them. Whether the playable campus has been corrected is recorded separately as `playable_state`."""
    rep_p = PROCESSED_DIR / "registry_integration_report.json"
    if not rep_p.exists():
        return
    ch = read_json(rep_p)["changes"]
    by = {}
    for c in ch:
        by.setdefault((c.get("registryId"), c["type"]), c)
    kind = {"footprint_differs": "footprint", "missing_from_playable": "add", "name_conflict": "rename"}
    for m in mism:
        k = kind.get(m["type"])
        if not k:
            m["playable_state"] = "open"
            continue
        c = by.get((m["id"], k))
        if c is None:
            m["playable_state"] = "open"
        elif c.get("applied", True):
            m["playable_state"] = "resolved"
            m["resolution"] = c["reason"]
        else:
            m["playable_state"] = "kept"
            m["resolution"] = c["reason"]


def _csv(reg):
    cols = ["id", "name_en", "name_tr", "official_code", "name_status", "identity_confidence", "lat", "lon",
            "footprint_source", "area_m2", "orientation_deg", "ground_elev_mean_m", "height_m", "height_status",
            "floors", "floors_status", "roof_shape", "gis_objectid", "osm", "gis_osm_iou", "gis_osm_offset_m",
            "near_guney_meydan", "photo_count", "video_refs", "reconstruction_status", "asset_url"]
    with open(PROCESSED_DIR / "building_registry.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in reg:
            c = r["footprint"]["gis_vs_osm"] or {}
            w.writerow([r["id"], r["names"]["en"], r["names"]["tr"], r["names"]["official_code"], r["names"]["status"],
                        r["identity_confidence"], r["location"]["lat"], r["location"]["lon"], r["footprint"]["source"],
                        r["footprint"]["area_m2"], r["footprint"]["orientation_deg"], r["ground_elevation"]["mean_m"],
                        r["height"]["value_m"], r["height"]["status"], r["floors"]["value"], r["floors"]["status"],
                        r["roof"]["shape"], r["sources"]["gis_objectid"], r["sources"]["osm"], c.get("iou"),
                        c.get("centroid_offset_m"), r["location"]["near_guney_meydan"], r["photo_count"],
                        "; ".join(f"{v['video']} {v['t_start_s']}-{v['t_end_s']}s" for v in r["videos"]),
                        r["reconstruction_status"], (r["asset_3d"] or {}).get("url")])


def _mismatches(reg, osm, official, o2s, s2o, boundary):
    out = []
    for r in reg:
        c = r["footprint"]["gis_vs_osm"]
        nm = r["names"]["en"] or r["names"]["tr"]
        if c and (c["iou"] < 0.6 or c["centroid_offset_m"] > 3.0):
            dori = abs((c["orientation_gis_deg"] - c["orientation_osm_deg"] + 90) % 180 - 90)
            out.append({"id": r["id"], "name": nm, "type": "footprint_differs",
                        "detail": f"playable (OSM) footprint vs university GIS: IoU {c['iou']}, centroid offset "
                                  f"{c['centroid_offset_m']} m, area {c['area_osm_m2']} vs {c['area_gis_m2']} m², orientation diff {dori:.0f}°"})
        if r["names"]["osm_name_conflict"]:
            out.append({"id": r["id"], "name": nm, "type": "name_conflict",
                        "detail": f"OSM/playable name '{r['names']['osm_name_conflict']['osm_name']}' vs official '{r['names']['osm_name_conflict']['official']}'"})
        if r["sources"]["gis_objectid"] and not r["sources"]["osm"]:
            out.append({"id": r["id"], "name": nm, "type": "missing_from_playable",
                        "detail": "official GIS building with no matching OSM footprint, so it is absent from the playable campus"
                                  + ("" if r["location"]["inside_osm_campus_boundary"] else " (outside the OSM campus boundary)")})
        if r["sources"]["osm"] and not r["sources"]["gis_objectid"] and r["location"]["inside_osm_campus_boundary"]:
            out.append({"id": r["id"], "name": nm, "type": "not_in_official_gis",
                        "detail": "OSM building inside the campus boundary with no official GIS polygon (outbuilding, demolished, or not university-owned)"})
        pl = r["playable"]
        if pl["building_id"] and pl["height_source"] not in (None, "override", "osm", "osm:height") and r["floors"]["status"] == "verified":
            out.append({"id": r["id"], "name": nm, "type": "height_default_vs_documented_floors",
                        "detail": f"playable height {pl['height_m']} m is a {pl['height_source']} value; officially {r['floors']['value']} floors"})
        elif pl["building_id"] and pl["height_status"] == "estimated" and pl["height_source"] not in ("override",):
            out.append({"id": r["id"], "name": nm, "type": "height_is_default",
                        "detail": f"playable height {pl['height_m']} m comes from '{pl['height_source']}' (no measured height)"})
    return out
