"""Step 18A ground-vegetation library: one shared photographic atlas (CC0 ambientCG Foliage00x / LeafSet0xx /
PineNeedles001 sprites) + small instancing-friendly clumps/patches with LOD0/LOD1 and bounverse.wind.v1 attributes.

  python grass18.py atlas      -> work/v18/library/ground_veg/textures/veg_{color,normal,orm}.png + atlas.json
  python grass18.py build      -> work/v18/library/ground_veg/<id>_lod{0,1}.glb + ground_veg.json

Every GLB references the shared atlas by relative URI (textures/...), so the textures are downloaded once for the whole
library. Pivot = patch centre on the ground, +Y up, metres. Wind: blades bend about their own base
(_BRANCH.xyz = blade base, w = stiffness), _WIND.y = (h/H)^2 bend weight, z = flutter, w = per-blade phase;
litter patches carry zero wind (static)."""
import json
import sys

import cv2
import numpy as np

from common_ng import NG
from glb_writer import GLB
import foliage18 as F

OUT = NG / "work/v18/library/ground_veg"; TEX = OUT / "textures"
S = 2048


def blade_sprites(aid, rotate=0, min_area=1500):
    sp = F.sprites_acg(aid, min_area=min_area)
    if rotate:
        rot = {90: cv2.ROTATE_90_CLOCKWISE, -90: cv2.ROTATE_90_COUNTERCLOCKWISE, 180: cv2.ROTATE_180}[rotate]
        out = []
        for s in sp:
            n = cv2.rotate(s["n"], rot).astype(np.float32) / 127.5 - 1
            # rotate the tangent-space vector with the image (BGR: x = ch2, y = ch1; image y is down, GL y is up)
            x, y = n[..., 2].copy(), n[..., 1].copy()
            if rotate == 90:
                n[..., 2], n[..., 1] = y, -x
            elif rotate == -90:
                n[..., 2], n[..., 1] = -y, x
            else:
                n[..., 2], n[..., 1] = -x, -y
            out.append(dict(c=cv2.rotate(s["c"], rot), a=cv2.rotate(s["a"], rot), n=((n + 1) * 127.5).clip(0, 255).astype(np.uint8), r=cv2.rotate(s["r"], rot)))
        sp = out
    return sp


def straw(sp, rng):
    """green blade -> cured straw: same luminance structure, yellow-brown hue."""
    return F.recolor(sp, rng.uniform(38, 50), .32, 1.4, rng)


def put_fit(cv, sp, x0, y0, w, h, ang=0.0, tint=(1, 1, 1), trans=.5, frac=.96):
    sh, sw = sp["a"].shape
    L = min(h * frac, w * frac * sh / max(sw, 1)) if ang == 0 else min(h, w) * frac
    cv.put(sp, x0 + w / 2, y0 + h - (h - L) / 2 if ang else y0 + h * .99, L, ang, tint=tint, trans=trans)


