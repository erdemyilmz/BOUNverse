"""Step 23A: Bosphorus suspension bridges at campus viewing distances (campus frame, absolute coordinates).

Replaces the 22A massing boxes (bridge_*.glb) with structural models, three LODs each, plus night-lighting metadata.

Evidence (also written into bridges23.json):
  plan            observed   OSM man_made=bridge outline (axis, ends)
  main span       observed   15 July 1074 m, FSM 1090 m, YSS 1408 m (Wikipedia / Structurae / KGM)
  clearance       observed   64 m (15 July, FSM); YSS estimated 64 m
  deck width      observed   15 July 33.4 m, FSM 39.4 m (22A used the OSM outline width: 32.1 / 44.4 m), YSS 58.5 m
  tower tops      observed   15 July 165 m asl, YSS 322 m; FSM 105 m towers above the road -> 169 m asl (estimated)
  hangers         observed   15 July inclined (zig-zag) hangers; FSM vertical double hangers; YSS hybrid: stay cables
                             in the outer thirds plus vertical hangers in the middle
  hanger spacing  inferred   18 m (15 July), 24 m (FSM), 24 m (YSS)
  tower positions inferred   symmetric about the deck's over-water midpoint (as 22A)
  cross beams     inferred   portal towers, three beams (top, mid, under deck)
  deck section    inferred   streamlined steel box 3 m deep with barriers and lamp posts every 30 m
  night lighting  observed   architectural LED lighting on towers and main cables (15 July since 2007; FSM and YSS lit
                             at night per press photographs); aviation red lights on tower tops; colours / programmes are
                             not modelled (metadata gives emitter geometry only)
LODs: lod0 (< 2.5 km: towers, box deck, barriers, lamp posts, cables as tubes + LINES, every hanger as a LINES segment),
      lod1 (< 9 km: towers, deck slab, cables as tubes, hangers every 3rd), lod2 (towers, deck, cables).
usage: python -m bosphorus23.bridges23"""
from __future__ import annotations

import json
import math

import numpy as np

import bosphorus.landmarks as LM
from bosphorus.osmgeo import area_geom, elements
from bosphorus23.glbw import Builder, write
from common import DATA_DIR

OUT = DATA_DIR / "bosphorus/v23/bridges"
STEEL = (0.80, 0.82, 0.82)          # pale grey paint (all three: observed in photographs)
MATS = [
    {"name": "bridge_steel", "color": [0.62, 0.64, 0.65, 1], "metal": 0.35, "rough": 0.55},
    {"name": "bridge_concrete", "color": [0.55, 0.55, 0.53, 1], "metal": 0.0, "rough": 0.9},
    {"name": "bridge_road", "color": [0.10, 0.10, 0.10, 1], "metal": 0.0, "rough": 0.95},
    {"name": "bridge_cable", "color": [0.45, 0.47, 0.48, 1], "metal": 0.6, "rough": 0.45},
    {"name": "bridge_hanger", "color": [0.22, 0.23, 0.24, 0.45], "metal": 0.0, "rough": 0.6, "alpha": "BLEND",
     "extras": {"note": "LINES primitive (hangers / stays); drawn 1 px; renderers may fade with distance"}},
    {"name": "bridge_lamp", "color": [0.9, 0.85, 0.7, 1], "metal": 0.0, "rough": 0.6, "extras": dict({"night_emissive_strength": 6.0, "note": "road lamp heads; at night set emissive = night_emissive, emissiveIntensity = night_emissive_strength"}, night_emissive=[1.0, 0.82, 0.55])},
    {"name": "bridge_aviation", "color": [0.6, 0.05, 0.05, 1], "metal": 0.0, "rough": 0.5, "extras": dict({"night_emissive_strength": 20.0, "note": "aviation obstruction lights on tower tops"}, night_emissive=[1.0, 0.0, 0.0])},
]
MI = {m["name"]: i for i, m in enumerate(MATS)}
BRIDGES = [
    # osm id, name, span, clearance, tower top asl, deck width, hanger kind, spacing, cable dia, towers
    (403255158, "bridge_15july", 1074.0, 64.0, 165.0, 33.4, "inclined", 18.0, 0.60, "portal"),
    (403376607, "bridge_fsm", 1090.0, 64.0, 169.0, 39.4, "vertical2", 24.0, 0.80, "portal"),
    (1011426485, "bridge_yss", 1408.0, 64.0, 322.0, 58.5, "hybrid", 24.0, 0.90, "A"),
]


