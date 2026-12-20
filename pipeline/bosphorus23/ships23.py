"""Step 23A: civilian vessels for the Bosphorus (own procedural models, CC0) and the maritime contract.

Vessel frame (every GLB): metres, origin = design waterline at mid-length on the centreline, +X = bow (forward),
+Y = up, +Z = starboard (right-handed: forward x up = starboard).  Waterline at y = 0; the hull continues below it to
the draft (the app's water surface hides it).  Heading 0 = bow towards campus -Z (north); see manifest.frame.

Each vessel: lod0 / lod1 / lod2 GLBs, material names stable across LODs (variants recolour them), and empties:
  nav_masthead[_aft], nav_port, nav_starboard, nav_stern, nav_anchor_fwd/aft, nav_allround  (COLREGS arcs in extras)
  wake_stern (+ wake_prop_p/s), wake_bow, spray_bow                                          (wake attachment)
Proportions are typical of each class (inferred from published classes, not of any specific ship); no names,
operator liveries or markings.

usage: python -m bosphorus23.ships23 [out_dir]"""
from __future__ import annotations

import json
import math
import sys

import numpy as np

from bosphorus23.glbw import Builder, write
from common import DATA_DIR

OUT = DATA_DIR / "bosphorus/v23/maritime"
NIGHT = {"note": "no emissive by day; at dusk / night set emissive = extras.night_emissive and emissiveIntensity = extras.night_emissive_strength"}
MATS = [
    {"name": "hull_paint", "color": [0.05, 0.05, 0.06, 1], "rough": 0.6, "metal": 0.1},
    {"name": "hull_boot", "color": [0.45, 0.07, 0.05, 1], "rough": 0.7},            # antifouling below the boot top
    {"name": "superstructure", "color": [0.86, 0.86, 0.83, 1], "rough": 0.55},
    {"name": "deck", "color": [0.42, 0.40, 0.36, 1], "rough": 0.85},
    {"name": "funnel", "color": [0.85, 0.66, 0.18, 1], "rough": 0.5},
    {"name": "funnel_top", "color": [0.05, 0.05, 0.05, 1], "rough": 0.7},
    {"name": "glass", "color": [0.08, 0.10, 0.12, 1], "rough": 0.08, "metal": 0.2, "extras": dict(dict(NIGHT, night_emissive_strength=1.5), night_emissive=[1.0, 0.86, 0.62])},
    {"name": "metal_grey", "color": [0.40, 0.42, 0.43, 1], "rough": 0.5, "metal": 0.4},
    {"name": "cargo_a", "color": [0.55, 0.12, 0.08, 1], "rough": 0.8},
    {"name": "cargo_b", "color": [0.10, 0.28, 0.50, 1], "rough": 0.8},
    {"name": "cargo_c", "color": [0.80, 0.78, 0.72, 1], "rough": 0.8},
    {"name": "cargo_d", "color": [0.12, 0.42, 0.22, 1], "rough": 0.8},
    {"name": "light_white", "color": [1, 1, 1, 1], "rough": 0.3, "extras": dict(dict(NIGHT, night_emissive_strength=30), night_emissive=[1, 1, 0.95])},
    {"name": "light_red", "color": [0.8, 0.05, 0.05, 1], "rough": 0.3, "extras": dict(dict(NIGHT, night_emissive_strength=30), night_emissive=[1, 0.05, 0.03])},
    {"name": "light_green", "color": [0.05, 0.7, 0.2, 1], "rough": 0.3, "extras": dict(dict(NIGHT, night_emissive_strength=30), night_emissive=[0.05, 1, 0.3])},
    {"name": "sail", "color": [0.93, 0.92, 0.88, 1], "rough": 0.8, "doubleSided": True},
    {"name": "trim_accent", "color": [0.10, 0.25, 0.55, 1], "rough": 0.5},
]
MI = {m["name"]: i for i, m in enumerate(MATS)}

