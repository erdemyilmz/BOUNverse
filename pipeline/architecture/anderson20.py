"""Step 20A: Anderson Hall (BSC-050) high-fidelity exterior, the architectural benchmark.

Every dimension below carries a status:
  observed  : measured on the owner's night photograph (camera solved from the official GIS footprint, 9 px rms; see
              experiments/nextgen/work/v20/night_pose.json) and/or the rectified HWS0S5J4CrM 670 s frame, or read
              directly in the 1922 Robert College photograph (public domain) where it agrees with today's building
  estimated : derived from those measurements with a stated assumption
  inferred  : not seen in any source; follows the observed vocabulary of the building
Heights are metres above the building base (campus asset y = -9.896, the lowest ground along the front wall).

usage: python -m architecture.anderson20 [out.glb]   (from pipeline/, pipeline venv)"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import trimesh
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from architecture.components20 import (Frame, rusticated_jambs, pierced_parapet, arch_head, arch_poly, balustrade, block, bracket, hip_roof, hood, loft_ring,
                                       poly_face, quoin_chain, rect, ridge_caps, ring_sides, shaped_gable, sill, window)
from architecture.detail import Bucket, _pbr
from common import DATA_DIR, CAMPUS_DIR

ROOT = Path(__file__).resolve().parents[2]
P0 = np.array([43.458, -9.896, 46.773])                 # campus asset position of arch-BSC-050 (unchanged)
O = np.array([55.76, 27.82]); Uv = np.array([-7.19, 40.87]); LEN = float(np.linalg.norm(Uv)); U = Uv / LEN
V = np.array([U[1], -U[0]]); V = -V if V[0] > 0 else V   # into the building (west)
DEPTH = 16.6

SPEC = {
    "registryId": "BSC-050", "name": "Anderson Hall", "step": "20A",
    "frame": {"origin_xz": O.tolist(), "u_dir_xz": U.tolist(), "v_dir_xz": V.tolist(), "length_m": LEN, "depth_m": DEPTH,
              "status": "observed", "source": "official GIS footprint (university ykr_yapi), east wall NE -> SE corner"},
    "heights": {
        "cornice_top": [19.0, "observed", "night photo 19.0 m (range 18.2-19.8 over pitch, stair-node elevation and eye-height assumptions)"],
        "soffit": [18.8, "observed", "night photo 18.7 +-0.8"],
        "frieze": [[18.1, 18.65], "observed", "night photo: plain band with paired brackets above the top-floor heads"],
        "ridge": [23.25, "observed", "night photo 23.25 (22.4-24.1)"],
        "gable_cap": [21.6, "observed", "night photo 21.7 / 21.4 (north / south bay)"],
        "gable_shoulder": [20.0, "observed", "night photo, bay parapet shoulders"],
        "storeys": {"ground": [[1.9, 4.4], "inferred", "1922 photo proportions; hidden by trees today"],
                    "second": [[6.45, 8.7], "observed", "night photo sill 6.45, head 8.71 (south bay tripartite window and main wall)"],
                    "third": [[10.75, 13.9], "observed", "night photo sill 10.75, segmental crown 13.88, keystone above"],
                    "top": [[15.9, 18.07], "observed", "night photo sill 15.90, head 18.07"]},
        "hoods": [[15.55, 15.9], "observed", "dark sloped tops under the top-floor sills (night photo, 670 s frame): one per third-floor window, 2.5 m wide"],
        "bands": [[[0.0, 0.92], "inferred", "plinth"], [[5.3, 5.55], "inferred", "string course under the second floor (1922 photo shows one)"],
                  [[10.3, 10.78], "observed", "sill course of the third floor (night photo 10.4-10.8)"]]},
    "front_axes_u": [[2.0, 5.8, 14.65, 17.7, 20.75, 23.8, 26.85, 35.7, 39.5], "observed",
                     "photo-fitted window axes 2.09, 5.86, 14.64, 17.66, 20.72, 23.67, 26.81, 35.77 (symmetric about 20.75)"],
    "window_w": [1.15, "observed", "top-floor window 77 px at 66.9 px/m"],
    "bays": {"centres_u": [10.55, 30.95], "width": 5.0, "proud": 0.45,
             "status": {"centres": "observed", "width": "observed (night photo 4.6-5.1 m)", "proud": "inferred (cornice returns visible; depth not measurable)"},
             "arch": {"w": 3.3, "bottom": 10.75, "spring": 17.55, "status": "observed: two-storey round-arched recess, crown just above the main cornice line (2016 photo)"},
             "recess_depth": [1.65, "inferred"],
             "balcony": {"floor": 14.9, "rail_top": 15.65, "status": "observed (night photo), stone balusters"},
             "loggia_window": {"w": 2.3, "bottom": 15.0, "spring": 16.95, "status": "observed: round-headed window behind the balcony"},
             "lower_window": {"w": 2.5, "sill": 10.95, "head": 13.3, "status": "observed (2016 photo): tripartite narrow / wide / narrow"},
             "second_floor": {"pattern": "tripartite 0.55 / 1.3 / 0.55", "status": "observed (night photo, south bay)"},
             "entrance": {"w": 1.8, "spring": 3.0, "status": "inferred from the 1922 photo (arched doorways at the head of the twin stairs)"},
             "gable": {"cap_half": 0.55, "neck_half": 0.45, "status": "observed outline (night photo, 670 s frame)"}},
    "corner_strip_w": [0.8, "observed", "plain light ashlar at the corners (night photo)"],
    "pier_chains": ["observed", "light rusticated chain (alternating long/short blocks) in the middle of every pier; grey rubble panels between"],
    "roof": {"type": "hip", "overhang": 0.85, "material": "red clay tile", "status": "observed (Commons 2005 PD, 2016 CC BY-SA 2.0, 1922)"},
    "sides_and_rear": ["inferred", "same vocabulary as the front without bays; windows dropped where the terrain (rear is ~5 m higher) covers them"],
    "rear_annex": ["inferred", "rear projection on the official footprint (stair wing); height assumed equal to the main block"],
}


def terrain_fn():
    T = np.load(ROOT / "data/processed/terrain_detail.npz")
    x0, z0, st, Y = float(T["x0"]), float(T["z0"]), float(T["step"]), T["y"]

    def ty(x, z):
        fx, fz = (x - x0) / st, (z - z0) / st
        ix = int(np.clip(math.floor(fx), 0, Y.shape[1] - 2)); iz = int(np.clip(math.floor(fz), 0, Y.shape[0] - 2))
        ax, az = min(max(fx - ix, 0), 1), min(max(fz - iz, 0), 1)
        return float(Y[iz, ix] * (1 - ax) * (1 - az) + Y[iz, ix + 1] * ax * (1 - az) + Y[iz + 1, ix] * (1 - ax) * az + Y[iz + 1, ix + 1] * ax * az)
    return ty


def uv2loc(u, v):
    w = O + u * U + v * V
    return np.array([w[0] - P0[0], w[1] - P0[2]])


def to3(x, y, z):
    return np.array([x, y, z])


def build(out_glb: Path):
    ty = terrain_fn()
    B = {k: Bucket(t) for k, t in {"stone": 2.0, "ashlar": 3.0, "trim": 3.0, "reveal": 3.0, "frame": 1.0, "glass": 1.0, "roof": 2.5, "iron": 2.2}.items()}
    Bs = {"trim": B["trim"], "iron": B["iron"], "reveal": B["reveal"], "frame": B["frame"], "glass": B["glass"]}
    H = SPEC["heights"]; WW = 1.15
    corners = [uv2loc(0, 0), uv2loc(LEN, 0), uv2loc(LEN, DEPTH), uv2loc(0, DEPTH)]   # NE, SE, SW, NW (local x, z)
    # annex (inferred): rear projection, u 17.6-25.0, v 16.6-23.0 (official footprint, notches simplified)
    ann = [uv2loc(17.6, DEPTH), uv2loc(25.0, DEPTH), uv2loc(25.0, 23.0), uv2loc(17.6, 23.0)]

    def frame_of(a, b):
        """Wall from a to b (local x, z), outward normal to the right of a->b for a CCW (x, z) loop."""
        t = (b - a) / np.linalg.norm(b - a)
        n = np.array([t[1], -t[0]])
        return Frame([a[0], 0.0, a[1]], t, n), float(np.linalg.norm(b - a))

    main = Polygon(corners)
    if not main.exterior.is_ccw:
        main = Polygon(corners[::-1])
    loop = np.asarray(main.exterior.coords)[:-1]
    front_dir = -V                                                        # east
    walls = []
    for i in range(4):
        a, b = loop[i], loop[(i + 1) % 4]
        fr, L = frame_of(a, b)
        kind = "front" if np.dot(fr.N[[0, 2]], front_dir) > 0.9 else ("rear" if np.dot(fr.N[[0, 2]], front_dir) < -0.9 else "side")
        walls.append((kind, fr, L))
    aloop = Polygon(ann); aloop = aloop if aloop.exterior.is_ccw else Polygon(ann[::-1])
    al = np.asarray(aloop.exterior.coords)[:-1]
    for i in range(4):
        a, b = al[i], al[(i + 1) % 4]
        fr, L = frame_of(a, b)
        if np.dot(fr.N[[0, 2]], front_dir) > 0.9:                       # face hidden against the main rear wall
            continue
        walls.append(("annex", fr, L))

    top_wall = H["frieze"][0][0]
    bay_c, bay_w, bay_p = SPEC["bays"]["centres_u"], SPEC["bays"]["width"], SPEC["bays"]["proud"]

    def storey_windows(kind, fr, L):
        """(s, storey) list for a wall."""
        if kind == "front":
            # the frame for the front runs SE->NE or NE->SE; map u to s
            pass
        return []

    for kind, fr, L in walls:
        # u (from the NE corner) -> s along this frame
        if kind == "front":
            s_of_u = (lambda u: u) if np.dot(fr.T[[0, 2]], U) > 0 else (lambda u, L=L: L - u)
            axes = [s_of_u(u) for u in SPEC["front_axes_u"][0]]
            bays = [s_of_u(u) for u in bay_c]
        else:
            n = max(1, int(round((L - 2.4) / 3.3)))
            axes = [1.2 + (k + .5) * (L - 2.4) / n for k in range(n)] if L > 4 else []
            bays = []
        openings = []; extras = []
        for s in axes:
            wx = fr.W(s, 0, 0); g = ty(wx[0] + P0[0], wx[2] + P0[2]) - P0[1]          # local terrain height at this window
            st = [("ground", 1.9, 4.2, 0.18), ("second", 6.45, 8.5, 0.2), ("third", 10.75, 13.5, 0.38), ("top", 15.9, 18.07, None)]
            for name, y0, y1, rise in st:
                if y0 < g + 0.35:
                    continue
                op = arch_poly(s, WW, y0, y1, rise) if rise else rect(s - WW / 2, s + WW / 2, y0, y1)
                openings.append(op); extras.append((name, s, y0, y1, rise))
        if kind == "front":
            for c in bays:                                                   # bay regions are built separately
                openings.append(rect(c - bay_w / 2, c + bay_w / 2, -1.0, top_wall))
        y_bottom = -1.5
        wall = rect(0, L, y_bottom, top_wall).difference(unary_union(openings))
        poly_face(B["stone"], fr, wall, 0.0)
        # corner strips (plain ashlar) and pier chains
        for s0 in (0.0, L - 0.8):
            block(B["ashlar"], fr, rect(s0, s0 + 0.8, y_bottom, top_wall), 0.0, 0.035)
        edges = []
        for k, s_ in enumerate(axes):                                       # cornice brackets over each window jamb
            edges += [s_ - 0.95, s_ + 0.95]
        # windows
        for name, s, y0, y1, rise in extras:
            op = arch_poly(s, WW, y0, y1, rise) if rise else rect(s - WW / 2, s + WW / 2, y0, y1)
            window(Bs, fr, op, reveal=0.32, bars=(1, 2) if name != "third" else (1, 3))
            sill(B["trim"], fr, s, WW + 0.5, y0, h=0.14, out=0.13)
            # rusticated jambs (observed, 2016 photo: alternating long / short light blocks both sides of every window)
            rusticated_jambs(B["ashlar"], fr, s, WW + 0.24, y0 - 0.02, y1 + (rise or 0.0) + 0.1, course=0.34, long=0.5, short=0.28, out=0.045)
            # plain architrave surround
            sur = (arch_poly(s, WW + 0.4, y0, y1, None if rise is None else rise + 0.2) if rise else rect(s - WW / 2 - .2, s + WW / 2 + .2, y0, y1 + .2)).difference(op)
            block(B["trim"], fr, sur, 0.0, 0.045)
            if rise:
                arch_head(B["trim"], fr, s, WW + 0.4, y1, rise + 0.2, band=0.0001, keystone=(0.34, 0.55, 0.1))
                if name == "third":                                          # observed: hood cornice with keystone over each third-floor arch
                    hood(Bs, fr, s, 2.3, y1 + rise + 0.32, h=0.38, out=0.28, metal=False)
        # brackets under the soffit (paired) above every chain and at the corners
        for s in edges + [0.4, L - 0.4]:
            for o in (-0.17, 0.17):
                bracket(B["trim"], fr, s + o, 18.8, h=0.55, w=0.12, depth=0.72, d0=0.03)
        # bays
        for c in bays:
            build_bay(B, Bs, fr, c, bay_w, bay_p)

    # footprint mouldings: plinth, bands, frieze + cornice (mitred around the main block and the annex)
    fp = unary_union([main, aloop])
    fp = Polygon(fp.exterior)
    bay_s = [(uv2loc(c - bay_w / 2, 0), uv2loc(c + bay_w / 2, 0)) for c in bay_c]

    def in_bay(x, z, y):
        for a, b in bay_s:
            t = b - a; L = np.linalg.norm(t); t /= L; p = np.array([x, z]) - a
            if -0.05 < np.dot(p, t) < L + 0.05 and abs(np.dot(p, np.array([t[1], -t[0]]))) < 1.2:
                return True
        return False
    for fpp in (main, aloop):
        loft_ring(B["ashlar"], fpp, [(0.0, -1.5), (0.08, -1.5), (0.08, 0.85), (0.0, 0.92)], 0.0, skip=lambda x, z, y: in_bay(x, z, y) and False)
        loft_ring(B["trim"], fpp, [(0.0, 5.3), (0.1, 5.32), (0.1, 5.52), (0.0, 5.56)], 0.0, skip=in_bay)
        loft_ring(B["trim"], fpp, [(0.0, 10.3), (0.13, 10.34), (0.13, 10.72), (0.0, 10.78)], 0.0, skip=in_bay)
        loft_ring(B["trim"], fpp, [(0.0, 18.07), (0.04, 18.08), (0.04, 18.65), (0.1, 18.7), (0.15, 18.8), (0.86, 18.8), (0.86, 19.0), (0.89, 19.05), (0.89, 19.08)],
                  0.0, skip=lambda x, z, y: in_bay(x, z, y) and y < 18.79)
    # roofs: main hip and annex hip, clay tile; ridge and hip caps
    ov = 0.86
    mr = Polygon(corners).buffer(ov, join_style=2); c4 = np.asarray(mr.exterior.coords)[:-1]
    (r0, r1), A = hip_roof(B["roof"], c4, 19.08, 23.25)
    ridge_caps(B["roof"], [(r0, r1)] + [(a, r0 if np.linalg.norm(a - r0) < np.linalg.norm(a - r1) else r1) for a in A], r=0.11)
    pitch = math.atan((23.25 - 19.08) / (DEPTH / 2 + ov))
    ar = Polygon(ann).buffer(ov, join_style=2); c4a = np.asarray(ar.exterior.coords)[:-1]
    short = min(np.linalg.norm(c4a[1] - c4a[0]), np.linalg.norm(c4a[2] - c4a[1]))
    (a0, a1), AA = hip_roof(B["roof"], c4a, 19.08, 19.08 + math.tan(pitch) * short / 2)
    ridge_caps(B["roof"], [(a0, a1)], r=0.11)
    # soffit under the overhang is part of the cornice loft (0.15 -> 0.86 at 18.8)
    # chimneys (observed: four stacks flank the bays, 670 s frame)
    for u0 in (16.5, 24.2):   # inferred: low stacks near the ridge (front stacks not seen in any photo)
        a = uv2loc(u0, 7.6); b = uv2loc(u0 + 0.8, 8.4)
        ch = trimesh.creation.box(extents=[0.7, 5.0, 0.7]); ch.apply_translation([(a[0] + b[0]) / 2, 19.0 + 2.5, (a[1] + b[1]) / 2])
        B["ashlar"].add_mesh(ch)
        cap = trimesh.creation.box(extents=[1.0, 0.18, 1.0]); cap.apply_translation([(a[0] + b[0]) / 2, 24.09, (a[1] + b[1]) / 2])
        B["trim"].add_mesh(cap)

    mats = {"stone": "a20_rubble_grey", "ashlar": "a20_ashlar_cream", "trim": "a20_limestone_trim", "reveal": "a20_ashlar_cream",
            "frame": "a20_timber_paint", "glass": "alh_glass", "roof": "a20_roof_clay", "iron": "a20_iron_paint"}
    keys = {"stone": "stone", "ashlar": "trim", "trim": "trim", "reveal": "trim", "frame": "frame", "glass": "glass", "roof": "roof", "iron": "iron"}
    sc = trimesh.Scene(); tri = 0
    for k, b in B.items():
        m = b.mesh(_pbr(mats[k]))
        if m is None:
            continue
        tri += len(m.faces)
        sc.add_geometry(m, node_name=f"{k}_{keys[k]}", geom_name=f"{k}_{keys[k]}")
    out_glb.parent.mkdir(parents=True, exist_ok=True)
    sc.export(out_glb)
    return tri


def build_bay(B, Bs, fr, c, w, p):
    """Anderson's projecting bay: smooth ashlar pavilion, two-storey round-arched loggia with balcony, tripartite second
    floor window, arched entrance, shaped gable parapet."""
    bs = SPEC["bays"]; A = bs["arch"]; hw = w / 2
    ar = arch_poly(c, A["w"], A["bottom"], A["spring"])
    tri = [rect(c - 0.65, c + 0.65, 6.45, 8.7), rect(c - 1.12 - .55, c - 1.12, 6.45, 8.7), rect(c + 1.12, c + 1.12 + .55, 6.45, 8.7)]
    door = arch_poly(c, bs["entrance"]["w"], 0.3, bs["entrance"]["spring"])
    from shapely.affinity import translate
    gable = translate(shaped_gable(hw, 18.6, 20.0, 21.6, cap_half=0.55, neck_half=0.45), c, 0.0)
    face = unary_union([rect(c - hw, c + hw, -1.5, 18.8), gable]).difference(unary_union([ar] + tri + [door]))
    # pavilion block (front face at +p, sides back to the wall plane)
    poly_face(B["ashlar"], fr, face, p)
    for sgn in (-1, 1):
        s = c + sgn * hw
        V = np.array([fr.W(s, -1.5, 0), fr.W(s, -1.5, p), fr.W(s, 18.8, p), fr.W(s, 18.8, 0)])
        from architecture.components20 import _orient
        Vv, F = _orient(V, [[0, 1, 2], [0, 2, 3]], sgn * fr.T); B["ashlar"].add_auto(Vv, F)
    # gable thickness: sides of the gable outline from the wall plane back into the roof
    from architecture.components20 import ring_sides as _rs
    g_only = gable.difference(rect(c - hw - 1, c + hw + 1, -5, 18.8))
    for gp in (g_only.geoms if hasattr(g_only, "geoms") else [g_only]):
        _rs(B["ashlar"], fr, gp.exterior, -0.9, p, inward=False)
        poly_face(B["ashlar"], fr, gp, -0.9, -1.0)
    # coping band along the gable top (trim)
    cop = gable.difference(gable.buffer(-0.12, join_style=2)).difference(rect(c - hw - 1, c + hw + 1, -5, 19.95))
    block(B["trim"], fr, cop, p, p + 0.05)
    # loggia: arch reveal down to the back wall, back wall with window, balcony slab, balustrade, brackets
    depth = bs["recess_depth"][0]; back = p - depth
    ring_sides(B["ashlar"], fr, ar.exterior, p, back, inward=True)
    lw = arch_poly(c, bs["loggia_window"]["w"], bs["loggia_window"]["bottom"], bs["loggia_window"]["spring"])
    y_a, y_b = bs["lower_window"]["sill"], bs["lower_window"]["head"]           # observed (2016): tripartite window under the balcony
    low = unary_union([rect(c - 0.6, c + 0.6, y_a, y_b), rect(c - 1.25, c - 0.8, y_a, y_b), rect(c + 0.8, c + 1.25, y_a, y_b)])
    poly_face(B["stone"], fr, ar.difference(unary_union([lw, low])), back)
    from architecture.components20 import Frame as _F
    fb = _F(fr.W(0, 0, back), fr.T[[0, 2]], fr.N[[0, 2]])
    window(Bs, fb, Polygon([(x, y) for x, y in lw.exterior.coords]), reveal=0.25, bars=(2, 3), transom=bs["loggia_window"]["spring"])
    for lp in low.geoms:
        window(Bs, fb, lp, reveal=0.25, bars=(1, 2))
    fl = bs["balcony"]["floor"]
    block(B["trim"], fr, rect(c - A["w"] / 2, c + A["w"] / 2, fl - 0.25, fl), back, p + 0.12, back=False)
    V = np.array([fr.W(c - A["w"] / 2, fl, back), fr.W(c + A["w"] / 2, fl, back), fr.W(c + A["w"] / 2, fl, p + .12), fr.W(c - A["w"] / 2, fl, p + .12)])
    from architecture.components20 import _orient as _o
    Vv, F = _o(V, [[0, 1, 2], [0, 2, 3]], np.array([0, 1.0, 0])); B["trim"].add_auto(Vv, F)
    V = np.array([fr.W(c - A["w"] / 2, fl - .25, back), fr.W(c + A["w"] / 2, fl - .25, back), fr.W(c + A["w"] / 2, fl - .25, p + .12), fr.W(c - A["w"] / 2, fl - .25, p + .12)])
    Vv, F = _o(V, [[0, 1, 2], [0, 2, 3]], np.array([0, -1.0, 0])); B["trim"].add_auto(Vv, F)
    pierced_parapet(Bs, fr, c - A["w"] / 2, c + A["w"] / 2, fl, h=0.85, d=p - 0.05, depth=0.22, posts=(c - A["w"] / 2 + .16, c + A["w"] / 2 - .16))
    for o in (-1.0, 1.0):
        bracket(B["trim"], fr, c + o, fl - 0.25, h=0.6, w=0.2, depth=0.4, d0=p - 0.3)
    # archivolt, impost blocks
    arch_head(B["trim"], fr, c, A["w"], A["spring"], None, band=0.28, out=p + 0.06, keystone=None)
    for sgn in (-1, 1):
        block(B["trim"], fr, rect(c + sgn * A["w"] / 2, c + sgn * (A["w"] / 2 + 0.32), A["spring"] - 0.22, A["spring"]), p, p + 0.08)
    # tripartite second floor window, sills, entrance
    for op in tri:
        window(Bs, fr if False else _F(fr.W(0, 0, p), fr.T[[0, 2]], fr.N[[0, 2]]), op, reveal=0.3, bars=(1, 2))
    block(B["trim"], fr, rect(c - 1.85, c + 1.85, 6.3, 6.45), p, p + 0.12)
    fp_ = _F(fr.W(0, 0, p), fr.T[[0, 2]], fr.N[[0, 2]])
    window(Bs, fp_, door, reveal=0.45, bars=(1, 0), transom=bs["entrance"]["spring"])
    arch_head(B["trim"], fr, c, bs["entrance"]["w"], bs["entrance"]["spring"], None, band=0.26, out=p + 0.06, keystone=(0.34, 0.5, p + 0.1))
    # band courses wrapping the bay
    for y0, y1, o in ((5.3, 5.56, 0.1), (10.3, 10.78, 0.13), (-1.5, 0.92, 0.08)):
        block(B["trim"] if y0 > 0 else B["ashlar"], fr, rect(c - hw - o, c + hw + o, y0, y1), p - 0.3, p + o)
    # pedestals with cap blocks at both bay corners above the cornice (observed, 2016 photo)
    for sgn in (-1, 1):
        a, b = sorted((c + sgn * hw, c + sgn * (hw - 0.55)))
        block(B["ashlar"], fr, rect(a, b, 18.8, 19.75), p - 0.6, p + 0.02, back=False)
        block(B["trim"], fr, rect(a - 0.05, b + 0.05, 19.75, 19.95), p - 0.65, p + 0.07, back=False)
    # small cornice under the gable shoulders (returns of the main cornice onto the bay)
    for sgn in (-1, 1):
        a, b = sorted((c + sgn * hw, c + sgn * (hw - 0.75)))
        block(B["trim"], fr, rect(a - 0.05, b + 0.05, 18.6, 19.0), p, p + 0.3)


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data/architecture/BSC-050/v20/BSC-050_v20_arch.glb"
    n = build(out)
    (out.parent / "spec20.json").write_text(json.dumps(SPEC, indent=1, ensure_ascii=False), encoding="utf-8")
    print("wrote", out, n, "triangles")
