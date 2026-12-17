"""Step 19A additions to the Step 18A tree generator: weeping tree (Camperdown-elm habit, the clipped weeping trees of the
Güney Meydan lawn and the roundabout) and Atlas/Lebanon cedar (the registered tree_conifer_cedar positions by Hamlin).
Step 18A species are not rebuilt here (their geometry is kept; fol19.py only corrects their foliage materials).

Original Step 18A notes -- trees: stone pine, oriental plane, Italian cypress, generic broadleaf, each in several age/shape variants
with LOD0/LOD1, wind-ready per bounverse.wind.v1 (ENVIRONMENT_ASSETS_HANDOFF_18A.md).

Branching: trunk (curved, leaning, root flare with buttress lobes) + space colonisation toward an irregular crown
envelope (union of offset ellipsoids = asymmetric canopy), radii by the pipe model (r^2.4 conserved at forks),
smoothed chains as tapered tubes with collars at junctions. Cypress: rule-based columnar whorls.
Foliage: small photographic clusters (foliage18 atlases) at branch tips and along fine twigs, 2-3 crossed cards per
cluster, crown-blended normals, per-cluster colour variation and inner-crown darkening in COLOR_0, translucency map
through KHR_materials_diffuse_transmission. Bark: CC0 Poly Haven sets (diffuse, GL normal, ARM) with UVs at constant
texel density.
Wind attributes: _WIND (u8n: x trunk, y branch, z flutter, w phase), _BRANCH (f32: pivot xyz, stiffness)."""
import io
import json
import sys

import cv2
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

from common_ng import NG
from glb_writer import GLB

SRC = NG / "library/src"; FOL = NG / "work/v18/foliage"; OUT = NG / "work/v19/library"


def jpg(arr, q=88):
    b = io.BytesIO(); Image.fromarray(arr).save(b, "JPEG", quality=q, optimize=True); return b.getvalue(), "image/jpeg"


def png(arr):
    b = io.BytesIO(); Image.fromarray(arr).save(b, "PNG", optimize=True); return b.getvalue(), "image/png"


# ------------------------------------------------------------------ species
SPECIES = {
    "stonepine": dict(name="stone pine (Pinus pinea)", cat="tree_stonepine", bark="pine_bark", bark_tint=(.86, .78, .72), fol="stonepine",
                      variants=[("a", 101, 1.0), ("b", 202, .85), ("c", 303, 1.1), ("young", 404, .55)]),
    "plane": dict(name="oriental plane (Platanus orientalis)", cat="tree_plane", bark="bark_platanus", bark_tint=(1, 1, 1), fol="plane",
                  variants=[("a", 11, 1.0), ("b", 22, .85), ("old", 33, 1.15), ("young", 44, .55)]),
    "cypress": dict(name="Italian cypress (Cupressus sempervirens)", cat="tree_cypress", bark="metasequoia_bark", bark_tint=(.8, .74, .7), fol="cypress",
                    variants=[("a", 7, 1.0), ("b", 8, .75), ("c", 9, 1.25)]),
    "broadleaf": dict(name="broadleaf deciduous tree (generic, species not identified)", cat="tree_broadleaf", bark="chinese_hackberry_bark", bark_tint=(.95, .95, .95),
                      fol="broadleaf", variants=[("a", 61, 1.0), ("b", 62, .8), ("young", 63, .5)]),
    "weeping": dict(name="weeping tree (Camperdown-elm habit; species not identified)", cat="tree_weeping", bark="chinese_hackberry_bark", bark_tint=(.8, .78, .76),
                    fol="broadleaf", variants=[("a", 71, 1.0), ("b", 72, .85), ("small", 73, .55)]),
    "cedar": dict(name="cedar (Cedrus atlantica / libani; registered tree_conifer_cedar)", cat="tree_cedar", bark="pine_bark", bark_tint=(.62, .6, .6),
                  fol="stonepine", variants=[("a", 81, 1.0), ("b", 82, .85), ("c", 83, 1.1)]),
}


