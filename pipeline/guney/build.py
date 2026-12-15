"""Güney Meydan: build plants, furniture and hardscape GLBs plus contract areas/structures from placements.json.

Outputs
  frontend/public/campus/models/guney/{plants,furniture,hardscape}.glb (+ _collider.glb)
  data/processed/guney_meydan_assets.json   picked up by exporters/campus_export.py
  data/guney_meydan/route_check.json        clearance of every object against walking routes
"""
import json
import math

import numpy as np
import trimesh
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from common import DATA_DIR, PROCESSED_DIR
from guney import models as M
from guney import placements
from guney.tmreg import _terrain

ROOT = DATA_DIR.parent
PUB = ROOT / "frontend/public/campus/models/guney"
CAMPUS = ROOT / "frontend/public/campus/campus.json"
ADAPTER = ROOT / "frontend/public/infrastructure/topography.json"
OUT = PROCESSED_DIR / "guney_meydan_assets.json"
ANCHOR = np.array([140.0, 0.0, 65.0])
CENTRAL = ("osm-way-708771294", "osm-way-162852667")         # slab path with granite centre strip (frames 410-447 s)
QUAD_FOOTWAYS = CENTRAL + ("osm-way-162852676", "osm-way-162767828", "osm-way-162852655", "osm-way-162767827",
                           "osm-way-162767863", "osm-way-215083939", "osm-way-167447111", "osm-way-710082949")
WIDTH = {"central": 3.6, "other": 2.8}                        # estimated from frames (slabs 2 x 1.5 m + strip)
RADIUS = {"bench": 0.9, "bin": 0.35, "bollard_light": 0.12, "lamp_banner": 0.2, "flagpole": 0.5, "shrub_ball": 0.85,
          "weeping_tree": 0.35, "cypress": 0.5, "picnic_table": 1.1, "globe_lamp": 0.15, "cafe_set": 0.9, "dumpster": 0.8, "floodlight": 0.15}
EDGE_OK = {"bollard_light", "bin", "lamp_banner", "globe_lamp"}             # path-edge furniture: may stand at the edge, not inside


def hf():
    return _terrain()


def _adapter():
    """Codex's adapter, or the pipeline's regenerated copy of it when only that one is bound to the current terrain."""
    import hashlib
    live = json.loads(ADAPTER.read_text(encoding="utf-8"))
    c = json.loads(CAMPUS.read_text(encoding="utf-8"))
    sha = hashlib.sha256((CAMPUS.parent / c["terrain"]["modelUrl"]).read_bytes()).hexdigest()
    regen = PROCESSED_DIR / "topography_adapter_regenerated.json"
    if live.get("binding", {}).get("terrainSha256") != sha and regen.exists():
        r = json.loads(regen.read_text(encoding="utf-8"))
        if r.get("binding", {}).get("terrainSha256") == sha:
            return r
    return live


_SUPPORT = None


def _supports():
    """Codex's walkway/stair profiles and levelled areas: the in-game floor where they apply."""
    global _SUPPORT
    if _SUPPORT is None:
        a = _adapter()
        segs = []
        for k in a["connections"]:
            P = np.array(k["points"], float)
            for i in range(len(P) - 1):
                segs.append((P[i], P[i + 1], k.get("width", 2.0) / 2 + 0.6))
        levels = [(Polygon(ar["polygon"]).buffer(0.5), ar["levelY"]) for ar in a["areas"] if ar.get("levelY") is not None]
        _SUPPORT = (segs, levels)
    return _SUPPORT


def gy(x, z, terrain_only=False):
    y = float(hf().sample(x, z))
    if terrain_only:
        return y
    segs, levels = _supports()
    best = None
    q = np.array([x, z])
    for a, b, hw in segs:
        A, B = a[[0, 2]], b[[0, 2]]
        d = B - A
        t = float(np.clip(np.dot(q - A, d) / (np.dot(d, d) + 1e-9), 0, 1))
        if np.linalg.norm(q - (A + t * d)) <= hw:
            yy = a[1] + t * (b[1] - a[1])
            best = yy if best is None else max(best, yy)
    for poly, ly in levels:
        if poly.contains(Point(x, z)):
            best = ly if best is None else max(best, ly)
    return y if best is None else max(y, best)


