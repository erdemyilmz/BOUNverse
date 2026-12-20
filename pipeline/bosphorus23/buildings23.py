"""Step 23A: Istanbul building families for the distant Bosphorus (replaces the 22A instanced boxes).

Same footprints and height evidence as 22A (Overture / OSM, ODbL; observed / estimated / inferred), now:
  * real footprint walls (simplified to <= 10 corners) instead of the minimum rectangle (lod0),
  * one of five architectural families per building, each with its own procedural facade texture (facades23):
  * inferred heights inside the Bosphorus foreshore / back-view zones (700 m from the water) are low-rise (2-4 storeys)
    with mostly pitched tile roofs, as the 1983 Bosphorus Law limits them (zone width approximate, inferred);
      yali              within 45 m of the water (20 m sea grid), <= 15 m high, 60-1500 m2, or named yali / kosk in OSM (observed)
      traditional       < 10 m high and < 250 m2 (2-3 storey houses, shutters, hipped tile roofs)
      apartment_old     10-19 m (1950s-80s apartments; 60 % hipped tile roofs, otherwise flat)
      apartment_modern  >= 19 m, or 10-19 m with 40 % probability (flat roofs, continuous balconies)
      civic             OSM school / university / commercial / industrial / office / retail / hospital ...
    (family thresholds inferred from typical Bosphorus street views; per-building family is recorded as
     'observed' only for the OSM-tagged civic and named heritage cases)
  * Istanbul palette: white, cream, ochre, pale pink, salmon, pale yellow, grey-blue; ox-blood red only on yalis,
  * hipped terracotta roofs with eaves (yali eaves 1.0 m), flat roofs with roof-top clutter (solar water heaters,
    water tanks, stair housings: inferred, lod0 only), ground-floor shop / door band below the upper storeys,
  * night emissive facades (lit windows; emissive off by day, values in material extras).
Chunks: 1 km tiles aligned with the terrain chunks.  LODs (published only where the playable campus can select them):
  lod0  textured, footprint walls, ground band, roofs, roof clutter      (chunk within 2.5 km + 600 m campus extent)
  lod1  textured, rectangle walls, roofs                                   (within 5 km + 600 m)
  lod2  untextured vertex-colour rectangles + roofs (the 22A look, merged) (everything)
usage: python -m bosphorus23.buildings23"""
from __future__ import annotations

import json
import math

import cv2
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import triangulate

from bosphorus.osmgeo import area_geom, campus_keepout, elements, ground_y, polys
from bosphorus23.facades23 import FAM
from bosphorus23.glbw import write
from common import DATA_DIR, PROCESSED_DIR

OUT = DATA_DIR / "bosphorus/v23/buildings"
CH = 1000.0
SHORE_ZONE_M = 700.0       # Bosphorus Law 2960 foreshore + back-view zones: low-rise, pitched tile roofs (zone width approximate)


def lin(c):
    c = np.clip(np.asarray(c, np.float64), 0, 1)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
CAMPUS_C = np.array([150.0, 80.0]); CAMPUS_R = 600.0
LOD_D = [2500, 5000, 9000]
PAL = {
    "yali": [(0.95, 0.94, 0.90), (0.94, 0.89, 0.76), (0.56, 0.24, 0.19), (0.94, 0.86, 0.62), (0.93, 0.80, 0.76), (0.72, 0.76, 0.79), (0.86, 0.70, 0.48)],
    "traditional": [(0.94, 0.89, 0.77), (0.93, 0.80, 0.76), (0.91, 0.68, 0.57), (0.94, 0.87, 0.64), (0.95, 0.94, 0.91), (0.88, 0.74, 0.54), (0.80, 0.86, 0.74), (0.76, 0.80, 0.83)],
    "apartment_old": [(0.95, 0.94, 0.91), (0.93, 0.88, 0.77), (0.86, 0.80, 0.70), (0.80, 0.80, 0.78), (0.91, 0.72, 0.62), (0.93, 0.86, 0.66)],
    "apartment_modern": [(0.96, 0.96, 0.94), (0.92, 0.91, 0.88), (0.84, 0.84, 0.83), (0.93, 0.87, 0.76), (0.94, 0.82, 0.72)],
    "civic": [(0.82, 0.82, 0.80), (0.92, 0.91, 0.88), (0.84, 0.79, 0.70)],
}
ROOF = [(0.66, 0.33, 0.24), (0.72, 0.40, 0.28), (0.58, 0.30, 0.22), (0.52, 0.31, 0.25), (0.46, 0.34, 0.29)]
CIVIC = {"school", "university", "college", "commercial", "industrial", "office", "retail", "hospital", "warehouse", "train_station",
         "public", "government", "hotel", "supermarket", "church", "synagogue", "stadium", "sports_hall", "kindergarten", "civic"}