def envelope(sp, rng, age):
    """irregular crown: centre, list of (centre, radii) ellipsoids; returns sampler and params."""
    if sp == "stonepine":
        H = rng.uniform(12.5, 15.5) * (.55 + .45 * age if age < 1 else 1) * (1.05 if age > 1 else 1)
        R = rng.uniform(5.0, 7.2) * (.5 + .5 * min(age, 1.1)); Hb = H * rng.uniform(.64, .72); top = H
        main = (np.array([rng.normal(0, .6), H - 1.25, rng.normal(0, .6)]), np.array([R, 1.25, R * rng.uniform(.8, 1.0)]))   # flat umbrella
        lobes = [main] + [(np.array([*(rng.normal(0, R * .5, 1)), H - rng.uniform(1.0, 1.8), *(rng.normal(0, R * .5, 1))]),
                           np.array([R * rng.uniform(.4, .6), rng.uniform(.7, 1.1), R * rng.uniform(.4, .6)])) for _ in range(int(rng.integers(3, 6)))]
        shell = (.55, 1.0)
    elif sp == "plane":
        H = rng.uniform(16, 21) * (.5 + .5 * min(age, 1.2)); R = rng.uniform(6.5, 9.0) * (.45 + .55 * min(age, 1.2)); Hb = rng.uniform(3.0, 4.5) * (.6 + .4 * min(age, 1))
        cy = Hb + (H - Hb) * .55
        main = (np.array([rng.normal(0, .8), cy, rng.normal(0, .8)]), np.array([R, (H - Hb) * .5, R * rng.uniform(.8, 1.0)]))
        lobes = [main] + [(main[0] + rng.normal(0, 1, 3) * [R * .45, (H - Hb) * .18, R * .45], np.array([R, (H - Hb) * .5, R]) * rng.uniform(.4, .65)) for _ in range(int(rng.integers(4, 7)))]
        shell = (.45, 1.0)
    elif sp == "broadleaf":
        H = rng.uniform(10, 14) * (.5 + .5 * min(age, 1.1)); R = rng.uniform(4.0, 5.5) * (.45 + .55 * min(age, 1.1)); Hb = rng.uniform(2.2, 3.2) * (.6 + .4 * min(age, 1))
        cy = Hb + (H - Hb) * .55
        main = (np.array([0, cy, 0]), np.array([R, (H - Hb) * .52, R]))
        lobes = [main] + [(main[0] + rng.normal(0, 1, 3) * [R * .4, (H - Hb) * .15, R * .4], np.array([R, (H - Hb) * .5, R]) * rng.uniform(.4, .65)) for _ in range(int(rng.integers(3, 6)))]
        shell = (.4, 1.0)
    elif sp == "cedar":                     # tiered crown: stacked flat plates, broad below, irregular flat-topped crown
        H = rng.uniform(17, 21) * (.55 + .45 * min(age, 1.1)); R = rng.uniform(5.5, 7.0) * (.5 + .5 * min(age, 1.1)); Hb = rng.uniform(2.0, 3.0)
        lobes = []; n = int(rng.integers(5, 8))
        for k in range(n):
            t = k / (n - 1); y = Hb + 1.2 + (H - Hb - 2.2) * t
            rr = R * (1.0 - .55 * t) * rng.uniform(.8, 1.1)
            c = np.array([rng.normal(0, R * .18), y, rng.normal(0, R * .18)])
            lobes.append((c, np.array([rr, rng.uniform(.9, 1.4), rr * rng.uniform(.75, 1.0)])))
        lobes.append((np.array([rng.normal(0, .8), H - 1.2, rng.normal(0, .8)]), np.array([R * .45, 1.3, R * .4])))
        shell = (.5, 1.0)
    else:
        raise ValueError(sp)
    return dict(H=H, R=R, Hb=Hb, lobes=lobes, shell=shell)


def weeping(rng, age):
    """trunk to the graft height, 5-7 gnarled scaffold limbs that rise, arch and turn down, secondary arcs, and many
    pendulous branchlets hanging to 0.5-1.6 m above the lawn (a dome-shaped curtain)."""
    H = rng.uniform(5.2, 6.2) * age; R = rng.uniform(2.2, 2.5) * age; Hb = max(1.3, rng.uniform(2.0, 2.5) * min(1.0, age * 1.1))
    pos, par = [], []; n = max(4, int(Hb / .3)); lean = rng.normal(0, .05, 2)
    for i in range(n + 1):
        y = Hb * i / n; pos.append([lean[0] * y + .04 * np.sin(y * 2.1), y, lean[1] * y]); par.append(i - 1)
    nt = len(pos); top = nt - 1; arcs = []
    def arc(start, ang, rad, rise, length, segs):
        base = start; p0 = np.array(pos[start]); out = []
        for k in range(1, segs + 1):
            t = k / segs; r = rad * t; y = p0[1] + rise * np.sin(np.pi * min(t * .9, 1.0)) - rise * .35 * t ** 2
            a = ang + .25 * np.sin(t * 5 + ang * 3)
            q = p0 + [np.cos(a) * r + rng.normal(0, .05), 0, np.sin(a) * r + rng.normal(0, .05)]; q[1] = y + rng.normal(0, .04)
            pos.append(list(q)); par.append(base); base = len(pos) - 1; out.append((base, t))
        return out
    m = int(rng.integers(5, 8))
    for k in range(m):
        ang = 2 * np.pi * k / m + rng.normal(0, .25)
        A = arc(top - int(rng.integers(0, 2)), ang, R * rng.uniform(.75, .95), (H - Hb) * rng.uniform(.8, 1.1), 1, int(10 * age) + 6)
        arcs += A
        for _ in range(int(rng.integers(2, 4))):
            j, t = A[int(rng.integers(2, len(A) - 2))]
            arcs += [(i2, t + t2 * .5) for i2, t2 in arc(j, ang + rng.normal(0, .7), R * rng.uniform(.3, .5), (H - Hb) * rng.uniform(.15, .3), 1, 5)]
    # pendulous branchlets
    for j, t in arcs:
        if t < .2:
            continue
        p0 = np.array(pos[j]); drop_to = rng.uniform(1.1, 2.0) * max(.6, age)
        L = p0[1] - drop_to
        if L < .4: continue
        segs = max(2, int(L / .32)); base = j; out = np.array([p0[0], 0, p0[2]]); out /= np.linalg.norm(out) + 1e-6
        for s_ in range(1, segs + 1):
            u = s_ / segs
            q = p0 + out * (.25 * u + rng.normal(0, .03)) + [rng.normal(0, .04), -L * u, rng.normal(0, .04)]
            pos.append(list(q)); par.append(base); base = len(pos) - 1
    return np.array(pos, float), np.array(par), nt, dict(H=H, R=R, Hb=Hb)


