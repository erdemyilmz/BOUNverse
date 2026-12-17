"""Step 20A: Washburn Hall (BSC-018), add the missing corner tower to the 14 December standalone model.

Evidence (all reference only, nothing used as texture):
  observed : a square tower at the right-hand end of the court-side facade, rising about one storey above the main eave,
             rusticated light corner chains on rubble panels, one window axis per face, arched door at the foot, a top
             storey with grouped round-arched openings and a heavy bracketed flat-topped cornice
             (Robert College photograph 'Washburn Hall', 1922, public domain; Commons 'Boğaziçi University South Campus
             Washburn Hall', Ks2754 2019, CC BY-SA 4.0, taken from the court osm-way-162852693)
  observed : the official GIS footprint has a 6.0 x 7.5 m projection at the east corner (runtime footprint vertices 18-22),
             the only corner on the court side; the tower stands on it
  estimated: cornice top 22.0 m above the model base (main eave 17.2 m; the photos put the tower top ~1 storey above it,
             level with or just above the mansard top 21.1 m; +-1.5 m)
  inferred : storey heights and window sizes follow the main block's measured passage face; the two faces against the
             main block get openings only above the mansard; flat roof.
usage: python -m architecture.washburn20   (pipeline venv)"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import trimesh
from shapely.geometry import Polygon
from shapely.ops import unary_union

from architecture.components20 import (Frame, arch_head, arch_poly, block, bracket, loft_ring, poly_face, quoin_chain, rect,
                                       rusticated_jambs, sill, window)
from architecture.detail import Bucket, _pbr

ROOT = Path(__file__).resolve().parents[2]
P0 = np.array([209.121, -18.668, 59.818])                     # campus asset position of arch-BSC-018 (unchanged)
TOWER_XZ = [(223.2, 52.8), (227.7, 56.8), (222.7, 62.5), (218.2, 58.5)]   # world x, z; first three = GIS vertices 19-21
OUTER = {(0, 1): "NE face", (1, 2): "SE (court) face"}
TOP = 22.0; CORNICE0 = 21.0
SPEC = {"registryId": "BSC-018", "step": "20A", "change": "corner tower added to the standalone model (nothing else changed)",
        "tower": {"plan_world_xz": TOWER_XZ, "plan_status": "observed (GIS footprint projection, vertices 19-21; 4th corner closes the square inside the main block)",
                  "cornice_top_m": [TOP, "estimated (+-1.5 m) from the 1922 and 2019 photos: about one storey above the 17.2 m eave"],
                  "storeys": ["inferred", "sills / heads of the main block's measured passage face: 5.26-7.51, 9.86-12.21, 14.09-15.96"],
                  "top_storey": ["observed (1922)", "three round-arched openings per face, 17.6-20.3 m"],
                  "door": ["observed (1922)", "arched door at the foot of the court face"],
                  "roof": ["inferred", "flat behind the cornice"]}}


def build(src: Path, out: Path):
    loc = [np.array([x - P0[0], z - P0[2]]) for x, z in TOWER_XZ]
    poly = Polygon(loc); poly = poly if poly.exterior.is_ccw else Polygon(loc[::-1])
    # the 14 December model already walls this footprint projection up to the eave (with its own window guesses): the
    # tower faces stand 0.15 m proud of it so they replace that facade instead of z-fighting with it
    poly = Polygon(np.asarray(poly.buffer(0.42, join_style=2).exterior.coords)[:-1]); poly = poly if poly.exterior.is_ccw else Polygon(np.asarray(poly.exterior.coords)[::-1])
    loc = [np.asarray(poly.exterior.coords)[np.argmin([np.linalg.norm(np.asarray(c) - q) for c in poly.exterior.coords])] for q in loc]
    B = {k: Bucket(t) for k, t in {"stone": 16.0, "trim": 4.0, "fascia": 4.0, "frame": 1.0, "glass": 1.0}.items()}
    Bs = {"trim": B["trim"], "iron": B["fascia"], "reveal": B["trim"], "frame": B["frame"], "glass": B["glass"]}
    ring = np.asarray(poly.exterior.coords)[:-1]
    for i in range(4):
        a, b = ring[i], ring[(i + 1) % 4]
        L = float(np.linalg.norm(b - a)); t = (b - a) / L; n = np.array([t[1], -t[0]])
        fr = Frame([a[0], 0.0, a[1]], t, n)
        # is this an outer face? match against the original vertex order
        ia = int(np.argmin([np.linalg.norm(a - q) for q in loc])); ib = int(np.argmin([np.linalg.norm(b - q) for q in loc]))
        outer = (min(ia, ib), max(ia, ib)) in OUTER
        c = L / 2; WW = 1.08
        ops = []; wins = []
        if outer:
            for y0, y1, rise in ((5.258, 7.512, 0.2), (9.86, 12.207, None), (14.085, 15.963, None)):
                op = arch_poly(c, WW, y0, y1, rise) if rise else rect(c - WW / 2, c + WW / 2, y0, y1); ops.append(op); wins.append((op, y0, y1, rise))
            if OUTER[(min(ia, ib), max(ia, ib))].startswith("SE"):
                door = arch_poly(c, 1.5, 0.3, 3.1); ops.append(door); wins.append((door, 0.3, 3.1, "door"))
            else:
                op = rect(c - .47, c + .47, 1.878, 3.38); ops.append(op); wins.append((op, 1.878, 3.38, None))
        trip = [arch_poly(c + k * 1.25, 0.85, 17.6, 19.88) for k in (-1, 0, 1)]
        ops += trip
        wall = rect(0, L, -1.0, CORNICE0).difference(unary_union(ops))
        poly_face(B["stone"], fr, wall, 0.0)
        # light frame: corner chains, smooth top storey, band courses
        for s0, sd in ((0.0, 1), (L, -1)):
            quoin_chain(B["trim"], fr, s0, 0.6, 16.9, side=sd, course=0.4, long=0.75, short=0.45, out=0.04)
        top = rect(0, L, 16.9, CORNICE0).difference(unary_union(trip))
        block(B["trim"], fr, top, 0.0, 0.05)
        for y, h, o in ((4.319, .329, .094), (8.827, .423, .094), (13.334, .47, .113), (16.75, .2, .12)):
            block(B["trim"], fr, rect(-o, L + o, y, y + h), -0.2, o)
        block(B["trim"], fr, rect(-.08, L + .08, -1.0, 0.939), -0.2, 0.08)
        for op, y0, y1, rise in wins:
            if rise == "door":
                window(Bs, fr, op, reveal=0.36, bars=(1, 1), transom=2.3)
                arch_head(B["trim"], fr, c, 1.5, 2.35, None, band=0.28, out=0.07, keystone=(0.34, 0.5, 0.1))
                continue
            window(Bs, fr, op, reveal=0.3, bars=(1, 2))
            sill(B["trim"], fr, c, WW + .4, y0, h=.12, out=.12)
            rusticated_jambs(B["trim"], fr, c, WW + 0.2, y0, y1 + (rise or 0) + .1, course=0.34, long=0.5, short=0.3, out=0.04)
        for k, op in zip((-1, 0, 1), trip):
            window(Bs, fr, op, reveal=0.35, bars=(1, 2), transom=19.45)
            arch_head(B["trim"], fr, c + k * 1.25, 0.85, 19.455, None, band=0.16, out=0.08, keystone=None)
        block(B["trim"], fr, rect(c - 2.05, c + 2.05, 17.45, 17.6), 0.0, 0.14)          # sill course of the arcade
        for s in np.arange(0.45, L - 0.2, 0.75):
            bracket(B["trim"], fr, s, 21.55, h=0.5, w=0.13, depth=0.55, d0=0.03)
    loft_ring(B["trim"], poly, [(0.0, CORNICE0), (0.06, CORNICE0 + .03), (0.06, 21.55), (0.62, 21.55), (0.62, 21.8), (0.7, 21.86), (0.7, TOP), (0.0, TOP)], 0.0)
    v, f = trimesh.creation.triangulate_polygon(poly.buffer(0.0))
    V = np.c_[v[:, 0], np.full(len(v), TOP - 0.02), v[:, 1]]
    from architecture.components20 import _orient
    Vv, F = _orient(V, f, [0, 1, 0]); B["fascia"].add_auto(Vv, F)
    # merge into the existing model
    sc = trimesh.load(src, force="scene")
    mats = {"stone": "wash_stone", "trim": "wash_trim", "fascia": "hw_fascia", "frame": "hw_frame", "glass": "alh_glass"}
    n = 0
    for k, b in B.items():
        m = b.mesh(_pbr(mats[k]))
        if m is None:
            continue
        n += len(m.faces)
        sc.add_geometry(m, node_name=f"tower20_{k}", geom_name=f"tower20_{k}")
    out.parent.mkdir(parents=True, exist_ok=True)
    sc.export(out)
    (out.parent / "spec20.json").write_text(json.dumps(SPEC, indent=1, ensure_ascii=False), encoding="utf-8")
    return n


if __name__ == "__main__":
    src = ROOT / "frontend/public/campus/models/architecture/BSC-018.glb"
    out = ROOT / "data/architecture/BSC-018/v20/BSC-018_v20_arch.glb"
    print("wrote", out, build(src, out), "tower triangles")