SHED = {"shed", "roof", "garage", "garages", "hut", "kiosk", "cabin", "carport", "greenhouse"}


def num(v):
    try: return float(str(v).split(";")[0].replace("m", "").strip())
    except Exception: return None


class Mesh:
    def __init__(self): self.p = {}
    def add(self, mat, V, F, UV=None, C=None):
        b = self.p.setdefault(mat, [[], [], [], [], 0])
        V = np.asarray(V, np.float64); F = np.asarray(F, np.int64).reshape(-1, 3)
        V = V[F.ravel()]; Fn = np.arange(len(V))
        if UV is not None: UV = np.asarray(UV, np.float64)[F.ravel()]
        if C is not None: C = np.tile(np.asarray(C, np.float64)[None], (len(V), 1)) if np.ndim(C) == 1 else np.asarray(C)[F.ravel()]
        b[0].append(V); b[1].append(Fn + b[4]); b[2].append(UV if UV is not None else np.zeros((len(V), 2))); b[3].append(C if C is not None else np.ones((len(V), 3))); b[4] += len(V)
    def tris(self):
        return sum(b[4] for b in self.p.values()) // 3
    def prims(self, mi):
        out = []
        for m, b in self.p.items():
            V = np.concatenate(b[0]).astype(np.float32); I = np.concatenate(b[1])
            T = V.reshape(-1, 3, 3); f = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); f /= np.maximum(np.linalg.norm(f, axis=1, keepdims=True), 1e-9)
            # weld identical vertices (same position / uv / colour / normal) to cut size
            N = np.repeat(f, 3, 0); UV = np.concatenate(b[2]); C = np.concatenate(b[3])
            key = np.round(np.c_[V, N * 100, UV * 512, C * 255]).astype(np.int64)
            _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
            out.append({"pos": V[first], "idx": inv.ravel().astype(np.uint32), "nrm": N[first].astype(np.float32),
                        "uv": UV[first].astype(np.float32), "col": lin(C[first]), "mat": mi[m]})   # palette is sRGB; COLOR_0 is linear
        return out


def wall_band(M, mat, ring, y0, y1, tile_w, tile_h, vref, col, u0, flip_v=True):
    """quads along a closed ring (outward-wound), u = running metres / tile_w, v = (vref - y) / tile_h"""
    s = u0
    c = ring.mean(0)
    for a, b in zip(ring, np.roll(ring, -1, 0)):
        L = float(np.hypot(*(b - a)))
        if L < 0.3: continue
        n = np.array([b[1] - a[1], -(b[0] - a[0])])          # candidate outward normal in x/z
        if np.dot(n, (a + b) / 2 - c) < 0: a, b = b, a
        V = [(a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y1, b[1]), (a[0], y1, a[1])]
        UV = [(s / tile_w, (vref - y0) / tile_h), ((s + L) / tile_w, (vref - y0) / tile_h), ((s + L) / tile_w, (vref - y1) / tile_h), (s / tile_w, (vref - y1) / tile_h)]
        M.add(mat, V, [0, 2, 1, 0, 3, 2], UV, col)
        s += L


