"""`export` stage: write frontend/public/campus/campus.json + metadata.json + ATTRIBUTION.txt.

campus.json follows the shared runtime contract exactly (no extra keys), so it validates
even against a strict schema. Everything else (provenance, confidence, estimates,
licensing) goes to metadata.json keyed by the same ids.
"""
from __future__ import annotations

from common import CAMPUS_DIR, PROCESSED_DIR, log, now_iso, read_json, write_json
from acquisition.dem import COPERNICUS_ATTRIBUTION
from geospatial.scene import load_scene

GENERATOR = "BOUNverse geopipeline 0.1"
OSM_ATTRIBUTION = "© OpenStreetMap contributors (ODbL 1.0) https://www.openstreetmap.org/copyright"


def _r(v, n=3):
    return round(float(v), n)


def build_campus(scene, gen, cfg) -> dict:
    """Follows contracts/INTEGRATION.md: building GLBs are local models placed through
    `assets`; their footprint entries keep `render: false` so the engine draws them only
    on the minimap (no duplicate procedural building)."""
    assets = []
    as_assets = cfg["output"]["building_mode"] == "assets"
    buildings = []
    for b in scene["buildings"]:
        entry = {"id": b["id"], "name": b["name"], "footprint": b["footprint"],
                 "height": _r(b["height"], 2)}
        if b.get("registryId"):   # permanent South Campus registry id (optional field; contract allows it)
            entry["registryId"] = b["registryId"]
        g = gen["buildings"].get(b["id"]) if as_assets else None
        if g:
            entry["render"] = False
            assets.append({"id": f"bldg-{b['id']}", "type": "building", "url": g["url"],
                           "position": [_r(b["centroid"][0]), _r(b["baseY"]), _r(b["centroid"][1])],
                           "rotation": [0, 0, 0], "scale": [1, 1, 1]})
        buildings.append(entry)
    for pid, st in gen.get("stairs", {}).items():
        assets.append({"id": f"stairs-{pid}", "type": "stairs", "url": st["url"],
                       "position": st["position"], "rotation": [0, 0, 0], "scale": [1, 1, 1]})
    return {
        "schemaVersion": 1,
        "origin": {"lat": scene["frame"]["lat"], "lon": scene["frame"]["lon"],
                   "elevation": scene["frame"]["elevation"]},
        "spawn": {k: scene["spawn"][k] for k in ("x", "y", "z")},
        "terrain": {"modelUrl": gen["terrain"]["terrain"]},
        "buildings": buildings,
        "paths": [{"id": p["id"], "type": p["type"], "points": p["points"], "width": p["width"]}
                  for p in scene["paths"]],
        "vegetation": [{"id": v["id"], "position": v["position"], "type": v["type"]}
                       for v in scene["vegetation"]],
        "landmarks": [{"id": l["id"], "name": l["name"], "position": l["position"]}
                      for l in scene["landmarks"]],
        "assets": assets,
    }


