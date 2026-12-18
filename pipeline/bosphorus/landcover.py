"""Step 22A: land-cover albedo textures for the distant terrain chunks (one 256 x 256 JPEG per 1 km chunk, 3.9 m/px).

Classes from OSM landuse / natural / leisure (ODbL); where OSM has no polygon the class is inferred from the DSM:
canopy height (DSM - opened DSM) > 6 m and rough -> wooded, otherwise the default open land.  Roads (motorway /
trunk / primary) and building footprints are drawn on top.  Albedo values are distance-appropriate sRGB colours
(estimated from typical aerial imagery of the Bosphorus shores: dark broadleaf woods, terracotta and pale concrete
roofs, grey streets) with low-frequency noise so the chunks do not look flat; no lighting is baked in.
Writes data/bosphorus/landcover/<chunk>.jpg + landcover.json.        usage: python -m bosphorus.landcover"""
from __future__ import annotations

import json

import cv2
import numpy as np

from bosphorus.osmgeo import area_geom, elements, line_geom, polys
from common import DATA_DIR

OUT = DATA_DIR / "bosphorus"
RES = 256
# class -> (sRGB colour, priority)
CLS = {
    "default": ((96, 98, 78), 0), "urban": ((150, 142, 132), 1), "industrial": ((150, 146, 140), 1),
    "farm": ((122, 120, 90), 1), "grass": ((96, 104, 70), 2), "park": ((80, 98, 58), 3), "scrub": ((84, 90, 62), 3),
    "cemetery": ((66, 80, 54), 4), "wood": ((48, 62, 40), 5), "beach": ((176, 166, 142), 6), "rock": ((140, 134, 122), 6),
    "inland_water": ((48, 70, 78), 7),
}


def classify(t):
    lu, na, le = t.get("landuse"), t.get("natural"), t.get("leisure")
    if lu == "forest" or na == "wood":
        return "wood"
    if na in ("scrub", "heath"):
        return "scrub"
    if na == "grassland" or lu in ("grass", "meadow", "recreation_ground", "allotments", "orchard") or le in ("pitch", "golf_course"):
        return "grass"
    if le in ("park", "garden", "nature_reserve"):
        return "park"
    if lu == "cemetery":
        return "cemetery"
    if lu in ("residential", "commercial", "retail", "construction", "military"):
        return "urban"
    if lu == "industrial":
        return "industrial"
    if lu == "farmland":
        return "farm"
    if na == "beach":
        return "beach"
    if na == "bare_rock":
        return "rock"
    if na == "water":
        return "inland_water"
    return None


