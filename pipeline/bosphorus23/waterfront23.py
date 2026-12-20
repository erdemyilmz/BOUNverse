"""Step 23A: Bosphorus waterfront edge (sea walls / quays, piers, ferry-pier pavilions).

  sea wall + quay strip  along the OSM coastline within 7 km of the campus: a 2.1 m dressed-stone wall from 0.5 m below
                         the sea to 1.6 m above it, and a 5 m paved quay / promenade strip behind it (the continuous
                         stone edge of the Bosphorus shore road and yali quays: inferred from photographs; the exact
                         wall height varies)
  piers                  OSM man_made=pier (areas as drawn; lines buffered to 5 m), deck 1.2 m above the sea, piles
                         implied by a dark skirt (observed outline, inferred height)
  ferry piers            OSM amenity=ferry_terminal areas: a small pavilion (6 m, cream walls, hipped grey roof) on the
                         pier, the typical Bosphorus 'iskele' building (observed position, inferred form)
  breakwaters            OSM man_made=breakwater, 8 m rubble mound to 2 m above the sea (observed line, inferred section)
Chunked in 2 km tiles, one LOD (walls are thin, they disappear naturally with distance; budget is small).
usage: python -m bosphorus23.waterfront23"""
from __future__ import annotations

import json

import numpy as np
from shapely.geometry import LineString, Polygon

from bosphorus.osmgeo import area_geom, line_geom, polys, xz
from bosphorus23.buildings23 import Mesh, flat_cap, hip_roof, lin, wall_band
from bosphorus23.glbw import write
from common import DATA_DIR

OUT = DATA_DIR / "bosphorus/v23/waterfront"
C0 = np.array([150.0, 80.0]); R = 7000.0; TILE = 2000.0