# class: (L, B, depth to main deck, draft, bow fullness, stern fullness)
CLASSES = {
    "ferry_bosphorus":  dict(L=68.0, B=13.6, D=4.6, T=2.8, kind="ferry", speed_kn=[10, 14],
                             label="Bosphorus passenger ferry (classic double-ended city-line type)"),
    "ferry_catamaran":  dict(L=35.0, B=10.0, D=3.0, T=1.6, kind="cat", speed_kn=[18, 28], label="Fast passenger catamaran (sea bus type)"),
    "motor_passenger":  dict(L=22.0, B=5.6, D=2.2, T=1.3, kind="motor", speed_kn=[8, 12], label="Small passenger motor boat (cross-strait motor)"),
    "tug":              dict(L=30.0, B=10.5, D=4.2, T=4.0, kind="tug", speed_kn=[6, 12], label="Harbour / escort tug"),
    "fishing_purse":    dict(L=24.0, B=7.2, D=3.0, T=2.4, kind="fishing", speed_kn=[6, 10], label="Purse-seine fishing boat"),
    "yacht_motor":      dict(L=24.0, B=6.2, D=2.6, T=1.6, kind="yacht", speed_kn=[10, 20], label="Motor yacht"),
    "yacht_sail":       dict(L=14.0, B=4.3, D=1.5, T=2.0, kind="sail", speed_kn=[4, 7], label="Sailing yacht"),
    "cargo_bulk":       dict(L=180.0, B=30.0, D=15.0, T=10.0, kind="bulk", speed_kn=[8, 11], label="Handymax bulk carrier"),
    "cargo_container":  dict(L=150.0, B=24.0, D=12.0, T=8.0, kind="container", speed_kn=[9, 13], label="Container feeder"),
    "tanker_product":   dict(L=183.0, B=32.2, D=18.0, T=11.0, kind="tanker", speed_kn=[8, 11], label="Product tanker (MR)"),
    "cargo_general":    dict(L=95.0, B=14.0, D=7.5, T=5.5, kind="general", speed_kn=[8, 11], label="Coaster / general cargo"),
}
VARIANTS = {
    "ferry_bosphorus": [{"name": "classic", "colors": {}},
                        {"name": "white_hull", "colors": {"hull_paint": [0.85, 0.86, 0.85], "funnel": [0.80, 0.62, 0.15]}}],
    "ferry_catamaran": [{"name": "white", "colors": {"hull_paint": [0.86, 0.87, 0.87], "trim_accent": [0.06, 0.25, 0.55]}},
                        {"name": "white_red", "colors": {"hull_paint": [0.86, 0.87, 0.87], "trim_accent": [0.65, 0.08, 0.08]}}],
    "motor_passenger": [{"name": "white_blue", "colors": {"hull_paint": [0.85, 0.86, 0.85]}},
                        {"name": "white_green", "colors": {"hull_paint": [0.85, 0.86, 0.85], "trim_accent": [0.10, 0.40, 0.22]}}],
    "tug": [{"name": "red_black", "colors": {"hull_paint": [0.06, 0.06, 0.06], "superstructure": [0.75, 0.15, 0.1]}},
            {"name": "blue_white", "colors": {"hull_paint": [0.08, 0.18, 0.40]}}],
    "fishing_purse": [{"name": "blue", "colors": {"hull_paint": [0.10, 0.25, 0.55]}}, {"name": "white_red", "colors": {"hull_paint": [0.85, 0.85, 0.82], "trim_accent": [0.6, 0.1, 0.1]}}],
    "yacht_motor": [{"name": "white", "colors": {"hull_paint": [0.92, 0.92, 0.9]}}, {"name": "navy", "colors": {"hull_paint": [0.05, 0.09, 0.18]}}],
    "yacht_sail": [{"name": "white", "colors": {"hull_paint": [0.92, 0.92, 0.9]}}],
    "cargo_bulk": [{"name": "black_red", "colors": {}}, {"name": "blue_red", "colors": {"hull_paint": [0.07, 0.15, 0.32]}},
                   {"name": "grey_red", "colors": {"hull_paint": [0.30, 0.32, 0.33]}}],
    "cargo_container": [{"name": "blue", "colors": {"hull_paint": [0.08, 0.16, 0.36]}}, {"name": "black", "colors": {}},
                        {"name": "green", "colors": {"hull_paint": [0.10, 0.28, 0.20]}}],
    "tanker_product": [{"name": "red", "colors": {"hull_paint": [0.50, 0.08, 0.06], "deck": [0.30, 0.38, 0.30]}},
                       {"name": "black", "colors": {"deck": [0.30, 0.38, 0.30]}}],
    "cargo_general": [{"name": "green", "colors": {"hull_paint": [0.12, 0.30, 0.20]}}, {"name": "grey", "colors": {"hull_paint": [0.32, 0.33, 0.34]}},
                      {"name": "blue", "colors": {"hull_paint": [0.08, 0.16, 0.36]}}],
}