def campus():
    return json.loads(CAMPUS.read_text(encoding="utf-8"))


def paths_by_id(c):
    return {p["id"]: p for p in c["paths"]}


def routes(c, adapter):
    """Walking routes: every mapped path at its width (quad footways at their reconstructed width) and Codex's connections."""
    geoms = []
    for p in c["paths"]:
        pts = [(q[0], q[2]) for q in p["points"]]
        if len(pts) < 2:
            continue
        w = WIDTH["central"] if p["id"] in CENTRAL else WIDTH["other"] if p["id"] in QUAD_FOOTWAYS else p.get("width", 2.2)
        geoms.append(LineString(pts).buffer(w / 2, cap_style=2))
    for k in adapter["connections"]:
        geoms.append(LineString([(q[0], q[2]) for q in k["points"]]).buffer(k.get("width", 2) / 2, cap_style=2))
    return unary_union(geoms)


# ----------------------------------------------------------------------------- contract additions
def footway_areas(c):
    P = paths_by_id(c)
    polys = []
    for pid in QUAD_FOOTWAYS:
        pts = [(q[0], q[2]) for q in P[pid]["points"]]
        w = WIDTH["central"] if pid in CENTRAL else WIDTH["other"]
        polys.append(LineString(pts).buffer(w / 2, cap_style=2, join_style=2, mitre_limit=2.0))
    return unary_union(polys)


PLAZA_CENTRE = Point(144.0, 62.0).buffer(6.5, 16)                    # cobbled junction, frames 420-433 s
PLAZA_TERRACE = Polygon([(162, 60), (170, 57.5), (177, 57), (184, 60), (188.5, 67), (187, 74.5), (176, 76.5), (165, 72.5)])
ROUND_C = (85.0, 50.6)


def roundabout_centre(c):
    pts = np.array([(q[0], q[2]) for q in paths_by_id(c)["osm-way-162767855"]["points"]])
    # algebraic circle fit
    A = np.column_stack([2 * pts, np.ones(len(pts))])
    b = (pts ** 2).sum(1)
    sol = np.linalg.lstsq(A, b, rcond=None)[0]
    r = math.sqrt(sol[2] + sol[0] ** 2 + sol[1] ** 2)
    return (float(sol[0]), float(sol[1])), r


def ring(poly, tol=0.02):
    p = poly.simplify(tol)
    return [[round(x, 3), round(z, 3)] for x, z in list(p.exterior.coords)[:-1]]


