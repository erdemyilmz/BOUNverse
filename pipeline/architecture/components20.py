"""Step 20A reusable architectural components (geometry, not textures).

Every component is built in a facade frame: point(s, y, d) = origin + s*T + y*UP + d*N, with N the outward wall normal,
s along the wall and y above the building base. d > 0 stands proud of the wall plane, d < 0 is recessed.
Geometry goes into material buckets (Bucket, from architecture.detail: UVs in metres / tile, world-planar).

Components: wall faces with real openings (shapely polygons with holes), reveals, window frames / sashes / glazing
bars / glass, sills, rusticated (alternating long-short) surrounds and quoin chains, segmental and round arch heads with
keystones, hoods, string courses, balustrades with turned balusters, brackets, shaped (curvilinear) gables, lofted
mouldings around a footprint (cornices, bands, plinths: mitred at every corner), hip roofs with overhang, chimneys.
Components take dimensions; nothing here is specific to one building."""
from __future__ import annotations

import math

import numpy as np
import trimesh
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union

UP = np.array([0.0, 1.0, 0.0])


def _orient(V, F, hint):
    """Flip triangles whose normal points against hint (3-vector or per-face array)."""
    V = np.asarray(V, float); F = np.asarray(F, int).copy()
    if len(F) == 0:
        return V, F
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    hint = np.broadcast_to(np.asarray(hint, float), n.shape)
    bad = (n * hint).sum(1) < 0
    F[bad] = F[bad][:, ::-1]
    return V, F


class Frame:
    """Wall frame. origin: world point (local model coords) of s=0, y=0, d=0; t: unit tangent (x, z); n: unit outward (x, z)."""

    def __init__(self, origin, t, n):
        self.O = np.asarray(origin, float)
        self.T = np.array([t[0], 0.0, t[1]]); self.N = np.array([n[0], 0.0, n[1]])

    def W(self, s, y, d=0.0):
        s, y, d = np.broadcast_arrays(np.asarray(s, float), np.asarray(y, float), np.asarray(d, float))
        return self.O + s[..., None] * self.T + y[..., None] * UP + d[..., None] * self.N

    def dirn(self, ds, dy, dd):
        return ds * self.T + dy * UP + dd * self.N


# ----------------------------------------------------------------------------- primitive emitters
def poly_face(B, fr: Frame, poly, d=0.0, facing=1.0):
    """Planar polygon (with holes) at depth d, facing +N (facing=1) or -N."""
    if poly.is_empty:
        return
    for p in (poly.geoms if isinstance(poly, MultiPolygon) else [poly]):
        if p.area < 1e-6:
            continue
        v, f = trimesh.creation.triangulate_polygon(p)
        V = fr.W(v[:, 0], v[:, 1], d)
        V, F = _orient(V, f, facing * fr.N)
        B.add_auto(V, F)


def ring_sides(B, fr: Frame, ring, d0, d1, inward=True):
    """Side walls of an opening (reveal) or of a proud block: extrude the ring between depths d0 and d1.
    inward=True: faces point into the ring's interior (reveals); False: outward (block sides)."""
    P = np.asarray(ring.coords)[:-1]
    if len(P) < 3:
        return
    c = np.asarray(Polygon(P).representative_point().coords[0])
    area = Polygon(P).area
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]
        if np.hypot(*(b - a)) < 1e-6:
            continue
        V = np.array([fr.W(a[0], a[1], d0), fr.W(b[0], b[1], d0), fr.W(b[0], b[1], d1), fr.W(a[0], a[1], d1)])
        e = b - a; nrm2 = np.array([-e[1], e[0]])                    # left normal in (s, y)
        if Polygon(P).exterior.is_ccw is False:
            nrm2 = -nrm2
        # left normal of a CCW ring points inside
        hint2 = nrm2 if inward else -nrm2
        hint = fr.dirn(hint2[0], hint2[1], 0.0)
        Vv, F = _orient(V, [[0, 1, 2], [0, 2, 3]], hint)
        B.add_auto(Vv, F)


def block(B, fr: Frame, poly, d0, d1, front=True, back=False):
    """Prism of a (s, y) polygon between depths d0 < d1 (front face at d1 facing +N)."""
    if poly.is_empty:
        return
    for p in (poly.geoms if isinstance(poly, MultiPolygon) else [poly]):
        if front:
            poly_face(B, fr, p, d1, 1.0)
        if back:
            poly_face(B, fr, p, d0, -1.0)
        ring_sides(B, fr, p.exterior, d0, d1, inward=False)
        for h in p.interiors:
            ring_sides(B, fr, h, d0, d1, inward=True)