def hull(b, c, n_st):
    """lofted displacement hull from keel (y=-T) to main deck (y=D-T... above water = D - T freeboard)"""
    L, B, D, T = c["L"], c["B"], c["D"], c["T"]
    kind = c["kind"]
    fb = D - T                                   # freeboard at the deck edge (amidships)
    xs = np.linspace(-L / 2, L / 2, n_st)
    def half_breadth(x, y):
        u = x / (L / 2)                          # -1 stern .. 1 bow
        if kind in ("ferry",):                   # double-ended: symmetric fine ends
            f = 1 - abs(u) ** 2.2
        elif kind in ("bulk", "tanker", "container", "general"):
            f = 1 - max(0, u - 0.55) ** 1.6 / 0.45 ** 1.6 if u > 0.55 else (1 - max(0, -u - 0.75) ** 1.5 / 0.25 ** 1.5 * 0.55)
        elif kind == "tug":
            f = 1 - max(0, u - 0.3) ** 1.5 / 0.7 ** 1.5 if u > 0.3 else 1 - max(0, -u - 0.8) ** 2 / 0.2 ** 2 * 0.3
        else:                                    # boats and yachts: fine bow, transom stern
            f = 1 - max(0, u - 0.1) ** 1.4 / 0.9 ** 1.4 if u > 0.1 else 1 - max(0, -u - 0.9) * 2.5
        f = max(f, 0.0)
        depth_f = (y + T) / (T + fb)             # 0 at keel, 1 at deck: hulls flare to the deck
        bilge = 1 - (1 - min(1, depth_f / 0.35)) ** 2 if kind in ("bulk", "tanker", "container", "general", "ferry", "tug") else depth_f ** 0.6
        return max(0.02, B / 2 * f * (0.25 + 0.75 * bilge))
    sheer = lambda x: fb + (0.04 * L * ((x / (L / 2)) ** 2) if kind not in ("ferry",) else 0.015 * L * (x / (L / 2)) ** 2) * (1 if x > 0 else 0.4)
    ys = np.linspace(-T, 1.0, 8)                 # section levels; top level replaced by the sheer line
    rings = []
    for x in xs:
        top = sheer(x)
        lv = list(np.linspace(-T, top, 9))
        ring = [(x, y, half_breadth(x, min(y, fb))) for y in lv]
        rings.append(ring)
    nl = len(rings[0])
    V = []; F = []
    for r in rings:
        for x, y, h in r: V.append((x, y, h))
        for x, y, h in r: V.append((x, y, -h))
    per = 2 * nl
    for i in range(len(rings) - 1):
        a0, a1 = i * per, (i + 1) * per
        for k in range(nl - 1):
            # starboard (+z) and port (-z) shells
            F += [a0 + k, a0 + k + 1, a1 + k + 1, a0 + k, a1 + k + 1, a1 + k]
            p0, p1 = a0 + nl + k, a1 + nl + k
            F += [p0, p1 + 1, p0 + 1, p0, p1, p1 + 1]
        F += [a0, a1, a1 + nl, a0, a1 + nl, a0 + nl]                     # keel strip
    V = np.array(V)
    Fa = np.array(F).reshape(-1, 3)
    cent = V[Fa].mean(1)
    below = cent[:, 1] < 0.6
    b.tris("hull_boot", V, Fa[below].ravel())
    b.tris("hull_paint", V, Fa[~below].ravel())
    # transom / end caps
    for i, sgn in ((0, -1), (len(rings) - 1, 1)):
        a = i * per
        cap = [a + k for k in range(nl)] + [a + nl + k for k in range(nl)][::-1]
        P = V[cap]; ctr = P.mean(0)
        Vc = np.vstack([P, ctr]); m = len(P)
        Fc = []
        for k in range(m):
            Fc += ([k, (k + 1) % m, m] if sgn < 0 else [k, m, (k + 1) % m])
        b.tris("hull_paint", Vc, Fc)
    # main deck surface following the sheer
    Vd = []; Fd = []
    for i, x in enumerate(xs):
        top = sheer(x); h = half_breadth(x, fb) * 0.98
        Vd += [(x, top - 0.05, -h), (x, top - 0.05, h)]
        if i: Fd += [2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i - 2, 2 * i + 1, 2 * i]
    b.tris("deck", Vd, Fd)
    return fb, sheer, half_breadth


