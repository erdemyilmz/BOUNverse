"""Detailed architectural model (realism pass, v2).

Same massing, footprint, base height and collider as architecture.build (v1); what changes is the
surface:
  * walls are real geometry with openings cut out of them (window and door reveals have depth);
  * windows have recessed glass, painted frames and glazing bars; sills and dressed-stone surrounds
    with rusticated edges stand proud of the wall; arched heads have archivolts;
  * corners have quoins; string courses and cornices are profiled; the main cornice carries
    modillion brackets; roofs have fascia, ridge and hip caps; gables have rake trim and corbel steps;
  * the tower has clock faces;
  * every surface uses a PBR material (albedo, normal, roughness, ambient occlusion) from
    data/architecture/materials/, at one texel density across buildings.
Photographs are used for measurement (positions and sizes of openings, colours, stone texture),
not stretched over the walls.

Spec: pipeline/config/architecture/<BSC>.json, key "detail". Each face layout carries a status:
observed (measured on a rectified photograph) or inferred (pattern repeated from observed faces).
"""
from __future__ import annotations

import math
import shutil

import numpy as np
import trimesh
from PIL import Image
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from architecture.build import (ARCH_DIR, ASSETS_JSON, RUNTIME_SUBDIR, SPEC_DIR, UV, _footprint, _ground, _roof)
from architecture.materials import MAT_DIR
from common import CAMPUS_DIR, log, now_iso, read_json, write_json

UP = np.array([0.0, 1.0, 0.0])


# ----------------------------------------------------------------------------- mesh buckets
class Bucket:
    """Triangles for one material: vertices, faces and UVs (UV in metres / tile size)."""

    def __init__(self, tile_m=4.0):
        self.V, self.F, self.T, self.n, self.tile = [], [], [], 0, tile_m

    def add(self, V, F, T):
        V = np.asarray(V, float)
        if len(V) == 0:
            return
        self.V.append(V)
        self.F.append(np.asarray(F, int) + self.n)
        self.T.append(np.asarray(T, float))
        self.n += len(V)

    def add_auto(self, V, F):
        """World-planar UVs by dominant face normal (vertices unmerged per face)."""
        V = np.asarray(V, float)
        F = np.asarray(F, int)
        if len(F) == 0:
            return
        P = V[F]                                   # (nf, 3, 3)
        n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        uv = np.zeros((len(F), 3, 2))
        flat = np.abs(n[:, 1]) > 0.7
        uv[flat] = P[flat][:, :, [0, 2]]
        h = np.stack([-n[:, 2], np.zeros(len(n)), n[:, 0]], axis=1)
        h /= np.linalg.norm(h, axis=1, keepdims=True) + 1e-12
        side = ~flat
        uv[side, :, 0] = np.einsum("fkj,fj->fk", P[side], h[side])
        uv[side, :, 1] = P[side][:, :, 1]
        self.add(P.reshape(-1, 3), np.arange(len(F) * 3).reshape(-1, 3), uv.reshape(-1, 2) / self.tile)

    def add_mesh(self, m: trimesh.Trimesh):
        self.add_auto(m.vertices, m.faces)

    def mesh(self, mat):
        if not self.V:
            return None
        m = trimesh.Trimesh(np.vstack(self.V), np.vstack(self.F), process=False)
        m.visual = trimesh.visual.TextureVisuals(uv=np.vstack(self.T), material=mat)
        return m


def _pbr(name):
    d = MAT_DIR / name
    alb = Image.open(d / "albedo.jpg")
    nrm = Image.open(d / "normal.jpg")
    orm = Image.open(d / "orm.jpg")
    return trimesh.visual.material.PBRMaterial(name=name, baseColorTexture=alb, normalTexture=nrm,
                                               occlusionTexture=orm, metallicRoughnessTexture=orm,
                                               metallicFactor=1.0, roughnessFactor=1.0, doubleSided=False)


# ----------------------------------------------------------------------------- wall frame
class Seg:
    """A straight wall: point(s, y, d) = a + s*t + d*n (+ y up); d > 0 is outside."""

    def __init__(self, a, b, to_local):
        self.a, self.b = np.asarray(a, float), np.asarray(b, float)
        self.L = float(np.hypot(*(self.b - self.a)))
        t = (self.b - self.a) / self.L
        self.t2 = t
        self.n2 = np.array([t[1], -t[0]])         # outward for a CCW polygon in (x, z)
        self.to_local = to_local
        self.A = to_local([self.a[0], 0.0, self.a[1]])
        self.A[1] = 0.0                            # heights are given above the building base
        self.t = np.array([t[0], 0.0, t[1]])
        self.n = np.array([self.n2[0], 0.0, self.n2[1]])
        # (t, up, n) handedness decides whether faces built in (s, y, d) space must be flipped
        self.flip = float(np.dot(np.cross(self.t, UP), self.n)) < 0
        self.s_off = float(np.dot(self.A[[0, 2]], t))   # continuous texture coordinate along straight walls

    def W(self, s, y, d=0.0):
        s, y, d = np.broadcast_arrays(np.asarray(s, float), np.asarray(y, float), np.asarray(d, float))
        return self.A + s[..., None] * self.t + y[..., None] * UP + d[..., None] * self.n

    def s_right(self):
        """True when s increases to the viewer's right, seen from outside."""
        return float(np.dot(self.t, np.cross(UP, self.n))) > 0


def _tri_poly(poly):
    v, f = trimesh.creation.triangulate_polygon(poly)
    return np.asarray(v, float), np.asarray(f, int)


def wall_face(bucket, seg: Seg, poly, d=0.0, facing=1.0, uv_d=False):
    """A planar polygon in (s, y) at offset d, facing +n (facing=1) or -n."""
    if poly.is_empty or poly.area < 1e-4:
        return
    polys = [poly] if poly.geom_type == "Polygon" else [g for g in getattr(poly, "geoms", []) if g.geom_type == "Polygon"]
    for p in polys:
        v2, f = _tri_poly(p)
        V = seg.W(v2[:, 0], v2[:, 1], np.full(len(v2), d))
        n = np.cross(V[f[0, 1]] - V[f[0, 0]], V[f[0, 2]] - V[f[0, 0]])
        if np.dot(n, seg.n * facing) < 0:
            f = f[:, ::-1]
        uv = np.column_stack([v2[:, 0] + seg.s_off, v2[:, 1]]) / bucket.tile
        bucket.add(V, f, uv)


def slab(bucket, seg: Seg, poly, d0, d1):
    """Extrude a polygon in (s, y) between offsets d0 and d1 (a proud stone element)."""
    if poly.is_empty or poly.area < 1e-5:
        return
    polys = [poly] if poly.geom_type == "Polygon" else [g for g in getattr(poly, "geoms", []) if g.geom_type == "Polygon"]
    for p in polys:
        m = trimesh.creation.extrude_polygon(p, d1 - d0)
        v = m.vertices
        V = seg.W(v[:, 0], v[:, 1], v[:, 2] + d0)
        F = m.faces[:, ::-1] if seg.flip else m.faces
        bucket.add_auto(V, F)