def rect(s0, s1, y0, y1):
    return box(min(s0, s1), min(y0, y1), max(s0, s1), max(y0, y1))


def arch_poly(sc, w, y_bottom, y_spring, rise=None, n=18):
    """Opening: rectangle from y_bottom to y_spring, closed by a round (rise=None: semicircle) or segmental arch."""
    r_half = w / 2
    if rise is None or rise >= r_half - 1e-6:
        pts = [(sc + r_half * math.cos(a), y_spring + r_half * math.sin(a)) for a in np.linspace(0, math.pi, n)]
    else:
        R = (r_half ** 2 + rise ** 2) / (2 * rise); yc = y_spring + rise - R; a0 = math.asin(r_half / R)
        pts = [(sc + R * math.sin(a), yc + R * math.cos(a)) for a in np.linspace(a0, -a0, n)]
    return Polygon([(sc - r_half, y_bottom), (sc + r_half, y_bottom)] + pts[1:-1] + [(sc - r_half, y_spring)]).buffer(0)


# ----------------------------------------------------------------------------- windows
def window(Bs, fr: Frame, opening, reveal=0.32, frame_w=0.08, bars=(2, 3), glass_d=None, transom=None):
    """Recessed window in an opening polygon: reveal (ashlar), painted frame ring, glazing bars, glass.
    bars = (vertical bars, horizontal bars) for sash panes; transom: y of a transom bar (fanlights)."""
    glass_d = -reveal + 0.07 if glass_d is None else glass_d
    ring_sides(Bs["reveal"], fr, opening.exterior, 0.0, -reveal, inward=True)
    inner = opening.buffer(-frame_w, join_style=2)
    if inner.is_empty:
        return
    poly_face(Bs["frame"], fr, opening.difference(inner), glass_d + 0.06, 1.0)
    ring_sides(Bs["frame"], fr, inner.exterior, glass_d + 0.06, glass_d, inward=True)
    poly_face(Bs["glass"], fr, inner, glass_d, 1.0)
    s0, y0, s1, y1 = inner.bounds
    bw = 0.035
    lines = []
    for k in range(1, bars[0] + 1):
        x = s0 + (s1 - s0) * k / (bars[0] + 1); lines.append(rect(x - bw / 2, x + bw / 2, y0, y1))
    for k in range(1, bars[1] + 1):
        y = y0 + (y1 - y0) * k / (bars[1] + 1); lines.append(rect(s0, s1, y - bw / 2, y + bw / 2))
    if transom is not None:
        lines.append(rect(s0, s1, transom - 0.05, transom + 0.05))
    if lines:
        g = unary_union(lines).intersection(inner)
        block(Bs["frame"], fr, g, glass_d, glass_d + 0.04)


def sill(B, fr: Frame, sc, w, y, h=0.12, out=0.14):
    block(B, fr, rect(sc - w / 2, sc + w / 2, y - h, y), 0.0, out)


def rusticated_jambs(B, fr: Frame, sc, w, y0, y1, course=0.33, long=0.58, short=0.36, out=0.05, gap=0.012):
    """Alternating long / short blocks up both jambs of an opening (Gibbs-like rusticated surround, also quoin chains)."""
    n = max(1, int(round((y1 - y0) / course))); c = (y1 - y0) / n
    for side in (-1, 1):
        edge = sc + side * w / 2
        for k in range(n):
            ln = long if k % 2 == 0 else short
            a, b = sorted((edge, edge + side * ln))
            block(B, fr, rect(a, b, y0 + k * c + gap, y0 + (k + 1) * c - gap), 0.0, out)


def quoin_chain(B, fr: Frame, s, y0, y1, side=1, course=0.36, long=0.62, short=0.38, out=0.04, gap=0.012):
    n = max(1, int(round((y1 - y0) / course))); c = (y1 - y0) / n
    for k in range(n):
        ln = long if k % 2 == 0 else short
        a, b = (s - ln / 2, s + ln / 2) if side == 0 else sorted((s, s + side * ln))     # side 0: centred chain
        block(B, fr, rect(a, b, y0 + k * c + gap, y0 + (k + 1) * c - gap), 0.0, out)


