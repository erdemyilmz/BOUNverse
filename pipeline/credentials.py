"""`main.py keys`: check the optional API credentials with free, read-only calls.

Never prints or logs key values: only "set/empty", HTTP status and a short reason.
  WLT_API_KEY             GET /operations?pageSize=1 and GET /assets?pageSize=1 (no credits)
  MAPILLARY_ACCESS_TOKEN  GET /images with a ~100 m bbox, limit 1
  OPENTOPOGRAPHY_API_KEY  small COP30 request (~400 m square); counts as 1 call of the daily quota
"""
from __future__ import annotations

import os

import requests

from common import PROCESSED_DIR, log, now_iso, write_json

# a ~100-200 m box inside South Campus (OSM way 41731417 centroid is 41.0841, 29.0508)
LAT, LON = 41.0841, 29.0508


def _status(r: requests.Response) -> str:
    try:
        j = r.json()
        msg = j.get("message") or (j.get("error") or {}).get("message") or j.get("code") or ""
    except ValueError:
        msg = r.text[:120] if "text" in r.headers.get("Content-Type", "") else ""
    return f"HTTP {r.status_code}" + (f": {str(msg)[:160]}" if msg else "")


def check_atlas() -> dict:
    key = os.environ.get("WLT_API_KEY", "").strip()
    if not key:
        return {"set": False}
    base = os.environ.get("WLT_API_BASE_URL", "").strip() or "https://api.atlas.worldlabs.ai/api/v2"
    out = {"set": True}
    for name, path in (("operations.read", "/operations"), ("assets.read", "/assets")):
        r = requests.get(base + path, params={"pageSize": 1}, headers={"WLT-Api-Key": key}, timeout=30)
        out[name] = {"ok": r.status_code == 200, "status": _status(r)}
        if r.status_code == 200:
            try:
                items = r.json().get("operations" if "operations" in path else "assets", [])
                out[name]["items_on_first_page"] = len(items)
            except ValueError:
                pass
    out["ok"] = all(v["ok"] for k, v in out.items() if isinstance(v, dict))
    out["note"] = ("tasks.create / assets.create cannot be tested without creating something; "
                   "they are exercised by the first approved run")
    return out


def check_mapillary() -> dict:
    tok = os.environ.get("MAPILLARY_ACCESS_TOKEN", "").strip()
    if not tok:
        return {"set": False}
    d = 0.001
    r = requests.get("https://graph.mapillary.com/images",
                     params={"bbox": f"{LON - d},{LAT - d},{LON + d},{LAT + d}", "fields": "id", "limit": 1},
                     headers={"Authorization": f"OAuth {tok}"}, timeout=60)
    out = {"set": True, "ok": r.status_code == 200, "status": _status(r)}
    if r.ok:
        out["images_in_test_box"] = len(r.json().get("data", []))
    return out


def check_opentopography() -> dict:
    key = os.environ.get("OPENTOPOGRAPHY_API_KEY", "").strip()
    if not key:
        return {"set": False}
    d = 0.002          # each side must exceed ~250 m
    r = requests.get("https://portal.opentopography.org/API/globaldem",
                     params={"demtype": "COP30", "south": LAT - d, "north": LAT + d, "west": LON - d,
                             "east": LON + d, "outputFormat": "GTiff", "API_Key": key}, timeout=120)
    tiff = r.content[:4] in (b"II*\x00", b"MM\x00*", b"II+\x00")
    return {"set": True, "ok": r.status_code == 200 and tiff,
            "status": f"HTTP {r.status_code}, " + ("GeoTIFF returned" if tiff else r.text[:160])}


def check_all() -> dict:
    res = {"checked_at": now_iso()}
    for name, fn in (("atlas", check_atlas), ("mapillary", check_mapillary),
                     ("opentopography", check_opentopography)):
        try:
            res[name] = fn()
        except requests.RequestException as ex:
            res[name] = {"set": True, "ok": False, "status": f"network error: {type(ex).__name__}"}
        log.info("%-15s %s", name, {k: v for k, v in res[name].items() if k != "note"})
    for k in ("TEXTURE_PROVIDER", "IMAGE_TO_3D_API_BASE_URL"):
        res[k] = "enabled" if os.environ.get(k, "").strip() else "disabled"
    write_json(PROCESSED_DIR / "credentials_check.json", res)
    return res