def build_metadata(scene, gen, extra_sources=None) -> dict:
    raw_osm = scene["sources"]
    from acquisition.dem import COPERNICUS_INFO
    dem_info = raw_osm.get("dem_dataset") or COPERNICUS_INFO
    bmeta = {}
    for b in scene["buildings"]:
        g = gen["buildings"].get(b["id"], {})
        bmeta[b["id"]] = {
            "osm": b["osm"], "name": b["name"], "nameEn": b.get("nameEn"), "nameTr": b.get("nameTr"),
            "registryId": b.get("registryId"), "nameStatus": b.get("nameStatus"), "aliases": b.get("aliases", []),
            "buildingType": b["buildingType"], "insideCampus": b["insideCampus"],
            "footprint": ({"status": "official", "source": b["footprintSource"],
                           "note": "university GIS polygon (no published licence; see config/registry_integration.json)"}
                          if b.get("footprintSource") else
                          {"status": "reported", "source": "OpenStreetMap",
                           "note": "OSM footprint, simplified to 0.15 m tolerance"}),
            "height": {"value": b["height"], "status": b["heightStatus"],
                       "source": b["heightSource"], "confidence": b["heightConfidence"],
                       "note": b["heightNote"]},
            "roof": g.get("roof", {"shape": b["roofShape"], "status": b["roofShapeStatus"]}),
            "baseElevation": {"y": b["baseY"], "status": "estimated",
                              "method": "min of DSM-derived terrain under footprint"},
            "groundRangeM": b["groundRangeM"],
            "facade": {"status": "procedural", "method": "uniform PBR colour, no texture"},
            "reconstructionMethod": "procedural_extrusion",
            "license": ("footprint: Boğaziçi University GIS (terms not published); other data ODbL-1.0"
                        if b.get("footprintSource") else "ODbL-1.0 (derived from OpenStreetMap)"),
            "tags": b["tags"],
        }
    est_veg = sum(1 for v in scene["vegetation"] if v["status"] == "estimated")
    return {
        "generator": GENERATOR,
        "generatedAt": now_iso(),
        "contract": {"schemaVersion": 1, "file": "campus.json"},
        "region": {"id": scene["region"]["id"], "name": scene["region"]["name"],
                   "boundary": scene["boundary"]},
        "coordinateSystem": {
            "origin": {k: scene["frame"][k] for k in ("lat", "lon", "elevation")},
            "axes": {"x": "east (m)", "y": "elevation relative to origin (m)", "z": "south (m)"},
            "horizontalProjection": scene["frame"]["proj"],
            "verticalDatum": f"geoid heights as provided by {dem_info['name']}",
            "terrainExtentXZ": scene["terrain_extent_xz"],
        },
        "spawn": scene["spawn"],
        "attribution": [OSM_ATTRIBUTION, dem_info["attribution"]],
        "attributionDisplayRequired": "Display '© OpenStreetMap contributors' with a link to "
                                      "https://www.openstreetmap.org/copyright in the app UI.",
        "sources": [
            {"id": "osm", "name": "OpenStreetMap via Overpass API", "license": "ODbL-1.0",
             "attribution": OSM_ATTRIBUTION, "rawFile": f"data/raw/osm/{raw_osm.get('osm_features')}",
             "osmBaseTimestamp": raw_osm.get("osm_base_timestamp"),
             "used_for": ["boundary", "building footprints", "names", "heights where tagged",
                          "roads", "paths", "stairs", "land cover", "trees", "landmarks",
                          "coastline"]},
            {"id": dem_info["id"], "name": dem_info["name"],
             "license": dem_info["license"],
             "attribution": dem_info["attribution"],
             "rawFile": [f"data/raw/dem/{n}" for n in raw_osm.get("dem", [])],
             "used_for": ["terrain", "building base elevation", "path elevation"],
             **({"check": dem_info["check"]} if "check" in dem_info else {}),
             "caveats": ["30 m resolution, resampled to 8 m grid with Gaussian smoothing",
                         *(["surface model: includes canopy and roofs, so wooded slopes read "
                            "several metres high"] if dem_info.get("kind") == "dsm" else
                           ["bare-earth model: canopy and buildings removed by the producer's model"]),
                         "small stairs/terraces are not resolved"]},
            *(extra_sources or []),
        ],
        "assets": {
            "terrain": {"url": gen["terrain"]["terrain"], "status": "measured",
                        "nodes": {"terrain": "DEM heightfield", "sea": "plane at 0 m EGM2008 over DEM sea cells"},
                        "method": "DEM heightfield mesh", "confidence": "medium-low (30 m DSM)",
                        "texture": gen["terrain"]["texture"],
                        "textureMethod": "rasterised OSM land cover (procedural colours, not imagery)",
                        "license": f"ODbL-1.0 + {dem_info['license']}"},
            **{f"stairs-{pid}": {"url": st["url"], "status": "estimated",
                                 "method": "stepped boxes along OSM steps centerline",
                                 "steps": st["steps"], "stepCountSource": st["stepCountSource"],
                                 "riseM": st["rise_m"], "lengthM": st["length_m"],
                                 "note": "rise taken from 30 m DSM; real flights may differ"}
               for pid, st in gen.get("stairs", {}).items()},
            **{f"bldg-{bid}": {"url": g["url"], "buildingId": bid, "status": "procedural",
                               "method": "footprint extrusion + rule-based roof",
                               "localOrigin": "footprint centroid at baseY",
                               "foundationDepthM": "see config buildings.foundation_depth_m"}
               for bid, g in gen["buildings"].items()},
        },
        "buildings": bmeta,
        "paths": {p["id"]: {"osm": p["osm"], "highway": p["highway"], "name": p["name"],
                            "width": {"value": p["width"], "status": p["widthStatus"],
                                      "source": p["widthSource"]},
                            "surface": p["surface"], "insideCampus": p["insideCampus"],
                            "elevation": "draped on DSM-derived terrain (estimated)"}
                  for p in scene["paths"]},
        "vegetation": {
            "measuredCount": len(scene["vegetation"]) - est_veg,
            "estimatedCount": est_veg,
            "note": "Procedural trees are scattered inside OSM forest/wood/scrub polygons "
                    "(spacing and positions estimated; species unknown). OSM natural=tree "
                    "nodes are measured positions.",
            "items": {v["id"]: {k: v[k] for k in v if k not in ("id", "position", "type")}
                      for v in scene["vegetation"]},
        },
        "landmarks": {l["id"]: {"kind": l["kind"], "osm": l["osm"], "status": "measured",
                                "positionMethod": "representative point of OSM geometry"}
                      for l in scene["landmarks"]},
        "coastlineXZ": scene["coastline"],
    }