def arch_head(B, fr: Frame, sc, w, y_spring, rise, band=0.26, out=0.06, keystone=(0.36, 0.5, 0.1), n=14):
    """Archivolt band following a round / segmental head, with a keystone."""
    outer = arch_poly(sc, w + 2 * band, y_spring - 0.001, y_spring, None if rise is None else rise + band, n)
    inner = arch_poly(sc, w, y_spring - 0.002, y_spring, rise, n)
    ring = outer.difference(inner).difference(rect(sc - w, sc + w, y_spring - 1, y_spring))
    block(B, fr, ring, 0.0, out)
    if keystone:
        kw, kh, ko = keystone
        top = y_spring + (w / 2 if rise is None else rise)
        block(B, fr, Polygon([(sc - kw / 2 * .8, top - 0.05), (sc + kw / 2 * .8, top - 0.05), (sc + kw / 2, top + kh), (sc - kw / 2, top + kh)]), 0.0, ko)


def hood(Bs, fr: Frame, sc, w, y, h=0.3, out=0.32, metal=True):
    """Projecting window hood / cornicette: limestone block with a sloped (sheet-metal) top."""
    block(Bs["trim"], fr, rect(sc - w / 2, sc + w / 2, y, y + h * 0.6), 0.0, out * 0.8)
    top = Polygon([(sc - w / 2 - .04, y + h * .6), (sc + w / 2 + .04, y + h * .6), (sc + w / 2 + .04, y + h), (sc - w / 2 - .04, y + h)])
    tgt = Bs["iron"] if metal else Bs["trim"]
    # sloped top: quad from (y+h*.6, d=out) to (y+h, d=0.02)
    for (a, b) in [((sc - w / 2 - .04), (sc + w / 2 + .04))]:
        V = np.array([fr.W(a, y + h * .6, out), fr.W(b, y + h * .6, out), fr.W(b, y + h, 0.02), fr.W(a, y + h, 0.02)])
        Vv, F = _orient(V, [[0, 1, 2], [0, 2, 3]], UP + fr.N)
        tgt.add_auto(Vv, F)
        for s_, sg in ((a, -1), (b, 1)):
            V = np.array([fr.W(s_, y + h * .6, out), fr.W(s_, y + h, 0.02), fr.W(s_, y + h * .6, 0.02)])
            Vv, F = _orient(V, [[0, 1, 2]], sg * fr.T)
            Bs["trim"].add_auto(Vv, F)


def bracket(B, fr: Frame, s, y_top, h=0.45, w=0.14, depth=0.5, d0=0.0):
    """Console / modillion: tapered side profile extruded across w."""
    prof = [(d0, y_top), (d0 + depth, y_top), (d0 + depth, y_top - h * .28), (d0 + depth * .45, y_top - h * .5), (d0 + .08, y_top - h), (d0, y_top - h)]
    P = np.array(prof)
    for sgn in (-1, 1):
        V = fr.W(np.full(len(P), s + sgn * w / 2), P[:, 1], P[:, 0])
        F = [[0, i, i + 1] for i in range(1, len(P) - 1)]
        Vv, Fv = _orient(V, F, sgn * fr.T); B.add_auto(Vv, Fv)
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]
        V = np.array([fr.W(s - w / 2, a[1], a[0]), fr.W(s + w / 2, a[1], a[0]), fr.W(s + w / 2, b[1], b[0]), fr.W(s - w / 2, b[1], b[0])])
        e = b - a; nn = np.array([e[1], -e[0]])                    # outward for a clockwise (d, y) profile
        Vv, Fv = _orient(V, [[0, 1, 2], [0, 2, 3]], fr.dirn(0, nn[1], nn[0])); B.add_auto(Vv, Fv)


def baluster(B, fr: Frame, s, y0, h, d, r=0.075, seg=8):
    prof = np.array([[r * .95, 0], [r * .95, .1], [r * .6, .14], [r * .55, .3], [r, .5], [r * .45, .78], [r * .4, .86], [r * .95, .9], [r * .95, 1.0]])
    prof[:, 1] *= h
    m = trimesh.creation.revolve(prof[::-1], sections=seg)
    m.apply_transform(trimesh.transformations.rotation_matrix(-math.pi / 2, [1, 0, 0]))
    V = m.vertices.copy(); P = fr.W(s, y0, d)
    V = P + V[:, 0:1] * fr.T + V[:, 1:2] * UP + V[:, 2:3] * fr.N
    B.add_auto(V, m.faces)