def main():
    sea_y = float(json.load(open(DATA_DIR / "bosphorus/water/water.json"))["sea_y"])
    g = np.load(DATA_DIR / "bosphorus/grid.npz"); sea = g["sea"]; x0, z0, st = float(g["x0"]), float(g["z0"]), float(g["step"])
    def is_sea(x, z):
        i = int(round((z - z0) / st)); j = int(round((x - x0) / st))
        return 0 <= i < sea.shape[0] and 0 <= j < sea.shape[1] and bool(sea[i, j])
    tiles = {}
    T = lambda x, z: tiles.setdefault((int(np.floor(x / TILE)), int(np.floor(z / TILE))), Mesh())
    stats = {"seawall_km": 0.0, "piers": 0, "pavilions": 0, "breakwaters": 0}
    stone = np.array([0.66, 0.63, 0.57]); quay = np.array([0.72, 0.71, 0.68])
    coast = json.load(open(DATA_DIR / "bosphorus/water/coastline.geojson", encoding="utf-8"))
    for f in coast["features"]:
        gm = f["geometry"]; lines = []
        def flat(c):
            if len(c) and isinstance(c[0], (int, float)): return None
            if len(c) and isinstance(c[0][0], (int, float)): lines.append(c); return None
            for k in c: flat(k)
        flat(gm["coordinates"])
        for L in lines:
            P = np.array([q[:2] for q in L], float)
            if len(P) < 2: continue
            for a, b in zip(P[:-1], P[1:]):
                m = (a + b) / 2
                if np.linalg.norm(m - C0) > R: continue
                d = b - a; Ln = np.linalg.norm(d)
                if Ln < 0.5: continue
                nrm = np.array([-d[1], d[0]]) / Ln
                if is_sea(*(m + nrm * 25)) and not is_sea(*(m - nrm * 25)): nrm = -nrm          # nrm points landwards
                elif is_sea(*(m + nrm * 25)) == is_sea(*(m - nrm * 25)): pass
                M = T(*m)
                # wall face (seaward) from sea_y-0.5 to sea_y+1.6
                V = [(a[0], sea_y - 0.5, a[1]), (b[0], sea_y - 0.5, b[1]), (b[0], sea_y + 1.6, b[1]), (a[0], sea_y + 1.6, a[1])]
                M.add("seawall", V, [0, 1, 2, 0, 2, 3] if np.cross(np.r_[d, 0][[0, 1, 2]], [0, 0, 1])[0] * 0 == 0 and facing(a, b, nrm) else [0, 2, 1, 0, 3, 2], None, stone)
                a2, b2 = a + nrm * 5, b + nrm * 5
                Vq = [(a[0], sea_y + 1.6, a[1]), (b[0], sea_y + 1.6, b[1]), (b2[0], sea_y + 1.6, b2[1]), (a2[0], sea_y + 1.6, a2[1])]
                M.add("quay", Vq, up_tris(Vq), None, quay)
                stats["seawall_km"] += Ln / 1000
    wf = json.load(open(DATA_DIR / "raw/osm/bosphorus23/waterfront.json", encoding="utf-8"))["elements"]
    for el in wf:
        t = el.get("tags", {}); kind = t.get("man_made") or t.get("amenity")
        if el["type"] != "way" or "geometry" not in el: continue
        P = xz(el["geometry"]); closed = len(P) > 3 and np.allclose(P[0], P[-1])
        if kind in ("pier", "ferry_terminal"):
            poly = Polygon(P) if closed else LineString(P).buffer(2.5, cap_style=2)
            if not poly.is_valid or poly.area < 8: continue
            c = np.array(poly.centroid.coords[0])
            if np.linalg.norm(c - C0) > R + 2000: continue
            M = T(*c)
            ring = np.array(poly.exterior.coords)[:-1]
            wall_band(M, "pier_skirt", ring, sea_y - 0.5, sea_y + 1.2, 1, 1, sea_y + 1.2, np.array([0.30, 0.29, 0.27]), 0)
            flat_cap(M, "pier_deck", poly, sea_y + 1.2, np.array([0.62, 0.60, 0.56]))
            stats["piers"] += 1
            if kind == "ferry_terminal" and closed and poly.area > 60:
                r = poly.minimum_rotated_rectangle; Rr = np.array(r.exterior.coords)[:4]
                e0, e1 = Rr[1] - Rr[0], Rr[2] - Rr[1]
                k = 0.55; rc = np.array(r.centroid.coords[0]); corners = rc + (Rr - rc) * k
                wall_band(M, "pavilion", corners, sea_y + 1.2, sea_y + 6.5, 1, 1, sea_y + 6.5, np.array([0.93, 0.89, 0.78]), 0)
                hip_roof(M, "pavilion_roof", rc, e0, np.linalg.norm(e0) * k, np.linalg.norm(e1) * k, sea_y + 6.5, np.array([0.36, 0.36, 0.38]), eave=1.2)
                stats["pavilions"] += 1
        elif kind == "breakwater":
            ls = LineString(P)
            if ls.length < 5: continue
            poly = ls.buffer(4.0, cap_style=1); c = np.array(poly.centroid.coords[0]); M = T(*c)
            ring = np.array(poly.exterior.coords)[:-1]
            wall_band(M, "rubble", ring, sea_y - 0.5, sea_y + 2.0, 1, 1, sea_y + 2.0, np.array([0.55, 0.53, 0.50]), 0)
            flat_cap(M, "rubble", poly, sea_y + 2.0, np.array([0.58, 0.56, 0.52]))
            stats["breakwaters"] += 1
    mats = [dict(name=n, color=[1, 1, 1, 1], rough=r) for n, r in (("seawall", 0.9), ("quay", 0.9), ("pier_skirt", 0.9), ("pier_deck", 0.85),
                                                                   ("pavilion", 0.8), ("pavilion_roof", 0.6), ("rubble", 0.95))]
    mi = {m["name"]: i for i, m in enumerate(mats)}
    OUT.mkdir(parents=True, exist_ok=True)
    out = []
    for (tx, tz), M in sorted(tiles.items()):
        name = f"w_{tx}_{tz}.glb"
        nb = write(OUT / name, [(name[:-4], M.prims(mi), {})], mats)
        out.append({"file": name, "bounds_xz": [tx * TILE, tz * TILE, (tx + 1) * TILE, (tz + 1) * TILE], "bytes": nb, "triangles": M.tris()})
    stats["seawall_km"] = round(stats["seawall_km"], 1)
    json.dump({"schema": "bounverse.waterfront.v1", "step": "23A", "frame": "campus-local metres, absolute", "sea_y": sea_y, "tiles": out, "stats": stats,
               "evidence": {"coastline": "observed (OSM natural=coastline)", "wall_height": "inferred 1.6 m above the sea", "piers": "observed outlines (OSM), inferred deck height",
                            "pavilions": "observed position (OSM ferry_terminal), inferred form"}, "sources": "OSM (ODbL)"},
              open(OUT / "waterfront23.json", "w"), indent=1)
    print(stats, round(sum(o["bytes"] for o in out) / 1e6, 2), "MB")


def facing(a, b, nrm):
    """wall quad winding so its normal points seawards (-nrm)"""
    d = b - a
    n_quad = np.array([d[1], -d[0]])          # normal of (a,b,b_up,a_up) in x/z for winding 0,1,2
    return np.dot(n_quad, -nrm) > 0


def up_tris(V):
    V = np.array(V); n = np.cross(V[1] - V[0], V[2] - V[0])
    return [0, 1, 2, 0, 2, 3] if n[1] > 0 else [0, 2, 1, 0, 3, 2]


if __name__ == "__main__":
    main()