def merge_topography(campus: dict, extra: dict, meta: dict) -> None:
    """Publish pedestrian infrastructure in campus.json root (contracts/PEDESTRIAN_INFRASTRUCTURE.md).

    Once campus.json carries root areas/connections/structures the frontend stops loading its own adapter
    (frontend/public/infrastructure/topography.json), so the adapter's content is copied in unchanged, read-only,
    and only after its binding matches this export's terrain. Our additions are appended after it."""
    import hashlib
    adapter_path = CAMPUS_DIR.parent / "infrastructure" / "topography.json"
    adapter = read_json(adapter_path) if adapter_path.exists() else {}
    binding = adapter.get("binding", {})
    terrain = CAMPUS_DIR / campus["terrain"]["modelUrl"]
    sha = hashlib.sha256(terrain.read_bytes()).hexdigest() if terrain.exists() else None
    ok = bool(adapter) and binding.get("terrainSha256") == sha and binding.get("origin", {}).get("lat") == campus["origin"]["lat"]
    if adapter and not ok:
        # after an evidence-based terrain correction (config/terrain_corrections.json) the pipeline reruns Codex's
        # frontend/scripts/import-topography.py unchanged on a staging copy (atlas_refined/terrain_fix.py); that
        # copy is used only if its binding matches this terrain. The live adapter file is never modified here.
        regen_path = PROCESSED_DIR / "topography_adapter_regenerated.json"
        regen = read_json(regen_path) if regen_path.exists() else {}
        rb = regen.get("binding", {})
        if regen and rb.get("terrainSha256") == sha and rb.get("origin", {}).get("lat") == campus["origin"]["lat"]:
            log.info("Using the regenerated infrastructure adapter (binding matches the corrected terrain)")
            adapter, binding, adapter_path, ok = regen, rb, regen_path, True
        else:
            log.warning("Infrastructure adapter binding does not match this terrain; its content is not copied")
    for key in ("areas", "connections", "structures"):
        campus[key] = (list(adapter.get(key, [])) if ok else []) + list(extra.get(key, []))
    if ok:
        if adapter.get("playableBoundary"):
            campus["playableBoundary"] = adapter["playableBoundary"]
        campus["topographyBinding"] = binding
        if adapter.get("deferred"):
            campus["topographyDeferred"] = adapter["deferred"]
    meta["topography"] = {"adapter": (adapter_path.relative_to(CAMPUS_DIR.parent.parent.parent).as_posix() if ok else None),
                          "adapterSha256": hashlib.sha256(adapter_path.read_bytes()).hexdigest() if ok else None,
                          "added": {k: [x["id"] for x in extra.get(k, [])] for k in ("areas", "connections", "structures")}}


def export(cfg: dict) -> dict:
    scene, _ = load_scene()
    gen = read_json(PROCESSED_DIR / "generation_report.json")
    extra = []
    vid = PROCESSED_DIR / "video" / "summary.json"
    if vid.exists() and read_json(vid).get("processed"):
        extra.append({"id": "videos", "name": "User-supplied campus videos",
                      "license": "Used with creators' permission (per project owner)",
                      "summary": "data/processed/video/summary.json",
                      "used_for": ["architectural reference", "reconstruction candidates"]})
    campus = build_campus(scene, gen, cfg)
    meta = build_metadata(scene, gen, extra)
    # carry forward reconstruction / enhancement entries written by later stages
    for name in ("reconstruction_assets.json", "architecture_assets.json", "enhancement_assets.json", "guney_meydan_assets.json"):
        p = PROCESSED_DIR / name
        if p.exists():
            add = read_json(p)
            drop = set(add.get("replacesAssets", []))
            if drop:   # e.g. procedural building GLBs superseded by an aligned reconstruction
                campus["assets"] = [a for a in campus["assets"] if a["id"] not in drop]
                for aid in drop:
                    meta["assets"].pop(aid, None)
            campus["assets"].extend(add.get("campusAssets", []))
            meta["assets"].update(add.get("metadata", {}))
            if add.get("representations"):   # contracts/BUILDING_REPRESENTATIONS.md
                have = {r["id"] for r in campus.get("representations", [])}
                campus.setdefault("representations", []).extend(r for r in add["representations"] if r["id"] not in have)
            if add.get("vegetation"):     # evidence-placed plants (guney_meydan_assets.json)
                campus["vegetation"].extend(add["vegetation"])
            if add.get("topography"):
                merge_topography(campus, add["topography"], meta)
    write_json(CAMPUS_DIR / "campus.json", campus, indent=None)
    write_json(CAMPUS_DIR / "metadata.json", meta)
    (CAMPUS_DIR / "ATTRIBUTION.txt").write_text(
        "BOUNverse campus data\n\n" + OSM_ATTRIBUTION + "\n" + "\n".join(meta["attribution"][1:]) + "\n\n"
        "Building heights, roofs, facades, path widths and procedural vegetation are partly "
        "estimated; see metadata.json for per-item provenance.\n", encoding="utf-8")
    log.info("Exported campus.json: %d buildings, %d paths, %d vegetation, %d landmarks, %d assets",
             len(campus["buildings"]), len(campus["paths"]), len(campus["vegetation"]),
             len(campus["landmarks"]), len(campus["assets"]))
    return campus