def balustrade(Bs, fr: Frame, s0, s1, y0, h=0.85, d=0.0, depth=0.26, spacing=0.22, posts=()):
    """Plinth, turned balusters, rail; posts: list of s where a square pedestal replaces balusters."""
    T = Bs["trim"]
    block(T, fr, rect(s0, s1, y0, y0 + 0.14), d - depth / 2, d + depth / 2, back=True)
    block(T, fr, rect(s0, s1, y0 + h - 0.14, y0 + h), d - depth / 2 - .02, d + depth / 2 + .02, back=True)
    poly_face(T, fr, rect(s0, s1, y0 + h, y0 + h), d, 1.0)
    V = np.array([fr.W(s0, y0 + h, d - depth / 2 - .02), fr.W(s1, y0 + h, d - depth / 2 - .02), fr.W(s1, y0 + h, d + depth / 2 + .02), fr.W(s0, y0 + h, d + depth / 2 + .02)])
    Vv, F = _orient(V, [[0, 1, 2], [0, 2, 3]], UP); T.add_auto(Vv, F)
    n = max(1, int((s1 - s0) / spacing))
    for k in range(n):
        s = s0 + (k + .5) * (s1 - s0) / n
        if any(abs(s - p) < 0.2 for p in posts):
            continue
        baluster(T, fr, s, y0 + 0.14, h - 0.28, d)
    for p in posts:
        block(T, fr, rect(p - .14, p + .14, y0, y0 + h + .05), d - depth / 2 - .03, d + depth / 2 + .03, back=True)


# ----------------------------------------------------------------------------- footprint-wide mouldings and roofs
def loft_ring(B, poly2d: Polygon, profile, base_y, to3=lambda x, y, z: np.array([x, y, z]), skip=None):
    """Moulding around a footprint: profile = [(offset_m, height_m), ...] from bottom to top (offset > 0 outward).
    Each profile point gives a mitred offset ring; consecutive rings are joined by quads. skip(x, z, y) -> True drops a quad."""
    rings = []
    poly2d = poly2d.simplify(0.02)
    for off, h in profile:
        r = (poly2d.buffer(off, join_style=2, mitre_limit=10) if abs(off) > 1e-9 else poly2d).simplify(0.001)
        c = np.asarray(r.exterior.coords)[:-1]
        if not Polygon(c).exterior.is_ccw:
            c = c[::-1]
        rings.append((c, base_y + h))
    # resample rings to equal vertex counts by matching to the base ring's corners (mitred rings keep the corner count)
    n0 = len(rings[0][0])
    for c, _ in rings:
        if len(c) != n0:
            raise ValueError("ring vertex counts differ: use a simpler footprint")
    # align starting vertex
    al = []
    for c, y in rings:
        k = int(np.argmin(np.linalg.norm(c - rings[0][0][0], axis=1))); al.append((np.roll(c, -k, 0), y))
    for (ca, ya), (cb, yb) in zip(al[:-1], al[1:]):
        for i in range(n0):
            j = (i + 1) % n0
            Q = [to3(ca[i][0], ya, ca[i][1]), to3(ca[j][0], ya, ca[j][1]), to3(cb[j][0], yb, cb[j][1]), to3(cb[i][0], yb, cb[i][1])]
            mid = (ca[i] + ca[j] + cb[i] + cb[j]) / 4
            if skip is not None and skip(mid[0], mid[1], (ya + yb) / 2):
                continue
            e = ca[j] - ca[i]; out2 = np.array([e[1], -e[0]])          # outward for CCW ring in (x, z)?
            # normal: outward in plan, plus up if the ring steps outward going up (soffits face down)
            dirv = np.array([out2[0], 0, out2[1]]); dirv /= np.linalg.norm(dirv) + 1e-12
            doff = (np.linalg.norm(cb[i] - ca[i]) * np.sign(np.dot(cb[i] - ca[i], out2))) if np.linalg.norm(cb[i] - ca[i]) > 1e-9 else 0.0
            dy = yb - ya
            hint = dirv * dy + UP * (-doff)
            if np.linalg.norm(hint) < 1e-9:
                hint = dirv
            Vv, F = _orient(np.array(Q), [[0, 1, 2], [0, 2, 3]], hint)
            B.add_auto(Vv, F)
    return al


