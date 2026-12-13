"""Elevation rasters available for the campus, as samplers in the local frame.

copernicus  Copernicus DEM GLO-30 (surface model, includes buildings and trees)
gedtm30     OpenTopography GEDTM30 (30 m terrain model, the current game terrain)
gem15       Google GEM-15 v1.1 DTM, 15 m grid, UTM 35N, EGM2008, CC BY 4.0, experimental,
            machine-learned from satellite data; not survey data
Every sampler interpolates bilinearly; interpolation does not add detail beyond the grid spacing."""
from __future__ import annotations

import numpy as np
import tifffile
from pyproj import Transformer

from common import RAW_DIR

GEM15_PATH = RAW_DIR / "dem" / "gem15" / "gem15_w29s41_dtm.tif"
GEM15_INFO = {"name": "GEM-15 v1.1.0 DTM (Google, experimental)", "grid_m": 15.0, "crs": "EPSG:32635",
              "vertical": "EGM2008", "license": "CC BY 4.0", "attribution": "This dataset was produced by Google.",
              "url": "https://storage.googleapis.com/climate-and-sustainability/gem-15_v1.1.0/p40_p20/w29s41/dtm/zall/mosaic.tif",
              "catalog": "https://developers.google.com/earth-engine/datasets/catalog/projects_climate-and-sustainability_assets_gem-15_v1"}


class UtmRaster:
    def __init__(self, path, epsg, window_lonlat):
        with tifffile.TiffFile(path) as t:
            p = t.pages[0]
            sx, sy = p.tags["ModelPixelScaleTag"].value[:2]
            tie = p.tags["ModelTiepointTag"].value
            self.e0, self.n0, self.sx, self.sy = tie[3], tie[4], sx, sy
            self._ll2utm = Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True)
            lo0, la0, lo1, la1 = window_lonlat
            es, ns = self._ll2utm.transform([lo0, lo1, lo0, lo1], [la0, la0, la1, la1])
            c0 = int((min(es) - self.e0) / sx) - 4
            c1 = int((max(es) - self.e0) / sx) + 5
            r0 = int((self.n0 - max(ns)) / sy) - 4
            r1 = int((self.n0 - min(ns)) / sy) + 5
            full = p.asarray(out="memmap") if False else p.asarray()
            self.data = np.array(full[r0:r1, c0:c1], dtype=np.float64)
            self.r0, self.c0 = r0, c0

    def sample_lonlat(self, lon, lat):
        e, n = self._ll2utm.transform(np.asarray(lon, float), np.asarray(lat, float))
        c = (e - self.e0) / self.sx - 0.5 - self.c0
        r = (self.n0 - n) / self.sy - 0.5 - self.r0
        d = self.data
        r0 = np.clip(np.floor(r).astype(int), 0, d.shape[0] - 2)
        c0 = np.clip(np.floor(c).astype(int), 0, d.shape[1] - 2)
        fr, fc = np.clip(r - r0, 0, 1), np.clip(c - c0, 0, 1)
        return (d[r0, c0] * (1 - fr) * (1 - fc) + d[r0, c0 + 1] * (1 - fr) * fc
                + d[r0 + 1, c0] * fr * (1 - fc) + d[r0 + 1, c0 + 1] * fr * fc)


def samplers(frame, window_lonlat):
    """{name: f(x, z) -> absolute elevation (m, EGM2008)}"""
    from acquisition.dem import load_tile
    out = {}
    cop = load_tile(RAW_DIR / "dem" / "Copernicus_DSM_COG_10_N41_00_E029_00_DEM.tif")
    ged = sorted((RAW_DIR / "dem").glob("ot_GEDTM30_*.tif"))
    def wrap(r):
        return lambda x, z: r.sample(*frame.xz_to_lonlat(np.asarray(x, float), np.asarray(z, float))[::-1])
    out["copernicus_dsm"] = wrap(cop)
    if ged:
        out["gedtm30"] = wrap(load_tile(ged[0]))
    if GEM15_PATH.exists():
        g = UtmRaster(GEM15_PATH, 32635, window_lonlat)
        out["gem15_dtm"] = lambda x, z: g.sample_lonlat(*frame.xz_to_lonlat(np.asarray(x, float), np.asarray(z, float)))
    return out