def build_topography(c, adapter):
    areas, structures = [], []
    fw = footway_areas(c).difference(PLAZA_CENTRE.buffer(-0.4)).difference(PLAZA_TERRACE.buffer(-0.4))   # overlap seams: no collision gaps
    for k, g in enumerate(getattr(fw, "geoms", [fw])):
        if g.area < 1:
            continue
        areas.append({"id": f"gm-footways-{k}", "kind": "surface", "polygon": ring(g),
                      "holes": [[[round(x, 3), round(z, 3)] for x, z in list(h.coords)[:-1]] for h in g.interiors],
                      "material": "concrete", "collision": True, "status": "estimated",
                      "source": "OSM footway centrelines; widths from TMsyf4WBJ9Q 385-447 s (concrete slabs)"})
    areas.append({"id": "gm-plaza-centre", "kind": "plaza", "polygon": ring(PLAZA_CENTRE), "material": "cobblestone",
                  "collision": True, "status": "estimated", "source": "cobbled junction seen in TMsyf4WBJ9Q 420-433 s; radius estimated"})
    areas.append({"id": "gm-plaza-terrace", "kind": "plaza", "polygon": ring(PLAZA_TERRACE), "material": "cobblestone",
                  "collision": True, "status": "estimated",
                  "source": "fan-pattern cobbles around the head of the Hamlin-Washburn passage stairs, TMsyf4WBJ9Q 440-458 s; outline estimated"})
    (cx, cz), r = roundabout_centre(c)
    areas.append({"id": "gm-roundabout-island", "kind": "plaza", "polygon": ring(Point(cx, cz).buffer(3.9, 24)),
                  "material": "cobblestone", "collision": True, "status": "estimated",
                  "source": f"roundabout island (TMsyf4WBJ9Q 378-381 s); centre fitted to OSM way 162767855 (road radius {r:.1f} m)"})
    # basketball court fence: 1 m outside the mapped court, 4 m chain-link (TMsyf4WBJ9Q 476-482 s)
    court = next(a for a in adapter["areas"] if a["id"] == "osm-way-162852693")
    cy = court["levelY"]
    fence = Polygon(court["polygon"]).buffer(1.0, join_style=2)
    pts = list(fence.exterior.coords)
    # start the line at the west corner so the gate interval is easy to state
    i0 = int(np.argmin([x + z for x, z in pts[:-1]]))
    pts = pts[i0:-1] + pts[:i0] + [pts[i0]]
    line = [[round(x, 3), round(cy, 3), round(z, 3)] for x, z in pts]
    seg = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    # gate: middle of the side facing the café passage; not visible in the frames, position estimated
    cum = np.cumsum([0] + seg)
    mids = [((pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2) for i in range(len(seg))]
    sw_side = min((i for i in range(len(seg)) if seg[i] > 6), key=lambda i: math.dist(mids[i], (207.0, 93.0)))
    gate_at = cum[sw_side] + seg[sw_side] / 2
    structures.append({"id": "gm-court-fence", "kind": "fence", "line": line, "height": 4.0, "thickness": 0.05,
                       "collision": True, "openings": [[round(gate_at - 0.8, 2), round(gate_at + 0.8, 2)]],
                       "status": "estimated", "source": "chain-link fence on posts seen in TMsyf4WBJ9Q 476-482 s; height and 1 m offset estimated, gate position estimated"})
    # railings on both sides of the passage stairs (TMsyf4WBJ9Q 460-470 s)
    P = paths_by_id(c)
    for pid in ("osm-way-162852684", "osm-way-162852654"):
        L = LineString([(q[0], q[2]) for q in P[pid]["points"]])
        for side, name in ((1.35, "l"), (-1.35, "r")):
            o = L.offset_curve(side, join_style=2)
            if o.is_empty:
                continue
            o = max(getattr(o, "geoms", [o]), key=lambda g: g.length)
            coords = list(o.coords)
            structures.append({"id": f"gm-rail-{pid[8:]}-{name}", "kind": "railing",
                               "line": [[round(x, 3), round(gy(x, z), 3), round(z, 3)] for x, z in coords],
                               "height": 1.0, "thickness": 0.05, "collision": True, "status": "observed",
                               "source": "green steel railings along the passage stairs, TMsyf4WBJ9Q 460-470 s; offsets estimated"})
    # drop any railing that would cross another walking route (e.g. Codex's recorded passage beside the stairs)
    others = unary_union([LineString([(q[0], q[2]) for q in k["points"]]).buffer(k.get("width", 2) / 2)
                          for k in adapter["connections"] if not k["id"].endswith(("162852684", "162852654"))])
    kept = []
    for st in structures:
        if st["kind"] == "railing" and LineString([(q[0], q[2]) for q in st["line"]]).buffer(0.1).intersects(others):
            print("railing dropped (crosses a route):", st["id"])
            continue
        kept.append(st)
    return areas, kept


# ----------------------------------------------------------------------------- objects
def yaw_to(x, z, face):
    """Yaw (radians, about +Y) turning local +Z of the model towards the face point; benches use -Z front."""
    return math.atan2(face[0] - x, face[1] - z)


def clearance(items, route_union):
    report = []
    for it in items:
        k = it["kind"]
        if k.startswith("veg:"):
            r = 0.45
        elif k in ("hedge", "juniper_bed"):
            r = None
        else:
            r = RADIUS.get(k, 0.5)
        x, z = it["xz"]
        if r is None:
            geom = LineString([it["xz"], it["to"]]).buffer(0.5 if k == "hedge" else 1.2)
        else:
            geom = Point(x, z).buffer(r)
        inter = geom.intersection(route_union).area
        moved = None
        allowed = 0.15 * geom.area if k in EDGE_OK else 0.0
        if inter > allowed + 1e-6 and r is not None:
            # nudge directly away from the nearest route edge until clear (max 3 m)
            best = None
            for ang in np.linspace(0, 2 * math.pi, 48, endpoint=False):
                for d in np.arange(0.25, 3.01, 0.25):
                    nx, nz = x + d * math.cos(ang), z + d * math.sin(ang)
                    if Point(nx, nz).buffer(r).intersection(route_union).area <= allowed + 1e-6:
                        if best is None or d < best[0]:
                            best = (d, nx, nz)
                        break
            if best:
                moved = [round(best[1], 2), round(best[2], 2)]
                it["xz_evidence"] = it["xz"]
                it["xz"] = moved
                it["nudged_m"] = round(best[0], 2)
        report.append({"id": it["id"], "kind": k, "overlap_m2": round(inter, 3), "nudged_to": moved})
    return report


def build_objects(items, c):
    plants, furn, hard = M.Group(), M.Group(), M.Group()
    veg = []
    for n, it in enumerate(items):
        k, (x, z) = it["kind"], it["xz"]
        y = gy(x, z) - 0.03
        face = it.get("face")
        yaw = yaw_to(x, z, face) if face else 0.0
        seed = 1000 + n
        if k.startswith("veg:"):
            veg.append({"id": it["id"], "position": [round(x, 3), round(y + 0.03, 3), round(z, 3)], "type": k[4:]})
        elif k == "weeping_tree":
            if it.get("small"):
                M.weeping_tree(plants, x, y, z, seed, crown_r=1.6, h=3.0)
            else:
                M.weeping_tree(plants, x, y, z, seed)
        elif k == "cypress":
            M.cypress(plants, x, y, z, seed)
        elif k == "shrub_ball":
            M.shrub_ball(plants, x, y, z, seed)
        elif k == "hedge":
            (bx, bz) = it["to"]
            M.hedge(plants, (x, z), (bx, bz), gy(x, z), gy(bx, bz), seed)
        elif k == "juniper_bed":
            M.juniper_bed(plants, (x, z), it["to"], lambda a, b: gy(a, b) - 0.05, seed)
        elif k == "bench":
            M.bench(furn, x, y, z, yaw + math.pi)
        elif k == "cafe_set":
            M.cafe_set(furn, x, y, z, yaw, seed)
        elif k in ("bin", "dumpster", "picnic_table", "flagpole", "lamp_banner", "floodlight", "globe_lamp"):
            M.BUILDERS[k](furn, x, y, z, yaw)
        elif k == "bollard_light":
            M.bollard_light(furn, x, y, z)
        else:
            raise ValueError(k)
    return plants, furn, hard, veg


def ribbon(g, line: LineString, width, offset, material, lift, clip=None, tile=1.0, step=0.8):
    """Draped strip along a line (granite centre strip / cobble edge bands)."""
    L = line.offset_curve(offset) if offset else line
    if clip is not None:
        L = L.difference(clip)
    for part in getattr(L, "geoms", [L]):
        if part.length < 0.5:
            continue
        n = max(2, int(part.length / step) + 1)
        P = np.array([part.interpolate(t, normalized=True).coords[0] for t in np.linspace(0, 1, n)])
        d = np.gradient(P, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
        nrm = np.column_stack([-d[:, 1], d[:, 0]]) * width / 2
        A, B = P + nrm, P - nrm
        V, UV = [], []
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        for i in range(n):
            for (q, u) in ((A[i], 0.0), (B[i], width)):
                V.append([q[0], gy(q[0], q[1]) + lift, q[1]])
                UV.append([u / tile, s[i] / tile])
        F = []
        for i in range(n - 1):
            a, b, cc, dd = 2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2
            F += [[a, dd, cc], [a, cc, b]]
        m = trimesh.Trimesh(np.array(V), np.array(F), process=False)
        if m.face_normals[:, 1].mean() < 0:
            m.faces = m.faces[:, ::-1]
        g.add(m, material, uv=np.array(UV))


def build_hardscape(hard, c):
    P = paths_by_id(c)
    setts = M.mat("setts_granite", 512)
    clip = PLAZA_CENTRE.union(PLAZA_TERRACE).buffer(0.2)
    for pid in CENTRAL:
        L = LineString([(q[0], q[2]) for q in P[pid]["points"]])
        ribbon(hard, L, 0.6, 0, setts, 0.045, clip)                       # granite sett centre strip
        for side in (1, -1):                                              # cobble edge bands
            ribbon(hard, L, 0.3, side * (WIDTH["central"] / 2 - 0.15), setts, 0.04, clip)
    # roundabout island curb (white-painted concrete) and painted ring (TMsyf4WBJ9Q 378-381 s)
    (cx, cz), _ = roundabout_centre(c)
    curb = M.mat("metal_white", 128)
    for r0, r1, h, m in ((3.9, 4.15, 0.14, M.mat("concrete_light", 256)), (5.3, 5.45, 0.025, curb)):
        n = 64
        V, F, UV = [], [], []
        base = [gy(cx + r0 * math.cos(a), cz + r0 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]
        for i, a in enumerate(np.linspace(0, 2 * math.pi, n, endpoint=False)):
            ca, sa = math.cos(a), math.sin(a)
            y0 = base[i] - 0.1
            for (rr, yy) in ((r0, y0), (r0, base[i] + h), (r1, base[i] + h), (r1, y0)):
                V.append([cx + rr * ca, yy, cz + rr * sa])
                UV.append([a * r1, yy])
        for i in range(n):
            j = (i + 1) % n
            for k in range(3):
                a0, a1, b0, b1 = 4 * i + k, 4 * i + k + 1, 4 * j + k, 4 * j + k + 1
                F += [[a0, b0, b1], [a0, b1, a1]]
        m_ = trimesh.Trimesh(np.array(V), np.array(F), process=False)
        hard.add(m_, m, uv=np.array(UV))
    # "Stepler": stepped stone-and-grass seating between the two Anderson stairs (TMsyf4WBJ9Q 378-381 s)
    x_top, x_bot, z0, z1, tiers = 62.0, 74.0, 42.8, 57.2, 8
    zm = (z0 + z1) / 2
    y_top, y_bot = gy(x_top, zm), gy(x_bot + 0.5, zm)
    rise = (y_top - y_bot) / tiers
    turf, stone = M.mat("turf", 256), M.mat("stone_steps", 256)
    col = []
    for k in range(tiers):
        xa = x_top + k * (x_bot - x_top) / tiers
        top = y_top - k * rise
        bottom = y_bot - 1.2
        xb = xa + (x_bot - x_top) / tiers
        box = M._box(xb - xa, top - bottom, z1 - z0, (xa + xb) / 2, (top + bottom) / 2, zm)
        mm, uv = M.tri_uv(box, 1.0)
        up = mm.face_normals[:, 1] > 0.9
        for sel, mt in ((up, turf), (~up, stone)):
            sub = trimesh.Trimesh(mm.vertices, mm.faces[sel], process=False)
            sub.remove_unreferenced_vertices()
            keep = np.unique(mm.faces[sel])
            hard.add(trimesh.Trimesh(mm.vertices[keep], np.searchsorted(keep, mm.faces[sel]), process=False), mt, uv=uv[keep])
        hard.collide(box)
    return {"stepler": {"xTop": x_top, "xBottom": x_bot, "z": [z0, z1], "tiers": tiers, "riserM": round(rise, 3),
                        "status": "estimated", "source": "TMsyf4WBJ9Q 378-381 s; OSM bench node 'Stepler'; levels from the DEM"}}


def main():
    c = campus()
    adapter = json.loads(ADAPTER.read_text(encoding="utf-8"))
    items = placements.write()
    # Stepler hedge on the Anderson terrace edge (frames 378-381 s show clipped hedges above the seating)
    items.append({"id": "gm-hedge-stepler", "kind": "hedge", "xz": [61.2, 43.2], "to": [61.2, 56.8], "status": "observed",
                  "source": "TMsyf4WBJ9Q 378-381 s: clipped hedge along the top of the stepped seating"})
    route_union = routes(c, adapter).difference(Polygon([(61, 42.6), (75, 42.6), (75, 57.4), (61, 57.4)]))
    blocked = unary_union([route_union] + [Polygon(b["footprint"]).buffer(0.3) for b in c["buildings"]
                                           if len(b["footprint"]) > 2 and Polygon(b["footprint"]).distance(Point(140, 65)) < 120])
    for it in items:   # line objects: shift sideways off the routes if needed
        if it["kind"] in ("hedge", "juniper_bed"):
            g = LineString([it["xz"], it["to"]]).buffer(0.5 if it["kind"] == "hedge" else 1.2)
            if g.intersection(route_union).area > 1e-6:
                a, b = np.array(it["xz"]), np.array(it["to"])
                d = (b - a) / np.linalg.norm(b - a)
                n = np.array([-d[1], d[0]])
                for off in [s * k * 0.25 for k in range(1, 17) for s in (1, -1)]:
                    if LineString([a + n * off, b + n * off]).buffer(0.5 if it["kind"] == "hedge" else 1.2).intersection(blocked).area < 1e-6:
                        it["xz_evidence"], it["to_evidence"] = it["xz"], it["to"]
                        it["xz"], it["to"] = (a + n * off).round(2).tolist(), (b + n * off).round(2).tolist()
                        it["nudged_m"] = abs(off)
                        break
    report = clearance(items, blocked)
    plants, furn, hard, veg = build_objects(items, c)
    hs = build_hardscape(hard, c)
    areas, structures = build_topography(c, adapter)
    PUB.mkdir(parents=True, exist_ok=True)
    assets, stats = [], {}
    for name, g in (("plants", plants), ("furniture", furn), ("hardscape", hard)):
        if not g.parts:
            continue
        anchor = ANCHOR.copy()
        anchor[1] = gy(anchor[0], anchor[2])
        tris, ctris = g.export(PUB / f"{name}.glb", PUB / f"{name}_collider.glb", anchor)
        stats[name] = {"triangles": tris, "colliderTriangles": ctris, "bytes": (PUB / f"{name}.glb").stat().st_size}
        assets.append({"id": f"guney-{name}", "type": "prop", "url": f"models/guney/{name}.glb",
                       "colliderUrl": f"models/guney/{name}_collider.glb",
                       "position": [float(anchor[0]), round(float(anchor[1]), 3), float(anchor[2])],
                       "rotation": [0, 0, 0], "scale": [1, 1, 1]})
    meta = {a["id"]: {"status": "mixed (observed / measured / estimated per object)", "evidence": "data/guney_meydan/placements.json",
                      "generator": "pipeline/guney/models.py (procedural, no third-party meshes)",
                      "textures": "pipeline/guney/textures.py (procedural)"} for a in assets}
    out = {"campusAssets": assets, "metadata": meta, "vegetation": veg,
           "topography": {"areas": areas, "structures": structures, "connections": []},
           "hardscape": hs, "stats": stats}
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    (DATA_DIR / "guney_meydan/route_check.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    (DATA_DIR / "guney_meydan/placements_final.json").write_text(json.dumps(items, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(stats), len(veg), "veg", len(areas), "areas", len(structures), "structures")
    print("nudged:", [(r["id"], r["kind"], r["nudged_to"]) for r in report if r["nudged_to"]])
    print("still overlapping:", [(r["id"], r["kind"]) for r in report if r["overlap_m2"] > 0 and not r["nudged_to"] and r["kind"] not in EDGE_OK])


if __name__ == "__main__":
    main()