def hip_roof(B, rect_pts, eave_y, ridge_y, to3=lambda x, y, z: np.array([x, y, z])):
    """Hip roof over a rectangle given by 4 corners (x, z) in order; ridge along the long axis."""
    P = np.asarray(rect_pts, float)
    e0, e1 = P[1] - P[0], P[2] - P[1]
    if np.linalg.norm(e0) < np.linalg.norm(e1):
        P = np.roll(P, -1, 0); e0, e1 = P[1] - P[0], P[2] - P[1]
    L, D = np.linalg.norm(e0), np.linalg.norm(e1); t = e0 / L
    c = P.mean(0); half = max(L / 2 - D / 2, 0.0)
    r0, r1 = c - t * half, c + t * half
    A = [to3(p[0], eave_y, p[1]) for p in P]; R0, R1 = to3(r0[0], ridge_y, r0[1]), to3(r1[0], ridge_y, r1[1])
    up = UP
    faces = [[A[0], A[1], R1, R0], [A[1], A[2], R1], [A[2], A[3], R0, R1], [A[3], A[0], R0]]
    cen = to3(c[0], eave_y, c[1])
    for f in faces:
        f = np.array(f); m = f.mean(0)
        hint = (m - cen) * np.array([1, 0, 1]); hint = hint / (np.linalg.norm(hint) + 1e-9) + up
        F = [[0, 1, 2], [0, 2, 3]] if len(f) == 4 else [[0, 1, 2]]
        Vv, Fv = _orient(f, F, hint)
        # roof UVs along slope: use add (planar by face normal from add_auto is fine for tiles)
        B.add_auto(Vv, Fv)
    # soffit (flat underside of the overhang) is added by the caller with the cornice
    return (R0, R1), A


def ridge_caps(B, segs, r=0.13, seg=6):
    for a, b in segs:
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = np.linalg.norm(b - a)
        if L < 1e-3:
            continue
        m = trimesh.creation.cylinder(radius=r, height=L, sections=seg * 2)
        z = np.array([0, 0, 1.0]); d = (b - a) / L
        R = trimesh.geometry.align_vectors(z, d)
        m.apply_transform(R); m.apply_translation((a + b) / 2)
        B.add_auto(m.vertices, m.faces)


def shaped_gable(half_w, base_y, shoulder_y, cap_y, cap_half=0.95, neck_half=0.8, kick=0.12, n=10):
    """Curvilinear (shaped) gable outline in (s, y), symmetric about s=0: vertical shoulder, small outward kick,
    concave sweep up to a vertical neck, flat cap block."""
    pts_r = [(half_w, base_y), (half_w, shoulder_y), (half_w + kick, shoulder_y + 0.06), (half_w + kick, shoulder_y + 0.2), (half_w - 0.05, shoulder_y + 0.22)]
    # concave quarter-ellipse sweep from (half_w-0.05, shoulder_y+0.22) to (neck_half, cap_y-0.25)
    x0, y0 = half_w - 0.05, shoulder_y + 0.22; x1, y1 = neck_half, cap_y - 0.3
    for a in np.linspace(0, math.pi / 2, n)[1:]:
        pts_r.append((x0 - (x0 - x1) * math.sin(a), y1 - (y1 - y0) * math.cos(a)))   # concave sweep
    pts_r += [(neck_half, cap_y - 0.3), (cap_half, cap_y - 0.3), (cap_half, cap_y), (0.0, cap_y)]
    pts_l = [(-x, y) for x, y in pts_r[::-1]][1:]
    return Polygon(pts_r + pts_l).buffer(0)


def pierced_parapet(Bs, fr: Frame, s0, s1, y0, h=0.85, d=0.0, depth=0.2, hole_w=0.42, hole_h=0.34, pitch=0.62, posts=()):
    """Solid stone balcony front pierced by a row of oval openings (Anderson's loggia balconies), plinth and rail."""
    T = Bs["trim"]
    panel = rect(s0, s1, y0, y0 + h)
    n = max(1, int((s1 - s0) / pitch)); holes = []
    ym = y0 + 0.14 + (h - 0.28) / 2
    for k in range(n):
        sc = s0 + (k + .5) * (s1 - s0) / n
        if any(abs(sc - p) < 0.25 for p in posts):
            continue
        from shapely.affinity import scale, translate
        holes.append(translate(scale(Point(0, 0).buffer(1.0, 16), hole_w / 2, hole_h / 2), sc, ym))
    face = panel.difference(unary_union(holes)) if holes else panel
    block(T, fr, face, d - depth / 2, d + depth / 2, back=True)
    for p in posts:
        block(T, fr, rect(p - .16, p + .16, y0, y0 + h + .06), d - depth / 2 - .04, d + depth / 2 + .04, back=True)
    block(T, fr, rect(s0 - .04, s1 + .04, y0 + h - 0.1, y0 + h + 0.02), d - depth / 2 - .03, d + depth / 2 + .03, back=True)
