"""Step 24A: procedural tree and shrub library for the Bosphorus woods (near / mid / far LODs).

Branch skeletons are grown by space colonisation inside a species-specific crown envelope (lobed, irregular), so
silhouettes are uneven and branch structure is visible through gaps.  Radii follow the pipe model.  Foliage is
alpha-tested twig cards from the 24A atlas (foliage24) placed on the thin terminal branches; mid and far LODs use
composited clump cards on clustered branch tips.  Card normals are blended towards the crown envelope normal so
masses shade as rounded volumes instead of facets; COLOR_0 carries crown self-occlusion (linear).

Species (Istanbul / Bosphorus groves, inferred from the 2015 photos and regional flora; not individually surveyed):
  oak        Quercus / Castanea / Carpinus mixed broadleaf, lobed rounded crown      H 11-16 m
  linden     Tilia / Celtis / Fraxinus, upright ovoid broadleaf                     H 13-18 m
  plane      Platanus orientalis, broad spreading                                   H 17-23 m
  stonepine  Pinus pinea, clear trunk, flat umbrella                                 H 12-18 m
  cypress    Cupressus sempervirens, narrow flame column                             H 11-20 m
  blackpine  Pinus nigra / brutia, irregular ovoid-conical                           H 12-18 m
  laurel     Laurus nobilis / Arbutus / Phillyrea, multi-stem small tree (maquis)    H 3.5-6 m
  shrub      understory / woodland-edge shrub (laurel, bramble)                      H 1.2-2.4 m
LODs (triangles incl. the back-face duplicates of every card):
  lod0  near   (< 40 m)   full branch tubes + twig cards           6-18 k
  lod1  mid    (< 220 m)  trunk / limbs + clump cards (crossed)     0.8-2.5 k
  lod2  far    (< 900 m)  trunk + 20-40 clump cards                  0.12-0.4 k
  impostor (beyond)       8-view atlas, see impostor24
Origin: trunk base on the ground, +Y up.  Units metres.  Instancing: uniform scale s and yaw about +Y.
usage: python -m env24.trees24"""
from __future__ import annotations

import json
import math

import numpy as np
from scipy.spatial import cKDTree

from env24 import glbw24
from env24.common24 import WORK

OUT = WORK / "trees"
FOL = WORK / "foliage"
SLOTS = json.load(open(FOL / "slots.json"))["slots"] if (FOL / "slots.json").exists() else {}

SPECIES = {
    #            H        crown base  width/H  twigs                          clump            card_m   bark          tint (lin mult)
    "oak":       dict(H=13.5, base=0.32, wid=0.78, twigs=["oak_twig", "broad_twig"], clump="oak_clump", card=1.2, bark="broadleaf", shape="lobed", tint=(0.92, 0.95, 0.85), dbh=0.62),
    "linden":    dict(H=15.5, base=0.28, wid=0.58, twigs=["broad_twig", "long_twig"], clump="broad_clump", card=1.0, bark="broadleaf", shape="ovoid", tint=(0.98, 1.0, 0.9), dbh=0.6),
    "plane":     dict(H=20.0, base=0.26, wid=0.95, twigs=["broad_twig", "oak_twig"], clump="broad_clump", card=1.25, bark="broadleaf", shape="dome", tint=(1.0, 1.02, 0.9), dbh=0.95),
    "stonepine": dict(H=15.0, base=0.62, wid=0.95, twigs=["pine_tuft_top", "pine_tuft_side", "pine_pad"], clump="pine_clump", card=1.35, bark="pine", shape="umbrella", tint=(0.85, 0.9, 0.82), dbh=0.62),
    "cypress":   dict(H=15.0, base=0.05, wid=0.16, twigs=["cypress_spray"], clump="cypress_clump", card=0.95, bark="pine", shape="column", tint=(0.72, 0.8, 0.74), dbh=0.42),
    "blackpine": dict(H=15.0, base=0.36, wid=0.5, twigs=["pine_tuft_side", "pine_tuft_top"], clump="pine_clump", card=1.2, bark="pine", shape="cone", tint=(0.74, 0.82, 0.8), dbh=0.62),
    "laurel":    dict(H=4.8, base=0.12, wid=0.95, twigs=["laurel_twig", "long_twig"], clump="shrub_clump", card=0.75, bark="broadleaf", shape="mound", tint=(0.8, 0.86, 0.76), dbh=0.12, stems=4),
    "shrub":     dict(H=1.8, base=0.0, wid=1.35, twigs=["laurel_twig", "bramble_clump"], clump="shrub_clump", card=0.65, bark="broadleaf", shape="mound", tint=(0.86, 0.9, 0.78), dbh=0.04, stems=6),
}
VARIANTS = {"oak": 3, "linden": 2, "plane": 2, "stonepine": 3, "cypress": 2, "blackpine": 2, "laurel": 2, "shrub": 2}