def sbox(bucket, seg, s0, s1, y0, y1, d0, d1):
    slab(bucket, seg, box(min(s0, s1), min(y0, y1), max(s0, s1), max(y0, y1)), d0, d1)


# ----------------------------------------------------------------------------- openings
def outline(o, n_arc=14):
    """Opening outline in (s, y), counter-clockwise: rectangle with optional semicircular head."""
    s0, s1, y0, y1 = o["s0"], o["s1"], o["y0"], o["y1"]
    pts = [(s0, y0), (s1, y0), (s1, y1)]
    if o.get("rise"):                       # segmental head
        w, r = s1 - s0, o["rise"]
        R = (w * w / 4 + r * r) / (2 * r)
        cy = y1 + r - R
        a0 = math.atan2(y1 - cy, w / 2)
        for k in range(1, n_arc):
            a = a0 + (math.pi - 2 * a0) * k / n_arc
            pts.append(((s0 + s1) / 2 + R * math.cos(a), cy + R * math.sin(a)))
    elif o.get("arch"):
        r = (s1 - s0) / 2
        c = (s0 + s1) / 2
        for k in range(1, n_arc):
            a = math.pi * k / n_arc
            pts.append((c + r * math.cos(a), y1 + r * math.sin(a)))
    pts.append((s0, y1))
    return Polygon(pts)


def reveal(bucket, seg, poly, depth, d0=0.0):
    P = np.array(poly.exterior.coords)[:-1]
    if Polygon(P).exterior.is_ccw is False:
        P = P[::-1]
    per = 0.0
    for i in range(len(P)):
        p, q = P[i], P[(i + 1) % len(P)]
        e = q - p
        ln = float(np.hypot(*e))
        if ln < 1e-6:
            continue
        inward = np.array([-e[1], e[0]]) / ln                  # left normal: into the hole
        V = seg.W(np.array([p[0], q[0], q[0], p[0]]), np.array([p[1], q[1], q[1], p[1]]), np.array([d0, d0, d0 - depth, d0 - depth]))
        nrm = seg.t * inward[0] + UP * inward[1]
        f = np.array([[0, 1, 2], [0, 2, 3]])
        if np.dot(np.cross(V[1] - V[0], V[2] - V[0]), nrm) < 0:
            f = f[:, ::-1]
        uv = np.array([[per, 0], [per + ln, 0], [per + ln, depth], [per, depth]]) / bucket.tile
        bucket.add(V, f, uv)
        per += ln


def glazing(o, poly, frame_w=0.07, bar_w=0.035):
    """Frame band + glazing bars as one polygon in (s, y)."""
    inner = poly.buffer(-frame_w, join_style=2)
    parts = [poly.difference(inner)]
    cols, rows = o.get("bars", [2, 3])
    s0, s1, y0, y1 = o["s0"], o["s1"], o["y0"], o["y1"]
    for k in range(1, cols):
        s = s0 + (s1 - s0) * k / cols
        top = y1 + (o.get("rise") or ((s1 - s0) / 2 if o.get("arch") else 0))
        parts.append(box(s - bar_w / 2, y0, s + bar_w / 2, top))
    for k in range(1, rows):
        y = y0 + (y1 - y0) * k / rows
        parts.append(box(s0, y - bar_w / 2, s1, y + bar_w / 2))
    if o.get("arch") and cols < 2:
        c = (s0 + s1) / 2
        parts.append(box(c - bar_w / 2, y1, c + bar_w / 2, y1 + (s1 - s0) / 2))
    if o.get("arch"):
        parts.append(box(s0, y1 - bar_w / 2, s1, y1 + bar_w / 2))   # transom at the springing line
    return unary_union(parts).intersection(poly)


# ----------------------------------------------------------------------------- face layouts
def _map_along(seg: Seg, frame: UV, side):
    """Function frame coordinate (u for ±v faces, v for ±u faces) -> s along the segment."""
    k = 0 if side[1] == "v" else 1
    ca = frame.to_uv(seg.a)[k]
    cb = frame.to_uv(seg.b)[k]
    return lambda c: (c - ca) / (cb - ca) * seg.L, (min(ca, cb), max(ca, cb))


def _side(seg: Seg, frame: UV):
    nu = float(np.dot(seg.n2, frame.u))
    nv = float(np.dot(seg.n2, frame.v))
    if abs(nu) > abs(nv):
        return ("+u" if nu > 0 else "-u"), abs(nu)
    return ("+v" if nv > 0 else "-v"), abs(nv)


def _match_face(seg, frame, faces):
    side, align = _side(seg, frame)
    if align < 0.9:
        return None, side
    mid = frame.to_uv((seg.a + seg.b) / 2)
    for f in faces:
        if f["side"] != side:
            continue
        k = 0 if side[1] == "v" else 1
        pos = mid[1 - k]
        lo, hi = f["along"]
        if abs(pos - f["at"]) <= f.get("tol", 0.8) and lo - 0.3 <= mid[k] <= hi + 0.3:
            return f, side
    return None, side


def openings_for(face, seg, frame):
    """Expand a face layout into openings in (s, y) for this segment."""
    to_s, (lo, hi) = _map_along(seg, frame, face["side"])
    out, groups, clocks = [], [], []
    for g in face.get("groups", []):
        ops = []
        for c, w in g["lights"]:
            if not (lo - 0.05 <= c <= hi + 0.05):
                continue
            sa, sb = sorted((to_s(c - w / 2), to_s(c + w / 2)))
            for part in g["parts"]:
                o = {"s0": sa, "s1": sb, "y0": part["y0"], "y1": part["y1"], "arch": part.get("arch", False),
                     "rise": part.get("rise"), "bars": part.get("bars", [2, 3]), "kind": g.get("kind", "window"),
                     "depth": g.get("depth", 0.3), "balustrade": g.get("balustrade"),
                     "balcony": part.get("balcony", g.get("balcony")) if part.get("balcony", True) is not False else None}
                if g.get("inner"):
                    o["inner"] = []
                    for ig in g["inner"]:
                        for ic, iw in ig["lights"]:
                            ia, ib = sorted((to_s(ic - iw / 2), to_s(ic + iw / 2)))
                            for ip in ig["parts"]:
                                o["inner"].append({"s0": ia, "s1": ib, "y0": ip["y0"], "y1": ip["y1"], "arch": ip.get("arch", False),
                                                   "rise": ip.get("rise"), "bars": ip.get("bars", [2, 3])})
                ops.append(o)
        if ops:
            out += ops
            if g.get("bridge", True):
                groups.append({"ops": ops, "teeth": g.get("teeth", True), "surround": g.get("surround", 0.2),
                               "sill": g.get("sill", True), "kind": g.get("kind", "window")})
            else:                               # each light its own surround (no pier bridging across the row)
                for o_ in ops:
                    groups.append({"ops": [o_], "teeth": g.get("teeth", True), "surround": g.get("surround", 0.2),
                                   "sill": g.get("sill", True), "kind": g.get("kind", "window")})
    for ck in face.get("clocks", []):
        if lo - 0.05 <= ck["c"] <= hi + 0.05:
            clocks.append({"s": to_s(ck["c"]), "y": ck["y"], "r": ck["r"], "ring": ck.get("ring", ck["r"] + 0.2)})
    return out, groups, clocks