def main():
    man = json.load(open(OUT / "terrain/chunks.json"))
    g = np.load(OUT / "grid.npz")
    x0, z0, st = float(g["x0"]), float(g["z0"]), float(g["step"])
    canopy = (g["dsm"] - g["dtm"]).astype(np.float32)
    areas = []
    for el in elements("landcover"):
        c = classify(el.get("tags", {}))
        if c:
            for p in polys(area_geom(el)):
                areas.append((CLS[c][1], c, p))
    areas.sort(key=lambda a: a[0])
    roads = [(line_geom(el), el["tags"].get("highway")) for el in elements("roads") if line_geom(el) is not None]
    bld = []
    for el in elements("buildings"):
        for p in polys(area_geom(el)):
            bld.append((p, el.get("tags", {})))
    print(len(areas), "land-cover polygons", len(roads), "roads", len(bld), "buildings")
    from shapely.strtree import STRtree
    from shapely.geometry import box
    ta = STRtree([a[2] for a in areas]) if areas else None
    tb = STRtree([b[0] for b in bld]) if bld else None
    tr = STRtree([r[0] for r in roads]) if roads else None
    (OUT / "landcover").mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(22)
    out = {}
    for ch in man["chunks"]:
        bx0, bz0, bx1, bz1 = ch["bounds_xz"]
        s = RES / (bx1 - bx0)
        tf = lambda P: np.round((np.asarray(P)[:, :2] - [bx0, bz0]) * s).astype(np.int32)
        img = np.zeros((RES, RES, 3), np.float32)
        # DSM-inferred base: default open land / wooded canopy
        i0 = int(round((bz0 - z0) / st)); j0 = int(round((bx0 - x0) / st)); n = int(round((bx1 - bx0) / st))
        cp = canopy[i0:i0 + n + 1, j0:j0 + n + 1]
        cp = cv2.resize(cp, (RES, RES), interpolation=cv2.INTER_LINEAR) if cp.size else np.zeros((RES, RES), np.float32)
        wood = np.clip((cp - 4.0) / 6.0, 0, 1)[..., None]
        img[:] = np.array(CLS["default"][0], np.float32) * (1 - wood) + np.array(CLS["wood"][0], np.float32) * wood
        q = box(bx0, bz0, bx1, bz1)
        if ta is not None:
            for k in sorted(ta.query(q), key=lambda k: areas[k][0]):
                _, c, p = areas[k]
                col = np.array(CLS[c][0], np.float32)
                if c == "urban":                           # urban blocks keep some DSM canopy (street trees, gardens)
                    col = col * 1.0
                m = np.zeros((RES, RES), np.uint8)
                cv2.fillPoly(m, [tf(p.exterior.coords)], 1)
                for hole in p.interiors:
                    cv2.fillPoly(m, [tf(hole.coords)], 0)
                if c in ("urban", "industrial", "farm", "grass", "park"):
                    w = wood * (0.55 if c == "urban" else 0.8)
                    col_img = col * (1 - w) + np.array(CLS["wood"][0], np.float32) * w
                    img = np.where(m[..., None] > 0, col_img, img)
                else:
                    img[m > 0] = col
        if tr is not None:
            for k in tr.query(q):
                ls, hw = roads[k]
                wpx = max(1, int(round({"motorway": 22, "trunk": 18, "primary": 13}.get(hw, 10) * s)))
                cv2.polylines(img, [tf(ls.coords)], False, (104, 104, 102), wpx, cv2.LINE_AA)
        if tb is not None:
            for k in tb.query(q):
                p, t = bld[k]
                r = rng.random()
                roof = (150, 84, 64) if r < 0.45 else (172, 168, 160) if r < 0.85 else (120, 118, 116)
                cv2.fillPoly(img, [tf(p.exterior.coords)], roof, cv2.LINE_AA)
        # low-frequency variation (+-7 %) and fine grain (+-3 %)
        lf = cv2.resize(rng.normal(0, 1, (8, 8)).astype(np.float32), (RES, RES), interpolation=cv2.INTER_CUBIC)
        hf_ = cv2.GaussianBlur(rng.normal(0, 1, (RES, RES)).astype(np.float32), (0, 0), 1.2)
        img = img * (1 + 0.07 * lf[..., None] + 0.03 * hf_[..., None])
        name = f"{ch['id']}.jpg"
        cv2.imwrite(str(OUT / "landcover" / name), np.clip(img, 0, 255).astype(np.uint8)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 85])
        out[ch["id"]] = name
    info = {"resolution_px": RES, "metres_per_px": round(1000 / RES, 2), "classes": {k: list(v[0]) for k, v in CLS.items()},
            "sources": {"landcover": "OSM landuse/natural/leisure (ODbL)", "roads": "OSM highway motorway/trunk/primary (ODbL)",
                        "roofs": "OSM building footprints (ODbL); roof colours estimated (45 % terracotta, 40 % pale, 15 % grey)",
                        "canopy": "Copernicus DSM minus its 60 m opening (inferred woods where OSM has no polygon)"},
            "chunks": out}
    json.dump(info, open(OUT / "landcover/landcover.json", "w"), indent=1)
    print(len(out), "textures")


if __name__ == "__main__":
    main()