def box(b, mat, x0, x1, y0, y1, z0, z1):
    V = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    F = [0, 1, 3, 0, 3, 2, 4, 6, 7, 4, 7, 5, 0, 4, 5, 0, 5, 1, 2, 3, 7, 2, 7, 6, 0, 2, 6, 0, 6, 4, 1, 5, 7, 1, 7, 3]
    b.tris(mat, V, F)


def windows(b, x0, x1, y0, y1, zface, pitch=1.6, h=1.0, lod=0):
    """window row on both sides of a superstructure (thin dark glass boxes, emissive at night)"""
    if lod >= 2: return
    if lod == 1:
        for s in (-1, 1): box(b, "glass", x0, x1, y0, y0 + h, s * zface - 0.04, s * zface + 0.04)
        return
    n = max(1, int((x1 - x0) / pitch))
    for i in range(n):
        xa = x0 + i * pitch + pitch * 0.18; xb = xa + pitch * 0.64
        for s in (-1, 1): box(b, "glass", xa, xb, y0, y0 + h, s * zface - 0.04, s * zface + 0.05)


def light(b, mat, p, s=0.5):
    box(b, mat, p[0] - s / 2, p[0] + s / 2, p[1] - s / 2, p[1] + s / 2, p[2] - s / 2, p[2] + s / 2)