def inside(P, lobes):
    """max over lobes of (1 - normalised ellipsoid distance); >0 inside."""
    v = np.full(len(P), -1e9)
    for c, r in lobes:
        d = np.sqrt((((P - c) / r) ** 2).sum(1)); v = np.maximum(v, 1 - d)
    return v


def attractors(env, n, rng):
    lo = np.min([c - r for c, r in env["lobes"]], 0); hi = np.max([c + r for c, r in env["lobes"]], 0)
    out = []
    while sum(len(o) for o in out) < n:
        P = rng.uniform(lo, hi, (n * 4, 3)); v = inside(P, env["lobes"])
        a, b = env["shell"]; P = P[(v > 0) & (v < 1 - a + (1 - b) + .45)]   # favour the outer shell
        P = P[P[:, 1] > env["Hb"] + .3]
        out.append(P)
    return np.vstack(out)[:n]


def trunk(env, rng, step=.45):
    Hb = env["Hb"]; lean = rng.normal(0, .07, 2) + (rng.normal(0, .12, 2) if env.get("leany") else 0)
    top = np.array([lean[0] * Hb + env["lobes"][0][0][0] * .3, Hb, lean[1] * Hb + env["lobes"][0][0][2] * .3])
    mid = top * [.3, .5, .3] + [rng.normal(0, .25), 0, rng.normal(0, .25)]
    n = max(3, int(Hb / step)); t = np.linspace(0, 1, n + 1)[:, None]
    return (1 - t) ** 2 * 0 + 2 * (1 - t) * t * mid + t ** 2 * top


def colonise(env, rng, n_attr, step=.36, ri=2.6, kill=.55, iters=320, up=.08):
    A = attractors(env, n_attr, rng)
    T = trunk(env, rng, step)
    pos = list(T); par = [-1] + list(range(len(T) - 1))
    for it in range(iters):
        if len(A) == 0:
            break
        P = np.array(pos); kd = cKDTree(P)
        d, j = kd.query(A, distance_upper_bound=ri)
        ok = np.isfinite(d)
        if not ok.any():
            # grow the trunk top toward the attractor centroid to reach the crown
            tip = len(pos) - 1; dirv = A.mean(0) - P[tip]; dirv /= np.linalg.norm(dirv)
            pos.append(P[tip] + dirv * step); par.append(tip); continue
        grow = {}
        for a, nd in zip(A[ok], j[ok]):
            v = a - P[nd]; v /= np.linalg.norm(v) + 1e-9
            grow.setdefault(nd, []).append(v)
        new = 0
        for nd, vs in grow.items():
            v = np.mean(vs, 0) + rng.normal(0, .12, 3) + [0, up, 0]     # slight phototropism + noise
            v /= np.linalg.norm(v) + 1e-9
            q = P[nd] + v * step
            pos.append(q); par.append(nd); new += 1
        P = np.array(pos); kd = cKDTree(P)
        hit = kd.query_ball_point(A, kill)
        A = A[np.array([len(h) == 0 for h in hit])]
        if new == 0:
            break
    return np.array(pos), np.array(par), len(T)