# ---------------------------------------------------------------------------------------------------- envelope
def envelope(sp, rng, H):
    """returns (inside(P)->bool, centre, radii, sample(n)) for the crown volume"""
    d = SPECIES[sp]; y0 = d["base"] * H; W = d["wid"] * H
    shape = d["shape"]
    if shape in ("lobed", "ovoid", "dome", "mound"):
        nl = {"lobed": 6, "ovoid": 4, "dome": 7, "mound": 5}[shape]
        cy = y0 + (H - y0) * (0.5 if shape != "dome" else 0.55)
        R = np.array([W / 2, (H - y0) / 2, W / 2])
        lobes = []
        for i in range(nl):
            v = rng.normal(0, 1, 3); v /= np.linalg.norm(v)
            if shape == "mound": v[1] = abs(v[1]) * 0.6
            c = np.array([0, cy, 0]) + v * R * rng.uniform(0.25, 0.55)
            r = R * rng.uniform(0.5, 0.72, 3)
            lobes.append((c, r))
        lobes.append((np.array([0, cy, 0]), R * 0.75))

        def inside(P):
            m = np.zeros(len(P), bool)
            for c, r in lobes: m |= (((P - c) / r) ** 2).sum(1) < 1
            return m & (P[:, 1] > y0 - 0.3) & (P[:, 1] < H)
        centre = np.array([0, cy, 0]); radii = R
    elif shape == "umbrella":
        cy = y0 + (H - y0) * 0.6; R = np.array([W / 2, (H - y0) * 0.5, W / 2])
        lobes = []
        for i in range(7):
            a = rng.uniform(0, 2 * math.pi); rr = rng.uniform(0.15, 0.6) * W / 2
            c = np.array([rr * math.cos(a), cy + rng.uniform(-0.15, 0.25) * (H - y0), rr * math.sin(a)])
            r = np.array([rng.uniform(0.35, 0.5) * W / 2, rng.uniform(0.28, 0.42) * (H - y0), 0]); r[2] = r[0] * rng.uniform(0.8, 1.1)
            lobes.append((c, r))

        def inside(P):
            m = np.zeros(len(P), bool)
            for c, r in lobes: m |= (((P - c) / r) ** 2).sum(1) < 1
            return m & (P[:, 1] > y0)
        centre = np.array([0, cy, 0]); radii = R
    elif shape == "column":
        R0 = W / 2

        def inside(P):
            t = np.clip((P[:, 1] - y0) / (H - y0), 0, 1)
            prof = R0 * (np.sin(np.pi * np.clip(t * 0.92 + 0.08, 0, 1)) ** 0.55) * (1 - t ** 3) * 1.15
            return (np.hypot(P[:, 0], P[:, 2]) < prof) & (P[:, 1] > y0) & (P[:, 1] < H)
        centre = np.array([0, (H + y0) / 2, 0]); radii = np.array([R0, (H - y0) / 2, R0])
    else:  # cone (black pine): irregular tiers
        R0 = W / 2
        tiers = [(y0 + (H - y0) * f, R0 * (1.05 - f) * rng.uniform(0.8, 1.15), rng.normal(0, 0.15, 2) * R0) for f in np.linspace(0.05, 0.85, 5)]

        def inside(P):
            m = np.zeros(len(P), bool)
            for ty, tr, off in tiers:
                q = P - np.array([off[0], ty, off[1]])
                m |= ((q[:, 0] / tr) ** 2 + (q[:, 1] / max(tr * 0.75, 1.2)) ** 2 + (q[:, 2] / tr) ** 2) < 1
            return m & (P[:, 1] > y0) & (P[:, 1] < H)
        centre = np.array([0, (H + y0) / 2, 0]); radii = np.array([R0, (H - y0) / 2, R0])

    lo = np.array([-W * 0.8, y0 - 0.5, -W * 0.8]); hi = np.array([W * 0.8, H, W * 0.8])

    def sample(n):
        out = []
        while sum(len(o) for o in out) < n:
            P = rng.uniform(lo, hi, (n * 4, 3)); out.append(P[inside(P)])
        return np.concatenate(out)[:n]
    return inside, centre, radii, sample