def vessel(name, c, lod):
    b = Builder(); L, B, T = c["L"], c["B"], c["T"]; kind = c["kind"]
    n_st = {0: 33, 1: 17, 2: 9}[lod]
    E = []                                        # empties: (name, xyz, extras)
    if kind == "cat":
        # two demi-hulls + bridge deck box
        for s in (-1, 1):
            hb = Builder(); cc = dict(c, B=B * 0.26, kind="yacht"); fb, sheer, hbf = hull(hb, cc, n_st)
            for m, d in hb.p.items():
                for i in range(len(d["pos"])): d["pos"][i] = d["pos"][i] + np.array([0, 0, s * B * 0.37])
                bb = b._b(m); offs = 0
                for P, I, N, U in zip(d["pos"], d["idx"], d["nrm"], d["uv"]):
                    bb["pos"].append(P); bb["idx"].append(I - offs + bb["n"]); bb["nrm"].append(N); bb["uv"].append(U); bb["n"] += len(P); offs += len(P)
        fb = c["D"] - T; sheer = lambda x: fb
        box(b, "hull_paint", -L / 2 + 1, L / 2 - 4, fb - 0.6, fb + 0.4, -B / 2, B / 2)
        box(b, "superstructure", -L / 2 + 3, L / 2 - 7, fb + 0.4, fb + 3.0, -B / 2 + 0.4, B / 2 - 0.4)
        box(b, "superstructure", -L / 2 + 8, L / 2 - 11, fb + 3.0, fb + 5.4, -B / 2 + 1.2, B / 2 - 1.2)
        box(b, "trim_accent", -L / 2 + 1, L / 2 - 4, fb + 0.4, fb + 0.8, -B / 2 - 0.02, B / 2 + 0.02)
        windows(b, -L / 2 + 4, L / 2 - 8, fb + 1.1, 0, B / 2 - 0.4, 1.4, 1.2, lod)
        box(b, "glass", L / 2 - 11.2, L / 2 - 10.9, fb + 3.6, fb + 4.9, -B / 2 + 1.5, B / 2 - 1.5)
        mast = (L / 2 - 14, fb + 8.0, 0)
        if lod < 2: b.beam("metal_grey", (mast[0], fb + 5.4, 0), mast, 0.25)
        E += [("nav_masthead", mast, {"type": "masthead", "color": "white", "arc_deg": 225, "range_nm": 3})]
        side_y = fb + 3.2; side_x = L / 2 - 11; stern = (-L / 2 + 1, fb + 1.0, 0)
        wake = [("wake_prop_p", (-L / 2, -T * 0.6, -B * 0.37)), ("wake_prop_s", (-L / 2, -T * 0.6, B * 0.37))]
        return b, E, side_x, side_y, stern, wake, fb
    fb, sheer, hb = hull(b, c, n_st)
    Hdeck = lambda x: sheer(x)
    wake = [("wake_prop_c", (-L / 2 + 2, -T * 0.6, 0))]
    if kind == "ferry":
        # classic ferry: two passenger decks with continuous windows, wheelhouses at both ends, one funnel amidships
        d0 = fb
        box(b, "superstructure", -L / 2 + 6, L / 2 - 6, d0, d0 + 2.7, -B / 2 + 0.6, B / 2 - 0.6)
        box(b, "superstructure", -L / 2 + 9, L / 2 - 9, d0 + 2.7, d0 + 5.3, -B / 2 + 0.9, B / 2 - 0.9)
        box(b, "deck", -L / 2 + 9, L / 2 - 9, d0 + 5.3, d0 + 5.5, -B / 2 + 0.7, B / 2 - 0.7)
        windows(b, -L / 2 + 7, L / 2 - 7, d0 + 1.0, 0, B / 2 - 0.6, 1.5, 1.2, lod)
        windows(b, -L / 2 + 10, L / 2 - 10, d0 + 3.7, 0, B / 2 - 0.9, 1.5, 1.1, lod)
        for s in (-1, 1):                                      # wheelhouses at both ends (double-ended)
            x = s * (L / 2 - 13)
            box(b, "superstructure", x - 2.2, x + 2.2, d0 + 5.5, d0 + 7.9, -3.0, 3.0)
            if lod < 2:
                box(b, "glass", x - 2.25, x + 2.25, d0 + 6.6, d0 + 7.6, -3.05, 3.05)
        box(b, "funnel", -1.6, 1.6, d0 + 5.5, d0 + 10.5, -1.3, 1.3)
        box(b, "funnel_top", -1.65, 1.65, d0 + 10.5, d0 + 11.4, -1.35, 1.35)
        if lod == 0:
            for x in np.arange(-L / 2 + 6.5, L / 2 - 6, 2.0):    # rails on the upper deck edge
                for s in (-1, 1): b.beam("superstructure", (x, d0 + 5.5, s * (B / 2 - 0.8)), (x, d0 + 6.5, s * (B / 2 - 0.8)), 0.06)
            for s in (-1, 1): b.beam("superstructure", (-L / 2 + 9, d0 + 6.5, s * (B / 2 - 0.8)), (L / 2 - 9, d0 + 6.5, s * (B / 2 - 0.8)), 0.08)
        mast = (L / 2 - 13, d0 + 11.0, 0); mast2 = (-(L / 2 - 13), d0 + 11.0, 0)
        if lod < 2:
            b.beam("metal_grey", (mast[0], d0 + 7.9, 0), mast, 0.25); b.beam("metal_grey", (mast2[0], d0 + 7.9, 0), mast2, 0.25)
        E += [("nav_masthead", mast, {"type": "masthead", "color": "white", "arc_deg": 225, "range_nm": 6, "note": "double-ended: the masthead at the end currently leading is lit"}),
              ("nav_masthead_aft", mast2, {"type": "masthead", "color": "white", "arc_deg": 225, "range_nm": 6})]
        side_x, side_y = L / 2 - 13, d0 + 6.8; stern = (-L / 2 + 1, d0 + 3.0, 0)
        wake = [("wake_prop_fwd", (L / 2 - 2, -T * 0.6, 0)), ("wake_prop_aft", (-L / 2 + 2, -T * 0.6, 0))]
    elif kind in ("bulk", "tanker", "container", "general"):
        aft = -L / 2 + 0.1 * L                                 # accommodation block aft
        hgt = {"bulk": 14, "tanker": 16, "container": 15, "general": 9}[kind]
        x_a0, x_a1 = -L / 2 + 0.035 * L, aft + 0.06 * L
        dy = Hdeck(aft)
        box(b, "superstructure", x_a0, x_a1, dy, dy + hgt, -B * 0.36, B * 0.36)
        box(b, "superstructure", x_a0 + 2, x_a1 - 1, dy + hgt, dy + hgt + 2.8, -B / 2, B / 2)   # bridge wings
        if lod < 2:
            box(b, "glass", x_a1 - 1.05, x_a1 - 0.9, dy + hgt + 0.9, dy + hgt + 2.2, -B / 2 + 0.5, B / 2 - 0.5)
            for k in range(int(hgt / 2.8)):
                windows(b, x_a0 + 1, x_a1 - 1, dy + 1 + k * 2.8, 0, B * 0.36, 2.2, 0.9, lod)
        box(b, "funnel", x_a0 - 0.5, x_a0 + 6, dy + hgt - 2, dy + hgt + 6, -2.8, 2.8)
        box(b, "funnel_top", x_a0 - 0.55, x_a0 + 6.05, dy + hgt + 6, dy + hgt + 7, -2.85, 2.85)
        fwd0, fwd1 = x_a1 + 4, L / 2 - 0.08 * L
        if kind == "bulk":                                      # hatch covers + 4 deck cranes
            nh = 5; w = (fwd1 - fwd0) / nh
            for i in range(nh):
                x0 = fwd0 + i * w + 2; x1 = x0 + w - 4; y = Hdeck((x0 + x1) / 2)
                box(b, "cargo_a" if lod else "metal_grey", x0, x1, y, y + 1.8, -B * 0.36, B * 0.36)
                if i < nh - 1 and lod < 2:
                    xc = x1 + 2
                    b.beam("funnel", (xc, y, 0), (xc, y + 14, 0), 1.6)
                    b.beam("funnel", (xc, y + 12, 0), (xc + 18, y + 5, 3), 0.8)
        elif kind == "container":
            nb = int((fwd1 - fwd0) / 13.5)
            rng = np.random.default_rng(7)
            cols = ["cargo_a", "cargo_b", "cargo_c", "cargo_d"]
            for i in range(nb):
                x0 = fwd0 + i * 13.5; y = Hdeck(x0 + 6)
                tiers = 4 if lod else int(rng.integers(3, 6))
                rows = 8 if lod == 0 else 1
                for r in range(rows):
                    z0 = -B * 0.42 + r * (B * 0.84 / rows); z1 = z0 + B * 0.84 / rows - (0.1 if rows > 1 else 0)
                    h = 2.6 * (tiers - (rng.integers(0, 2) if lod == 0 else 0))
                    box(b, cols[int(rng.integers(0, 4))] if lod == 0 else cols[i % 4], x0, x0 + 12.6, y, y + h, z0, z1)
        elif kind == "tanker":
            y = Hdeck(0)
            box(b, "deck", fwd0, fwd1, y, y + 0.4, -B * 0.45, B * 0.45)
            if lod < 2:
                for z in (-1.5, 0, 1.5):
                    b.beam("metal_grey", (fwd0, y + 1.2, z), (fwd1, y + 1.2, z), 0.6)
                b.beam("metal_grey", (fwd0 + (fwd1 - fwd0) * 0.45, y + 1, -B * 0.4), (fwd0 + (fwd1 - fwd0) * 0.45, y + 1, B * 0.4), 0.8)
                b.beam("superstructure", (fwd0, y + 3.5, 0), (fwd1, y + 3.5, 0), 1.0, 0.6)   # catwalk
        else:  # general cargo: 2 hatches + 2 cranes
            w = (fwd1 - fwd0) / 2
            for i in range(2):
                x0 = fwd0 + i * w + 2; x1 = x0 + w - 4; y = Hdeck((x0 + x1) / 2)
                box(b, "metal_grey", x0, x1, y, y + 1.4, -B * 0.38, B * 0.38)
                if lod < 2: b.beam("funnel", (x0 - 1, y, 0), (x0 - 1, y + 10, 0), 1.0); b.beam("funnel", (x0 - 1, y + 9, 0), (x0 + 12, y + 4, 0), 0.5)
        fc = L / 2 - 0.04 * L                                   # forecastle + foremast
        hw_f = hb(L / 2 - 0.06 * L, fb) * 0.85
        box(b, "hull_paint", L / 2 - 0.1 * L, L / 2 - 0.06 * L, Hdeck(fc) - 0.5, Hdeck(fc) + 2.0, -hw_f, hw_f)
        mast = (fc, Hdeck(fc) + 12, 0); mast2 = ((x_a0 + x_a1) / 2, dy + hgt + 10, 0)
        if lod < 2:
            b.beam("metal_grey", (fc, Hdeck(fc) + 2.4, 0), mast, 0.5); b.beam("metal_grey", (mast2[0], dy + hgt + 2.8, 0), mast2, 0.5)
        E += [("nav_masthead", mast, {"type": "masthead", "color": "white", "arc_deg": 225, "range_nm": 6}),
              ("nav_masthead_aft", mast2, {"type": "masthead", "color": "white", "arc_deg": 225, "range_nm": 6, "note": "vessels >= 50 m: second masthead light aft and higher"})]
        side_x, side_y = x_a1 - 1.5, dy + hgt + 2.0; stern = (-L / 2 + 0.5, dy + 3, 0)
        E += [("nav_anchor_fwd", (fc, Hdeck(fc) + 4, 0), {"type": "anchor", "color": "white", "arc_deg": 360, "when": "at anchor only"}),
              ("nav_anchor_aft", (-L / 2 + 2, dy + 2, 0), {"type": "anchor", "color": "white", "arc_deg": 360, "when": "at anchor only"})]
    else:  # tug, motor, fishing, yacht, sail
        d0 = fb
        if kind == "tug":
            box(b, "superstructure", -L * 0.15, L * 0.22, d0, d0 + 2.6, -B * 0.32, B * 0.32)
            box(b, "superstructure", -L * 0.02, L * 0.16, d0 + 2.6, d0 + 5.2, -B * 0.28, B * 0.28)
            if lod < 2: box(b, "glass", -L * 0.03, L * 0.17, d0 + 3.6, d0 + 4.8, -B * 0.285, B * 0.285)
            box(b, "funnel", -L * 0.12, -L * 0.04, d0 + 2.6, d0 + 6.0, -B * 0.32, B * 0.32)
            if lod < 2: b.beam("hull_boot", (-L / 2, d0 + 0.3, -B / 2), (L / 2 - 3, d0 + 0.3, -B / 2), 0.7); b.beam("hull_boot", (-L / 2, d0 + 0.3, B / 2), (L / 2 - 3, d0 + 0.3, B / 2), 0.7)
            mast = (L * 0.08, d0 + 9.0, 0)
        elif kind == "motor":
            box(b, "superstructure", -L * 0.38, L * 0.25, d0, d0 + 2.3, -B / 2 + 0.3, B / 2 - 0.3)
            box(b, "trim_accent", -L * 0.38, L * 0.25, d0 + 2.3, d0 + 2.5, -B / 2 + 0.2, B / 2 - 0.2)
            windows(b, -L * 0.36, L * 0.23, d0 + 0.9, 0, B / 2 - 0.3, 1.1, 0.9, lod)
            box(b, "superstructure", L * 0.12, L * 0.24, d0 + 2.5, d0 + 4.2, -1.2, 1.2)
            mast = (L * 0.18, d0 + 5.5, 0)
        elif kind == "fishing":
            box(b, "superstructure", L * 0.05, L * 0.3, d0, d0 + 3.6, -B * 0.3, B * 0.3)
            if lod < 2:
                box(b, "glass", L * 0.29, L * 0.305, d0 + 2.2, d0 + 3.2, -B * 0.28, B * 0.28)
                b.beam("metal_grey", (L * 0.1, d0 + 3.6, 0), (L * 0.1, d0 + 9, 0), 0.25)
                b.beam("metal_grey", (-L * 0.3, d0, 0), (-L * 0.3, d0 + 7, 0), 0.3)
                b.beam("metal_grey", (-L * 0.3, d0 + 6, 0), (-L * 0.05, d0 + 1.5, 0), 0.2)
                box(b, "trim_accent", -L * 0.46, -L * 0.2, d0, d0 + 1.0, -B * 0.35, B * 0.35)   # net pile
            mast = (L * 0.1, d0 + 9.2, 0)
        elif kind == "yacht":
            box(b, "superstructure", -L * 0.3, L * 0.22, d0, d0 + 2.2, -B / 2 + 0.5, B / 2 - 0.5)
            box(b, "superstructure", -L * 0.15, L * 0.1, d0 + 2.2, d0 + 4.0, -B / 2 + 0.9, B / 2 - 0.9)
            windows(b, -L * 0.28, L * 0.2, d0 + 0.8, 0, B / 2 - 0.5, 2.6, 0.8, lod)
            if lod < 2: box(b, "glass", L * 0.095, L * 0.11, d0 + 2.4, d0 + 3.7, -B / 2 + 1.0, B / 2 - 1.0)
            mast = (-L * 0.02, d0 + 5.2, 0)
        else:  # sail
            box(b, "superstructure", -L * 0.1, L * 0.18, d0, d0 + 0.8, -B * 0.3, B * 0.3)
            mh = L * 1.25
            b.beam("metal_grey", (L * 0.08, d0, 0), (L * 0.08, d0 + mh, 0), 0.18)
            if lod < 2: b.beam("metal_grey", (L * 0.08, d0 + 1.6, 0), (-L * 0.35, d0 + 1.6, 0), 0.12)
            b.tris("sail", [(L * 0.08 - 0.15, d0 + 1.7, 0), (L * 0.08 - 0.15, d0 + mh * 0.95, 0), (-L * 0.35, d0 + 1.7, 0)], [0, 1, 2, 0, 2, 1])
            b.tris("sail", [(L * 0.08 + 0.15, d0 + mh * 0.9, 0), (L * 0.46, d0 + 0.9, 0), (L * 0.1 + 0.2, d0 + 1.2, 0)], [0, 1, 2, 0, 2, 1])
            mast = (L * 0.08, d0 + mh + 0.2, 0)
            E += [("nav_allround", mast, {"type": "tricolour_masthead", "color": "red/green/white", "arc_deg": 360, "note": "sailing vessel < 20 m: tricolour at the masthead (optional)"})]
        if lod < 2 and kind != "sail": b.beam("metal_grey", (mast[0], mast[1] - 2.5, 0), mast, 0.15)
        if kind != "sail":
            E += [("nav_masthead", mast, {"type": "masthead", "color": "white", "arc_deg": 225, "range_nm": 5 if L >= 20 else 3})]
        side_x, side_y = L * 0.12, d0 + (4.0 if kind in ("tug", "fishing") else 2.4); stern = (-L / 2 + 0.3, d0 + 1.0, 0)
        if kind == "tug": E += [("nav_towing", (L * 0.08, d0 + 8.0, 0), {"type": "towing", "color": "white", "arc_deg": 225, "when": "when towing: two or three masthead lights in a vertical line"})]
        if kind == "fishing": E += [("nav_fishing", (L * 0.1, d0 + 8.0, 0), {"type": "fishing_allround", "color": "green over white", "arc_deg": 360, "when": "trawling: green over white all-round"})]
    zside = max(hb(side_x, fb) if kind != "cat" else B / 2, 1.0) if kind != "cat" else B / 2
    E += [("nav_port", (side_x, side_y, -zside - 0.3), {"type": "sidelight", "color": "red", "arc_deg": 112.5, "from": "ahead to 22.5 deg abaft the port beam"}),
          ("nav_starboard", (side_x, side_y, zside + 0.3), {"type": "sidelight", "color": "green", "arc_deg": 112.5, "from": "ahead to 22.5 deg abaft the starboard beam"}),
          ("nav_stern", stern, {"type": "sternlight", "color": "white", "arc_deg": 135})]
    if lod < 2:
        for n, p, ex in E:
            light(b, {"red": "light_red", "green": "light_green"}.get(ex.get("color"), "light_white"), p, 0.35 if L < 40 else 0.6)
    return b, E, side_x, side_y, stern, wake, fb