def inferred_layout(seg, eave, rules):
    """Bays of paired windows repeated from the observed facades; marked inferred."""
    if seg.L < rules.get("min_wall_m", 4.0):
        return [], []
    bay = rules["bay_m"]
    n = int((seg.L - 2 * rules.get("edge_m", 1.2)) // bay) + 1
    if n < 1:
        return [], []
    start = (seg.L - (n - 1) * bay) / 2
    out, groups = [], []
    if rules.get("edge_pilasters"):
        pass
    for st in rules["storeys"]:
        if st["top_m"] > eave - 0.6:
            continue
        for i in range(n):
            c = start + i * bay
            ops = []
            lights = st.get("lights", [[0.0, 1.0]])
            for dc, w in lights:
                sa, sb = c + dc - w / 2, c + dc + w / 2
                for part in st["parts"]:
                    ops.append({"s0": sa, "s1": sb, "y0": part["y0"], "y1": part["y1"], "arch": part.get("arch", False),
                                "rise": part.get("rise"), "bars": part.get("bars", [2, 3]), "kind": "window", "depth": 0.3,
                                "balcony": part.get("balcony")})
            out += ops
            groups.append({"ops": ops, "teeth": st.get("teeth", True), "surround": st.get("surround", 0.2), "sill": True, "kind": "window"})
    return out, groups


def _clip_tri(a, b, c, n, clip):
    """Intersect a roof triangle with a plan polygon; returns triangles (world xyz) on the same plane."""
    tri2 = Polygon([(a[0], a[2]), (b[0], b[2]), (c[0], c[2])])
    if tri2.area < 1e-6:
        return []
    inter = tri2.intersection(clip)
    if inter.is_empty:
        return []
    out = []
    for g in ([inter] if inter.geom_type == "Polygon" else [x for x in getattr(inter, "geoms", []) if x.geom_type == "Polygon"]):
        if g.area < 1e-4:
            continue
        v2, f = _tri_poly(g)
        y = a[1] - (n[0] * (v2[:, 0] - a[0]) + n[2] * (v2[:, 1] - a[2])) / n[1]
        V = np.column_stack([v2[:, 0], y, v2[:, 1]])
        for t in f:
            P = V[t]
            if np.cross(P[1] - P[0], P[2] - P[0])[1] < 0:
                P = P[[0, 2, 1]]
            out.append(P)
    return [np.vstack(out)] if out else []


# ----------------------------------------------------------------------------- balconies, pilasters, dormers, mansard
def balcony(B, seg, o, cfg):  # noqa: C901
    """Shallow iron balcony on a stone slab at the window sill (Hamlin type)."""
    if not isinstance(cfg, dict):
        cfg = {}
    dep, rail, sp = cfg.get("depth", 0.45), cfg.get("rail_m", 0.8), cfg.get("post_m", 0.13)
    s0, s1 = min(o["s0"], o["s1"]) - cfg.get("over_m", 0.15), max(o["s0"], o["s1"]) + cfg.get("over_m", 0.15)
    y = o["y0"] + cfg.get("dy", 0.0)
    sbox(B["trim"], seg, s0 - 0.05, s1 + 0.05, y - 0.16, y, 0.0, dep + 0.05)          # stone slab
    for cs in np.linspace(s0 + 0.15, s1 - 0.15, max(2, int((s1 - s0) / 0.45))):       # corbels
        sbox(B["trim"], seg, cs - 0.06, cs + 0.06, y - 0.42, y - 0.16, 0.0, dep * 0.7)
    d_r = dep - 0.03
    path = [(s0 + 0.02, 0.02), (s0 + 0.02, d_r), (s1 - 0.02, d_r), (s1 - 0.02, 0.02)]
    parts = []
    for (sa, da), (sb, db) in zip(path[:-1], path[1:]):
        ln = math.hypot(sb - sa, db - da)
        nk = max(1, int(ln / sp))
        for k in range(nk + 1):
            ss, dd = sa + (sb - sa) * k / nk, da + (db - da) * k / nk
            parts.append(trimesh.creation.cylinder(radius=0.014, segment=[seg.W(ss, y, dd), seg.W(ss, y + rail, dd)], sections=4))
        parts.append(trimesh.creation.cylinder(radius=0.024, segment=[seg.W(sa, y + rail, da), seg.W(sb, y + rail, db)], sections=6))
    m = trimesh.util.concatenate(parts)
    B["iron"].add(m.vertices, m.faces, np.zeros((len(m.vertices), 2)))      # flat-colour iron: shared vertices, smooth posts


def pilaster(B, seg, s, w, style, y0, y1, ops, wall, q):
    """Dressed-stone strip: 'plain' (continuous, proud) or 'quoin' (alternating long and short blocks)."""
    holes = unary_union([outline(o) for o in ops]) if ops else Polygon()
    if style == "plain":
        slab(B["trim"], seg, box(s - w / 2, y0, s + w / 2, y1).difference(holes).intersection(wall), 0.0, 0.06)
        return
    course = q.get("course_m", 0.34) if q else 0.34
    y, k = y0, 0
    while y < y1 - 0.05:
        half = w / 2 if k % 2 == 0 else w / 2 * 0.62
        slab(B["trim"], seg, box(s - half, y + 0.01, s + half, min(y + course, y1) - 0.01).difference(holes).intersection(wall), 0.0, 0.035)
        y += course
        k += 1


def _profile_dormer(c, w, y0, y1, style, rise):
    """Dormer front outline in (s, y): rectangle with a segmental, round or 'bonnet' (raised curved) head."""
    o = {"s0": c - w / 2, "s1": c + w / 2, "y0": y0, "y1": y1}
    if style == "round":
        o["arch"] = True
    else:
        o["rise"] = rise
    return outline(o, n_arc=16)


def dormer(B, seg, c, eave, roof):
    """Dormer on a mansard slope: stone front with a recessed arched window, cheeks and a slate cap."""
    dm = roof["dormers"]
    w, h, style = dm.get("w", 1.7), dm.get("h", 1.9), dm.get("style", "segmental")
    y0 = eave + dm.get("sill_above_eave", 0.25)
    d_f = -dm.get("set_back", 0.35)
    back = -(roof.get("inset_m", 1.3) + 0.6)
    body = _profile_dormer(c, w, y0, y0 + h, style, dm.get("rise", 0.45))
    if style == "bonnet":           # raised scroll pediment: a second, taller curved crest behind the head
        crest = _profile_dormer(c, w + 0.3, y0 + h - 0.1, y0 + h + 0.15, "segmental", dm.get("rise", 0.45) + 0.35)
        slab(B["trim"], seg, crest, d_f - 0.15, d_f + 0.08)
    win = {"s0": c - dm.get("win_w", 0.9) / 2, "s1": c + dm.get("win_w", 0.9) / 2, "y0": y0 + 0.2, "y1": y0 + h - 0.55,
           "arch": style in ("round", "bonnet"), "bars": [2, 3]}
    if style == "segmental":
        win["rise"] = 0.25
        win["arch"] = False
    hole = outline(win)
    slab(B[dm.get("material", "trim")], seg, body.difference(hole), back, d_f)
    reveal(B["trim"], seg, hole, 0.25, d0=d_f)
    wall_face(B["glass"], seg, hole, d=d_f - 0.18)
    slab(B["frame"], seg, glazing(win, hole), d_f - 0.18, d_f - 0.14)
    # slate cap over the head and a stone surround band
    cap = body.buffer(0.09, join_style=2).difference(body.buffer(-0.02, join_style=2))
    cap = cap.intersection(box(c - w, y0 + h - 0.15, c + w, y0 + h + 2))
    slab(B["roof"], seg, cap, back, d_f + 0.06)
    surround = hole.buffer(0.12, join_style=2).difference(hole)
    slab(B["trim"], seg, surround, d_f, d_f + 0.04)
    sbox(B["trim"], seg, c - w / 2 - 0.08, c + w / 2 + 0.08, y0 - 0.12, y0 + 0.02, d_f, d_f + 0.12)   # sill


def _inset_heights(V2, outer: Polygon, inset):
    d = np.array([outer.exterior.distance(Point(x, z)) for x, z in V2])
    return np.clip(d / inset, 0, 1)


def mansard(B, poly, eave, roof, base_y, to_local):
    """Mansard: steep lower slope from the eave line to a curb inset by inset_m, flat (or low) top.
    Works on any simple footprint (T-shapes too): the slope is the triangulated ring between the outline
    and its mitred inset; each vertex's height follows its distance from the outline."""
    inset, hl = roof.get("inset_m", 1.3), roof.get("lower_h_m", 3.8)
    ov = roof.get("overhang_v2", 0.3)
    outer = poly.buffer(ov, join_style=2)
    inner = poly.buffer(-inset, join_style=2)
    if inner.is_empty:
        return
    if inner.geom_type != "Polygon":
        inner = max(inner.geoms, key=lambda g: g.area)
    ring = outer.difference(inner)
    rings = [ring] if ring.geom_type == "Polygon" else list(ring.geoms)
    tile = B["roof"].tile
    curb_y = eave + hl
    for rp in rings:
        v2, f = _tri_poly(rp)
        dist_out = np.array([outer.exterior.distance(Point(x, z)) for x, z in v2])
        dist_in = np.array([inner.exterior.distance(Point(x, z)) for x, z in v2])
        t = dist_out / np.maximum(dist_out + dist_in, 1e-6)
        y = eave - ov * 0.35 + t * (hl + ov * 0.35)
        V = np.array([to_local([x, base_y + yy, z]) for (x, z), yy in zip(v2, y)])
        for tri in f:
            P = V[tri]
            n = np.cross(P[1] - P[0], P[2] - P[0])
            if n[1] < 0:
                tri = tri[[0, 2, 1]]
                P = V[tri]
                n = -n
            n = n / (np.linalg.norm(n) + 1e-12)
            hdir = np.cross(UP, n)
            if np.linalg.norm(hdir) < 1e-6:
                hdir = np.array([1.0, 0, 0])
            hdir /= np.linalg.norm(hdir)
            sl = np.cross(n, hdir)
            B["roof"].add(P, np.array([[0, 1, 2]]), np.column_stack([P @ hdir, P @ sl]) / tile)
            B["fascia"].add(P - n * 0.02, np.array([[0, 2, 1]]), P[:, [0, 2]])
    # flat top (zinc / slate) slightly raised to the centre, and a curb moulding
    top = inner.buffer(0.02, join_style=2)
    v2, f = _tri_poly(top)
    V = np.array([to_local([x, base_y + curb_y + 0.02, z]) for x, z in v2])
    f2 = np.array([t if np.cross(V[t[1]] - V[t[0]], V[t[2]] - V[t[0]])[1] > 0 else t[[0, 2, 1]] for t in f])
    B["fascia"].add(V, f2, V[:, [0, 2]] / 4.0)
    curb = inner.buffer(0.12, join_style=2).difference(inner.buffer(-0.08, join_style=2))
    for cp in ([curb] if curb.geom_type == "Polygon" else list(curb.geoms)):
        m = trimesh.creation.extrude_polygon(cp, 0.18)
        Vv = np.array([to_local([x, base_y + curb_y - 0.1 + z, yv]) for x, yv, z in m.vertices])
        mm = trimesh.Trimesh(Vv, m.faces[:, ::-1], process=False)
        if mm.volume < 0:
            mm.invert()
        B["trim"].add_mesh(mm)
    # chimneys (optional, positions in the plan polygon's own coordinates are not known: given as local xz)
    for ch in roof.get("chimneys", []):
        x, z = ch["xz"]
        p = box(x - ch.get("w", 0.8) / 2, z - ch.get("d", 0.6) / 2, x + ch.get("w", 0.8) / 2, z + ch.get("d", 0.6) / 2)
        m = trimesh.creation.extrude_polygon(p, ch.get("h", 1.6) + 1.0)
        Vv = np.array([to_local([xx, base_y + curb_y - 1.0 + zz, yv]) for xx, yv, zz in m.vertices])
        mm = trimesh.Trimesh(Vv, m.faces[:, ::-1], process=False)
        if mm.volume < 0:
            mm.invert()
        B["stone"].add_mesh(mm)


# ----------------------------------------------------------------------------- build
def build_detail(bsc: str) -> dict:
    from geospatial.scene import load_scene
    spec = read_json(SPEC_DIR / f"{bsc}.json")
    D = spec["detail"]
    scene, hf = load_scene()
    rb, fp = _footprint(spec, scene)
    work = ARCH_DIR / bsc
    frame = UV(spec["frame"]["origin_xz"], spec["frame"]["u_dir_xz"])
    gmin, gmax = _ground(hf, fp)
    base_y = gmin
    centre = np.array(fp.centroid.coords[0])
    found = (gmax - gmin) + spec.get("foundation_extra_m", 0.6)

    def to_local(p):
        return np.array([p[0] - centre[0], p[1] - base_y, p[2] - centre[1]], float)

    # ---- massing blocks (identical to v1)
    remaining, blocks = fp, []
    for blk in spec["blocks"]:
        u0, v0, u1, v1 = blk["rect_uv"]
        cell = remaining if blk.get("is_rest") else Polygon(frame.to_xz(np.array([[u0, v0], [u1, v0], [u1, v1], [u0, v1]]))).intersection(remaining)
        cell = cell.buffer(0)
        if cell.is_empty or cell.area < 0.5:
            continue
        if cell.geom_type != "Polygon":
            cell = max(cell.geoms, key=lambda g: g.area)
        remaining = remaining.difference(cell).buffer(0)
        uvb = frame.to_uv(np.array(cell.exterior.coords))
        rect = [float(uvb[:, 0].min()), float(uvb[:, 1].min()), float(uvb[:, 0].max()), float(uvb[:, 1].max())]
        blocks.append({**blk, "poly": orient(cell.simplify(0.02), 1.0), "rect": rect})

    M = D["materials"]
    tiles = D.get("tiles_m", {})
    B = {k: Bucket(tiles.get(k, 4.0)) for k in ("stone", "trim", "roof", "frame", "glass", "recess", "fascia", "clock", "iron")}
    B["clock"].tile = 1.0
    q = D.get("quoins", {})
    meta_faces = []
    rules = D["inferred"]
    doors = []        # (seg, s0, s1, y0, y1): horizontal bands are cut away in front of doors

    for blk in blocks:
        eave = blk["eave_m"]
        roof = blk["roof"]
        ridge = roof.get("ridge_m", eave)
        P = np.array(blk["poly"].exterior.coords)
        n_v = len(P) - 1
        for i in range(n_v):
            a, b = P[i], P[i + 1]
            if np.hypot(*(b - a)) < 0.05:
                continue
            seg = Seg(a, b, to_local)
            on_boundary = fp.exterior.distance(Point((a + b) / 2)) < 0.05
            ylo = -found
            if not on_boundary:
                neigh = [o for o in blocks if o is not blk and o["poly"].distance(LineString([a, b])) < 0.05]
                if not neigh:
                    continue
                ylo = max(o["eave_m"] for o in neigh)
                if ylo >= eave - 0.01:
                    continue
            # top profile: eave, or the gable triangle when this wall is a gable end
            side, align = _side(seg, frame)
            top = [(0.0, eave), (seg.L, eave)]
            gable_end = roof["type"] == "gable" and side[1] == roof.get("ridge_axis", "u") and align > 0.9
            if gable_end:
                k = 0 if side[1] == "v" else 1
                lo_, hi_ = blk["rect"][k], blk["rect"][k + 2]
                mid_c = (lo_ + hi_) / 2
                to_s, _ = _map_along(seg, frame, side)
                sm = to_s(mid_c)
                if 0.05 < sm < seg.L - 0.05:
                    half = (hi_ - lo_) / 2
                    def yat(s):
                        c = frame.to_uv(seg.a + seg.t2 * s)[k]
                        return eave + max(0.0, 1 - abs(c - mid_c) / half) * (ridge - eave)
                    top = [(0.0, yat(0.0)), (sm, ridge), (seg.L, yat(seg.L))]
                else:
                    gable_end = False
            wall = Polygon([(0.0, ylo), (seg.L, ylo)] + top[::-1])
            wall = orient(wall.buffer(0), 1.0)
            # openings
            face, _ = _match_face(seg, frame, D.get("faces", [])) if on_boundary else (None, side)
            ops, groups, clocks = ([], [], [])
            status = "plain"
            if face is not None:
                ops, groups, clocks = openings_for(face, seg, frame)
                status = face["status"]
            elif on_boundary and blk.get("windows", True):
                ops, groups = inferred_layout(seg, eave, rules)
                status = "inferred" if ops else "plain"
            holes = [outline(o) for o in ops]
            holes = [h.intersection(wall) for h in holes]
            holes = [h for h in holes if not h.is_empty and h.area > 0.01]
            wall_cut = wall.difference(unary_union(holes)) if holes else wall
            wall_face(B["stone"], seg, wall_cut)
            for o, h in zip(ops, holes):
                dep = o["depth"]
                if o["kind"] == "door":
                    doors.append((seg, min(o["s0"], o["s1"]), max(o["s0"], o["s1"]), o["y0"], o["y1"] + (o["s1"] - o["s0"]) / 2))
                    reveal(B["trim"], seg, h, dep)
                    wall_face(B["recess"], seg, h, d=-dep)
                    continue
                if o["kind"] == "niche":
                    reveal(B["stone"], seg, h, dep)
                    inner = [outline(io) for io in o.get("inner", [])]
                    wall_face(B["stone"], seg, h.difference(unary_union(inner)) if inner else h, d=-dep)
                    for io, ih in zip(o.get("inner", []), inner):
                        reveal(B["trim"], seg, ih, 0.25, d0=-dep)
                        wall_face(B["glass"], seg, ih, d=-dep - 0.2)
                        slab(B["frame"], seg, glazing(io, ih), -dep - 0.2, -dep - 0.15)
                    if o.get("balustrade"):
                        by0, by1 = o["balustrade"]
                        s0b, s1b = min(o["s0"], o["s1"]) + 0.05, max(o["s0"], o["s1"]) - 0.05
                        sbox(B["trim"], seg, s0b, s1b, by0, by0 + 0.12, -dep, -dep + 0.35)
                        sbox(B["trim"], seg, s0b, s1b, by1 - 0.1, by1, -dep, -dep + 0.35)
                        for sp in np.arange(s0b + 0.12, s1b - 0.05, 0.2):
                            post = trimesh.creation.cylinder(radius=0.05, segment=[seg.W(sp, by0 + 0.12, -dep + 0.2), seg.W(sp, by1 - 0.1, -dep + 0.2)], sections=8)
                            B["trim"].add_mesh(post)
                    continue
                reveal(B["trim"], seg, h, dep)
                wall_face(B["glass"], seg, h, d=-0.2)
                slab(B["frame"], seg, glazing(o, h), -0.2, -0.15)
                if o.get("balcony"):
                    balcony(B, seg, o, o["balcony"])
            # surrounds, sills
            for g in groups:
                sur = g["surround"]
                if sur <= 0:
                    continue
                band = unary_union([outline(o).buffer(sur, join_style=2) for o in g["ops"]])
                # bridge piers between lights of one group
                ss0 = min(o["s0"] for o in g["ops"]) - sur
                ss1 = max(o["s1"] for o in g["ops"]) + sur
                for y0p, y1p in sorted({(o["y0"], o["y1"]) for o in g["ops"]}):
                    band = band.union(box(ss0, y0p - sur, ss1, y1p + (0.0 if True else sur)))
                if g["teeth"]:
                    ylo_g = min(o["y0"] for o in g["ops"]) - sur
                    yhi_g = max(o["y1"] for o in g["ops"]) + sur
                    y = ylo_g
                    k = 0
                    course = q.get("course_m", 0.34)
                    while y < yhi_g - 0.05:
                        if k % 2 == 0:
                            band = band.union(box(ss0 - 0.16, y, ss0, min(y + course, yhi_g)))
                            band = band.union(box(ss1, y, ss1 + 0.16, min(y + course, yhi_g)))
                        y += course
                        k += 1
                band = band.difference(unary_union([outline(o) for o in g["ops"]])).intersection(wall)
                slab(B["trim"], seg, band, 0.0, 0.035)
                y0s = min(o["y0"] for o in g["ops"])
                if g["sill"] and g["kind"] == "window" and y0s - sur - 0.12 > D.get("plinth", {}).get("top_m", 0.9) + 0.15:
                    sbox(B["trim"], seg, ss0 - 0.06, ss1 + 0.06, y0s - sur - 0.12, y0s - sur + 0.02, 0.0, 0.11)
            if face is not None:
                to_s_, (lo_p, hi_p) = _map_along(seg, frame, face["side"])
                for c0, c1, py0, py1 in face.get("panels", []):
                    if c1 < lo_p or c0 > hi_p:
                        continue
                    pa, pb = sorted((to_s_(max(c0, lo_p)), to_s_(min(c1, hi_p))))
                    panel = box(pa, py0, pb, py1).difference(unary_union([outline(o) for o in ops]) if ops else Polygon()).intersection(wall)
                    slab(B["trim"], seg, panel, 0.0, 0.04)
            pil = []
            if face is not None and face.get("pilasters"):
                to_sp, (lo_q, hi_q) = _map_along(seg, frame, face["side"])
                pil = [(to_sp(c), w, st) for c, w, st in face["pilasters"] if lo_q - 0.05 <= c <= hi_q + 0.05]
            elif face is None and on_boundary and rules.get("pilasters") and seg.L >= rules.get("min_wall_m", 4.0):
                pr = rules["pilasters"]
                k_ = max(1, int(round(seg.L / pr["spacing_m"])))
                pil = [(seg.L * i_ / k_, pr["w"], pr.get("style", "plain")) for i_ in range(1, k_)]
            for ps, pw, pst in pil:
                pilaster(B, seg, ps, pw, pst, D.get("plinth", {}).get("top_m", 0.9), eave - 0.9, ops, wall, q)
            if roof["type"] == "mansard" and on_boundary and roof.get("dormers") and seg.L > 2.5:
                dcs = face.get("dormers") if (face is not None and face.get("dormers") is not None) else None
                if dcs is not None:
                    to_sd, (lo_d, hi_d) = _map_along(seg, frame, face["side"])
                    centres = [to_sd(c) for c in dcs if lo_d - 0.05 <= c <= hi_d + 0.05]
                else:
                    wins = [o for o in ops if o["kind"] == "window"]
                    centres = []
                    if wins:
                        ytop = max(o["y1"] for o in wins)
                        centres = sorted({round((o["s0"] + o["s1"]) / 2, 2) for o in wins if abs(o["y1"] - ytop) < 0.3})
                for cs_ in centres:
                    if 1.0 < cs_ < seg.L - 1.0:
                        dormer(B, seg, cs_, eave, roof)
            for ck in clocks:
                ring = Point(ck["s"], ck["y"]).buffer(ck["ring"], 48).difference(Point(ck["s"], ck["y"]).buffer(ck["r"], 48))
                slab(B["trim"], seg, ring, 0.0, 0.08)
                disc = Point(ck["s"], ck["y"]).buffer(ck["r"], 48)
                v2, f = _tri_poly(disc)
                V = seg.W(v2[:, 0], v2[:, 1], np.full(len(v2), 0.03))
                if np.dot(np.cross(V[f[0, 1]] - V[f[0, 0]], V[f[0, 2]] - V[f[0, 0]]), seg.n) < 0:
                    f = f[:, ::-1]
                uv = np.column_stack([(v2[:, 0] - ck["s"]) / (2 * ck["r"]) + 0.5, (v2[:, 1] - ck["y"]) / (2 * ck["r"]) + 0.5])
                if not seg.s_right():
                    uv[:, 0] = 1 - uv[:, 0]
                B["clock"].add(V, f, uv)
            # quoins at convex corners of exterior walls
            if on_boundary and q:
                for end, s_edge, sgn in ((0, 0.0, 1.0), (1, seg.L, -1.0)):
                    j = i if end == 0 else i + 1
                    p_prev, p, p_next = P[(j - 1) % n_v], P[j % n_v], P[(j + 1) % n_v]
                    cr = (p[0] - p_prev[0]) * (p_next[1] - p[1]) - (p[1] - p_prev[1]) * (p_next[0] - p[0])
                    if cr <= 0.02:          # reflex or straight corner: no quoins
                        continue
                    if not on_boundary:
                        continue
                    y = q.get("from_m", 0.9)
                    k = end
                    yq = top[0][1] if end == 0 else top[-1][1]
                    while y < yq - q.get("course_m", 0.34) - 0.3:
                        w = q.get("long_m", 0.62) if k % 2 == 0 else q.get("short_m", 0.36)
                        sbox(B["trim"], seg, s_edge, s_edge + sgn * w, y + 0.01, y + q.get("course_m", 0.34) - 0.01, 0.0, q.get("out_m", 0.03))
                        y += q.get("course_m", 0.34)
                        k += 1
            # gable rake trim and corbel steps
            if gable_end:
                (s0_, y0_), (sm_, ym_), (s1_, y1_) = top
                for (sa, ya), (sb, yb) in (((s0_, y0_), (sm_, ym_)), ((sm_, ym_), (s1_, y1_))):
                    ln = math.hypot(sb - sa, yb - ya)
                    nx, ny = -(yb - ya) / ln, (sb - sa) / ln     # left normal (up/out of gable)
                    if ny > 0:
                        nx, ny = -nx, -ny                       # point down into the wall
                    w = 0.28
                    rake = Polygon([(sa, ya), (sb, yb), (sb + nx * w, yb + ny * w), (sa + nx * w, ya + ny * w)])
                    slab(B["trim"], seg, rake.buffer(0), 0.0, 0.07)
                    nst = int(ln / 0.5)
                    for k in range(1, nst):
                        t_ = k / nst
                        cs, cy = sa + (sb - sa) * t_, ya + (yb - ya) * t_
                        tooth = box(cs - 0.13, cy + ny * w - 0.3, cs + 0.13, cy + ny * w)
                        slab(B["trim"], seg, tooth.intersection(wall), 0.0, 0.04)
            meta_faces.append({"block": blk["id"], "side": side, "length_m": round(seg.L, 2), "status": status,
                               "face": face["id"] if face else None, "openings": len(ops), "clocks": len(clocks)})

        # ---- horizontal relief: plinth, string courses, cornice (rings around the block)
        poly = blk["poly"]

        def ring(out_m, y0, y1, bucket, inner=-0.02):
            outer = poly.buffer(out_m, join_style=2)
            r = outer.difference(poly.buffer(inner, join_style=2))
            for sg, s0, s1, dy0, dy1 in doors:
                if y1 > dy0 and y0 < dy1:
                    cut = Polygon([tuple(sg.a + sg.t2 * ss + sg.n2 * dd) for ss, dd in ((s0, -0.4), (s1, -0.4), (s1, 0.9), (s0, 0.9))])
                    r = r.difference(cut)
            if r.is_empty:
                return
            for p in ([r] if r.geom_type == "Polygon" else list(r.geoms)):
                if p.area < 0.005:
                    continue
                m = trimesh.creation.extrude_polygon(p, y1 - y0)
                v = m.vertices
                V = np.array([to_local([x, base_y + y0 + z, y]) for x, y, z in v])
                F = m.faces[:, ::-1]
                mm = trimesh.Trimesh(V, F, process=False)
                if mm.volume < 0:
                    mm.invert()
                bucket.add_mesh(mm)
        pl = D.get("plinth", {"top_m": 0.9, "out_m": 0.06})
        ring(pl["out_m"], -found, pl["top_m"], B["stone"])
        ring(pl["out_m"] + 0.03, pl["top_m"], pl["top_m"] + 0.12, B["trim"])
        for sc in D.get("string_courses", []):
            if sc["y"] < eave - 0.6 and (not sc.get("blocks") or blk["id"] in sc["blocks"]):
                ring(sc.get("out", 0.08), sc["y"], sc["y"] + sc.get("h", 0.18), B["trim"])
                ring(sc.get("out", 0.08) + 0.04, sc["y"] + sc.get("h", 0.18) - 0.05, sc["y"] + sc.get("h", 0.18), B["trim"])
        cor = D.get("cornice", {})
        if roof["type"] != "flat" or cor.get("on_flat", False):
            ring(0.03, eave - 0.9, eave - 0.55, B["trim"])          # frieze
            ring(0.10, eave - 0.55, eave - 0.45, B["trim"])         # bed mould
            ring(0.45, eave - 0.29, eave - 0.08, B["trim"])         # corona
            ring(0.40, eave - 0.08, eave, B["trim"])                # cyma
            ring(0.50, eave, eave + 0.16, B["fascia"], inner=0.30)  # gutter / fascia
            sp = cor.get("modillion_spacing_m", 0.6)
            if sp:
                ext = LineString(poly.exterior.coords)
                for dist in np.arange(sp / 2, ext.length, sp):
                    p0 = np.array(ext.interpolate(dist).coords[0])
                    p1 = np.array(ext.interpolate(min(dist + 0.05, ext.length)).coords[0])
                    if np.hypot(*(p1 - p0)) < 1e-4:
                        continue
                    seg_m = Seg(p0, p0 + (p1 - p0) / np.hypot(*(p1 - p0)) * 0.14, to_local)
                    sbox(B["trim"], seg_m, 0.0, 0.14, eave - 0.45, eave - 0.29, 0.0, 0.40)
        # ---- roof with slope-aligned tile UVs, ridge and hip caps
        if roof["type"] == "mansard":
            mansard(B, blk["poly"], eave, roof, base_y, to_local)
            continue
        if roof["type"] != "flat":
            tris, _g = _roof(blk["rect"], frame, base_y + eave, {**roof, "ridge_m": base_y + ridge}, overhang=roof.get("overhang_v2", 0.55))
        else:
            tris, _g = _roof(blk["rect"], frame, base_y + eave, roof, overhang=0.1)
        bc = frame.to_xz(np.array([(blk["rect"][0] + blk["rect"][2]) / 2, (blk["rect"][1] + blk["rect"][3]) / 2]))
        cen = np.array([bc[0], base_y + eave - 5.0, bc[1]])
        edges = {}
        clip = blk["poly"].buffer(roof.get("overhang_v2", 0.55) if roof["type"] != "flat" else 0.1, join_style=2)
        for a3, b3, c3 in tris:
            a3, b3, c3 = (np.asarray(x, float) for x in (a3, b3, c3))
            n = np.cross(b3 - a3, c3 - a3)
            if n[1] < 0 or (abs(n[1]) < 1e-9 and np.dot(n, (a3 + b3 + c3) / 3 - cen) < 0):
                b3, c3 = c3, b3
                n = -n
            n /= np.linalg.norm(n) + 1e-12
            h = np.cross(UP, n)
            if np.linalg.norm(h) < 1e-6:
                h = np.array([1.0, 0, 0])
            h /= np.linalg.norm(h)
            sl = np.cross(n, h)
            # clip the roof plane to the block outline plus the eaves overhang (not its bounding box)
            for V in _clip_tri(a3, b3, c3, n, clip):
                V = np.array([to_local(p) for p in V])
                F = np.arange(len(V)).reshape(-1, 3)
                B["roof"].add(V, F, np.column_stack([V @ h, V @ sl]) / B["roof"].tile)
                # soffit seen from below the eaves
                B["fascia"].add(V - n * 0.02, F[:, ::-1], np.column_stack([V[:, 0], V[:, 2]]))
            for e in ((a3, b3), (b3, c3), (c3, a3)):
                key = tuple(sorted((tuple(np.round(e[0], 2)), tuple(np.round(e[1], 2)))))
                edges.setdefault(key, []).append(n.copy())
        if roof["type"] != "flat":
            for (p0, p1), ns in edges.items():
                p0, p1 = np.array(p0), np.array(p1)
                # ridge and hip lines: shared by two roof planes that meet at an angle (not quad diagonals)
                if len(ns) == 2 and float(np.dot(ns[0], ns[1])) < 0.985 and np.linalg.norm(p1 - p0) > 0.3:
                    ln = LineString([(p0[0], p0[2]), (p1[0], p1[2])]).intersection(clip)
                    if ln.is_empty or ln.geom_type != "LineString" or ln.length < 0.3:
                        continue
                    L2 = np.hypot(p1[0] - p0[0], p1[2] - p0[2])
                    ends = []
                    for x, z in ln.coords:
                        t_ = np.hypot(x - p0[0], z - p0[2]) / L2
                        ends.append(to_local(p0 + (p1 - p0) * t_) + [0, 0.04, 0])
                    cap = trimesh.creation.cylinder(radius=0.11, segment=ends, sections=8)
                    B["roof"].add_mesh(cap)

    # ---- extras: belvedere, chimneys (stone with trim caps), balustrade
    for ex in spec.get("extras", []):
        u0, v0, u1, v1 = ex["rect_uv"]
        poly = orient(Polygon(frame.to_xz(np.array([[u0, v0], [u1, v0], [u1, v1], [u0, v1]]))), 1.0)
        for y0, y1, bucket, grow in ((ex["base_m"], ex["top_m"] - 0.3, B["stone"], 0.0), (ex["top_m"] - 0.3, ex["top_m"], B["trim"], 0.12)):
            p = poly.buffer(grow, join_style=2)
            m = trimesh.creation.extrude_polygon(p, y1 - y0)
            V = np.array([to_local([x, base_y + y0 + z, y]) for x, y, z in m.vertices])
            mm = trimesh.Trimesh(V, m.faces[:, ::-1], process=False)
            if mm.volume < 0:
                mm.invert()
            bucket.add_mesh(mm)
        if ex.get("balustrade"):
            ext = LineString(poly.buffer(-0.05, join_style=2).exterior.coords)
            for dist in np.arange(0.0, ext.length, 0.28):
                c = np.array(ext.interpolate(dist).coords[0])
                post = trimesh.creation.cylinder(radius=0.055, segment=[to_local([c[0], base_y + ex["top_m"], c[1]]),
                                                                        to_local([c[0], base_y + ex["top_m"] + 0.55, c[1]])], sections=8)
                B["trim"].add_mesh(post)
            r = poly.difference(poly.buffer(-0.16, join_style=2))
            m = trimesh.creation.extrude_polygon(r, 0.1)
            V = np.array([to_local([x, base_y + ex["top_m"] + 0.55 + z, y]) for x, y, z in m.vertices])
            mm = trimesh.Trimesh(V, m.faces[:, ::-1], process=False)
            if mm.volume < 0:
                mm.invert()
            B["trim"].add_mesh(mm)

    # ---- assemble
    sc = trimesh.Scene()
    for k, bucket in B.items():
        m = bucket.mesh(_pbr(M[k]) if k in M else None)
        if m is not None:
            sc.add_geometry(m, node_name=f"{bsc}_{k}", geom_name=f"{bsc}_{k}")
    (work / "runtime").mkdir(parents=True, exist_ok=True)
    out_glb = work / "runtime" / f"{bsc}.glb"
    sc.export(out_glb)
    pub = CAMPUS_DIR / RUNTIME_SUBDIR
    shutil.copy2(out_glb, pub / f"{bsc}.glb")
    tri = sum(len(g.faces) for g in sc.geometry.values())

    if spec.get("standalone"):
        return _standalone_outputs(spec, bsc, work, out_glb, pub, sc, tri, meta_faces, M, fp, base_y, centre, found, blocks)
    # ---- metadata (collider is the v1 collider, unchanged)
    meta = read_json(work / "metadata.json")
    meta["version"] = 2
    meta["generated_at"] = now_iso()
    meta["detail"] = {
        "method": "geometric facade: openings cut from the wall with reveals, recessed glazing, frames and bars, "
                  "proud stone surrounds, sills, quoins, profiled bands and cornice with modillions, roof caps; "
                  "PBR materials (albedo, normal, roughness, AO) at a shared texel density",
        "faces": meta_faces, "triangles": tri,
        "materials": {k: read_json(MAT_DIR / v / "material.json") for k, v in M.items()},
        "observed_faces": sorted({f["face"] for f in meta_faces if f["face"]}),
        "inferred_wall_count": sum(1 for f in meta_faces if f["status"] == "inferred"),
        "note": "Observed faces: opening positions measured on rectified photographs. Inferred faces repeat the observed "
                "window pattern and are not evidence of real windows there.",
    }
    meta["position"] = [round(centre[0], 3), round(base_y, 3), round(centre[1], 3)]
    write_json(work / "metadata.json", meta)
    reg = read_json(ASSETS_JSON)
    aid = f"arch-{bsc}"
    md = reg["metadata"].get(aid, {})
    md.update({"status": "reconstructed (detailed v2)", "version": 2,
               "note": "Geometric facades with PBR materials. Opening layouts on observed faces are measured from photographs; other faces are inferred."})
    reg["metadata"][aid] = md
    write_json(ASSETS_JSON, reg)
    log.info("%s v2: %d triangles, %d wall faces (%d observed, %d inferred)", bsc, tri, len(meta_faces),
             sum(1 for f in meta_faces if f["status"].startswith("observed")), meta["detail"]["inferred_wall_count"])
    return meta


def _standalone_outputs(spec, bsc, work, out_glb, pub, sc, tri, meta_faces, M, fp, base_y, centre, found, blocks):
    """A standalone architectural alternative to an existing reconstruction (Hamlin, Washburn).

    Nothing that exists is replaced: the reconstruction asset, its splat and its collider stay as they are.
    The model is registered as an ordinary campus asset plus a `representations` group (contracts/
    BUILDING_REPRESENTATIONS.md) so the frontend decides which one is shown."""
    st = spec["standalone"]
    aid = st["asset_id"]
    # collider: the same footprint extrusion the reconstruction collider uses (terrain-sunk base to roof top)
    top = max(b["eave_m"] + b["roof"].get("lower_h_m", 0.0) for b in blocks)
    m = trimesh.creation.extrude_polygon(fp, top + found)
    V = np.array([[x - centre[0], z - found, y - centre[1]] for x, y, z in m.vertices])
    col = trimesh.Trimesh(V, m.faces[:, ::-1], process=False)
    if col.volume < 0:
        col.invert()
    col_path = work / "runtime" / f"{bsc}_collider.glb"
    col.export(col_path)
    shutil.copy2(col_path, pub / f"{bsc}_collider.glb")
    meta = {
        "registryId": bsc, "buildingId": spec["runtimeId"], "name": spec["name"], "version": 1, "generated_at": now_iso(),
        "kind": "standalone architectural model (alternative representation)",
        "alternativeTo": st["alternative_to"],
        "position": [round(centre[0], 3), round(base_y, 3), round(centre[1], 3)],
        "footprint": "runtime footprint (same polygon as the reconstruction collider); passage width unchanged",
        "scale_note": st.get("scale_note"),
        "detail": {"faces": meta_faces, "triangles": tri,
                   "materials": {k: read_json(MAT_DIR / v / "material.json") for k, v in M.items()},
                   "observed_faces": sorted({f["face"] for f in meta_faces if f["face"] and f["status"].startswith("observed")}),
                   "inferred_wall_count": sum(1 for f in meta_faces if f["status"].startswith("inferred")),
                   "inferred_details": st.get("inferred_details", [])},
        "files": {"visual": f"{RUNTIME_SUBDIR}/{bsc}.glb", "collider": f"{RUNTIME_SUBDIR}/{bsc}_collider.glb"},
        "sources": spec.get("sources", []),
    }
    write_json(work / "metadata.json", meta)
    reg = read_json(ASSETS_JSON)
    reg["campusAssets"] = [a for a in reg["campusAssets"] if a["id"] != aid]
    reg["campusAssets"].append({"id": aid, "type": "building", "url": f"{RUNTIME_SUBDIR}/{bsc}.glb",
                                "position": meta["position"], "rotation": [0, 0, 0], "scale": [1, 1, 1],
                                "colliderUrl": f"{RUNTIME_SUBDIR}/{bsc}_collider.glb"})
    reg["metadata"][aid] = {"status": "reconstructed (standalone architectural alternative)", "registryId": bsc,
                            "buildingId": spec["runtimeId"], "alternativeTo": st["alternative_to"],
                            "representationGroup": st["group"], "details": f"data/architecture/{bsc}/metadata.json",
                            "observedFaces": len(meta["detail"]["observed_faces"]),
                            "inferredFaces": meta["detail"]["inferred_wall_count"],
                            "note": st.get("note", "")}
    groups = {g["id"]: g for g in reg.get("representations", [])}
    g = groups.get(st["group"], {"id": st["group"], "splatAssetId": st["alternative_to"], "assetIds": [],
                                 "validated": False, "hybridValidated": False})
    if aid not in g["assetIds"]:
        g["assetIds"].append(aid)
    groups[st["group"]] = g
    reg["representations"] = list(groups.values())
    write_json(ASSETS_JSON, reg)
    log.info("%s standalone: %d triangles, %d walls (%d observed faces)", bsc, tri, len(meta_faces), len(meta["detail"]["observed_faces"]))
    return meta
