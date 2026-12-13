"""Optional DEM source: OpenTopography Global DEM API (key in OPENTOPOGRAPHY_API_KEY).

Endpoint: https://portal.opentopography.org/API/globaldem?demtype=..&south=..&north=..&west=..
&east=..&outputFormat=GTiff&API_Key=..  The free key is rate limited (50 calls / 24 h for
non-academic users), so every response is cached under data/raw/dem/ keyed by dataset + bbox.

Bare-earth models (EU_DTM, GEDTM30) remove the canopy/roof bias of the Copernicus DSM. Each
candidate is checked against the Copernicus tile before use (coverage, unit scale, offset);
a candidate that fails is skipped and the next one, finally Copernicus itself, is used.
"""
from __future__ import annotations

import os

import numpy as np
import requests

from common import RAW_DIR, file_sha256, log, now_iso, sha1, write_json

DEM_DIR = RAW_DIR / "dem"
API = "https://portal.opentopography.org/API/globaldem"

# Per-dataset descriptions. Licences are as published by OpenTopography / the producers;
# check https://portal.opentopography.org/dataCatalog before redistribution.
DATASETS = {
    "EU_DTM": {"name": "EU-DTM 30 m digital terrain model (bare earth), via OpenTopography",
               "kind": "dtm", "license": "CC BY 4.0 (see OpenTopography dataset page)",
               "attribution": "EU-DTM 30 m (OpenLandMap / Ho et al.), distributed by OpenTopography"},
    "GEDTM30": {"name": "GEDTM30 global 30 m digital terrain model (bare earth), via OpenTopography",
                "kind": "dtm", "license": "CC BY 4.0 (see OpenTopography dataset page)",
                "attribution": "GEDTM30 (OpenLandMap / Ho et al. 2025), distributed by OpenTopography"},
    "COP30": {"name": "Copernicus DEM GLO-30 (DSM), via OpenTopography", "kind": "dsm",
              "license": "Copernicus DEM licence: free use with attribution",
              "attribution": None},  # filled with the Copernicus text by the caller
    "NASADEM": {"name": "NASADEM 30 m (DSM), via OpenTopography", "kind": "dsm",
                "license": "public domain (NASA)", "attribution": "NASADEM, NASA JPL, via OpenTopography"},
}


def fetch(bbox, demtype: str, key: str, refresh: bool = False):
    s, w, n, e = bbox
    tag = sha1(f"{demtype}:{s:.5f},{w:.5f},{n:.5f},{e:.5f}")[:10]
    path = DEM_DIR / f"ot_{demtype}_{tag}.tif"
    miss = path.with_suffix(".nodata")
    if path.exists() and not refresh:
        log.info("Using cached OpenTopography %s %s", demtype, path.name)
        return path
    if miss.exists() and not refresh:   # remembered empty answer; saves the daily quota
        raise RuntimeError(f"{demtype} returned no data for this area before ({miss.name})")
    DEM_DIR.mkdir(parents=True, exist_ok=True)
    params = {"demtype": demtype, "south": s, "north": n, "west": w, "east": e, "outputFormat": "GTiff"}
    log.info("Requesting OpenTopography %s for bbox %s", demtype, [round(v, 4) for v in bbox])
    r = requests.get(API, params={**params, "API_Key": key}, timeout=300)
    ctype = r.headers.get("Content-Type", "")
    if r.status_code != 200 or not (r.content[:4] in (b"II*\x00", b"MM\x00*", b"II+\x00")):
        msg = r.text[:300] if "text" in ctype or "json" in ctype else f"{len(r.content)} bytes {ctype}"
        if r.status_code == 204 or (r.status_code == 200 and not r.content):
            miss.write_text(now_iso())
        raise RuntimeError(f"OpenTopography {demtype} failed ({r.status_code}): {msg}")
    tmp = path.with_suffix(".part")
    tmp.write_bytes(r.content)
    tmp.replace(path)
    write_json(path.with_suffix(".meta.json"), {
        "api": API, "params": params, "retrieved_at": now_iso(), "sha256": file_sha256(path),
        **DATASETS.get(demtype, {"name": demtype}),
    })
    return path


def validate(candidate, reference, bbox, max_nodata=0.05, max_median_abs_diff_m=25.0) -> dict:
    """Compare a candidate raster with the Copernicus reference on a grid over land cells.

    Detects decimetre-encoded rasters (scale 0.1) and rejects rasters with gaps or offsets."""
    s, w, n, e = bbox
    lat, lon = np.meshgrid(np.linspace(s, n, 60), np.linspace(w, e, 60), indexing="ij")
    ref = reference.sample(lat, lon)
    cand = candidate.sample(lat, lon).astype(np.float64)
    land = ref > 5
    bad = ~np.isfinite(cand) | (cand < -1000) | (cand > 1e5)
    out = {"nodata_fraction_on_land": float((bad & land).sum() / max(land.sum(), 1))}
    ok = land & ~bad
    if out["nodata_fraction_on_land"] > max_nodata or ok.sum() < 50:
        out["accepted"] = False
        out["reason"] = "insufficient coverage over the area"
        return out
    ratio = float(np.median(cand[ok] / ref[ok]))
    scale = 0.1 if 7 < ratio < 14 else 1.0
    diff = cand[ok] * scale - ref[ok]
    out.update(value_scale=scale, median_diff_m=round(float(np.median(diff)), 2),
               median_abs_diff_m=round(float(np.median(np.abs(diff))), 2))
    out["accepted"] = out["median_abs_diff_m"] <= max_median_abs_diff_m
    if not out["accepted"]:
        out["reason"] = "differs too much from Copernicus; units or datum unclear"
    return out


def best_raster(bbox, cfg: dict, reference, load_tile):
    """Return (raster, path, info) for the first acceptable configured dataset, or None."""
    key = os.environ.get("OPENTOPOGRAPHY_API_KEY", "").strip()
    ot = cfg["dem"].get("opentopography", {})
    if not key:
        log.info("OPENTOPOGRAPHY_API_KEY not set; using Copernicus GLO-30 from AWS")
        return None
    for demtype in ot.get("demtypes", ["GEDTM30", "COP30"]):
        try:
            path = fetch(bbox, demtype, key)
            r = load_tile(path)
        except Exception as ex:  # noqa: BLE001 - try the next dataset
            log.warning("OpenTopography %s unavailable: %s", demtype, ex)
            continue
        check = validate(r, reference, bbox, ot.get("max_nodata_fraction", 0.05),
                         ot.get("max_median_abs_diff_m", 25.0))
        log.info("OpenTopography %s check: %s", demtype, check)
        if not check["accepted"]:
            continue
        if check["value_scale"] != 1.0:
            r.data = r.data * check["value_scale"]
        info = {"id": f"opentopography-{demtype.lower()}", "demtype": demtype, "check": check,
                **DATASETS.get(demtype, {"name": demtype, "kind": "unknown"})}
        return r, path, info
    log.warning("No OpenTopography dataset passed the checks; using Copernicus GLO-30")
    return None