# ---------------------------------------------------------------------------------------------------- skeleton
def colonise(sp, rng, H):
    d = SPECIES[sp]; inside, centre, radii, sample = envelope(sp, rng, H)
    y0 = d["base"] * H
    seg = max(0.18, H * 0.028) if sp not in ("shrub",) else 0.12
    n_att = {"cypress": 1800, "shrub": 700, "laurel": 1000}.get(sp, 1400)
    A = sample(n_att)
    infl, kill = seg * 9, seg * 1.6
    P = [np.zeros(3)]; par = [-1]
    # trunk(s)
    stems = d.get("stems", 1)
    roots = []
    for s in range(stems):
        if stems > 1:
            a = 2 * math.pi * s / stems + rng.uniform(-0.4, 0.4)
            base = np.array([math.cos(a), 0, math.sin(a)]) * (0.06 * H if sp == "shrub" else 0.08)
            P.append(base); par.append(0)
        roots.append(len(P) - 1)
    lean = rng.normal(0, 0.035, 2)
    top_trunk = y0 if d["shape"] != "column" else H * 0.88
    if sp == "stonepine": top_trunk = y0 * rng.uniform(0.82, 0.95)
    for r in roots:
        cur = r; p = P[r].copy()
        dirv = np.array([lean[0], 1, lean[1]]) if stems == 1 else np.array([P[r][0] * 3, 1, P[r][2] * 3])
        dirv /= np.linalg.norm(dirv)
        up = np.array([lean[0] * (3 if sp == "stonepine" else 1), 1, lean[1]]); up /= np.linalg.norm(up)    # pines lean towards light
        for _ in range(400):
            if p[1] >= (top_trunk if stems == 1 else y0 + 0.4): break
            dirv = dirv + rng.normal(0, 0.06, 3) * np.array([1, 0, 1]); dirv = 0.85 * dirv / np.linalg.norm(dirv) + 0.15 * up; dirv /= np.linalg.norm(dirv)
            p = p + dirv * seg; P.append(p.copy()); par.append(cur); cur = len(P) - 1
    trunk_n = len(P)
    tropism = np.array([0, {"stonepine": 0.25, "cypress": 0.9, "linden": 0.35, "blackpine": 0.2}.get(sp, 0.12), 0])
    for it in range(220):
        if len(A) == 0: break
        Pn = np.array(P); tree = cKDTree(Pn)
        dist, near = tree.query(A, distance_upper_bound=infl)
        ok = np.isfinite(dist)
        if not ok.any(): break
        grow = {}
        for a, n in zip(A[ok], near[ok]):
            v = a - Pn[n]; v /= np.linalg.norm(v) + 1e-9
            grow.setdefault(n, []).append(v)
        added = 0
        for n, vs in grow.items():
            if sp == "cypress" and n < trunk_n - 8 and Pn[n][1] > 0.15 * H and rng.random() < 0.4: pass
            v = np.sum(vs, 0) + tropism + rng.normal(0, 0.12, 3); v /= np.linalg.norm(v) + 1e-9
            q = Pn[n] + v * seg
            P.append(q); par.append(n); added += 1
        Pn = np.array(P)
        dd, _ = cKDTree(Pn).query(A)
        A = A[dd > kill]
        if added == 0: break
    P = np.array(P); par = np.array(par)
    # pipe model radii
    n = len(P); kids = [[] for _ in range(n)]
    for i in range(1, n): kids[par[i]].append(i)
    r = np.zeros(n); cnt = np.zeros(n)
    for i in range(n - 1, -1, -1):
        cnt[i] = 1.0 if not kids[i] else sum(cnt[k] for k in kids[i])
    rtip = (d["dbh"] / 2) / max(cnt[0], 1) ** (1 / 2.3)           # pipe model calibrated so the base radius = dbh / 2
    r = rtip * cnt ** (1 / 2.3)
    r[0] = max(r[0], d["dbh"] / 2)
    # primary limb of every node (for _BRANCH pivots): first node after leaving the trunk
    limb = np.zeros(n, int)
    for i in range(n):
        limb[i] = i if (par[i] < trunk_n and i >= trunk_n) else (limb[par[i]] if par[i] >= trunk_n else 0)
    return dict(P=P, par=par, r=r, kids=kids, trunk_n=trunk_n, limb=limb, centre=centre, radii=radii, inside=inside, sample=sample, H=H, y0=y0)