def cypress(rng, age):
    H = rng.uniform(11, 15) * age; W = rng.uniform(1.0, 1.5) * (.7 + .3 * age)
    pos, par = [], []
    n = int(H / .35); lean = rng.normal(0, .02, 2)
    for i in range(n + 1):
        y = H * i / n; pos.append([lean[0] * y + .05 * np.sin(y * .7), y, lean[1] * y]); par.append(i - 1)
    nt = len(pos)
    # ascending branches (narrow, held close to the stem) from 0.6 m to the top
    for i in range(2, n):
        y = H * i / n; prof = W * (1 - (y / H) ** 1.6) ** .7 * (0.55 + .45 * min(1, y / 1.5))   # columnar, tapered top
        for k in range(int(rng.integers(3, 6))):
            ang = rng.uniform(0, 2 * np.pi); L = max(.25, prof * rng.uniform(.7, 1.1)); up = rng.uniform(.9, 1.6)
            base = i; segs = max(2, int(L / .3))
            for s in range(1, segs + 1):
                t = s / segs
                pos.append([pos[i][0] + np.cos(ang) * L * t, pos[i][1] + up * L * t * 1.1, pos[i][2] + np.sin(ang) * L * t])
                par.append(base); base = len(pos) - 1
    return np.array(pos, float), np.array(par), nt, dict(H=H, R=W, Hb=.6)


def radii(pos, par, r_base, r_tip=.012, e=2.4):
    n = len(pos); ch = [[] for _ in range(n)]
    for i, p in enumerate(par):
        if p >= 0:
            ch[p].append(i)
    order = np.argsort([0] * n)  # placeholder
    # post-order accumulation
    r = np.zeros(n); depth = np.zeros(n, int)
    for i in range(n):
        if par[i] >= 0:
            depth[i] = depth[par[i]] + 1
    for i in np.argsort(-depth):
        r[i] = r_tip if not ch[i] else sum(r[c] ** e for c in ch[i]) ** (1 / e)
    s = r_base / r[0]
    return np.maximum(r * s, r_tip), ch


def chains(par, r, ch):
    """continuation = child with the largest radius; returns list of (node list, parent chain, start node)."""
    out = []; stack = [(0, -1)]
    while stack:
        start, pc = stack.pop(); seq = [start] if pc < 0 else [par[start], start]
        i = start
        while ch[i]:
            k = sorted(ch[i], key=lambda c: -r[c])
            for o in k[1:]:
                stack.append((o, len(out)))
            i = k[0]; seq.append(i)
        out.append((seq, pc))
    return out


def smooth(P, it=2):
    for _ in range(it):
        if len(P) < 3:
            return P
        Q = [P[0]]
        for a, b in zip(P[:-1], P[1:]):
            Q += [a * .75 + b * .25, a * .25 + b * .75]
        Q.append(P[-1]); P = np.array(Q)
    return P


def tube(P, R, sides, tile, flare=0.0, lobes=0, rng=None):
    n = len(P); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
    ref = np.array([1.0, 0, 0]) if abs(T[0, 1]) > .9 else np.array([0, 1.0, 0])
    Nk = np.cross(T[0], ref); Nk /= np.linalg.norm(Nk)
    circ = 2 * np.pi * max(R.max(), .01); ur = max(1, int(round(circ / tile)))
    V, N, UV = [], [], []
    ph = rng.uniform(0, 2 * np.pi) if rng is not None else 0
    for i in range(n):
        Nk = Nk - T[i] * (Nk @ T[i]); Nk /= np.linalg.norm(Nk) + 1e-9; B = np.cross(T[i], Nk)
        r = R[i]
        for k in range(sides + 1):
            a = 2 * np.pi * k / sides; d = np.cos(a) * Nk + np.sin(a) * B
            rr = r
            if flare and s[i] < 1.2:                 # root flare with buttress lobes
                f = (1 - s[i] / 1.2) ** 2
                rr = r * (1 + flare * f * (1 + .55 * np.cos(lobes * a + ph)))
            V.append(P[i] + rr * d); N.append(d); UV.append([ur * k / sides, s[i] / tile])
    F = []
    for i in range(n - 1):
        for k in range(sides):
            a = i * (sides + 1) + k; b = a + sides + 1; F += [[a, b, a + 1], [a + 1, b, b + 1]]
    return np.array(V), np.array(N), np.array(UV), np.array(F)