def hip_roof(M, mat, rect_c, ax, sx, sz, y, col, pitch=0.30, eave=0.5, uv_tile=4.0):
    ax = ax / np.linalg.norm(ax); ay = np.array([-ax[1], ax[0]])
    if sx < sz: sx, sz, ax, ay = sz, sx, ay, -ax
    hx, hz = sx / 2 + eave, sz / 2 + eave
    rh = pitch * sz / 2 * 2 * 0.95; rl = max(0.0, hx - hz)
    P = lambda u, v, yy: (rect_c[0] + ax[0] * u + ay[0] * v, yy, rect_c[1] + ax[1] * u + ay[1] * v)
    e = [P(-hx, -hz, y - eave * pitch), P(hx, -hz, y - eave * pitch), P(hx, hz, y - eave * pitch), P(-hx, hz, y - eave * pitch)]
    r0, r1 = P(-rl, 0, y + rh), P(rl, 0, y + rh)
    V = e + [r0, r1]
    F = [0, 1, 5, 0, 5, 4, 2, 3, 4, 2, 4, 5, 1, 2, 5, 3, 0, 4]     # long sides (trapezoids) + hip ends
    V = np.array(V)
    M.add(mat, V, F, V[:, [0, 2]] / uv_tile, col)


def flat_cap(M, mat, poly, y, col, uv_tile=8.0):
    tri = [t for t in triangulate(poly) if poly.contains(t.representative_point())]
    for t in tri:
        P = np.array(t.exterior.coords)[:3]
        V = np.c_[P[:, 0], np.full(3, y), P[:, 1]]
        nrm = np.cross(V[1] - V[0], V[2] - V[0])
        F = [0, 1, 2] if nrm[1] > 0 else [0, 2, 1]
        M.add(mat, V, F, P / uv_tile, col)


def box(M, mat, c, hx, hz, y0, y1, yaw, col):
    ca, sa = math.cos(yaw), math.sin(yaw)
    pts = [(c[0] + ca * x - sa * z, c[1] + sa * x + ca * z) for x, z in ((-hx, -hz), (hx, -hz), (hx, hz), (-hx, hz))]
    V = [(p[0], y, p[1]) for y in (y0, y1) for p in pts]
    F = [4, 5, 6, 4, 6, 7] + sum([[k, k + 1 if k < 3 else 0, 4 + (k + 1 if k < 3 else 0), k, 4 + (k + 1 if k < 3 else 0), 4 + k] for k in range(4)], [])
    # make outward: test with centre
    V = np.array(V); F = np.array(F).reshape(-1, 3); cen = V.mean(0)
    for i, f in enumerate(F):
        n = np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]])
        if np.dot(n, V[f].mean(0) - cen) < 0: F[i] = f[[0, 2, 1]]
    M.add(mat, V, F.ravel(), None, col)


