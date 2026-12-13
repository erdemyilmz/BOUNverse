"""Optional street-level imagery: Mapillary API v4 (token in MAPILLARY_ACCESS_TOKEN).

Mapillary is an authorised source: images are contributed under CC BY-SA 4.0 and served by the
official Graph API (https://graph.mapillary.com). Used here only as *reference and
reconstruction input* (GPS-tagged views help identify buildings and give COLMAP an absolute
position/scale); no Mapillary pixels are copied into frontend/public/campus/.

`main.py mapillary`:
  1. Lists images in the campus bbox (split into small tiles; API calls time out on large boxes),
     cached as data/raw/mapillary/images_<hash>.json.
  2. Keeps images inside the campus boundary + margin, thins them spatially (one per
     `min_spacing_m`), downloads `thumb_2048_url` into data/raw/mapillary/images/<id>.jpg.
  3. Registers a reconstruction group `mapillary_campus` (frames + GPS + compass) in
     data/processed/video/segments.json so `reconstruct --group mapillary_campus` works.
"""
from __future__ import annotations

import math
import os
import time

import requests

from common import PROCESSED_DIR, RAW_DIR, log, now_iso, read_json, rel_to_project, sha1, write_json

API = "https://graph.mapillary.com/images"
MAP_DIR = RAW_DIR / "mapillary"
FIELDS = "id,computed_geometry,geometry,captured_at,compass_angle,computed_compass_angle,camera_type," \
         "is_pano,sequence,creator,thumb_2048_url,width,height"
ATTRIBUTION = "Street-level imagery © Mapillary contributors, CC BY-SA 4.0 (https://www.mapillary.com)"


def _token() -> str:
    t = os.environ.get("MAPILLARY_ACCESS_TOKEN", "").strip()
    if not t:
        raise SystemExit("Set MAPILLARY_ACCESS_TOKEN in pipeline/.env (client token from "
                         "https://www.mapillary.com/dashboard/developers)")
    return t


def _get(params: dict, token: str, retries: int = 5) -> dict:
    for i in range(retries):
        try:
            r = requests.get(API, params=params, headers={"Authorization": f"OAuth {token}"}, timeout=90)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(2 ** i)
                continue
            raise RuntimeError(f"Mapillary {r.status_code}: {r.text[:300]}")
        except requests.RequestException as ex:
            log.warning("Mapillary request error (%s); retrying", ex)
            time.sleep(2 ** i)
    raise RuntimeError("Mapillary API kept failing")


def list_images(bbox, token: str, tile_deg: float = 0.004, refresh: bool = False) -> list[dict]:
    s, w, n, e = bbox
    cache = MAP_DIR / f"images_{sha1(f'{s:.5f},{w:.5f},{n:.5f},{e:.5f}')[:10]}.json"
    if cache.exists() and not refresh:
        log.info("Using cached Mapillary listing %s", cache.name)
        return read_json(cache)["images"]
    seen, out = set(), []
    lats = [s + i * tile_deg for i in range(math.ceil((n - s) / tile_deg))]
    lons = [w + j * tile_deg for j in range(math.ceil((e - w) / tile_deg))]
    for la in lats:
        for lo in lons:
            box = f"{lo:.6f},{la:.6f},{min(lo + tile_deg, e):.6f},{min(la + tile_deg, n):.6f}"
            data = _get({"bbox": box, "fields": FIELDS, "limit": 2000}, token)
            for im in data.get("data", []):
                if im["id"] not in seen:
                    seen.add(im["id"])
                    out.append(im)
            time.sleep(0.3)
    MAP_DIR.mkdir(parents=True, exist_ok=True)
    write_json(cache, {"retrieved_at": now_iso(), "bbox": bbox, "api": API, "license": "CC BY-SA 4.0",
                       "attribution": ATTRIBUTION, "images": out})
    log.info("Mapillary: %d images listed in bbox", len(out))
    return out


def fetch(cfg: dict, refresh: bool = False) -> dict:
    from shapely.geometry import Point
    from acquisition import overpass
    from geospatial.osm_parse import boundary_polygon
    from geospatial.projection import LocalFrame
    mc = cfg.get("mapillary", {})
    token = _token()
    bpoly = boundary_polygon(overpass.fetch_boundary(cfg))
    c = bpoly.centroid
    frame = LocalFrame(c.y, c.x, 0.0)
    region = frame.geom_to_xz(bpoly).buffer(mc.get("margin_m", 40))
    w, s, e, n = bpoly.bounds
    pad = mc.get("margin_m", 40) / 111_320
    padlon = pad / math.cos(math.radians(c.y))
    ims = list_images((s - pad, w - padlon, n + pad, e + padlon), token, refresh=refresh)
    keep, taken = [], []
    for im in sorted(ims, key=lambda x: x.get("captured_at") or 0, reverse=True):   # newest first
        g = im.get("computed_geometry") or im.get("geometry")
        if not g or not im.get("thumb_2048_url"):
            continue
        if im.get("is_pano") and not mc.get("include_panoramas", False):
            continue
        x, z = map(float, frame.lonlat_to_xz(*g["coordinates"][:2]))
        if not region.contains(Point(x, z)):
            continue
        if any((x - a) ** 2 + (z - b) ** 2 < mc.get("min_spacing_m", 2.0) ** 2 for a, b in taken):
            continue
        taken.append((x, z))
        keep.append({**im, "xz": [round(x, 2), round(z, 2)]})
        if len(keep) >= mc.get("max_images", 600):
            break
    img_dir = MAP_DIR / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    frames, gps = [], {}
    for im in keep:
        p = img_dir / f"{im['id']}.jpg"
        if not p.exists():
            r = requests.get(im["thumb_2048_url"], timeout=120)
            if r.status_code != 200:
                log.warning("Mapillary image %s: HTTP %s", im["id"], r.status_code)
                continue
            p.write_bytes(r.content)
        frames.append(rel_to_project(p))
        g = (im.get("computed_geometry") or im["geometry"])["coordinates"]
        gps[p.name] = {"lon": g[0], "lat": g[1], "xz": im["xz"],
                       "compass": im.get("computed_compass_angle", im.get("compass_angle")),
                       "captured_at": im.get("captured_at"), "camera_type": im.get("camera_type"),
                       "sequence": im.get("sequence"), "creator": (im.get("creator") or {}).get("username")}
    write_json(MAP_DIR / "selected.json", {"retrieved_at": now_iso(), "attribution": ATTRIBUTION,
                                           "license": "CC BY-SA 4.0", "images": gps})
    # register as a reconstruction group (shares the segments registry with --video segments)
    seg_path = PROCESSED_DIR / "video" / "segments.json"
    reg = read_json(seg_path) if seg_path.exists() else {"groups": []}
    reg["groups"] = [g for g in reg["groups"] if g["id"] != "mapillary_campus"]
    seqs = sorted({v["sequence"] for v in gps.values() if v.get("sequence")}) or ["mapillary"]
    # one "video" per Mapillary sequence: the runner then uses per-image cameras + exhaustive matching
    reg["groups"].append({"id": "mapillary_campus", "footage": ["ground"], "videos": seqs,
                          "source": "mapillary", "license": "CC BY-SA 4.0", "frames": frames,
                          "gps_file": "data/raw/mapillary/selected.json"})
    seg_path.parent.mkdir(parents=True, exist_ok=True)
    write_json(seg_path, reg)
    log.info("Mapillary: %d listed, %d kept inside campus, %d downloaded; group mapillary_campus registered",
             len(ims), len(keep), len(frames))
    return {"listed": len(ims), "kept": len(keep), "downloaded": len(frames)}
