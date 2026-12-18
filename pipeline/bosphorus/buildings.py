"""Step 22A: instanced buildings of the Bosphorus shores from OSM footprints (ODbL).

Each footprint -> its minimum rotated rectangle -> one instance of a unit box (walls) and, for pitched roofs, one
instance of a unit hip cap (roof).  Only footprints in the visible area (viewshed, dilated) and outside the campus
terrain rectangle are kept; batches are 2 km tiles for culling.
Height (per building, in order of evidence):  observed = OSM height / building:levels x 3.1 m (+ roof);
estimated = DSM minus the opened DSM at the footprint (Copernicus, 30 m, clipped 4-45 m); inferred = storeys from the footprint area (<120 m2: 2-3, <400 m2: 4-6, larger: 5-8) x 3.1 m.
Ground: the terrain surface (terrain_heights.npz) at the centroid, sunk 1.5 m.  Colours: OSM building:colour /
roof:colour where tagged, else estimated Istanbul palette (pale plaster, cream, ochre, light grey walls; 55 %
terracotta hipped roofs on buildings under 5 storeys).
Instance layout (Float32, stride 10): x y z yaw sx sy sz r g b  (sRGB 0-1).  Box / cap geometry origin = base centre.
Writes data/bosphorus/buildings/*.bin + buildings.json.   usage: python -m bosphorus.buildings"""
from __future__ import annotations

import json
import math
import re

import numpy as np

from bosphorus.osmgeo import area_geom, elements, polys
from common import DATA_DIR, PROCESSED_DIR

OUT = DATA_DIR / "bosphorus"
TILE = 2000.0
WALLS = [(0.78, 0.76, 0.70), (0.82, 0.80, 0.74), (0.76, 0.68, 0.56), (0.70, 0.70, 0.68), (0.70, 0.62, 0.52), (0.80, 0.72, 0.62),
         (0.62, 0.64, 0.64), (0.74, 0.60, 0.50)]
ROOFS = [(0.58, 0.31, 0.24), (0.62, 0.36, 0.27), (0.52, 0.30, 0.25)]


def colour(v):
    named = {"white": (0.9, 0.9, 0.88), "yellow": (0.86, 0.78, 0.5), "red": (0.6, 0.3, 0.25), "grey": (0.6, 0.6, 0.6),
             "gray": (0.6, 0.6, 0.6), "brown": (0.45, 0.33, 0.25), "beige": (0.85, 0.78, 0.65), "pink": (0.86, 0.68, 0.66)}
    if not v:
        return None
    v = v.strip().lower()
    if v in named:
        return named[v]
    m = re.fullmatch(r"#?([0-9a-f]{6})", v)
    if m:
        h = m.group(1)
        return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return None


def num(v):
    try:
        return float(str(v).split(";")[0].replace("m", "").strip())
    except Exception:
        return None


