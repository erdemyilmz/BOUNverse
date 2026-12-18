"""Step 22A: landmark meshes of the Bosphorus skyline, in the campus frame (absolute coordinates).

Distance-appropriate massing models built from OSM geometry (ODbL) and published dimensions; no textures, vertex
colours only.  Every element records its evidence (observed / estimated / inferred) in landmarks.json.

  bridges  : 15 July Martyrs (Bosphorus) Bridge, Fatih Sultan Mehmet Bridge, Yavuz Sultan Selim Bridge.
             Plan = the OSM man_made=bridge outline (axis + width, observed).  Clearance 64 m (observed, Wikipedia /
             Structurae / ICE), main spans 1074 / 1090 / 1408 m (observed), tower tops 165 m (15 July, observed),
             FSM 165 m (estimated: 105 m towers on ~60 m footings), YSS 322 m A-towers (observed, widely published).
             Towers sit symmetric about the deck's over-water midpoint (inferred).  Main cables = parabolas from the
             anchorages over the tower tops, sagging to 3 m above the deck mid-span (inferred); hangers omitted
             (sub-pixel beyond 400 m).
  fortresses: Rumeli Hisari (wall band = OSM outer ring minus inner ring), Anadolu Hisari (OSM outline); wall heights
             estimated (12 m / 8 m), towers from OSM building=tower footprints inside the walls, heights estimated
             (Saruca Pasha ~28 m, others ~22 m) with conical caps (observed restored lead cones).
  towers   : Camlica TV tower, 369 m (OSM height tag, observed); shaft / pod proportions estimated from photographs.
  mosques  : Grand Camlica Mosque (OSM outline; 6 minarets, 4 of 107 m, main dome ~72 m to the finial: published,
             observed), other visible mosques as generic proxies (box + dome + one minaret, inferred proportions).
usage: python -m bosphorus.landmarks"""
from __future__ import annotations

import json
import math

import numpy as np
import trimesh
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

from bosphorus.osmgeo import area_geom, elements, polys, xz
from common import DATA_DIR

OUT = DATA_DIR / "bosphorus"
SEA_Y = None
_G = None


def ground(x, z):
    g, th = _G
    i = int(np.clip(round((z - float(g["z0"])) / float(g["step"])), 0, th.shape[0] - 1))
    j = int(np.clip(round((x - float(g["x0"])) / float(g["step"])), 0, th.shape[1] - 1))
    return float(th[i, j])


def col(m, rgb):
    c = np.array(list(rgb) + [1.0]) * 255
    m.visual.vertex_colors = np.tile(c.astype(np.uint8), (len(m.vertices), 1))
    return m