# ---------------------------------------------------------------------------------------------------- meshes
def chains(S, rmin):
    """decompose the skeleton into continuous chains (follow the thickest child)"""
    P, par, r, kids = S["P"], S["par"], S["r"], S["kids"]
    out = []; stack = [0]
    while stack:
        s = stack.pop(); ch = [s] if par[s] < 0 else [par[s], s]
        cur = s
        while kids[cur]:
            ks = sorted(kids[cur], key=lambda k: -r[k])
            for k in ks[1:]:
                if r[k] >= rmin: stack.append(k)
            if r[ks[0]] < rmin: break
            cur = ks[0]; ch.append(cur)
        if len(ch) >= 2: out.append(ch)
    return out


def tubes(S, rmin, sides, stride=1):
    P, r = S["P"], S["r"]
    V, N, UV, F, W, B = [], [], [], [], [], []
    H = S["H"]
    for ch in chains(S, rmin):
        ch = ch[::stride] if len(ch) > 2 * stride else ch
        if len(ch) < 2: continue
        pts = P[ch]; rad = r[ch]
        t = np.gradient(pts, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
        u = np.cross(t[0], [0, 0, 1.0]); u = u if np.linalg.norm(u) > 1e-3 else np.cross(t[0], [1.0, 0, 0]); u /= np.linalg.norm(u)
        base = len(V) and sum(len(v) for v in V)
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        ring_v, ring_n, ring_uv = [], [], []
        for i in range(len(pts)):
            u = u - t[i] * np.dot(u, t[i]); u /= np.linalg.norm(u) + 1e-9; w = np.cross(t[i], u)
            circ = 2 * math.pi * rad[i]
            for k in range(sides + 1):
                a = 2 * math.pi * k / sides; nn = math.cos(a) * u + math.sin(a) * w
                ring_v.append(pts[i] + nn * rad[i]); ring_n.append(nn)
                ring_uv.append([k / sides * max(1, round(circ / 0.9)), L[i] / 1.1])
        V.append(np.array(ring_v)); N.append(np.array(ring_n)); UV.append(np.array(ring_uv))
        lim = S["limb"][ch]
        W.append(np.repeat(np.c_[np.clip((pts[:, 1] / H) ** 1.5, 0, 1), np.where(lim > 0, np.clip(1 - rad / max(rad.max(), 1e-6), 0, 1), 0), np.zeros(len(pts)), np.full(len(pts), (ch[0] * 0.618) % 1)], sides + 1, 0))
        piv = S["P"][np.where(lim > 0, lim, 0)]
        B.append(np.repeat(np.c_[lim, np.where(lim > 0, 0.45, 0.85)], sides + 1, 0))
        f = []
        for i in range(len(pts) - 1):
            for k in range(sides):
                a = base + i * (sides + 1) + k; b = a + sides + 1
                f += [a, b, a + 1, a + 1, b, b + 1]
        F.append(np.array(f))
    if not V: return None
    return dict(pos=np.concatenate(V), nrm=np.concatenate(N), uv=np.concatenate(UV), idx=np.concatenate(F),
                wind=np.concatenate(W), branch=np.concatenate(B))


def crown_normal(S, X):
    c, R = S["centre"], S["radii"]
    g = (X - c) / (R ** 2)
    return g / (np.linalg.norm(g, axis=1, keepdims=True) + 1e-9)


def cards(S, sp, rng, mode, n_target):
    """alpha cards. mode 'twig' = per terminal twig; 'clump' = clustered tips, crossed pairs"""
    d = SPECIES[sp]; P, par, r, kids = S["P"], S["par"], S["r"], S["kids"]
    tips = np.array([i for i in range(len(P)) if not kids[i] and i >= S["trunk_n"]] or [len(P) - 1])
    rt = r[tips].mean() if len(tips) else 0.01
    thin = np.array([i for i in range(S["trunk_n"], len(P)) if r[i] < 2.2 * rt and kids[i]])
    c, R = S["centre"], S["radii"]
    quads = []          # (centre/base, up, side, w, h, slot, anchor_bottom)
    if mode == "twig":
        cand = np.r_[tips, tips, rng.choice(thin, min(len(thin), 2 * len(tips)), replace=False)] if len(thin) else np.r_[tips, tips]
        if len(cand) > n_target: cand = rng.choice(cand, n_target, replace=False)
        pos = [P[i] + rng.normal(0, 0.12 * d["card"], 3) for i in cand]; src = list(cand)
        extra = n_target - len(cand)
        if extra > 0:                                    # fill the outer shell of the envelope so LOD0 is as dense as the clump LODs
            Q = S["sample"](extra * 3); q = (Q - c) / R; rq = np.linalg.norm(q, axis=1)
            Q = Q[np.argsort(-rq + rng.uniform(0, 0.35, len(rq)))][:extra]
            nn = cKDTree(P[S["trunk_n"]:]).query(Q)[1] + S["trunk_n"]
            pos += list(Q); src += list(nn)
        for p, i in zip(pos, src):
            gdir = P[i] - P[par[i]]; gdir /= np.linalg.norm(gdir) + 1e-9
            out = crown_normal(S, p[None])[0]
            up = gdir * 0.6 + out * 0.4 + np.array([0, 0.15, 0]) + rng.normal(0, 0.25, 3)
            if sp == "cypress": up = np.array([0, 1, 0]) + out * 0.35 + rng.normal(0, 0.12, 3)
            up /= np.linalg.norm(up)
            side = np.cross(up, rng.normal(0, 1, 3)); side /= np.linalg.norm(side) + 1e-9
            s = d["card"] * rng.uniform(0.75, 1.2)
            slot = d["twigs"][rng.integers(len(d["twigs"]))]
            if sp == "stonepine" and out[1] > 0.55: slot = "pine_tuft_top" if rng.random() < 0.5 else "pine_pad"
            if slot in ("pine_tuft_top", "pine_pad"):       # pads lie roughly flat, facing the sky
                nrm = np.array([0, 1, 0]) + rng.normal(0, 0.25, 3); nrm /= np.linalg.norm(nrm)
                up = np.cross(nrm, rng.normal(0, 1, 3)); up /= np.linalg.norm(up); side = np.cross(up, nrm)
                quads.append((p + nrm * 0.05, up, side, s * 1.1, s * 1.1, slot, False))
            else:
                quads.append((p - up * 0.08 * s, up, side, s, s, slot, True))
    else:
        T = P[tips]; k = min(n_target, len(T))
        # k-means on tips
        C = T[rng.choice(len(T), k, replace=False)]
        for _ in range(8):
            lab = cKDTree(C).query(T)[1]
            for j in range(k):
                m = lab == j
                if m.any(): C[j] = T[m].mean(0)
        lab = cKDTree(C).query(T)[1]
        for j in range(k):
            m = lab == j
            if not m.any(): continue
            ext = np.ptp(T[m], 0).max() if m.sum() > 1 else d["card"]
            out = crown_normal(S, C[j][None])[0]
            # push slightly outward so the clump surface sits on the envelope, not inside it
            ctr = C[j] + out * 0.25 * d["card"]
            s = np.clip(ext * 1.25 + d["card"] * 1.4, d["card"] * 1.6, d["card"] * 5.5)
            slot = d["clump"]
            # first card faces outwards, second crossed at 90 deg about the vertical
            up = np.array([0, 1, 0.0]); side = np.cross(up, out); side = side / (np.linalg.norm(side) + 1e-9) if np.linalg.norm(side) > 1e-3 else np.array([1, 0, 0.0])
            h = s * (0.75 if sp == "stonepine" else 1.0)
            if sp == "cypress": h = s * 1.35
            quads.append((ctr, up, side, s, h, slot, False))
            side2 = np.cross(up, side)
            quads.append((ctr, up, side2, s * 0.9, h * 0.9, slot, False))
            if sp == "stonepine" and out[1] > 0.5:        # a flat pad over the top of the umbrella
                nrm = np.array([0, 1.0, 0]); up2 = np.array([0, 0, 1.0]); quads.append((ctr + np.array([0, 0.25 * h, 0]), up2, np.array([1.0, 0, 0]), s, s, slot, False))
    # build geometry (front + back duplicates, both with the blended crown normal)
    V, N, UV, F, COL, W, B = [], [], [], [], [], [], []
    n0 = 0
    kd = cKDTree(P)
    for (p, up, side, w, h, slot, bottom) in quads:
        limc = S["limb"][kd.query(p)[1]]
        u0, v0, u1, v1 = SLOTS[slot]["uv_rect"]
        e = 0.5 / 2048
        u0, v0, u1, v1 = u0 + e, v0 + e, u1 - e, v1 - e
        if bottom:
            corners = [p - side * w / 2, p + side * w / 2, p + side * w / 2 + up * h, p - side * w / 2 + up * h]
        else:
            corners = [p - side * w / 2 - up * h / 2, p + side * w / 2 - up * h / 2, p + side * w / 2 + up * h / 2, p - side * w / 2 + up * h / 2]
        Q = np.array(corners); uv = np.array([[u0, v1], [u1, v1], [u1, v0], [u0, v0]])
        fn = np.cross(side, up); fn /= np.linalg.norm(fn) + 1e-9
        cn = crown_normal(S, Q)
        blend = 0.8 if mode != "twig" else 0.7
        for sgn, order in ((1, [0, 1, 2, 0, 2, 3]), (-1, [0, 2, 1, 0, 3, 2])):
            nn = cn * blend + sgn * fn * (1 - blend); nn /= np.linalg.norm(nn, axis=1, keepdims=True)
            V.append(Q); N.append(nn); UV.append(uv); F.append(np.array(order) + n0); n0 += 4
            # crown occlusion: depth inside the envelope and height (linear multiplier)
            q = (Q - c) / R; rr = np.clip(np.linalg.norm(q, axis=1), 0, 1.2)
            occ = np.clip(0.38 + 0.62 * rr ** 1.3, 0.35, 1.0) * np.clip(0.75 + 0.25 * (Q[:, 1] - S["y0"]) / max(S["H"] - S["y0"], 1), 0.6, 1.05)
            jit = rng.uniform(0.88, 1.1); tint = np.array(d["tint"]) * jit * np.array([rng.uniform(0.95, 1.05), 1, rng.uniform(0.93, 1.05)])
            COL.append(np.clip(occ[:, None] * tint[None], 0, 1))
            W.append(np.c_[np.clip(np.maximum(Q[:, 1], 0) / S["H"], 0, 1) ** 1.5, np.full(4, 0.85), np.full(4, 1.0 if mode == "twig" else 0.5), np.full(4, (n0 * 0.0137) % 1)])
            B.append(np.c_[np.full(4, limc), np.full(4, 0.4)])
    return dict(pos=np.concatenate(V), nrm=np.concatenate(N), uv=np.concatenate(UV), idx=np.concatenate(F),
                col=np.concatenate(COL), wind=np.concatenate(W), branch=np.concatenate(B), n_cards=len(quads))


def build(sp, var, seed):
    rng = np.random.default_rng(seed)
    d = SPECIES[sp]
    H = d["H"] * rng.uniform(0.92, 1.08)
    S = colonise(sp, rng, H)
    lods = {}
    ntw = {"oak": 2400, "linden": 2200, "plane": 3200, "stonepine": 2000, "cypress": 1700, "blackpine": 1900, "laurel": 520, "shrub": 160}[sp]
    ncl1 = {"oak": 70, "linden": 70, "plane": 90, "stonepine": 55, "cypress": 60, "blackpine": 60, "laurel": 26, "shrub": 10}[sp]
    ncl2 = {"oak": 16, "linden": 16, "plane": 20, "stonepine": 14, "cypress": 14, "blackpine": 14, "laurel": 8, "shrub": 4}[sp]
    spec = {"lod0": (0.05 if sp == "cypress" else 0.012 if sp not in ("shrub", "laurel") else 0.006, 7, 1, "twig", ntw),
            "lod1": (0.05 if sp not in ("shrub", "laurel") else 0.02, 5, 2, "clump", ncl1),
            "lod2": (0.07 if sp not in ("shrub", "laurel") else 0.04, 3, 4, "clump", ncl2)}
    for k, (rmin, sides, stride, mode, nc) in spec.items():
        t = tubes(S, rmin, sides, stride)
        c = cards(S, sp, np.random.default_rng(seed + hash(k) % 1000), mode, nc)
        lods[k] = (t, c)
    return S, lods


def write_glb(path, name, sp, t, c, embed=False, lod="lod0"):
    d = SPECIES[sp]
    tex = (lambda f: open(FOL / f, "rb").read()) if embed else (lambda f: "../tex/" + f)
    bark = "bark_" + d["bark"]
    mats = [dict(name=f"bark_{d['bark']}", tex=tex(bark + ".jpg"), ntex=tex(bark + "_normal.jpg"), rough=0.92, extras={"class": "bark"}),
            dict(name="foliage24", tex=tex("foliage_albedo.png"), ntex=tex("foliage_normal.png"), rough=0.78, alpha="MASK", alphaCutoff=0.42,
                 extras={"class": "foliage", "note": "single-sided cards duplicated back-to-back; keep side=FrontSide; COLOR_0 = crown occlusion x tint (linear)"})]
    prims = []
    wind = lod in ("lod0", "lod1")
    # bounverse.wind.v1 'packed' encoding (as windpack18): COLOR_1 = wind weights (u8n), TEXCOORD_1 = (pivot index,
    # stiffness) float, node.extras.windPivots = limb pivots (model space).  gltfpack keeps these standard slots.
    S = getattr(write_glb, "skeleton")
    limbs = sorted({int(v) for g in ([t] if t is not None else []) + [c] for v in g["branch"][:, 0]})
    li = {v: k for k, v in enumerate(limbs)}
    piv = [[round(float(x), 3) for x in S["P"][v]] for v in limbs]
    def pk(g):
        return np.c_[[li[int(v)] for v in g["branch"][:, 0]], g["branch"][:, 1]].astype(np.float32)
    if t is not None:
        prims.append(dict(pos=t["pos"], nrm=t["nrm"], uv=t["uv"], idx=t["idx"], mat=0, **({"uv1": pk(t), "col1": t["wind"]} if wind else {})))
    prims.append(dict(pos=c["pos"], nrm=c["nrm"], uv=c["uv"], idx=c["idx"], col=c["col"], mat=1, **({"uv1": pk(c), "col1": c["wind"]} if wind else {})))
    tris = sum(len(p["idx"]) // 3 for p in prims)
    glbw24.write(path, [(name, prims, {"species": sp, "lod": lod, "triangles": tris, **({"windPivots": piv, "wind": "bounverse.wind.v1 packed"} if wind else {})})], mats)
    return tris


def main(only=None):
    OUT.mkdir(parents=True, exist_ok=True)
    lib = {}
    for sp, nv in VARIANTS.items():
        if only and sp not in only: continue
        for v in range(nv):
            vid = f"{sp}_{'abc'[v]}"; seed = 24000 + 97 * list(SPECIES).index(sp) + 13 * v
            S, lods = build(sp, v, seed)
            ent = {"species": sp, "variant": "abc"[v], "height_m": round(float(S["H"]), 2),
                   "crown_radius_m": round(float(max(np.ptp(S["P"][:, 0]), np.ptp(S["P"][:, 2])) / 2 + SPECIES[sp]["card"] * 0.5), 2),
                   "nodes": int(len(S["P"])), "lods": {}}
            for k, (t, c) in lods.items():
                f = OUT / f"{vid}_{k}.glb"
                write_glb.skeleton = S
                tri = write_glb(f, vid, sp, t, c, lod=k)
                ent["lods"][k] = {"file": f.name, "triangles": tri, "cards": c["n_cards"]}
            lib[vid] = ent
            print(vid, ent["height_m"], {k: v["triangles"] for k, v in ent["lods"].items()})
    old = json.load(open(OUT / "trees24.json")) if (OUT / "trees24.json").exists() and only else {}
    old.update(lib)
    json.dump(old, open(OUT / "trees24.json", "w"), indent=1)


if __name__ == "__main__":
    import sys
    main(sys.argv[1:] or None)