def main():
    g = np.load(OUT / "grid.npz")
    th = np.load(OUT / "terrain_heights.npz")["y"]
    x0, z0, st = float(g["x0"]), float(g["z0"]), float(g["step"])
    ndsm = (g["dsm"] - g["dtm"]).astype(np.float32)
    import cv2
    vis = cv2.dilate(g["vis"].astype(np.uint8), np.ones((5, 5), np.uint8)) > 0   # roofs show above ground cells that are hidden
    hf = np.load(PROCESSED_DIR / "heightfield.npz")
    cx0, cz0 = float(hf["x0"]), float(hf["z0"]); cx1 = cx0 + float(hf["step"]) * (hf["y"].shape[1] - 1)
    cz1 = cz0 + float(hf["step"]) * (hf["y"].shape[0] - 1)
    from bosphorus.osmgeo import campus_keepout, ground_y
    KO = campus_keepout()
    rng = np.random.default_rng(2201)
    rows, stats = {}, {"observed": 0, "estimated": 0, "inferred": 0, "skipped_invisible": 0, "skipped_campus": 0}
    seen = set()
    for el in elements("buildings"):
        if el["id"] in seen:
            continue
        seen.add(el["id"])
        t = el.get("tags", {})
        for p in polys(area_geom(el)):
            if p.area < 12:
                continue
            c = p.centroid
            if KO.intersects(p):                      # the app's own campus (playable area + its buildings)
                stats["skipped_campus"] += 1; continue
            i = int(round((c.y - z0) / st)); j = int(round((c.x - x0) / st))
            near = (c.x - 150) ** 2 + (c.y - 80) ** 2 < 1500 ** 2       # slopes right below the campus: keep regardless of the 20 m viewshed
            if not (0 <= i < vis.shape[0] and 0 <= j < vis.shape[1]) or not (vis[i, j] or near):
                stats["skipped_invisible"] += 1; continue
            r = p.minimum_rotated_rectangle
            P = np.array(r.exterior.coords)[:4]
            e0, e1 = P[1] - P[0], P[2] - P[1]
            L0, L1 = np.linalg.norm(e0), np.linalg.norm(e1)
            yaw = -math.atan2(e0[1], e0[0])              # three.js yaw about +Y: x' = cos*x + sin*z ...
            sx, sz = L0, L1
            # area-preserving shrink: rectangle area vs footprint area
            k = math.sqrt(max(0.35, min(1.0, p.area / max(r.area, 1e-6))))
            sx *= k; sz *= k
            h = num(t.get("height"))
            lv = num(t.get("building:levels"))
            if h:
                ev = "observed"
            elif lv:
                h = lv * 3.1 + 0.6; ev = "observed"
            else:
                a = ndsm[max(0, i - 1):i + 2, max(0, j - 1):j + 2]
                hh = float(np.percentile(a, 75)) if a.size else 0
                if hh >= 4.0:
                    h = min(45.0, hh); ev = "estimated"
                else:                                   # inferred: Istanbul shore typology by footprint area
                    a = p.area
                    lv = rng.integers(2, 4) if a < 120 else rng.integers(4, 7) if a < 400 else rng.integers(5, 9)
                    h = float(lv) * 3.1 + 0.6; ev = "inferred"
            stats[ev] += 1
            gy = float(min(ground_y(xx, zz)[0] for xx, zz in list(P[:4]))) - 0.5   # lowest corner of the rectangle
            wall = colour(t.get("building:colour")) or WALLS[rng.integers(len(WALLS))]
            wall = tuple(np.clip(np.array(wall) * rng.uniform(0.92, 1.05), 0, 1))
            tile = (int((c.x - x0) // TILE), int((c.y - z0) // TILE))
            R = rows.setdefault(tile, {"walls": [], "roofs": []})
            pitched = t.get("roof:shape") in ("hipped", "gabled", "pyramidal") or (
                t.get("roof:shape") is None and h < 16 and rng.random() < 0.55)
            R["walls"].append([c.x, gy, c.y, yaw, sx, h + 1.5, sz, *wall])
            if pitched:
                roof = colour(t.get("roof:colour")) or ROOFS[rng.integers(len(ROOFS))]
                rh = min(sx, sz) * 0.28
                R["roofs"].append([c.x, gy + h + 1.5, c.y, yaw, sx * 1.04, rh, sz * 1.04, *roof])
    (OUT / "buildings").mkdir(parents=True, exist_ok=True)
    batches = []
    for (tx, tz), R in sorted(rows.items()):
        for kind in ("walls", "roofs"):
            if not R[kind]:
                continue
            a = np.array(R[kind], np.float32)
            name = f"{kind}_{tx}_{tz}.bin"
            a.tofile(OUT / "buildings" / name)
            batches.append({"file": name, "geometry": "box" if kind == "walls" else "hip", "stride": 10, "count": int(len(a)),
                            "bounds_xz": [x0 + tx * TILE, z0 + tz * TILE, x0 + (tx + 1) * TILE, z0 + (tz + 1) * TILE]})
    info = {"layout": "Float32 x y z yaw sx sy sz r g b (sRGB 0-1); yaw radians about +Y; geometry origin at base centre",
            "geometries": {"box": "unit cube, base at y=0 (walls, flat roof)", "hip": "unit square pyramid / hip cap, base at y=0"},
            "height_evidence": stats, "batches": batches,
            "instances": {"walls": sum(b["count"] for b in batches if b["geometry"] == "box"),
                          "roofs": sum(b["count"] for b in batches if b["geometry"] == "hip")},
            "source": "OSM building footprints (ODbL) within the campus viewshed"}
    json.dump(info, open(OUT / "buildings/buildings.json", "w"), indent=1)
    print(info["instances"], stats)


if __name__ == "__main__":
    main()
