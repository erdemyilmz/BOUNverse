"""Wikidata entities and geotagged Wikimedia Commons photos (both free, cached).

Used only as *reference*: Wikidata facts carry their property ids, and Commons photos are
listed by page URL (each file keeps its own licence on Commons; nothing is downloaded).
"""
from __future__ import annotations

import hashlib
import json

import requests

from common import RAW_DIR, log, now_iso, write_json

DIR = RAW_DIR / "wikimedia"
UA = {"User-Agent": "BOUNverse-geopipeline/0.1 (research prototype)"}
WD_PROPS = {"P571": "inception", "P84": "architect", "P1101": "floors_above_ground",
            "P2048": "height", "P1435": "heritage_designation", "P149": "architectural_style",
            "P18": "image", "P373": "commons_category"}


def _cache(name: str):
    DIR.mkdir(parents=True, exist_ok=True)
    return DIR / name


def wikidata(qids: list[str], refresh: bool = False) -> dict:
    qids = sorted(set(q for q in qids if q))
    if not qids:
        return {}
    path = _cache(f"wikidata_{hashlib.sha1(','.join(qids).encode()).hexdigest()[:10]}.json")
    if path.exists() and not refresh:
        return json.loads(path.read_text(encoding="utf-8"))["entities"]
    r = requests.get("https://www.wikidata.org/w/api.php", headers=UA, timeout=60, params={
        "action": "wbgetentities", "ids": "|".join(qids), "format": "json",
        "props": "labels|aliases|claims|sitelinks", "languages": "en|tr"})
    r.raise_for_status()
    ents = r.json()["entities"]
    write_json(path, {"retrieved_at": now_iso(), "source": "https://www.wikidata.org (CC0)", "entities": ents})
    log.info("Wikidata: %d entities", len(ents))
    return ents


def wikidata_facts(ent: dict) -> dict:
    """Flatten the properties we care about; values keep their Wikidata form (ids, quantities, times)."""
    out = {"labels": {k: v["value"] for k, v in ent.get("labels", {}).items()},
           "aliases": {k: [a["value"] for a in v] for k, v in ent.get("aliases", {}).items()}}
    for pid, key in WD_PROPS.items():
        vals = []
        for c in ent.get("claims", {}).get(pid, []):
            dv = c.get("mainsnak", {}).get("datavalue", {}).get("value")
            if isinstance(dv, dict):
                dv = dv.get("time") or dv.get("amount") or dv.get("id") or dv
            vals.append(dv)
        if vals:
            out[key] = vals
    return out


def commons_geosearch(lat: float, lon: float, radius_m: int = 800, refresh: bool = False) -> list[dict]:
    path = _cache(f"commons_geo_{lat:.5f}_{lon:.5f}_{radius_m}.json")
    if path.exists() and not refresh:
        return json.loads(path.read_text(encoding="utf-8"))["files"]
    files, cont = [], {}
    while True:
        r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA, timeout=60, params={
            "action": "query", "list": "geosearch", "gscoord": f"{lat}|{lon}", "gsradius": radius_m,
            "gsnamespace": 6, "gslimit": 500, "format": "json", **cont})
        r.raise_for_status()
        j = r.json()
        files += j.get("query", {}).get("geosearch", [])
        if "continue" not in j:
            break
        cont = j["continue"]
    write_json(path, {"retrieved_at": now_iso(), "source": "https://commons.wikimedia.org geosearch",
                      "note": "camera or object coordinates as tagged by uploaders; licences per file",
                      "files": files})
    log.info("Commons geosearch: %d geotagged files within %d m", len(files), radius_m)
    return files