def main():
    out = OUT if len(sys.argv) < 2 else __import__("pathlib").Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    vessels = []
    for name, c in CLASSES.items():
        lods = {}
        for lod in (0, 1, 2):
            b, E, sx, sy, stern, wake, fb = vessel(name, c, lod)
            L, B, T = c["L"], c["B"], c["T"]
            Ew = [("wake_stern", (-L / 2, 0.0, 0.0), {"type": "wake", "width_m": round(B, 1)}),
                  ("wake_bow", (L / 2, 0.0, 0.0), {"type": "bow_wave", "width_m": round(B * 0.6, 1)}),
                  ("spray_bow", (L / 2 - 0.05 * L, fb * 0.5, 0.0), {"type": "spray"})] + [(n, p, {"type": "propeller_wash"}) for n, p in wake]
            f = out / f"{name}_lod{lod}.glb"
            n = write(f, [(f"{name}_lod{lod}", b.prims(MI), {"vessel": name, "lod": lod})], MATS,
                      empties=[(n_, p, ex) for n_, p, ex in E + Ew])
            lods[f"lod{lod}"] = {"url": f"maritime/v23/{f.name}", "bytes": n, "triangles": b.tri_count()}
        vessels.append({"id": name, "label": c["label"], "kind": c["kind"], "length_m": c["L"], "beam_m": c["B"], "draft_m": c["T"],
                        "freeboard_m": round(c["D"] - c["T"], 2), "speed_kn": c["speed_kn"], "lods": lods,
                        "lod_distance_m": [400, 2000, 1e9], "variants": VARIANTS.get(name, []),
                        "waterline": {"y": 0.0, "draft_m": c["T"], "note": "origin on the design waterline; place at sea_y and add the hull below"},
                        "nav_lights": [n for n, *_ in E], "wake_points": [n for n, *_ in Ew],
                        "evidence": "inferred: typical class dimensions; no specific ship, name or operator livery"})
        print(name, {k: (v["triangles"], v["bytes"]) for k, v in lods.items()})
    return vessels, MATS


if __name__ == "__main__":
    main()
