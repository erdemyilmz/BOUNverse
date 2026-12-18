"""Step 22A: helpers - OSM Overpass JSON (out geom) -> shapely geometries in the campus frame."""
from __future__ import annotations

import json

import numpy as np
from shapely.geometry import LineString, MultiPolygon, Polygon
from shapely.ops import linemerge, polygonize, unary_union

from common import CAMPUS_DIR, DATA_DIR
from geospatial.projection import LocalFrame

RAW = DATA_DIR / "raw/osm/bosphorus22"
_o = json.load(open(CAMPUS_DIR / "campus.json", encoding="utf-8"))["origin"]
F = LocalFrame(_o["lat"], _o["lon"], _o["elevation"])


def xz(geom):
    lon = [p["lon"] for p in geom]; lat = [p["lat"] for p in geom]
    x, z = F.lonlat_to_xz(lon, lat)
    return np.c_[x, z]


OVERTURE = DATA_DIR / "raw/overture/bosphorus22"


def elements(*names):
    for n in names:
        files = sorted(RAW.glob(f"{n}.json")) + sorted(RAW.glob(f"{n}_*.json"))
        if n == "buildings" and (OVERTURE / "buildings.json").exists():
            files = [OVERTURE / "buildings.json"]     # Overture already contains the OSM buildings: no duplicates
        for f in files:
            if f.name.endswith(".meta.json"):
                continue
            for el in json.load(open(f, encoding="utf-8")).get("elements", []):
                yield el


def area_geom(el):
    """closed way or multipolygon relation -> Polygon/MultiPolygon (campus x,z) or None"""
    try:
        if el["type"] == "way" and "geometry" in el:
            P = xz(el["geometry"])
            if len(P) >= 4 and np.allclose(P[0], P[-1]):
                g = Polygon(P).buffer(0)
                return g if not g.is_empty else None
            return None
        if el["type"] == "relation":
            outer, inner = [], []
            for m in el.get("members", []):
                if m.get("type") != "way" or "geometry" not in m:
                    continue
                (outer if m.get("role") != "inner" else inner).append(LineString(xz(m["geometry"])))
            if not outer:
                return None
            po = list(polygonize(unary_union(outer)))
            pi = list(polygonize(unary_union(inner))) if inner else []
            g = unary_union(po)
            if pi:
                g = g.difference(unary_union(pi))
            g = g.buffer(0)
            return g if not g.is_empty else None
    except Exception:
        return None
    return None


def line_geom(el):
    if el["type"] == "way" and "geometry" in el and len(el["geometry"]) >= 2:
        return LineString(xz(el["geometry"]))
    return None


def polys(g):
    if g is None:
        return []
    if isinstance(g, Polygon):
        return [g]
    if isinstance(g, MultiPolygon):
        return list(g.geoms)
    return [p for p in getattr(g, "geoms", []) if isinstance(p, Polygon)]


# --- Step 22A: shared ground sampler and campus keep-out -------------------------------------------------------
_GS = None


def ground_y(x, z):
    """visible ground: the app's campus heightfield inside its rectangle, the distant terrain heights outside (vectorised)"""
    global _GS
    if _GS is None:
        from common import PROCESSED_DIR
        hf = np.load(PROCESSED_DIR / "heightfield.npz"); g = np.load(DATA_DIR / "bosphorus/grid.npz")
        th = np.load(DATA_DIR / "bosphorus/terrain_heights.npz")["y"]
        _GS = (hf["y"].astype(np.float64), float(hf["x0"]), float(hf["z0"]), float(hf["step"]), th, float(g["x0"]), float(g["z0"]), float(g["step"]))
    hy, hx0, hz0, hs, th, gx0, gz0, gs = _GS
    x = np.atleast_1d(np.asarray(x, np.float64)); z = np.atleast_1d(np.asarray(z, np.float64))
    fj = (x - hx0) / hs; fi = (z - hz0) / hs
    inside = (fj >= 0) & (fi >= 0) & (fj <= hy.shape[1] - 1) & (fi <= hy.shape[0] - 1)
    j0 = np.clip(np.floor(fj).astype(int), 0, hy.shape[1] - 2); i0 = np.clip(np.floor(fi).astype(int), 0, hy.shape[0] - 2)
    tj = np.clip(fj - j0, 0, 1); ti = np.clip(fi - i0, 0, 1)
    yc = (hy[i0, j0] * (1 - tj) * (1 - ti) + hy[i0, j0 + 1] * tj * (1 - ti) + hy[i0 + 1, j0] * (1 - tj) * ti + hy[i0 + 1, j0 + 1] * tj * ti)
    gi = np.clip(np.round((z - gz0) / gs).astype(int), 0, th.shape[0] - 1); gj = np.clip(np.round((x - gx0) / gs).astype(int), 0, th.shape[1] - 1)
    return np.where(inside, yc, th[gi, gj])


def campus_keepout():
    """the app's own campus: playable boundary + 15 m, and every campus.json building footprint + 3 m"""
    from shapely.geometry import Polygon as P
    d = json.load(open(CAMPUS_DIR / "campus.json", encoding="utf-8"))
    parts = [P(d["playableBoundary"]["polygon"]).buffer(15)]
    for b in d["buildings"]:
        try:
            parts.append(P([(p[0], p[1]) if len(p) == 2 else (p[0], p[2]) for p in b["footprint"]]).buffer(3))
        except Exception:
            pass
    return unary_union(parts)
