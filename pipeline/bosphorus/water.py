"""Step 22A: Bosphorus water surface and coastline from OSM natural=coastline (ODbL).

The coastline ways (clipped to the environment extent) are polygonised together with the extent box; each face is
classified sea / land by the DSM sea mask (Copernicus water = 0.0), majority vote.  The sea is written as a flat
surface at the campus sea level (-102.618, the campus heightfield's own sea), split into 2 km tiles for culling:
  water/water_<tx>_<tz>.glb   outside the campus terrain rectangle
  water/water_campus.glb      the part over the campus terrain rectangle (the campus terrain already has a sea
                              floor there; optional for the runtime, it lies 0.0 m above the campus sea cells)
coastline.geojson (campus-local x,z metres) is also written for Codex (shore foam, boundaries, minimap).
usage: python -m bosphorus.water"""
from __future__ import annotations

import json

import numpy as np
import trimesh
from shapely.geometry import LineString, Polygon, box, mapping
from shapely.ops import polygonize, unary_union

from common import CAMPUS_DIR, DATA_DIR, PROCESSED_DIR
from geospatial.projection import LocalFrame

OUT = DATA_DIR / "bosphorus"
RAW = DATA_DIR / "raw/osm/bosphorus22"
TILE = 2000.0


def main():
    o = json.load(open(DATA_DIR.parent / "frontend/public/campus/campus.json", encoding="utf-8"))["origin"]
    F = LocalFrame(o["lat"], o["lon"], o["elevation"])
    g = np.load(OUT / "grid.npz")
    x0, z0, st = float(g["x0"]), float(g["z0"]), float(g["step"])
    sea = g["sea"]
    ext = box(x0, z0, x0 + st * (sea.shape[1] - 1), z0 + st * (sea.shape[0] - 1))
    js = json.load(open(RAW / "coastline.json", encoding="utf-8"))
    lines = []
    for el in js["elements"]:
        if el.get("type") != "way" or "geometry" not in el:
            continue
        lon = [p["lon"] for p in el["geometry"]]; lat = [p["lat"] for p in el["geometry"]]
        x, z = F.lonlat_to_xz(lon, lat)
        ls = LineString(np.c_[x, z]).intersection(ext)
        if not ls.is_empty:
            lines.append(ls)
    merged = unary_union(lines + [ext.exterior])
    faces = list(polygonize(merged))
    hf = np.load(PROCESSED_DIR / "heightfield.npz")
    sea_y = -float(json.load(open(CAMPUS_DIR / "campus.json", encoding="utf-8"))["origin"]["elevation"])   # 0 m = the app's 'sea' mesh
    water = []
    for f in faces:
        b = f.bounds
        xs = np.random.default_rng(0).uniform(b[0], b[2], 400); zs = np.random.default_rng(1).uniform(b[1], b[3], 400)
        from shapely import contains_xy
        m = contains_xy(f, xs, zs)
        if m.sum() < 5:
            rp = f.representative_point(); xs, zs, m = np.array([rp.x]), np.array([rp.y]), np.array([True])
        ii = np.clip(np.round((zs[m] - z0) / st).astype(int), 0, sea.shape[0] - 1)
        jj = np.clip(np.round((xs[m] - x0) / st).astype(int), 0, sea.shape[1] - 1)
        if sea[ii, jj].mean() > 0.5:
            water.append(f)
    W = unary_union(water)
    camp = box(float(hf["x0"]), float(hf["z0"]), float(hf["x0"]) + float(hf["step"]) * (hf["y"].shape[1] - 1),
               float(hf["z0"]) + float(hf["step"]) * (hf["y"].shape[0] - 1))
    (OUT / "water").mkdir(parents=True, exist_ok=True)
    tiles = []

    def write(poly, name, lift=0.0):
        polys = [poly] if poly.geom_type == "Polygon" else [p for p in getattr(poly, "geoms", []) if p.geom_type == "Polygon"]
        V, Fc, base = [], [], 0
        for p in polys:
            if p.area < 1:
                continue
            v, f = trimesh.creation.triangulate_polygon(p)
            V.append(np.c_[v[:, 0], np.full(len(v), sea_y + lift), v[:, 1]]); Fc.append(np.asarray(f) + base); base += len(v)
        if not V:
            return None
        V = np.concatenate(V); Fc = np.concatenate(Fc)
        n = np.cross(V[Fc[:, 1]] - V[Fc[:, 0]], V[Fc[:, 2]] - V[Fc[:, 0]])
        Fc = np.where((n[:, 1] < 0)[:, None], Fc[:, ::-1], Fc)
        m = trimesh.Trimesh(V, Fc, process=False)
        m.visual = trimesh.visual.TextureVisuals(uv=V[:, [0, 2]] / 100.0)   # 100 m per UV unit (world-scale waves)
        m.export(OUT / "water" / name)
        return int(len(Fc))

    far = W.difference(camp)
    for tx in np.arange(x0, ext.bounds[2], TILE):
        for tz in np.arange(z0, ext.bounds[3], TILE):
            p = far.intersection(box(tx, tz, tx + TILE, tz + TILE))
            if p.is_empty:
                continue
            name = f"water_{int(tx)}_{int(tz)}.glb"
            t = write(p, name)
            if t:
                tiles.append({"file": name, "bounds_xz": [float(tx), float(tz), float(tx + TILE), float(tz + TILE)], "triangles": t,
                              "area_km2": round(p.area / 1e6, 3)})
    tc = write(W.intersection(camp), "water_campus.glb", lift=0.25)   # 0.25 m over the campus terrain's own sea cells
    coast = unary_union(lines)
    json.dump({"type": "FeatureCollection", "crs": "campus-local metres (x east, z south)",
               "features": [{"type": "Feature", "properties": {"kind": "coastline", "source": "OSM natural=coastline"},
                             "geometry": mapping(coast)},
                            {"type": "Feature", "properties": {"kind": "sea", "y": sea_y}, "geometry": mapping(W.simplify(2.0))}]},
              open(OUT / "water/coastline.geojson", "w"))
    info = {"sea_y": sea_y, "sea_y_source": "0 m above sea level = the campus terrain.glb 'sea' mesh (y -101.118); the heightfield's -102.618 cells are its sea floor",
            "campus_overlap_note": "not needed in the app: terrain.glb already draws its own sea mesh inside the campus rectangle",
            "tile_m": TILE, "tiles": tiles, "campus_overlap": {"file": "water_campus.glb", "triangles": tc},
            "sea_area_km2": round(W.area / 1e6, 2), "coastline_ways": len(lines),
            "classification": "polygonised OSM coastline + extent box; faces voted sea/land by the Copernicus water cells"}
    json.dump(info, open(OUT / "water/water.json", "w"), indent=1)
    print(len(tiles), "water tiles", info["sea_area_km2"], "km2, sea_y", sea_y)


if __name__ == "__main__":
    main()