def atlas():
    rng = np.random.default_rng(18)
    cv = F.Canvas(S); cells = {}
    def cell(name, x, y, w, h, kind):
        cells.setdefault(kind, []).append({"name": name, "uv": [x / S, y / S, (x + w) / S, (y + h) / S], "px": [x, y, w, h]})
    # ---- tall cells 128 x 512 (two rows of 16)
    g1 = blade_sprites("Foliage001"); g6 = blade_sprites("Foliage006"); g7 = blade_sprites("Foliage007", min_area=500)
    s2 = blade_sprites("Foliage002", min_area=800); s3 = blade_sprites("Foliage003", min_area=800); s4 = blade_sprites("Foliage004", min_area=400)
    g5 = blade_sprites("Foliage005", rotate=-90)
    green = g1[:8] + g6[:8]
    row2 = [("blade_thin", s) for s in g7[:5]] + [("blade_dry", straw(s, rng)) for s in g1[:3] + g6[:2]] + [("blade_dry", g5[-1])] \
        + [("seedhead", s) for s in s2[:2] + s3[:2] + s4[:1]]
    k = 0
    for i, s in enumerate(green[:16]):
        x, y = (i % 16) * 128, 0
        put_fit(cv, s, x, y, 128, 512, tint=rng.uniform(.92, 1.05, 3)); cell(f"blade_{i}", x, y, 128, 512, "blade")
    for i, (kind, s) in enumerate(row2[:16]):
        x, y = (i % 16) * 128, 512
        put_fit(cv, s, x, y, 128, 512, trans=.35 if kind != "blade_thin" else .5); cell(f"{kind}_{i}", x, y, 128, 512, kind)
    # ---- square cells 256 x 256 (8 x 4) from y = 1024
    sq = []
    for s in F.sprites_acg("LeafSet020")[:5]:
        sq.append(("weed_lanceolate", s, 0))
    for s in blade_sprites("LeafSet026", rotate=-90)[:6]:
        sq.append(("weed_dandelion", s, 0))
    small = F.sprites_acg("LeafSet024")
    clover = [F.recolor(s, rng.uniform(95, 110), .52, .78, rng) for s in small[:6]]
    for j in range(4):
        sq.append(("clover", [clover[(j + q) % 6] for q in range(3)], "tri"))
    for s in F.sprites_acg("LeafSet027")[:3]:      # plane-like palmate leaves, cured brown (litter under the planes)
        sq.append(("litter_plane", F.recolor(s, rng.uniform(26, 36), .5, .78, rng), 0))
    for s in F.sprites_acg("LeafSet030")[:3] + F.sprites_acg("LeafSet012")[:2] + F.sprites_acg("LeafSet028")[:2]:
        sq.append(("litter_mixed", s, 0))
    for s in blade_sprites("PineNeedles001", min_area=800)[:3]:
        sq.append(("litter_needles", s, 0))
    dark = [F.recolor(s, rng.uniform(96, 112), .55, .62, rng) for s in small[:8]]
    for j in range(3):
        sq.append(("spray_smallleaf", [dark[(j * 3 + q) % 8] for q in range(7)], "spray"))
    for i, (kind, s, mode) in enumerate(sq[:32]):
        x, y = (i % 8) * 256, 1024 + (i // 8) * 256
        if mode == "tri":           # trifoliate leaf seen from above, centre of the cell = petiole
            for q, sp in enumerate(s):
                cv.put(sp, x + 128, y + 128, 118 * rng.uniform(.85, 1), q * 120 + rng.uniform(-10, 10), trans=.45)
        elif mode == "spray":       # small-leaved sprig (boxwood / periwinkle-like ground cover)
            cv.stem((x + 128, y + 250), (x + 128 + rng.uniform(-20, 20), y + 20), 4)
            for q, sp in enumerate(s):
                t = (q + 1) / (len(s) + 1); side = 1 if q % 2 else -1
                cv.put(sp, x + 128, y + 250 - t * 220, 70 * rng.uniform(.8, 1.1), side * rng.uniform(35, 70), trans=.4)
        else:
            sh, sw = s["a"].shape
            ang = 0
            if kind.startswith("litter"):
                ang = float(rng.uniform(-30, 30))
            L = (238 if sh >= sw else 238 * sh / sw) * (.72 if ang else 1.0)
            cv.put(s, x + 128, y + 128 + L / 2 if not ang else y + 128 + L / 2, L, ang, trans=.3 if kind.startswith("litter") else .45)
        cell(f"{kind}_{i}", x, y, 256, 256, kind)
    TEX.mkdir(parents=True, exist_ok=True)
    from scipy import ndimage
    idx = ndimage.distance_transform_edt(cv.a < .05, return_distances=False, return_indices=True)
    c = cv.c[idx[0], idx[1]]
    n = cv.n.copy(); n[cv.a < .05] = (1.0, .5, .5)                      # flat normal under transparent texels
    rgba = (np.dstack([np.clip(c, 0, 1), cv.a]) * 255 + .5).astype(np.uint8)
    cv2.imwrite(str(TEX / "veg_color.png"), rgba)
    cv2.imwrite(str(TEX / "veg_normal.png"), (np.clip(n, 0, 1) * 255 + .5).astype(np.uint8))
    rough = (178 + np.clip(cv.r, 0, 1) * 72).astype(np.uint8)
    trans = (np.clip(cv.t, 0, 1) * 255).astype(np.uint8)
    # glTF ORM: R occlusion (=1), G roughness, B metal (=0). Translucency travels in the R of a separate map? keep it
    # in the colour alpha-free 'veg_trans' file for engines that support diffuse transmission.
    cv2.imwrite(str(TEX / "veg_orm.png"), np.dstack([np.zeros_like(rough), rough, np.full_like(rough, 255)]))   # BGR
    cv2.imwrite(str(TEX / "veg_trans.png"), trans)
    json.dump({"size": S, "cells": cells, "sources": ["ambientCG Foliage001-007", "ambientCG LeafSet020/024/026/027/030/012/028", "ambientCG PineNeedles001"],
               "license": "CC0-1.0"}, open(TEX / "atlas.json", "w"), indent=1)
    sheet = rgba[..., :3].astype(np.float32) * (rgba[..., 3:] / 255) + 150 * (1 - rgba[..., 3:] / 255)
    cv2.imwrite(str(NG / "work/v18/veg_atlas_sheet.jpg"), cv2.resize(sheet.astype(np.uint8), (1536, 1536)))
    print({k: len(v) for k, v in cells.items()}, "coverage", round(float((cv.a > .5).mean()), 3))


# ------------------------------------------------------------------ geometry
class Mesh:
    def __init__(self):
        self.P, self.N, self.UV, self.I, self.W, self.B, self.C = [], [], [], [], [], [], []; self.n = 0

    def add(self, P, N, UV, I, W, B, C):
        self.I.append(np.asarray(I) + self.n); self.n += len(P)
        for L, v in ((self.P, P), (self.N, N), (self.UV, UV), (self.W, W), (self.B, B), (self.C, C)):
            L.append(np.asarray(v, float))

    def arrays(self):
        return dict(pos=np.vstack(self.P), nrm=np.vstack(self.N), uv=np.vstack(self.UV), idx=np.vstack(self.I),
                    wind=np.vstack(self.W), branch=np.vstack(self.B), color=np.vstack(self.C))


def norm(v):
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


def blade(M, base, H, width, uv, rng, segs=3, lean=.25, bend=.35, phase=None, stiff=.3, tint=1.0, up_n=.75, flutter=.3, Hwind=None):
    """curved upright card; uv=[u0,v0,u1,v1] (top-left origin); texture base at v1."""
    yaw = rng.uniform(0, 2 * np.pi); d = np.array([np.cos(yaw), 0, np.sin(yaw)]); side = np.array([-d[2], 0, d[0]])
    le = rng.uniform(.3, 1) * lean; be = rng.uniform(.3, 1) * bend
    ts = np.linspace(0, 1, segs + 1)
    axis = [base + H * np.array([0, t - .5 * be * t ** 2, 0]) * 1 + d * H * (le * t + be * t ** 2) for t in ts]
    P, UV, N = [], [], []
    for t, a in zip(ts, axis):
        P += [a - side * width / 2, a + side * width / 2]
        v = uv[3] + (uv[1] - uv[3]) * t; UV += [[uv[0], v], [uv[2], v]]
        fn = norm(np.cross(side, (axis[min(len(axis) - 1, list(ts).index(t) + 1)] - axis[max(0, list(ts).index(t) - 1)])))
        n = norm(fn * (1 - up_n) + np.array([0, 1.0, 0]) * up_n); N += [n, n]
    P = np.array(P); I = []
    for i in range(segs):
        a = 2 * i; I += [[a, a + 1, a + 3], [a, a + 3, a + 2]]
    h = np.clip((P[:, 1] - base[1]) / max(Hwind or H, 1e-3), 0, 1)
    ph = rng.uniform() if phase is None else phase
    W = np.c_[np.zeros(len(P)), h ** 2, flutter * h, np.full(len(P), ph)]
    B = np.c_[np.repeat(base[None], len(P), 0), np.full(len(P), stiff)]
    col = np.ones((len(P), 4)); col[:, :3] = (np.clip(.7 + .4 * h, 0, 1.08) * tint)[:, None] * rng.uniform(.93, 1.05, 3)
    M.add(P, N, UV, I, W, B, col)


def flat_card(M, centre, size, uv, rng, tilt=.15, yaw=None, normal_up=True, wind=False, tint=1.0, lift=0.0):
    yaw = rng.uniform(0, 2 * np.pi) if yaw is None else yaw
    u = np.array([np.cos(yaw), 0, np.sin(yaw)]); v = np.array([-u[2], 0, u[0]])
    tl = rng.normal(0, tilt, 2); nrm = norm(np.array([tl[0], 1, tl[1]]))
    u = norm(u - nrm * (u @ nrm)); v = np.cross(nrm, u)
    c = centre + np.array([0, lift, 0])
    P = np.array([c - u * size / 2 - v * size / 2, c + u * size / 2 - v * size / 2, c + u * size / 2 + v * size / 2, c - u * size / 2 + v * size / 2])
    UV = [[uv[0], uv[3]], [uv[2], uv[3]], [uv[2], uv[1]], [uv[0], uv[1]]]
    N = np.repeat(nrm[None], 4, 0)
    ph = rng.uniform()
    if wind:
        h = np.clip((P[:, 1] - centre[1]) / .15, 0, 1); W = np.c_[np.zeros(4), .3 + .3 * h, np.full(4, .6), np.full(4, ph)]
    else:
        W = np.zeros((4, 4))
    B = np.c_[np.repeat(centre[None], 4, 0), np.full(4, .5)]
    col = np.ones((4, 4)); col[:, :3] = tint * rng.uniform(.88, 1.08) * rng.uniform(.95, 1.05, 3)
    M.add(P, N, UV, [[0, 1, 2], [0, 2, 3]], W, B, col)


def scatter(n, R, rng, clump=0.0, k=3):
    """irregular (clustered, not uniform) points in a disc of radius R."""
    if clump <= 0:
        r = R * np.sqrt(rng.random(n)); a = rng.uniform(0, 2 * np.pi, n)
        return np.c_[r * np.cos(a), np.zeros(n), r * np.sin(a)]
    cs = scatter(k, R * .7, rng)
    lab = rng.integers(0, k, n); off = rng.normal(0, R * clump, (n, 3)); off[:, 1] = 0
    p = cs[lab] + off
    d = np.linalg.norm(p[:, [0, 2]], axis=1); p[d > R] *= (R / d[d > R])[:, None]
    return p


def build_asset(aid, lod, cells, rng):
    M = Mesh(); pick = lambda kind: cells[kind][int(rng.integers(0, len(cells[kind])))]["uv"]
    f = 1.0 if lod == 0 else .35; segs = 3 if lod == 0 else 1
    if aid == "lawn_short":
        R, H = .3, .095
        for p in scatter(int(420 * f), R, rng, clump=.14, k=6):
            h = H * rng.uniform(.45, 1.25); blade(M, p, h, h * .32, pick("blade"), rng, segs=2 if lod == 0 else 1, lean=.35, bend=.25, stiff=.35, Hwind=H * 1.25)
        for p in scatter(int(14 * f) + 1, R, rng):
            h = H * rng.uniform(.6, 1.0); blade(M, p, h, h * .3, pick("blade_dry"), rng, segs=1, lean=.4, bend=.3, tint=.95)
    elif aid == "grass_long":
        R, H = .35, .42
        for p in scatter(int(70 * f), R, rng, clump=.1, k=3):
            h = H * rng.uniform(.45, 1.1); blade(M, p, h, h * .25, pick("blade") if rng.random() < .8 else pick("blade_thin"), rng, segs=segs, lean=.35, bend=.55, stiff=.25, Hwind=H * 1.1)
        for p in scatter(int(8 * f) + 1, R * .7, rng):
            h = H * rng.uniform(1.0, 1.35); blade(M, p, h, h * .25, pick("seedhead"), rng, segs=segs, lean=.2, bend=.35, stiff=.2, flutter=.6, Hwind=H * 1.35)
        for p in scatter(int(6 * f) + 1, R, rng):
            h = H * rng.uniform(.5, .9); blade(M, p, h, h * .25, pick("blade_dry"), rng, segs=segs, lean=.5, bend=.7, Hwind=H)
    elif aid == "grass_dry":
        R, H = .35, .38
        for p in scatter(int(60 * f), R, rng, clump=.1, k=3):
            h = H * rng.uniform(.45, 1.1); blade(M, p, h, h * .25, pick("blade_dry"), rng, segs=segs, lean=.45, bend=.6, stiff=.3, Hwind=H * 1.1)
        for p in scatter(int(10 * f) + 1, R * .8, rng):
            h = H * rng.uniform(1.0, 1.4); blade(M, p, h, h * .25, pick("seedhead"), rng, segs=segs, lean=.25, bend=.4, stiff=.2, flutter=.6, Hwind=H * 1.4)
        for p in scatter(int(10 * f) + 1, R, rng):
            h = H * rng.uniform(.4, .8); blade(M, p, h, h * .25, pick("blade"), rng, segs=segs, lean=.4, bend=.5, tint=.8, Hwind=H)
    elif aid == "clover":
        R = .28
        for p in scatter(int(34 * f) + 2, R, rng, clump=.08, k=3):
            s = rng.uniform(.035, .06); flat_card(M, p, s, pick("clover"), rng, tilt=.25, lift=rng.uniform(.015, .07), wind=True)
        for p in scatter(int(30 * f), R, rng):
            h = rng.uniform(.03, .07); blade(M, p, h, h * .3, pick("blade"), rng, segs=1, lean=.4, bend=.3, Hwind=.08)
    elif aid in ("weed_dandelion", "weed_lanceolate"):
        kind = aid; n = int(rng.integers(7, 12)) if lod == 0 else 5
        for i in range(n):
            yaw = 2 * np.pi * i / n + rng.uniform(-.25, .25); h = rng.uniform(.10, .2) * (1.0 if kind == "weed_dandelion" else 1.3)
            d = np.array([np.cos(yaw), 0, np.sin(yaw)])
            # leaf as a 2-segment card starting at the rosette centre, lying low (dandelion) or half upright (lanceolate)
            M2 = Mesh(); r2 = np.random.default_rng(int(rng.integers(1e9)))
            blade(M2, np.zeros(3), h, h * .55, pick(kind), r2, segs=2, lean=0, bend=0, up_n=.5, Hwind=h)
            A = M2.arrays(); P = A["pos"]
            elev = rng.uniform(.15, .35) if kind == "weed_dandelion" else rng.uniform(.6, 1.0)
            # rotate the upright card down to 'elev' rad above the ground, toward yaw
            c, s_ = np.cos(np.pi / 2 - elev), np.sin(np.pi / 2 - elev)
            y = P[:, 1]; lat = P @ np.array([-d[2], 0, d[0]])
            side = np.array([-d[2], 0, d[0]])
            P2 = np.outer(y * s_, d) + np.outer(y * c, [0, 1, 0]) + np.outer(lat, side) + [0, .005, 0]
            nrm = norm(np.repeat(norm(np.cross(side, d * s_ + np.array([0, 1, 0]) * c))[None], len(P2), 0) * .5 + [0, .5, 0])
            nrm[nrm[:, 1] < 0] *= -1
            A["wind"][:, 1] = np.clip(y / h, 0, 1) ** 2 * .6
            M.add(P2, nrm, A["uv"], A["idx"] - 0, A["wind"], A["branch"], A["color"])
        if aid == "weed_dandelion" and lod == 0:
            for p in scatter(3, .03, rng):
                blade(M, p, rng.uniform(.15, .25), .05, pick("blade_thin"), rng, segs=2, lean=.1, bend=.1, flutter=.8, Hwind=.25)
    elif aid == "shrub_low":
        H, R = .7, .55
        for i in range(int(170 * f) + 6):
            a = rng.uniform(0, 2 * np.pi); e = np.arccos(rng.uniform(0, 1) ** .6)        # dome, denser on the outside
            rr = rng.uniform(.75, 1.0)
            p = np.array([np.cos(a) * np.sin(e) * R * rr, H * np.cos(e) * rr * .9 + .05, np.sin(a) * np.sin(e) * R * rr])
            out = norm(p / [R, H, R]); s = rng.uniform(.16, .24) * (1 if lod == 0 else 1.6)
            uv = pick("spray_smallleaf")
            ref = norm(np.cross(out, [0, 1, 0]) if abs(out[1]) < .95 else np.cross(out, [1, 0, 0])); up = norm(out * .6 + [0, .4, 0] + rng.normal(0, .2, 3))
            Q = np.array([p - ref * s / 2 - up * s * .3, p + ref * s / 2 - up * s * .3, p + ref * s / 2 + up * s * .7, p - ref * s / 2 + up * s * .7])
            depth = np.linalg.norm(p / [R, H, R])
            col = np.ones((4, 4)); col[:, :3] = (.55 + .45 * depth) * rng.uniform(.9, 1.05)
            h = np.clip(Q[:, 1] / H, 0, 1)
            W = np.c_[np.zeros(4), .35 * h, np.full(4, .5), np.full(4, rng.uniform())]
            B = np.c_[np.repeat(np.array([0, 0, 0.0])[None], 4, 0), np.full(4, .6)]
            M.add(Q, np.repeat(out[None], 4, 0), [[uv[0], uv[3]], [uv[2], uv[3]], [uv[2], uv[1]], [uv[0], uv[1]]], [[0, 1, 2], [0, 2, 3]], W, B, col)
    elif aid == "ground_cover":
        R = .5
        for p in scatter(int(150 * f) + 4, R, rng, clump=.15, k=4):
            s = rng.uniform(.1, .17) * (1 if lod == 0 else 1.5); flat_card(M, p, s, pick("spray_smallleaf"), rng, tilt=.55, lift=rng.uniform(.02, .1), wind=True, tint=rng.uniform(.75, 1))
    elif aid in ("litter_plane", "litter_mixed", "litter_needles"):
        R = .6
        n = {"litter_plane": 70, "litter_mixed": 80, "litter_needles": 90}[aid]
        for i, p in enumerate(scatter(int(n * f) + 4, R, rng, clump=.18, k=4)):
            s = {"litter_plane": rng.uniform(.12, .2), "litter_mixed": rng.uniform(.07, .13), "litter_needles": rng.uniform(.12, .2)}[aid]
            flat_card(M, p, s * (1 if lod == 0 else 1.3), pick(aid), rng, tilt=.12, lift=.004 + .0015 * (i % 7), tint=rng.uniform(.75, 1.0))
    return M.arrays()


ASSETS = {
    "lawn_short": "short mown lawn clump (0.6 m), blades 3-9 cm",
    "grass_long": "longer irregular grass tuft (0.7 m) with seed heads, 20-55 cm",
    "grass_dry": "dry/cured grass tuft with seed heads, 20-50 cm",
    "clover": "clover / small trifoliate broadleaf patch (0.55 m), 2-8 cm",
    "weed_dandelion": "dandelion-type rosette weed, leaves 10-20 cm",
    "weed_lanceolate": "lanceolate-leaf rosette weed (plantain-like), 12-25 cm",
    "shrub_low": "low small-leaved shrub dome (~1.1 x 0.75 m, boxwood-like, generic)",
    "ground_cover": "small-leaved evergreen ground cover mat (1 m, ~10 cm high)",
    "litter_plane": "fallen dry plane-type leaves (1.2 m patch) for under the oriental planes",
    "litter_mixed": "mixed fallen leaves (oak/maple/beech, 1.2 m patch)",
    "litter_needles": "fallen pine needles (1.2 m patch) for under the stone pines",
}
STATIC = {"litter_plane", "litter_mixed", "litter_needles"}


def build():
    cells = json.load(open(TEX / "atlas.json"))["cells"]
    lib = {}
    for k, (aid, desc) in enumerate(ASSETS.items()):
        lods = {}
        for lod in (0, 1):
            rng = np.random.default_rng(1800 + k)
            A = build_asset(aid, lod, cells, rng)
            G = GLB(); root = G.group(f"veg18_{aid}", extras={"assetId": f"veg18_{aid}", "lod": lod, "wind": None if aid in STATIC else "bounverse.wind.v1",
                                                                 "instancing": "pivot at patch centre on the ground; rotate about Y and scale 0.8-1.2 per instance", "windLayout": "v1-final"})
            imgs = []
            for key, f, mime in (("veg_color", "veg_color.png", "image/png"), ("veg_normal", "veg_normal.png", "image/png"), ("veg_orm", "veg_orm.png", "image/png")):
                G.j["images"].append({"uri": f"textures/{f}", "mimeType": mime, "name": key}); G.j["textures"].append({"source": len(G.j["images"]) - 1, "sampler": 0}); imgs.append(len(G.j["textures"]) - 1)
            mat = G.material("veg18_atlas", base=imgs[0], normal=imgs[1], mr=imgs[2], roughness=1.0, alpha="MASK", cutoff=.4, double=True,
                             extras={"translucency": "textures/veg_trans.png (single channel)", "license": "CC0-1.0 (ambientCG)"})
            G.mesh(f"veg18_{aid}", [{"pos": A["pos"], "nrm": A["nrm"], "uv": A["uv"], "idx": A["idx"], "material": mat, "color": A["color"],
                                     "wind": __import__("wind_v1").remap_build(A["wind"], grass=True), "branch": A["branch"]}], parent=root)
            fn = OUT / f"{aid}_lod{lod}.glb"; sz = G.save(fn)
            ext = A["pos"]
            lods[f"lod{lod}"] = {"file": f"ground_veg/{fn.name}", "bytes": sz, "triangles": int(len(A["idx"]))}
        lib[aid] = {"id": f"veg18_{aid}", "description": desc, "lods": lods, "height_m": round(float(ext[:, 1].max()), 3),
                    "footprint_m": round(float(np.ptp(ext[:, [0, 2]], 0).max()), 2), "textures": ["textures/veg_color.png", "textures/veg_normal.png", "textures/veg_orm.png", "textures/veg_trans.png"],
                    "wind": None if aid in STATIC else {"schema": "bounverse.wind.v1", "branchFrequencyHz": 1.2, "flutterFrequencyHz": 3.5, "maxBendRad": .35},
                    "license": "CC0-1.0", "step": "18A"}
        print(aid, {k: (v["triangles"], round(v["bytes"] / 1e3)) for k, v in lods.items()}, lib[aid]["height_m"], flush=True)
    json.dump(lib, open(OUT / "ground_veg.json", "w"), indent=1)


if __name__ == "__main__":
    {"atlas": atlas, "build": build}[sys.argv[1]]()
