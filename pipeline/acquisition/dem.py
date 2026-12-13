"""Digital elevation model acquisition.

Default source: Copernicus DEM GLO-30 (30 m, public AWS open-data bucket, no key).
Important: Copernicus GLO-30 is a *surface* model (DSM). In wooded/built areas it
includes canopy and roof heights; the terrain derived from it is therefore smoothed
and flagged as "dsm_derived" in metadata.

License / attribution (required):
  "Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence
   and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA;
   all rights reserved."
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import requests

from common import RAW_DIR, file_sha256, log, now_iso, write_json

DEM_DIR = RAW_DIR / "dem"

COPERNICUS_ATTRIBUTION = (
    "Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence "
    "and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; "
    "all rights reserved."
)


COPERNICUS_INFO = {
    "id": "copernicus-glo30", "name": "Copernicus DEM GLO-30 (DSM)", "kind": "dsm",
    "license": "Copernicus DEM licence: free use with attribution", "attribution": COPERNICUS_ATTRIBUTION,
}


def _tile_name(lat: int, lon: int) -> tuple[str, str]:
    ns = f"N{lat:02d}" if lat >= 0 else f"S{-lat:02d}"
    ew = f"E{lon:03d}" if lon >= 0 else f"W{-lon:03d}"
    return ns, ew


def fetch_tiles(bbox, cfg: dict) -> list[Path]:
    s, w, n, e = bbox
    paths = []
    for lat in range(math.floor(s), math.floor(n) + 1):
        for lon in range(math.floor(w), math.floor(e) + 1):
            ns, ew = _tile_name(lat, lon)
            url = cfg["dem"]["url_template"].format(lat=ns, lon=ew)
            path = DEM_DIR / Path(url).name
            if not path.exists():
                DEM_DIR.mkdir(parents=True, exist_ok=True)
                log.info("Downloading DEM tile %s", url)
                with requests.get(url, stream=True, timeout=300) as r:
                    r.raise_for_status()
                    tmp = path.with_suffix(".part")
                    with open(tmp, "wb") as f:
                        for chunk in r.iter_content(1 << 20):
                            f.write(chunk)
                    tmp.replace(path)
                write_json(path.with_suffix(".meta.json"), {
                    "url": url, "retrieved_at": now_iso(), "sha256": file_sha256(path),
                    "dataset": "Copernicus DEM GLO-30 (DSM)",
                    "license": "Copernicus DEM licence (free, attribution required)",
                    "attribution": COPERNICUS_ATTRIBUTION,
                })
            else:
                log.info("Using cached DEM tile %s", path.name)
            paths.append(path)
    return paths


@dataclass
class DemRaster:
    data: np.ndarray        # [rows, cols] float32 elevation (EGM2008 heights, metres)
    lat0: float             # latitude of top edge of row 0
    lon0: float             # longitude of left edge of col 0
    dlat: float             # degrees per row (positive, rows go south)
    dlon: float             # degrees per col
    info: dict = field(default_factory=lambda: dict(COPERNICUS_INFO))

    def sample(self, lat, lon):
        """Bilinear sample at pixel centres. lat/lon may be arrays."""
        lat = np.asarray(lat, dtype=np.float64)
        lon = np.asarray(lon, dtype=np.float64)
        r = (self.lat0 - lat) / self.dlat - 0.5
        c = (lon - self.lon0) / self.dlon - 0.5
        r0 = np.clip(np.floor(r).astype(int), 0, self.data.shape[0] - 2)
        c0 = np.clip(np.floor(c).astype(int), 0, self.data.shape[1] - 2)
        fr = np.clip(r - r0, 0, 1)
        fc = np.clip(c - c0, 0, 1)
        d = self.data
        v = (d[r0, c0] * (1 - fr) * (1 - fc) + d[r0, c0 + 1] * (1 - fr) * fc
             + d[r0 + 1, c0] * fr * (1 - fc) + d[r0 + 1, c0 + 1] * fr * fc)
        return v


def load_tile(path: Path) -> DemRaster:
    import tifffile
    with tifffile.TiffFile(path) as tif:
        page = tif.pages[0]
        data = page.asarray().astype(np.float32)
        scale = page.tags["ModelPixelScaleTag"].value
        tie = page.tags["ModelTiepointTag"].value
    # tie = (i, j, k, x, y, z): pixel (i,j) corner maps to (lon=x, lat=y)
    lon0 = tie[3] - tie[0] * scale[0]
    lat0 = tie[4] + tie[1] * scale[1]
    return DemRaster(data=data, lat0=lat0, lon0=lon0, dlat=scale[1], dlon=scale[0])


def load_dem(bbox, cfg: dict) -> tuple[DemRaster, list[Path]]:
    paths = fetch_tiles(bbox, cfg)
    if len(paths) != 1:
        # Simple prototype: South Campus lies in one tile. Mosaicking is a TODO.
        log.warning("Bounding box spans %d DEM tiles; only the first is used", len(paths))
    ref = load_tile(paths[0])
    if cfg["dem"].get("provider") in ("auto", "opentopography"):
        from acquisition import opentopography
        got = opentopography.best_raster(bbox, cfg, ref, load_tile)
        if got:
            r, path, info = got
            if info.get("attribution") is None:
                info["attribution"] = COPERNICUS_ATTRIBUTION
            r.info = info
            return r, [path]
    return ref, paths