def build(sp, var, seed, age, lod):
    cfg = SPECIES[sp]; rng = np.random.default_rng(seed)
    if sp == "cypress":
        pos, par, nt, env = cypress(rng, age); r_base = .22 * age + .08
    elif sp == "weeping":
        pos, par, nt, env = weeping(rng, age); r_base = .17 * age + .06
    else:
        env = envelope(sp, rng, age)
        n_attr = {"stonepine": 3200, "plane": 4200, "broadleaf": 2800, "cedar": 5200}[sp]
        pos, par, nt = colonise(env, rng, int(n_attr * (.6 + .4 * min(age, 1.2))), up=.0 if sp == "stonepine" else -.03 if sp == "cedar" else .08)
        r_base = {"stonepine": .36, "plane": .48, "broadleaf": .26, "cedar": .5}[sp] * (.35 + .65 * min(age, 1.2))
    H = float(pos[:, 1].max()); env["H"] = H
    r, ch = radii(pos, par, r_base, r_tip=.010 if sp != "plane" else .012)
    C = chains(par, r, ch)
    # primary branch of every node: chain whose parent chain is the trunk chain (0)
    chain_of = np.zeros(len(pos), int)
    for ci, (seq, pc) in enumerate(C):
        for i in seq[1:] if pc >= 0 else seq:
            chain_of[i] = ci
    prim = {0: 0}
    for ci, (seq, pc) in enumerate(C):
        if ci == 0:
            continue
        prim[ci] = ci if pc == 0 else prim[pc]
    # per primary: pivot, stiffness, max path length
    pivot = {ci: pos[C[ci][0][0]] for ci in set(prim.values())}
    stiff = {ci: (.85 if ci == 0 else float(np.clip(.25 + 1.6 * r[C[ci][0][1]] / r_base, .25, .65))) for ci in set(prim.values())}
    phase = {ci: float(rng.uniform(0, 1)) for ci in set(prim.values())}
    plen = np.zeros(len(pos))
    for ci, (seq, pc) in enumerate(C):
        for a, b in zip(seq[:-1], seq[1:]):
            plen[b] = (0 if prim[ci] == ci and a == seq[0] and pc == 0 else plen[a]) + np.linalg.norm(pos[b] - pos[a])
    pmax = {}
    for i in range(len(pos)):
        p = prim[chain_of[i]]; pmax[p] = max(pmax.get(p, 1e-3), plen[i])
    rng2 = np.random.default_rng(seed * 13 + lod)
    tile = 1.4
    Wp = {"pos": [], "nrm": [], "uv": [], "idx": [], "wind": [], "branch": [], "color": []}; nW = 0
    min_r = .0 if lod == 0 else (.03 if sp != "cypress" else .02)
    for ci, (seq, pc) in enumerate(C):
        if r[seq[min(1, len(seq) - 1)]] < min_r and ci != 0:
            continue
        P = smooth(pos[seq], 1 if lod == 0 else 0)
        Rr = np.interp(np.linspace(0, 1, len(P)), np.linspace(0, 1, len(seq)), r[seq])
        if pc >= 0:
            Rr[0] = min(Rr[0] * 1.25, r[seq[0]] * .9)                  # collar inside the parent
        rm = Rr.max()
        sides = (14 if rm > .2 else 8 if rm > .08 else 5 if rm > .03 else 3)
        if lod:
            sides = max(3, sides // 2)
        V, N, UV, F = tube(P, Rr, sides, tile, flare=.45 if ci == 0 and sp not in ("cypress", "weeping") else (.25 if ci == 0 else 0), lobes=5, rng=rng2)
        p = prim[ci]
        # attributes per vertex: nearest skeleton node along the chain
        si = np.clip(np.round(np.linspace(0, len(seq) - 1, len(P))).astype(int), 0, len(seq) - 1)
        node = np.repeat(np.array(seq)[si], sides + 1)
        x = np.clip(V[:, 1] / H, 0, 1) ** 1.5
        y = np.zeros(len(V)) if p == 0 else np.clip(plen[node] / pmax[p], 0, 1)
        w = np.c_[x, y, np.zeros(len(V)), np.full(len(V), phase[p])]
        b = np.c_[np.repeat(pivot[p][None], len(V), 0), np.full(len(V), stiff[p])]
        col = np.ones((len(V), 4)); col[:, :3] = np.clip(.78 + .22 * np.clip(V[:, 1] / 1.0, 0, 1), 0, 1)[:, None]   # damp/soil splash at the base
        for k, v in zip(("pos", "nrm", "uv", "idx", "wind", "branch", "color"), (V, N, UV, F + nW, w, b, col)):
            Wp[k].append(v)
        nW += len(V)
    # ---- foliage
    tips = [i for i in range(len(pos)) if not ch[i]]
    fine = [i for i in range(len(pos)) if ch[i] and r[i] < (.025 if sp != "cypress" else .05) and i >= nt]
    if sp == "cypress":
        sites = [i for i in range(nt, len(pos))] + list(range(int(nt * .15), nt))
    elif sp == "weeping":
        pend = [i for i in range(nt, len(pos)) if par[i] >= 0 and pos[i][1] < pos[par[i]][1] - .1]
        crown = [i for i in range(nt, len(pos)) if i not in set(pend) and pos[i][1] > env["Hb"] + .3]   # the arching limbs: dome cover
        crown += [i for i in range(nt, len(pos)) if i not in set(pend) and np.hypot(pos[i][0], pos[i][2]) < env["R"] * .55 and pos[i][1] > env["Hb"] + .5]  # closed top
        sites = list(rng2.choice(pend, size=int(len(pend) * .8), replace=False)) + crown + crown[::2] + tips
    else:
        sites = tips + list(rng2.choice(fine, size=min(len(fine), len(tips) // 2), replace=False)) if fine else tips
    sites = np.array(sites)
    sat = {"stonepine": 2, "plane": 2, "broadleaf": 2, "cypress": 2, "weeping": 1, "cedar": 3}[sp] if lod == 0 else 1
    offs = []
    for i in sites:
        offs.append((i, np.zeros(3)))
        for _ in range(sat if i in set(tips) else 0):
            offs.append((i, rng2.normal(0, {"stonepine": .45, "cypress": .22, "cedar": .5, "weeping": .2}.get(sp, .35), 3) * [1, .5, 1]))
    dens = 1.0
    if lod:
        offs = [o for o in offs if rng2.random() < .3]
    size = {"stonepine": .95, "plane": .85, "broadleaf": .7, "cypress": .9, "weeping": .55, "cedar": .85}[sp] * (1.0 if lod == 0 else 1.7) * (.8 + .2 * min(age, 1))
    crown_c = np.array([0, (env["Hb"] + H) / 2 if sp != "stonepine" else H - 1.8, 0]) if sp != "cypress" else None
    if sp == "weeping": crown_c = np.array([0, H * .55, 0])
    Fp = {"pos": [], "nrm": [], "uv": [], "idx": [], "wind": [], "branch": [], "color": []}; nF = 0
    for i, off in offs:
        p = prim[chain_of[i]]
        d = pos[i] - pos[par[i]] if par[i] >= 0 else np.array([0, 1.0, 0]); d /= np.linalg.norm(d) + 1e-9
        if sp == "cypress":
            out = pos[i] - [0, pos[i][1], 0]; out = out / (np.linalg.norm(out) + 1e-6)
            cn = (out * .8 + [0, .35, 0]); cn /= np.linalg.norm(cn)
        else:
            cn = pos[i] - crown_c; cn /= np.linalg.norm(cn) + 1e-9
            if sp in ("stonepine", "cedar"):
                cn = cn * .5 + [0, .7, 0]; cn /= np.linalg.norm(cn)
        ncard = 2 if (lod or sp == 'cypress') else 3
        for k in range(ncard):
            s = size * rng2.uniform(.75, 1.2)
            if sp in ("stonepine", "cedar") and k == 0:        # needle tuft seen from above: near-horizontal card centred on the tip
                cell = int(rng2.integers(0, 2)); up = np.array([0, 1.0, 0]) + rng2.normal(0, .25, 3); up /= np.linalg.norm(up)
                t1 = np.cross(up, [1, 0, 0]); t1 /= np.linalg.norm(t1); t2 = np.cross(up, t1)
                a = rng2.uniform(0, 2 * np.pi); u = np.cos(a) * t1 + np.sin(a) * t2; v = np.cross(up, u)
                c0 = pos[i] + off + up * .05
                Q = np.array([c0 - u * s / 2 - v * s / 2, c0 + u * s / 2 - v * s / 2, c0 + u * s / 2 + v * s / 2, c0 - u * s / 2 + v * s / 2])
                fl = np.array([.8, .8, .8, .8])
                cnrm = up * .4 + cn * .6
            else:
                cell = int(rng2.integers(2, 4)) if sp in ("stonepine", "cedar") else int(rng2.integers(0, 4))
                ax = d * .7 + cn * .3 + rng2.normal(0, .2, 3); ax /= np.linalg.norm(ax) + 1e-9
                ref = np.cross(ax, [0, 1, 0]) if abs(ax[1]) < .95 else np.cross(ax, [1, 0, 0]); ref /= np.linalg.norm(ref)
                rot = np.pi * k / ncard + rng2.uniform(-.3, .3)
                side = np.cos(rot) * ref + np.sin(rot) * np.cross(ax, ref)
                b0 = pos[i] + off - ax * s * .12
                Q = np.array([b0 - side * s / 2, b0 + side * s / 2, b0 + side * s / 2 + ax * s, b0 - side * s / 2 + ax * s])
                fl = np.array([.1, .1, 1, 1])
                cnrm = cn
            cu, cv = (cell % 2) * .5, (cell // 2) * .5
            UV = np.array([[cu, cv + .5], [cu + .5, cv + .5], [cu + .5, cv], [cu, cv]])
            nrm = np.repeat((cnrm / np.linalg.norm(cnrm))[None], 4, 0)
            # colour: per-cluster tint + inner-crown darkening (no bake for vegetation)
            if sp == "cypress":
                depth = np.clip(np.linalg.norm((pos[i] - [0, pos[i][1], 0])) / max(env["R"], .3), 0, 1)
            else:
                rel = (pos[i] - crown_c) / np.array([env["R"], max(1.5, (H - env["Hb"]) / 2), env["R"]]); depth = np.clip(np.linalg.norm(rel), 0, 1)
            shade = .62 + .38 * depth ** .8
            tint = rng2.uniform(.92, 1.06) * np.array([rng2.uniform(.95, 1.05), 1, rng2.uniform(.93, 1.03)])
            col = np.ones((4, 4)); col[:, :3] = np.clip(tint * shade, 0, 1)
            x = np.clip(Q[:, 1] / H, 0, 1) ** 1.5
            y = np.full(4, 1.0 if p else .3) if p else np.full(4, .3)
            y = np.full(4, np.clip(plen[i] / pmax[p], 0, 1) if p else .3)
            w = np.c_[x, y, fl, np.full(4, phase[p])]
            b = np.c_[np.repeat(pivot[p][None], 4, 0), np.full(4, stiff[p])]
            F = np.array([[0, 1, 2], [0, 2, 3]])
            for kk, vv in zip(("pos", "nrm", "uv", "idx", "wind", "branch", "color"), (Q, nrm, UV, F + nF, w, b, col)):
                Fp[kk].append(vv)
            nF += 4
    cat = lambda D: {k: np.vstack(v) if k != "idx" else np.vstack(v) for k, v in D.items()}
    return cat(Wp), cat(Fp), dict(H=H, R=float(np.ptp(pos[:, [0, 2]], 0).max() / 2), Hb=env["Hb"], nodes=len(pos), chains=len(C), sites=len(offs),
                                  r_base=r_base, primaries=len(set(prim.values())) - 1)


def materials(G, sp, tsz):
    cfg = SPECIES[sp]; d = SRC / f"tex_{cfg['bark']}"
    rd = lambda f: cv2.resize(cv2.imread(str(d / f))[:, :, ::-1], (tsz // 2, tsz // 2), interpolation=cv2.INTER_AREA)
    bark = G.material(f"{sp}_bark", base=G.texture("bark_d", *jpg(rd("Diffuse.jpg"))), normal=G.texture("bark_n", *jpg(rd("nor_gl.jpg"), 92)),
                      mr=G.texture("bark_arm", *jpg(rd("arm.jpg"))), occlusion=G.texture("bark_arm", *jpg(rd("arm.jpg"))), roughness=1.0,
                      color=(*cfg["bark_tint"], 1), extras={"source": f"https://polyhaven.com/a/{cfg['bark']}", "license": "CC0-1.0"})
    fs = tsz
    c = cv2.imread(str(FOL / f"{cfg['fol']}_color.png"), cv2.IMREAD_UNCHANGED); c = cv2.resize(c, (fs, fs), interpolation=cv2.INTER_AREA)
    rgba = np.dstack([c[..., 2], c[..., 1], c[..., 0], c[..., 3]])
    n = cv2.resize(cv2.imread(str(FOL / f"{cfg['fol']}_normal.png")), (fs, fs), interpolation=cv2.INTER_AREA)[:, :, ::-1]
    rough = cv2.resize(cv2.imread(str(FOL / f"{cfg['fol']}_rough.png"), 0), (fs, fs), interpolation=cv2.INTER_AREA)
    trans = cv2.resize(cv2.imread(str(FOL / f"{cfg['fol']}_trans.png"), 0), (fs, fs), interpolation=cv2.INTER_AREA)
    rough = (178 + rough.astype(np.float32) * (250 - 178) / 255).astype(np.uint8)   # canopy-scale leaves read matte: 0.70..0.98
    orm = np.dstack([np.full_like(rough, 255), rough, np.zeros_like(rough)])
    tr = np.dstack([trans] * 3 + [trans])
    fol = G.material(f"{sp}_foliage", base=G.texture("fol_c", *png(rgba)), normal=G.texture("fol_n", *png(n)), mr=G.texture("fol_mr", *png(orm)),
                     roughness=1.0, alpha="MASK", cutoff=.45, double=True, color=(*FOLTINT[sp], 1),
                     extras={"translucency": "KHR_materials_diffuse_transmission texture (A = transmission, from leaf luminance); front-lit colour is the photographed leaf",
                             "normals": "card normals blended with the crown shape; the atlas normal map is in tangent space of the card"})
    ti = G.texture("fol_trans", *png(tr))
    G.j["materials"][fol]["extensions"] = {"KHR_materials_diffuse_transmission": {"diffuseTransmissionFactor": .35, "diffuseTransmissionTexture": {"index": ti},
                                                                                   "diffuseTransmissionColorFactor": [.9, 1.0, .55]}}
    G.j.setdefault("extensionsUsed", []).append("KHR_materials_diffuse_transmission")
    return bark, fol


FOLTINT = {"stonepine": (.66, .74, .56), "plane": (.92, .95, .86), "broadleaf": (.88, .92, .82), "cypress": (.36, .50, .26), "weeping": (.62, .7, .58), "cedar": (.52, .62, .58)}

WIND = {"stonepine": dict(trunkFrequencyHz=.18, branchFrequencyHz=.55, flutterFrequencyHz=2.2, maxTrunkBendRad=.025, maxBranchBendRad=.09, flutterAmplitudeM=.03),
        "plane": dict(trunkFrequencyHz=.15, branchFrequencyHz=.5, flutterFrequencyHz=3.0, maxTrunkBendRad=.02, maxBranchBendRad=.12, flutterAmplitudeM=.05),
        "broadleaf": dict(trunkFrequencyHz=.22, branchFrequencyHz=.6, flutterFrequencyHz=3.2, maxTrunkBendRad=.03, maxBranchBendRad=.13, flutterAmplitudeM=.05),
        "weeping": dict(trunkFrequencyHz=.25, branchFrequencyHz=.45, flutterFrequencyHz=2.6, maxTrunkBendRad=.012, maxBranchBendRad=.16, flutterAmplitudeM=.06),
        "cedar": dict(trunkFrequencyHz=.14, branchFrequencyHz=.42, flutterFrequencyHz=1.8, maxTrunkBendRad=.015, maxBranchBendRad=.07, flutterAmplitudeM=.02),
        "cypress": dict(trunkFrequencyHz=.28, branchFrequencyHz=.9, flutterFrequencyHz=2.0, maxTrunkBendRad=.035, maxBranchBendRad=.06, flutterAmplitudeM=.02)}


def main(only=None):
    OUT.mkdir(parents=True, exist_ok=True)
    lib = {}
    if (OUT / "trees19.json").exists():
        lib = json.load(open(OUT / "trees19.json"))
    for sp, cfg in SPECIES.items():
        if only and sp not in only:
            continue
        for var, seed, age in cfg["variants"]:
            aid = f"{sp}19_{var}"; lods = {}
            for lod in (0, 1):
                W, Fo, info = build(sp, var, seed, age, lod)
                G = GLB(); root = G.group(aid, extras={"assetId": aid, "lod": lod, "wind": "bounverse.wind.v1", "pivot": "trunk base at origin, +Y up, metres", "windLayout": "v1-final"})
                bark, fol = materials(G, sp, 1024 if lod == 0 else 512)
                G.mesh(f"{aid}_wood", [{"pos": W["pos"], "nrm": W["nrm"], "uv": W["uv"], "idx": W["idx"], "material": bark, "color": W["color"], "wind": __import__("wind_v1").remap_build(W["wind"], W["branch"]), "branch": W["branch"]}], parent=root)
                G.mesh(f"{aid}_foliage", [{"pos": Fo["pos"], "nrm": Fo["nrm"], "uv": Fo["uv"], "idx": Fo["idx"], "material": fol, "color": Fo["color"], "wind": __import__("wind_v1").remap_build(Fo["wind"], Fo["branch"]), "branch": Fo["branch"]}], parent=root)
                fn = OUT / cfg["cat"] / f"{aid}_lod{lod}.glb"; fn.parent.mkdir(parents=True, exist_ok=True)
                G.save(fn); import pivot18; pivot18.fix(fn); pivot18.compact(fn); sz = fn.stat().st_size; tris = len(W["idx"]) + len(Fo["idx"])
                lods[f"lod{lod}"] = {"file": f"{cfg['cat']}/{fn.name}", "bytes": sz, "triangles": int(tris), "wood_triangles": int(len(W["idx"])), "foliage_cards": int(len(Fo["idx"]) // 2)}
                print(aid, lod, tris, "tris", round(sz / 1e6, 2), "MB", {k: round(v, 2) if isinstance(v, float) else v for k, v in info.items()}, flush=True)
            lib[aid] = {"id": aid, "category": cfg["cat"], "species": cfg["name"], "variant": var, "age_factor": age, "height_m": round(info["H"], 2),
                        "crown_diameter_m": round(2 * info["R"], 2), "trunk_base_radius_m": round(info["r_base"], 3), "lods": lods,
                        "wind": {"schema": "bounverse.wind.v1", "heightM": round(info["H"], 2), "crownRadiusM": round(info["R"], 2), **WIND[sp],
                                 "attributes": {"_WIND": "u8n x trunk (h/H)^1.5, y branch 0 base..1 tip, z flutter, w phase", "_BRANCH": "f32 pivot xyz, w stiffness"}},
                        "alpha": "MASK 0.45, double-sided", "pivot": "trunk base", "step": "19A"}
    json.dump(lib, open(OUT / "trees19.json", "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1:] or ["weeping", "cedar"])