def axis(outline):
    r = outline.minimum_rotated_rectangle
    P = np.array(r.exterior.coords)[:4]
    e = [P[1] - P[0], P[2] - P[1]]
    k = int(np.argmax([np.linalg.norm(v) for v in e]))
    ax = e[k] / np.linalg.norm(e[k])
    return np.array(r.centroid.coords[0]), ax, float(np.linalg.norm(e[k])) / 2


def build(el, name, span, clear, top_asl, width, hk, spacing, cdia, shape):
    sea = LM.SEA_Y
    c, ax, half = axis(area_geom(el))
    nrm = np.array([-ax[1], ax[0]])
    ss = np.linspace(-half, half, 600)
    wet = np.array([LM.ground(*(c + s * ax)) <= sea + 0.5 for s in ss])
    mid = float(ss[wet].mean()) if wet.any() else 0.0
    deck = sea + clear; top = sea + top_asl
    t0, t1 = mid - span / 2, mid + span / 2
    P3 = lambda s, y, o=0.0: np.array([*(c + s * ax + o * nrm)][:1] + [y] + [(c + s * ax + o * nrm)[1]])
    gy = lambda s, o=0.0: LM.ground(*(c + s * ax + o * nrm))
    # deck profile: level main span with a slight camber; approaches fall to the ground at the outline ends
    end0, end1 = -half, half
    y_end0 = max(gy(end0) + 1.0, sea + 8); y_end1 = max(gy(end1) + 1.0, sea + 8)

    def deck_y(s):
        if s < t0: return y_end0 + (deck - y_end0) * (s - end0) / max(t0 - end0, 1)
        if s > t1: return y_end1 + (deck - y_end1) * (end1 - s) / max(end1 - t1, 1)
        u = (s - mid) / (span / 2); return deck + 1.5 * (1 - u * u)          # 1.5 m camber (inferred)
    sag_low = deck + 1.5 + 3.0
    hw = width / 2; co = hw - 1.0                                          # cable planes just inside the deck edge
    if shape == "A": co = hw - 2.0

    def cable_y(s):
        if t0 <= s <= t1:
            u = (s - mid) / (span / 2); return sag_low + (top - 1.5 - sag_low) * u * u
        anch = (end0, y_end0 + 2) if s < t0 else (end1, y_end1 + 2)
        tt = t0 if s < t0 else t1
        f = (s - anch[0]) / (tt - anch[0]); return anch[1] + (top - 1.5 - anch[1]) * f

    L = {k: Builder() for k in ("lod0", "lod1", "lod2")}
    lines = {"lod0": [], "lod1": []}
    lights = {"cable_led": [], "tower_flood": [], "aviation": [], "road_lamps": [], "hanger_led": []}
    # ---- deck ----
    seg = np.r_[np.arange(end0, end1, 20.0), end1]
    for a, b in zip(seg[:-1], seg[1:]):
        ya, yb = deck_y(a), deck_y(b)
        for k in ("lod0", "lod1", "lod2"):
            if k == "lod0":   # streamlined box: soffit narrower than the road (trapezoid), road slab on top
                L[k].beam("bridge_steel", P3(a, ya - 1.6), P3(b, yb - 1.6), width * 0.86, 2.6)
                L[k].beam("bridge_road", P3(a, ya - 0.2), P3(b, yb - 0.2), width - 1.2, 0.3)
                for o in (-hw + 0.3, hw - 0.3):                      # barriers / fascia
                    L[k].beam("bridge_steel", P3(a, ya + 0.3, o), P3(b, yb + 0.3, o), 0.4, 1.1)
                L[k].beam("bridge_concrete", P3(a, ya + 0.1, 0), P3(b, yb + 0.1, 0), 0.8, 0.9)   # median
            else:
                L[k].beam("bridge_steel", P3(a, ya - 1.5), P3(b, yb - 1.5), width, 3.0)
    # approach piers where the deck is more than 12 m above the ground outside the main span
    for s in np.arange(end0 + 40, end1 - 40, 60.0):
        if t0 - 20 < s < t1 + 20: continue
        g = gy(s); y = deck_y(s) - 3.0
        if y - g > 12:
            for o in (-hw * 0.5, hw * 0.5):
                for k in ("lod0", "lod1"):
                    L[k].beam("bridge_concrete", P3(s, g - 2, o), P3(s, y, o), 3.0, 3.0)
    # lamp posts (road lighting, inferred spacing 30 m, staggered)
    for i, s in enumerate(np.arange(end0 + 15, end1 - 15, 30.0)):
        o = (-hw + 1.0) if i % 2 else (hw - 1.0); y = deck_y(s)
        L["lod0"].beam("bridge_steel", P3(s, y, o), P3(s, y + 10, o), 0.25, 0.25)
        L["lod0"].beam("bridge_lamp", P3(s, y + 10, o), P3(s, y + 10, o * 0.92), 0.5, 0.35)
        lights["road_lamps"].append([round(v, 2) for v in P3(s, y + 9.8, o * 0.95)])
    # ---- towers ----
    towers = []
    for s in (t0, t1):
        g = gy(s, -hw); g2 = gy(s, hw)
        base = max(min(g, g2) - 3, sea - 4)
        if g > deck - 6: base = deck - 6            # tower on a high bank: base clipped (FSM European tower stands on land)
        towers.append((s, base))
        legs = []
        for o in (-(hw + 2.5), hw + 2.5):
            ot = o * (0.12 if shape == "A" else 1.0)
            w_b, w_t = (7.0, 4.5) if shape == "portal" else (14.0, 7.0)
            for k in ("lod0", "lod1", "lod2"):
                if shape == "portal":
                    L[k].taper("bridge_steel", P3(s, base, o), P3(s, top, ot), w_b, w_b * 1.3, w_t, w_t * 1.3, nrm)
                else:
                    L[k].beam("bridge_concrete", P3(s, base, o), P3(s, top, ot), w_b * 0.7, w_b)
            legs.append(o)
            lights["aviation"].append([round(v, 2) for v in P3(s, top + 0.5, ot)])
        lights["tower_flood"].append({"base": [round(v, 2) for v in P3(s, deck, 0)], "top": [round(v, 2) for v in P3(s, top, 0)]})
        if shape == "portal":
            for yb in (deck - 4.5, (deck + top) / 2 + 8, top - 4):
                for k in ("lod0", "lod1", "lod2"):
                    L[k].beam("bridge_steel", P3(s, yb, -(hw + 2.5)), P3(s, yb, hw + 2.5), 4.5, 5.0)
        else:  # A tower: one cross beam under the deck, apex block
            for k in ("lod0", "lod1", "lod2"):
                L[k].beam("bridge_concrete", P3(s, deck - 5, -(hw + 2.5)), P3(s, deck - 5, hw + 2.5), 6.0, 6.0)
        for k in ("lod0", "lod1"):
            L[k].beam("bridge_aviation", P3(s, top + 0.2, legs[0] * (0.12 if shape == "A" else 1)), P3(s, top + 1.2, legs[0] * (0.12 if shape == "A" else 1)), 1.0, 1.0)
            L[k].beam("bridge_aviation", P3(s, top + 0.2, legs[1] * (0.12 if shape == "A" else 1)), P3(s, top + 1.2, legs[1] * (0.12 if shape == "A" else 1)), 1.0, 1.0)
    # ---- main cables ----
    cs = np.r_[np.linspace(end0, t0, 12), np.linspace(t0, t1, 81)[1:], np.linspace(t1, end1, 12)[1:]]
    for o in (-co, co):
        pts = [P3(s, cable_y(s), o) for s in cs]
        for a, b in zip(pts[:-1], pts[1:]):
            for k, d in (("lod0", cdia), ("lod1", max(cdia, 1.0)), ("lod2", 1.6)):
                L[k].beam("bridge_cable", a, b, d, d)
        lines["lod0"] += [p for ab in zip(pts[:-1], pts[1:]) for p in ab]
        lights["cable_led"].append([[round(v, 2) for v in p] for p in pts])
    # ---- hangers / stays ----
    hs = np.arange(t0 + spacing, t1 - spacing / 2, spacing)
    for o in (-co, co):
        for i, s in enumerate(hs):
            yd = deck_y(s) + 0.3
            if hk == "inclined":           # zig-zag: alternate inclination along the span (15 July)
                s2 = s + (spacing * 0.5 if i % 2 == 0 else -spacing * 0.5)
                seg_ = [P3(s, yd, o), P3(s2, cable_y(s2), o)]
            elif hk == "hybrid" and abs(s - mid) > span / 6:
                continue                   # outer thirds carried by stays (below)
            else:
                seg_ = [P3(s, yd, o), P3(s, cable_y(s), o)]
                # FSM: double hangers 0.6 m apart (observed); one LINES segment represents the pair (sub-pixel apart)
            lines["lod0"] += seg_
            if i % 3 == 0: lines["lod1"] += seg_[:2]
        if hk == "hybrid":                 # stay cables fanning from each tower to the deck's outer thirds
            for s_t in (t0, t1):
                dirn = 1 if s_t == t0 else -1
                for j in range(1, 23):
                    sd = s_t + dirn * j * (span / 3) / 22
                    for side in (1, -1):
                        sd2 = s_t - dirn * j * (span / 3) / 22 if side == -1 else sd
                        a = P3(s_t, top - 8 - j * 2.2, o * 0.12); b = P3(sd2, deck_y(sd2) + 0.3, o)
                        lines["lod0"] += [a, b]
                        if j % 3 == 0: lines["lod1"] += [a, b]
    lights["hanger_led"] = {"segments_lod0": len(lines["lod0"]) // 2, "note": "hanger / stay LED strips follow the lod0 LINES primitive (bridge_cable_lines)"}
    files = {}
    for k in ("lod0", "lod1", "lod2"):
        prims = L[k].prims(MI)
        if k in lines and lines[k]:
            P = np.array(lines[k], np.float32)
            prims.append({"pos": P, "idx": None, "mode": 1, "mat": MI["bridge_hanger"]})
        f = OUT / f"{name}_{k}.glb"
        n = write(f, [(f"{name}_{k}", prims, {"lod": k})], MATS)
        files[k] = {"file": f.name, "bytes": n, "triangles": L[k].tri_count(), "line_segments": len(lines.get(k, [])) // 2}
    ev = {"plan": "observed (OSM man_made=bridge outline)", "span_m": span, "clearance_m": clear, "deck_width_m": width,
          "tower_top_above_sea_m": top_asl, "tower_top_campus_y": round(top, 2), "hangers": hk, "hanger_spacing_m": spacing,
          "cable_diameter_m": cdia, "length_m": round(2 * half), "tower_s": [round(t0, 1), round(t1, 1)],
          "tower_xz": [[round(float(v), 1) for v in (c + s * ax)] for s in (t0, t1)]}
    return files, ev, lights


def main():
    g = np.load(LM.OUT / "grid.npz"); th = np.load(LM.OUT / "terrain_heights.npz")
    LM._G = (g, th["y"]); LM.SEA_Y = float(json.load(open(LM.OUT / "water/water.json"))["sea_y"])
    OUT.mkdir(parents=True, exist_ok=True)
    L = {el["id"]: el for el in elements("landmarks")}
    info = []
    for wid, name, *p in BRIDGES:
        files, ev, lights = build(L[wid], name, *p)
        info.append({"id": name, "lods": files, "lod_distance_m": [2500, 9000, 1e9], "evidence": ev, "night_lighting": lights,
                     "replaces": f"landmarks/{name}.glb (22A)"})
        print(name, {k: (v["triangles"], v["line_segments"], v["bytes"]) for k, v in files.items()})
    json.dump({"schema": "bounverse.bridges.v1", "step": "23A", "frame": "campus-local metres, absolute positions",
               "materials": [m["name"] for m in MATS], "bridges": info,
               "notes": ["LINES primitives carry hangers / stays (1 px at any distance, like real cables against the sky)",
                         "emissiveStrength of bridge_lamp / bridge_aviation is 0 by day; extras.night_emissive_strength gives the night value",
                         "cable_led lists the main-cable polylines for an LED-strip effect; colours and programmes are not modelled"]},
              open(OUT / "bridges23.json", "w"), indent=1)


if __name__ == "__main__":
    main()