def main():
    g = np.load(DATA_DIR / "bosphorus/grid.npz")
    x0, z0, st = float(g["x0"]), float(g["z0"]), float(g["step"])
    ndsm = (g["dsm"] - g["dtm"]).astype(np.float32)
    vis = cv2.dilate(g["vis"].astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    seadist = cv2.distanceTransform((~g["sea"]).astype(np.uint8), cv2.DIST_L2, 5) * st
    KO = campus_keepout()
    rng = np.random.default_rng(2301)
    # named heritage buildings (yali / kosk) from the 23A OSM layer
    herit = []
    try:
        for el in json.load(open(DATA_DIR / "raw/osm/bosphorus23/heritage.json", encoding="utf-8"))["elements"]:
            p = area_geom(el)
            if p is not None: herit.append((p, el.get("tags", {}).get("name", "")))
    except FileNotFoundError:
        pass
    from shapely.strtree import STRtree
    htree = STRtree([h[0] for h in herit]) if herit else None
    recs = []; stats = {"observed": 0, "estimated": 0, "inferred": 0}; fam_n = {}; fam_ev = {"observed": 0, "inferred": 0}
    seen = set()
    for el in elements("buildings"):
        if el["id"] in seen: continue
        seen.add(el["id"]); t = el.get("tags", {})
        bt = t.get("building", "yes")
        if bt == "mosque" or t.get("amenity") == "place_of_worship" and t.get("religion") == "muslim":
            continue                                          # mosques come from the landmark set
        for p in polys(area_geom(el)):
            if p.area < 12: continue
            c = p.centroid
            if KO.intersects(p): continue
            i = int(round((c.y - z0) / st)); j = int(round((c.x - x0) / st))
            near = (c.x - 150) ** 2 + (c.y - 80) ** 2 < 1500 ** 2
            if not (0 <= i < vis.shape[0] and 0 <= j < vis.shape[1]) or not (vis[i, j] or near): continue
            h = num(t.get("height")); lv = num(t.get("building:levels"))
            if h: ev = "observed"
            elif lv: h = lv * 3.1 + 0.6; ev = "observed"
            else:
                a = ndsm[max(0, i - 1):i + 2, max(0, j - 1):j + 2]; hh = float(np.percentile(a, 75)) if a.size else 0
                if hh >= 4.0: h = min(45.0, hh); ev = "estimated"
                else:
                    ar = p.area
                    if seadist[i, j] < SHORE_ZONE_M:   # Bosphorus foreshore / back-view zones: low-rise by law (inferred)
                        l_ = rng.integers(2, 4) if ar < 250 else rng.integers(3, 5)
                    else:
                        l_ = rng.integers(2, 4) if ar < 120 else rng.integers(3, 6) if ar < 400 else rng.integers(4, 8)
                    h = float(l_) * 3.1 + 0.6; ev = "inferred"
            stats[ev] += 1
            sd = float(seadist[i, j])
            named = None
            if htree is not None:
                for k in htree.query(p):
                    if herit[k][0].intersects(p) and any(w in herit[k][1].lower() for w in ("yal", "köşk", "kosk", "kasr")): named = herit[k][1]; break
            if bt in SHED: fam = "shed"; fev = "observed"
            elif bt in CIVIC or t.get("amenity") in ("school", "university", "hospital"): fam = "civic"; fev = "observed"
            elif named or (sd < 45 and h <= 15 and 60 <= p.area <= 1500): fam = "yali"; fev = "observed" if named else "inferred"
            elif h < 10 and p.area < 250: fam = "traditional"; fev = "inferred"
            elif h >= 19: fam = "apartment_modern"; fev = "inferred"
            elif h >= 10: fam = "apartment_old" if rng.random() < 0.6 else "apartment_modern"; fev = "inferred"
            else: fam = "apartment_old"; fev = "inferred"
            fam_n[fam] = fam_n.get(fam, 0) + 1; fam_ev[fev] += 1
            ps = p.simplify(0.8, preserve_topology=True)
            if len(ps.exterior.coords) > 11: ps = ps.simplify(2.0, preserve_topology=True)
            if not ps.is_valid or ps.area < 10: ps = p.minimum_rotated_rectangle
            ring = np.array(ps.exterior.coords)[:-1]
            r = p.minimum_rotated_rectangle; R = np.array(r.exterior.coords)[:4]
            e0, e1 = R[1] - R[0], R[2] - R[1]
            k_ = math.sqrt(max(0.35, min(1.0, p.area / max(r.area, 1e-6))))
            rc = np.array(r.centroid.coords[0])
            corners = rc + (R - rc) * k_
            gys = ground_y(ring[:, 0], ring[:, 1])
            gmin, gmax = float(gys.min()), float(gys.max())
            pal = PAL.get(fam, PAL["civic"])
            wall = np.array(colour_tag(t.get("building:colour")) or pal[rng.integers(len(pal))]) * rng.uniform(0.94, 1.04)
            if fam != "yali" or wall[0] - wall[2] < 0.25: wall = wall * 0.6 + np.array([0.90, 0.89, 0.86]) * 0.4   # distance-weathered pastels
            if fam == "yali": pitched = True
            elif fam == "traditional": pitched = rng.random() < 0.9
            elif fam == "apartment_old": pitched = rng.random() < (0.85 if sd < SHORE_ZONE_M else 0.65)
            elif fam == "apartment_modern": pitched = t.get("roof:shape") in ("hipped", "gabled", "pyramidal") or rng.random() < (0.5 if sd < SHORE_ZONE_M else 0.12)
            elif fam == "shed": pitched = False
            else: pitched = t.get("roof:shape") in ("hipped", "gabled", "pyramidal")
            roof = np.array(colour_tag(t.get("roof:colour")) or ROOF[rng.integers(len(ROOF))]) * rng.uniform(0.92, 1.05)
            recs.append(dict(c=(c.x, c.y), poly=ps, ring=ring, corners=corners, ax=e0, sx=float(np.linalg.norm(e0) * k_), sz=float(np.linalg.norm(e1) * k_), rc=rc,
                             h=float(h), gmin=gmin, gmax=gmax, fam=fam, wall=np.clip(wall, 0, 1), roof=np.clip(roof, 0, 1), pitched=pitched,
                             u0=float(rng.uniform(0, 50)), ev=ev, seed=int(rng.integers(1 << 30))))
    print(len(recs), "buildings", stats, fam_n)
    # ---- materials ----
    mats, mi = [], {}
    def mat(name, **kw):
        mi[name] = len(mats); mats.append(dict(name=name, **kw))
    for f in FAM:
        for band in ("upper", "ground"):
            mat(f"{f}_{band}", color=[1, 1, 1, 1], rough=0.85, tex=f"../tex/{f}_{band}.jpg", etex=f"../tex/{f}_{band}_night.jpg",
                emissive=[0, 0, 0], extras={"night_emissive": [1, 1, 1], "night_emissive_strength": 1.0, "family": f})
    mat("roof_tile", color=[1, 1, 1, 1], rough=0.8, tex="../tex/roof_tile.jpg")
    mat("roof_flat", color=[1, 1, 1, 1], rough=0.9, tex="../tex/roof_flat.jpg")
    mat("plain", color=[1, 1, 1, 1], rough=0.85)
    mat("clutter", color=[1, 1, 1, 1], rough=0.6, metal=0.1)
    # ---- chunks ----
    groups = {}
    for b in recs:
        key = (int(math.floor(b["c"][0] / CH)), int(math.floor(b["c"][1] / CH)))
        groups.setdefault(key, []).append(b)
    (OUT / "chunks").mkdir(parents=True, exist_ok=True)
    chunks = []; tot = {"lod0": [0, 0], "lod1": [0, 0], "lod2": [0, 0]}
    for (cx, cz), bs in sorted(groups.items()):
        cc = np.array([(cx + 0.5) * CH, (cz + 0.5) * CH])
        d = max(0.0, float(np.linalg.norm(cc - CAMPUS_C)) - CAMPUS_R - CH * 0.71)
        lmin = next((k for k, x in enumerate(LOD_D) if d < x), 2)
        lmin = min(lmin, 2)
        entry = {"id": f"b_{cx}_{cz}", "bounds_xz": [cx * CH, cz * CH, (cx + 1) * CH, (cz + 1) * CH], "buildings": len(bs), "lods": {}}
        for lod in range(lmin, 3):
            M = Mesh()
            for b in bs:
                build(M, b, lod)
            name = f"b_{cx}_{cz}_lod{lod}.glb"
            n = write(OUT / "chunks" / name, [(f"b_{cx}_{cz}_lod{lod}", M.prims(mi), {"lod": lod})], mats)
            entry["lods"][f"lod{lod}"] = {"file": f"chunks/{name}", "bytes": n, "triangles": M.tris()}
            tot[f"lod{lod}"][0] += n; tot[f"lod{lod}"][1] += M.tris()
        chunks.append(entry)
    info = {"schema": "bounverse.distant-buildings.v2", "step": "23A",
            "frame": "campus-local metres, absolute positions; chunks of 1 km aligned with terrain chunks",
            "lod_rule": "per chunk: lodK where K = first index with distance(camera, chunk centre) < lod_distance_m[K] (as terrain); only the LODs the playable campus can select are published (minimum lod per chunk listed)",
            "lod_distance_m": LOD_D + [1e9], "families": fam_n, "family_evidence": fam_ev, "height_evidence": stats,
            "buildings": len(recs), "chunks": chunks, "totals": {k: {"MB": round(v[0] / 1e6, 2), "triangles": v[1]} for k, v in tot.items()},
            "textures": "tex/*.jpg (shared, relative URIs from chunks/); *_night.jpg are emissive maps (emissiveFactor 0 by day; at night set emissive = (1,1,1) x night_emissive_strength)",
            "sources": "footprints Overture Maps / OSM (ODbL); heights: OSM tags (observed), Copernicus DSM-DTM (estimated), footprint-area typology (inferred); families and palette inferred",
            "replaces": "buildings/*.bin instanced boxes (22A)"}
    json.dump(info, open(OUT / "buildings23.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(info["totals"])


def colour_tag(v):
    named = {"white": (0.95, 0.95, 0.93), "yellow": (0.93, 0.85, 0.55), "red": (0.62, 0.30, 0.24), "grey": (0.7, 0.7, 0.7), "gray": (0.7, 0.7, 0.7),
             "brown": (0.5, 0.36, 0.27), "beige": (0.9, 0.83, 0.7), "pink": (0.92, 0.75, 0.73), "cream": (0.94, 0.89, 0.76)}
    if not v: return None
    v = v.strip().lower()
    if v in named: return named[v]
    import re
    m = re.fullmatch(r"#?([0-9a-f]{6})", v)
    return tuple(int(m.group(1)[i:i + 2], 16) / 255 for i in (0, 2, 4)) if m else None


STONE = np.array([0.60, 0.57, 0.51])   # sRGB (Mesh.prims linearises)


def rng_col(b):
    return 0.85 + 0.3 * ((hash(b["u0"]) % 97) / 97.0)


def build(M, b, lod):
    fam = b["fam"]; h = b["h"]; base = b["gmin"] - 1.0; top = b["gmax"] + h
    wall = b["wall"]
    if lod == 2 or fam == "shed":
        ring = b["corners"]
        col = wall * (0.82 if fam != "shed" else 0.9)               # windows darken the far facade on average
        wall_band(M, "plain", ring, base, top, 1, 1, top, col, 0)
        if b["pitched"]: hip_roof(M, "plain", b["rc"], b["ax"], b["sx"], b["sz"], top, b["roof"] * 0.95, eave=0.3)
        else: flat_cap(M, "plain", Polygon(ring), top, col * 0.85)
        return
    F = FAM[fam]; tw, th = 4 * F["bay"], 4 * F["st"]
    ring = b["ring"] if lod == 0 else b["corners"]
    if b["gmax"] - base > 2.5:         # hillside: stone retaining plinth / terrace wall below the uphill ground line (inferred)
        wall_band(M, "plain", ring, base, b["gmax"] - 0.4, 1, 1, top, STONE * rng_col(b), 0)
        base = b["gmax"] - 0.4
    gtop = min(top, base + 3.4)
    if lod == 0 and h > 5.0:
        wall_band(M, f"{fam}_ground", ring, base, gtop, tw, 3.4, gtop, wall, b["u0"])
        wall_band(M, f"{fam}_upper", ring, gtop, top, tw, th, top, wall, b["u0"])
    else:
        wall_band(M, f"{fam}_upper", ring, base, top, tw, th, top, wall, b["u0"])
    if b["pitched"]:
        hip_roof(M, "roof_tile", b["rc"], b["ax"], b["sx"], b["sz"], top, b["roof"], eave=1.0 if fam == "yali" else 0.5)
    else:
        poly = b["poly"] if lod == 0 else Polygon(b["corners"])
        flat_cap(M, "roof_flat", poly, top, np.array([0.62, 0.61, 0.59]) * (0.9 + 0.2 * ((b["seed"] % 7) / 7)))
        if lod == 0 and fam in ("apartment_modern", "apartment_old", "civic") and b["poly"].area > 60:
            rng = np.random.default_rng(b["seed"])
            yaw = -math.atan2(b["ax"][1], b["ax"][0])
            for _ in range(int(rng.integers(1, 4))):                       # solar water heaters: panel + white tank
                p = b["poly"].representative_point(); off = rng.uniform(-0.3, 0.3, 2) * np.array([b["sx"], b["sz"]])
                c = (p.x + off[0], p.y + off[1])
                if not b["poly"].buffer(-1.5).contains(Polygon([(c[0] - 1, c[1] - 1), (c[0] + 1, c[1] - 1), (c[0] + 1, c[1] + 1), (c[0] - 1, c[1] + 1)])): continue
                box(M, "clutter", c, 1.0, 0.9, top, top + 0.9, yaw, np.array([0.10, 0.14, 0.24]))
                box(M, "clutter", (c[0], c[1]), 0.9, 0.3, top + 0.9, top + 1.5, yaw, np.array([0.88, 0.88, 0.86]))
            if rng.random() < 0.7:                                           # stair housing
                p = b["poly"].representative_point()
                box(M, "clutter", (p.x, p.y), 1.6, 1.6, top, top + 2.4, yaw, b["wall"] * 0.95)


if __name__ == "__main__":
    main()
