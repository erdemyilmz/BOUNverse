"""WGS84 <-> local metric frame.

Local frame (shared with the frontend contract):
  X = east (m), Y = elevation relative to origin (m), Z = south (m).
Horizontal projection: transverse Mercator centred on the origin with k0 = 1, so
scale error is < 1e-8 within a few km of the origin (negligible for a campus).
"""
from __future__ import annotations

import numpy as np
from pyproj import Transformer
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform as shp_transform


class LocalFrame:
    def __init__(self, lat0: float, lon0: float, elev0: float = 0.0):
        self.lat0, self.lon0, self.elev0 = lat0, lon0, elev0
        proj = (f"+proj=tmerc +lat_0={lat0} +lon_0={lon0} +k=1 +x_0=0 +y_0=0 "
                f"+ellps=WGS84 +units=m +no_defs")
        self._fwd = Transformer.from_crs("EPSG:4326", proj, always_xy=True)
        self._inv = Transformer.from_crs(proj, "EPSG:4326", always_xy=True)
        self.proj_string = proj

    # --- horizontal ---------------------------------------------------
    def lonlat_to_xz(self, lon, lat):
        e, n = self._fwd.transform(np.asarray(lon, float), np.asarray(lat, float))
        return np.asarray(e), -np.asarray(n)

    def xz_to_lonlat(self, x, z):
        lon, lat = self._inv.transform(np.asarray(x, float), -np.asarray(z, float))
        return np.asarray(lon), np.asarray(lat)

    def geom_to_xz(self, geom: BaseGeometry) -> BaseGeometry:
        """Project a lon/lat shapely geometry into (x, z) metres."""
        def f(lon, lat, z=None):
            x, zz = self.lonlat_to_xz(lon, lat)
            return x, zz
        return shp_transform(f, geom)

    def geom_to_lonlat(self, geom: BaseGeometry) -> BaseGeometry:
        def f(x, z, _=None):
            return self.xz_to_lonlat(x, z)
        return shp_transform(f, geom)

    # --- vertical -------------------------------------------------------
    def elev_to_y(self, elev):
        return np.asarray(elev, float) - self.elev0

    def as_dict(self) -> dict:
        return {"lat": round(self.lat0, 8), "lon": round(self.lon0, 8),
                "elevation": round(float(self.elev0), 3)}
