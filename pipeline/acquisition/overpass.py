"""OpenStreetMap retrieval through the Overpass API.

* Every response is cached under data/raw/osm/ keyed by a hash of the query text,
  together with a sidecar describing endpoint, timestamp and OSM base timestamp.
* Requests are rate limited (config overpass.min_interval_s) and retried with
  exponential backoff across several public endpoints.
* Data (c) OpenStreetMap contributors, ODbL 1.0.
"""
from __future__ import annotations

import time
from pathlib import Path

import requests

from common import RAW_DIR, log, now_iso, read_json, sha1, write_json

OSM_DIR = RAW_DIR / "osm"
_last_request = [0.0]

FEATURE_FILTERS = [
    'nwr["building"]',
    'nwr["building:part"]',
    'way["highway"]',
    'relation["highway"]',
    'nwr["area:highway"]',
    'nwr["leisure"]',
    'nwr["landuse"]',
    'nwr["natural"]',
    'nwr["amenity"]',
    'nwr["historic"]',
    'nwr["tourism"]',
    'nwr["man_made"]',
    'nwr["barrier"]',
    'node["entrance"]',
    'nwr["sport"]',
    'nwr["waterway"]',
    'nwr["memorial"]',
    'nwr["place"]',
]


def _post(query: str, cfg: dict) -> dict:
    oc = cfg["overpass"]
    headers = {"User-Agent": oc["user_agent"]}
    delay = 10.0
    last_err = None
    for attempt in range(oc["max_retries"]):
        endpoint = oc["endpoints"][attempt % len(oc["endpoints"])]
        wait = oc["min_interval_s"] - (time.time() - _last_request[0])
        if wait > 0:
            time.sleep(wait)
        _last_request[0] = time.time()
        try:
            log.info("Overpass request -> %s (attempt %d)", endpoint, attempt + 1)
            r = requests.post(endpoint, data={"data": query}, headers=headers,
                              timeout=oc["timeout_s"] + 30)
            if r.status_code == 200 and r.text.lstrip().startswith("{"):
                data = r.json()
                remark = data.get("remark", "")
                if "runtime error" in remark.lower():
                    raise RuntimeError(remark)
                data["_endpoint"] = endpoint
                return data
            last_err = f"HTTP {r.status_code}: {r.text[:200]!r}"
        except (requests.RequestException, ValueError, RuntimeError) as e:
            last_err = repr(e)
        log.warning("Overpass failed (%s); backing off %.0fs", last_err, delay)
        time.sleep(delay)
        delay = min(delay * 2, 120)
    raise RuntimeError(f"Overpass query failed after retries: {last_err}")


def query_cached(query: str, cfg: dict, name: str, refresh: bool = False) -> dict:
    """Run an Overpass query, caching the raw JSON response in data/raw/osm/."""
    OSM_DIR.mkdir(parents=True, exist_ok=True)
    key = sha1(query)[:12]
    path = OSM_DIR / f"{name}_{key}.json"
    if path.exists() and not refresh:
        log.info("Using cached OSM data %s", path.name)
        data = read_json(path)
        data["_cache_file"] = path.name
        return data
    data = _post(query, cfg)
    write_json(path, data, indent=None)
    write_json(path.with_suffix(".meta.json"), {
        "query": query,
        "endpoint": data.get("_endpoint"),
        "retrieved_at": now_iso(),
        "osm_base_timestamp": data.get("osm3s", {}).get("timestamp_osm_base"),
        "element_count": len(data.get("elements", [])),
        "license": "ODbL-1.0",
        "attribution": "© OpenStreetMap contributors",
    })
    data["_cache_file"] = path.name
    return data


def fetch_boundary(cfg: dict, refresh: bool = False) -> dict:
    b = cfg["region"]["boundary"]
    q = f"[out:json][timeout:60];{b['osm_type']}({b['osm_id']});out body geom;"
    data = query_cached(q, cfg, "boundary", refresh)
    els = [e for e in data["elements"] if e["id"] == b["osm_id"]]
    if not els:
        raise RuntimeError(f"Boundary {b['osm_type']}/{b['osm_id']} not found in OSM")
    name = els[0].get("tags", {}).get("name")
    if b.get("expected_name") and name != b["expected_name"]:
        log.warning("Boundary name changed in OSM: %r (expected %r)", name, b["expected_name"])
    return els[0]


def fetch_features(bbox: tuple[float, float, float, float], cfg: dict,
                   refresh: bool = False) -> dict:
    """bbox = (south, west, north, east)."""
    s, w, n, e = (round(v, 6) for v in bbox)
    body = ";".join(FEATURE_FILTERS)
    q = (f"[out:json][timeout:{cfg['overpass']['timeout_s']}][bbox:{s},{w},{n},{e}];"
         f"({body};way[\"natural\"=\"coastline\"];);out body geom qt;")
    return query_cached(q, cfg, "features", refresh)


def fetch_coastline(bbox, cfg: dict, refresh: bool = False) -> dict:
    """Coastline in a wider window so the shoreline can be closed into a sea polygon."""
    s, w, n, e = bbox
    pad = 0.02
    q = (f"[out:json][timeout:90];way[\"natural\"=\"coastline\"]"
         f"({s - pad:.5f},{w - pad:.5f},{n + pad:.5f},{e + pad:.5f});out body geom;")
    return query_cached(q, cfg, "coastline", refresh)