def box_between(a, b, w, h_dir_up=True, d=None):
    """beam of square-ish section w x (d or w) from point a to b"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    v = b - a; L = np.linalg.norm(v)
    m = trimesh.creation.box((w, d or w, L))
    z = np.array([0, 0, 1.0]); vn = v / L
    R = trimesh.geometry.align_vectors(z, vn)
    m.apply_transform(R); m.apply_translation((a + b) / 2)
    return m


def extrude(poly, y0, h):
    m = trimesh.creation.extrude_polygon(poly, h)
    V = m.vertices.copy(); m.vertices = np.c_[V[:, 0], V[:, 2] + y0, V[:, 1]]
    m.invert() if m.volume < 0 else None
    return m


def suspension(name, outline, span, clearance, tower_top, colour, tower_shape="portal"):
    r = outline.minimum_rotated_rectangle
    P = np.array(r.exterior.coords)[:4]
    e = [P[1] - P[0], P[2] - P[1]]
    k = int(np.argmax([np.linalg.norm(v) for v in e]))
    ax = e[k] / np.linalg.norm(e[k]); width = float(np.linalg.norm(e[1 - k]))
    c = np.array(r.centroid.coords[0])
    half = float(np.linalg.norm(e[k])) / 2
    nrm = np.array([-ax[1], ax[0]])
    # over-water midpoint along the axis
    ss = np.linspace(-half, half, 400)
    wet = np.array([ground(*(c + s * ax)) <= SEA_Y + 0.5 for s in ss])
    mid = float(ss[wet].mean()) if wet.any() else 0.0
    deck = SEA_Y + clearance
    parts, ev = [], {}
    t0, t1 = mid - span / 2, mid + span / 2
    end0, end1 = -half, half
    def P3(s, y, o=0.0):
        q = c + s * ax + o * nrm
        return np.array([q[0], y, q[1]])
    y_end0 = max(ground(*(c + end0 * ax)) + 2, SEA_Y + 10); y_end1 = max(ground(*(c + end1 * ax)) + 2, SEA_Y + 10)
    # deck: approach ramps then the level main span
    pts = [(end0, y_end0), (t0, deck), (t1, deck), (end1, y_end1)]
    for (sa, ya), (sb, yb) in zip(pts[:-1], pts[1:]):
        if sb - sa < 1:
            continue
        parts.append(col(box_between(P3(sa, ya - 1.5), P3(sb, yb - 1.5), width, d=3.0), colour))
    # towers
    leg = 7.0 if tower_shape == "portal" else 9.0
    for s in (t0, t1):
        base = min(ground(*(c + s * ax)), deck - 5)
        base = max(base, SEA_Y - 2)
        for o in (-width / 2 - 1, width / 2 + 1):
            top_o = o * (0.15 if tower_shape == "A" else 1.0)
            parts.append(col(box_between(P3(s, base, o), P3(s, tower_top, top_o), leg, d=leg * 0.8), colour))
        if tower_shape == "portal":
            for yb in (deck - 4, (deck + tower_top) / 2, tower_top - 3):
                parts.append(col(box_between(P3(s, yb, -width / 2 - 1), P3(s, yb, width / 2 + 1), 4.0), colour))
    # main cables (parabola between towers, straight back-stays to the anchorages)
    for o in (-width / 2 + 1, width / 2 - 1):
        sag = tower_top - (deck + 3)
        pc = [P3(end0, y_end0 + 1, o)]
        for s in np.linspace(t0, t1, 41):
            u = (s - (t0 + t1) / 2) / (span / 2)
            pc.append(P3(s, deck + 3 + sag * u * u, o))
        pc.append(P3(end1, y_end1 + 1, o))
        for a, b in zip(pc[:-1], pc[1:]):
            parts.append(col(box_between(a, b, 1.2), colour))
    m = trimesh.util.concatenate(parts)
    ev = {"plan": "observed (OSM man_made=bridge outline)", "span_m": span, "clearance_m": clearance, "tower_top_campus_y": round(tower_top, 3), "tower_top_above_sea_m": round(tower_top - SEA_Y, 1),
          "deck_width_m": round(width, 1), "length_m": round(2 * half), "tower_positions": "inferred (symmetric about the over-water midpoint)"}
    return m, ev


def fortress(name, walls_poly, wall_h, towers, colour=(0.74, 0.70, 0.62)):
    parts = []
    for p in polys(walls_poly):
        # walls follow the slope: split into 40 m cells and extrude each from its own ground
        b = p.bounds
        for gx in np.arange(b[0], b[2], 20.0):
            for gz in np.arange(b[1], b[3], 20.0):
                q = p.intersection(Polygon([(gx, gz), (gx + 20, gz), (gx + 20, gz + 20), (gx, gz + 20)]))
                for qq in polys(q):
                    if qq.area < 0.5:
                        continue
                    cc = qq.centroid; y0 = ground(cc.x, cc.y)
                    parts.append(col(extrude(qq, y0 - 3, wall_h + 3), colour))
    for tp, th in towers:
        cc = tp.centroid; y0 = ground(cc.x, cc.y)
        parts.append(col(extrude(tp, y0 - 3, th + 3), colour))
        r = math.sqrt(tp.area / math.pi) * 1.05
        cone = trimesh.creation.cone(r, r * 1.4, sections=16)
        cone.apply_transform(trimesh.transformations.rotation_matrix(-math.pi / 2, [1, 0, 0]))
        cone.apply_translation([cc.x, y0 + th, cc.y])
        parts.append(col(cone, (0.45, 0.47, 0.50)))
    return trimesh.util.concatenate(parts)


def minaret(x, z, y0, h, r=2.2):
    m = trimesh.creation.cylinder(r, h * 0.88, sections=12); m.apply_transform(trimesh.transformations.rotation_matrix(-math.pi / 2, [1, 0, 0]))
    m.apply_translation([x, y0 + h * 0.44, z])
    cap = trimesh.creation.cone(r * 1.05, h * 0.12, sections=12); cap.apply_transform(trimesh.transformations.rotation_matrix(-math.pi / 2, [1, 0, 0]))
    cap.apply_translation([x, y0 + h * 0.88, z])
    gal = trimesh.creation.cylinder(r * 1.6, 1.2, sections=12); gal.apply_transform(trimesh.transformations.rotation_matrix(-math.pi / 2, [1, 0, 0]))
    gal.apply_translation([x, y0 + h * 0.7, z])
    return [col(m, (0.88, 0.87, 0.84)), col(cap, (0.42, 0.45, 0.48)), col(gal, (0.85, 0.84, 0.8))]


def mosque(poly, body_h, dome_top, minarets, n_min_h=None, detail=1):
    parts = []
    c = poly.centroid; y0 = ground(c.x, c.y)
    parts.append(col(extrude(poly.buffer(0).simplify(1.0), y0 - 2, body_h + 2), (0.86, 0.85, 0.82)))
    rr = poly.minimum_rotated_rectangle; P = np.array(rr.exterior.coords)[:4]
    side = min(np.linalg.norm(P[1] - P[0]), np.linalg.norm(P[2] - P[1]))
    rd = min(side * 0.36, max(4.0, dome_top - body_h))
    dome = trimesh.creation.icosphere(detail, rd); dome.vertices[:, 1] = np.maximum(dome.vertices[:, 1], 0)
    dome.vertices[:, 1] *= (dome_top - body_h) / rd
    dome.apply_translation([c.x, y0 + body_h, c.y])
    parts.append(col(dome, (0.48, 0.52, 0.56)))
    for k, h in enumerate(minarets):
        q = P[k % 4]; q = q + (np.array([c.x, c.y]) - q) * 0.04
        parts += minaret(q[0], q[1], y0, h)
    return parts


def pylon(x, z, H, base_w=16.0, top_w=3.0, arm=22.0):
    """lattice power-line pylon as 4 tapered legs in red / white aviation bands, bracing and two cross-arms"""
    y0 = ground(x, z); parts = []; nb = 7
    w = lambda t: base_w + (top_w - base_w) * t
    for b in range(nb):
        t0, t1 = b / nb, (b + 1) / nb
        c = (0.72, 0.22, 0.18) if b % 2 == 0 else (0.90, 0.90, 0.88)
        for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            a = [x + sx * w(t0) / 2, y0 + H * t0, z + sz * w(t0) / 2]; e = [x + sx * w(t1) / 2, y0 + H * t1, z + sz * w(t1) / 2]
            parts.append(col(box_between(a, e, 0.9), c))
        for (sx0, sz0), (sx1, sz1) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            a = [x + sx0 * w(t0) / 2, y0 + H * t0, z + sz0 * w(t0) / 2]; e = [x + sx1 * w(t1) / 2, y0 + H * t1, z + sz1 * w(t1) / 2]
            parts.append(col(box_between(a, e, 0.45), c))
    for t in (0.78, 0.93):
        parts.append(col(box_between([x - arm / 2, y0 + H * t, z], [x + arm / 2, y0 + H * t, z], 1.2), (0.90, 0.90, 0.88)))
    return trimesh.util.concatenate(parts)


def main():
    global SEA_Y, _G
    g = np.load(OUT / "grid.npz"); th = np.load(OUT / "terrain_heights.npz")
    _G = (g, th["y"]); SEA_Y = float(json.load(open(OUT / "water/water.json"))["sea_y"])
    (OUT / "landmarks").mkdir(parents=True, exist_ok=True)
    L = {el["id"]: el for el in elements("landmarks")}
    B = list(elements("buildings"))
    meshes, info = [], []

    def save(name, m, ev):
        f = OUT / "landmarks" / f"{name}.glb"
        m.export(f)
        b = m.bounds
        meshes.append({"file": f.name, "id": name, "triangles": int(len(m.faces)),
                       "bounds": [round(float(v), 1) for v in list(b[0]) + list(b[1])], "evidence": ev})
        print(name, len(m.faces), "tris")

    for wid, name, span, top, shape in ((403255158, "bridge_15july", 1074.0, 165.0, "portal"),
                                        (403376607, "bridge_fsm", 1090.0, 165.0, "portal"),
                                        (1011426485, "bridge_yss", 1408.0, 322.0, "A")):
        el = L.get(wid)
        if el is None:
            continue
        m, ev = suspension(name, area_geom(el), span, 64.0, SEA_Y + top, (0.80, 0.81, 0.80), shape)
        save(name, m, ev)
    # Rumeli Hisari: wall band = outer ring (closed) minus inner ring
    el = L.get(7318154)
    if el is not None:
        outer = [LineString(xz(mm["geometry"])) for mm in el["members"] if mm.get("role") == "outer" and mm.get("geometry")]
        inner = [LineString(xz(mm["geometry"])) for mm in el["members"] if mm.get("role") == "inner" and mm.get("geometry")]
        po = Polygon(list(outer[0].coords)); pi = Polygon(list(inner[0].coords))
        walls = po.buffer(0).symmetric_difference(pi.buffer(0)).buffer(0)
        if walls.area > 0.5 * po.buffer(0).area:      # rings did not nest as walls: use a 4 m band on the outer ring
            walls = po.buffer(0).difference(po.buffer(0).buffer(-4))
        hull = po.buffer(0).union(pi.buffer(0)).buffer(2)
        towers = []
        for b in B:
            t = b.get("tags", {})
            if t.get("building") in ("tower", "castle") or t.get("historic") == "tower" or t.get("man_made") == "tower":
                for p in polys(area_geom(b)):
                    if hull.contains(p.centroid) and p.area > 30:
                        towers.append((p, 28.0 if "Saruca" in t.get("name", "") else 22.0))
        save("rumeli_hisari", fortress("rumeli_hisari", walls, 12.0, towers),
             {"walls": "observed (OSM relation 7318154 rings)", "wall_height_m": [12, "estimated"],
              "towers": f"{len(towers)} OSM tower footprints (observed), heights estimated 22-28 m, conical caps observed"})
    el = L.get(13234926)
    if el is not None:
        p = area_geom(el)
        towers = []
        for b in B:
            t = b.get("tags", {})
            for q in polys(area_geom(b)):
                if p.buffer(15).contains(q.centroid) and (t.get("building") in ("tower", "castle") or t.get("historic")):
                    towers.append((q, 25.0))
        walls = p.difference(p.buffer(-2.5)) if p.area > 200 else p
        save("anadolu_hisari", fortress("anadolu_hisari", walls, 8.0, towers),
             {"walls": "observed (OSM relation 13234926)", "wall_height_m": [8, "estimated"], "towers": f"{len(towers)} footprints, 25 m estimated"})
    # Camlica TV tower
    el = L.get(722961117)
    if el is not None:
        p = area_geom(el); c = p.centroid; y0 = ground(c.x, c.y); H = 369.0
        parts = []
        sh = trimesh.creation.cone(14.0, 230.0, sections=24); sh.apply_transform(trimesh.transformations.rotation_matrix(-math.pi / 2, [1, 0, 0]))
        sh.apply_translation([c.x, y0, c.y]); parts.append(col(sh, (0.82, 0.83, 0.84)))
        core = trimesh.creation.cylinder(4.5, 200.0, sections=16); core.apply_transform(trimesh.transformations.rotation_matrix(-math.pi / 2, [1, 0, 0]))
        core.apply_translation([c.x, y0 + 100, c.y]); parts.append(col(core, (0.82, 0.83, 0.84)))
        pod = trimesh.creation.cylinder(12.0, 30.0, sections=24); pod.apply_transform(trimesh.transformations.rotation_matrix(-math.pi / 2, [1, 0, 0]))
        pod.apply_translation([c.x, y0 + 175, c.y]); parts.append(col(pod, (0.55, 0.62, 0.68)))
        ant = trimesh.creation.cylinder(1.6, H - 200, sections=8); ant.apply_transform(trimesh.transformations.rotation_matrix(-math.pi / 2, [1, 0, 0]))
        ant.apply_translation([c.x, y0 + 200 + (H - 200) / 2, c.y]); parts.append(col(ant, (0.75, 0.76, 0.78)))
        save("camlica_tv_tower", trimesh.util.concatenate(parts), {"height_m": [H, "observed (OSM height)"], "shape": "estimated proportions"})
    # Bosphorus 154 kV power-line crossing (Vaniköy - Etiler), Asian pylon: OSM node 2262228324, height 113 m (observed)
    save("pylon_vanikoy", pylon(*[float(v) for v in __import__("bosphorus.osmgeo", fromlist=["F"]).F.lonlat_to_xz(29.0592592, 41.0703087)], 113.0),
         {"position": "observed (OSM node 2262228324)", "height_m": [113, "observed (OSM height)"],
          "lattice": "simplified; red / white aviation bands observed in the 2005 campus photograph"})
    # Grand Camlica Mosque + other mosques visible from campus
    vis = g["vis"]
    parts_m = []
    el = L.get(7534888)
    if el is not None:
        p = area_geom(el)
        parts_m += mosque(Polygon(p.exterior.coords) if isinstance(p, Polygon) else p.convex_hull, 30.0, 72.0, [107.1, 107.1, 107.1, 107.1, 90.0, 90.0], detail=3)
    n_other = 0
    for el in L.values():
        t = el.get("tags", {})
        if t.get("building") != "mosque" or el["id"] == 7534888:
            continue
        for p in polys(area_geom(el)):
            c = p.centroid
            i = int(round((c.y - float(g["z0"])) / float(g["step"]))); j = int(round((c.x - float(g["x0"])) / float(g["step"])))
            if p.area < 120 or not (0 <= i < vis.shape[0] and 0 <= j < vis.shape[1]) or not vis[i, j]:
                continue
            side = math.sqrt(p.area)
            parts_m += mosque(p, min(14.0, 6 + side * 0.25), min(14.0, 6 + side * 0.25) + side * 0.35, [min(55.0, 20 + side * 0.9)])
            n_other += 1
    if parts_m:
        save("mosques", trimesh.util.concatenate(parts_m), {"grand_camlica": "observed outline (OSM relation 7534888); 6 minarets, 4 x 107.1 m, dome 72 m (published)",
                                                           "others": f"{n_other} visible OSM building=mosque footprints, proportions inferred"})
    json.dump({"meshes": meshes, "colours": "vertex colours (sRGB), no textures", "frame": "campus-local absolute"},
              open(OUT / "landmarks/landmarks.json", "w"), indent=1)


if __name__ == "__main__":
    main()
