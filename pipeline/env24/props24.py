"""Step 24A: campus prop kit (realistic dimensions, PBR, two LODs) for the visually weak South Campus objects.

Replaces (as candidates; the 21A guney furniture.glb / court_fence hoops stay untouched):
  bin_post        green steel litter bin on a post     observed (TMsyf4WBJ9Q 385-440 s): body d 0.42 m x 0.55 m, perforated
                  sheet, rolled rim, black liner; post d 60 mm x 1.05 m (dimensions typical of the product type, estimated)
  dumpster_1100   1100 l wheeled refuse container      observed (TMsyf4WBJ9Q 476-482 s): EN 840-3 dimensions (1.37 x 1.07 x
                  1.33 m), tapered HDPE body, split lid, front grab bars, side trunnions, four 200 mm castors
  hoop            outdoor basketball unit              observed (r09 / r10 frames): 150 mm square post, 1.2 m offset arm,
                  1.80 x 1.05 m backboard with 0.59 x 0.45 m target box, rim d 0.45 m at 3.05 m, chain-style net (FIBA)
  bench_slat      timber slat bench, cast-iron frames  observed (TMsyf4WBJ9Q 414-452 s): 1.8 m, seat 0.45 m
  picnic_table    timber table with attached benches   observed (TMsyf4WBJ9Q 452-455 s)
  globe_lamp      fluted cast post with opal globe     estimated (Commons, Anderson Hall photographs): 4.0 m
  bollard_light   short path light                     observed (TMsyf4WBJ9Q 385-423 s)
  planter         precast concrete planter 1.2 x 0.6 x 0.5 m with shrub fill (inferred kit item)
  railing         green steel stair railing: posts 1.5 m, handrail d 48 mm at 1.0 m, mid rail   observed line (campus.json
                  structures gm-rail-162852684-r), built in place
Placements: the 21A guney placements (data/guney_meydan/placements_final.json, same positions, ground and yaw) and the
21A court hoops (court21 geometry), listed in props24.json with their evidence.
usage: python -m env24.props24"""
from __future__ import annotations

import json
import math

import cv2
import numpy as np
import trimesh

from env24.common24 import WORK, LIBSRC, DATA, CAMPUS
from env24 import glbw24

OUT = WORK / "props"
RNG = np.random.default_rng(2440)


# ----------------------------------------------------------------------------- textures (512 px, metric tiling)
def tex():
    d = OUT / "tex"; d.mkdir(parents=True, exist_ok=True)
    W = 512
    def noise(s, a, sc=8):
        n = RNG.normal(0, 1, (W // sc + 2, W // sc + 2)).astype(np.float32)
        return cv2.resize(n, (W, W), interpolation=cv2.INTER_CUBIC)[:W, :W] * a + RNG.normal(0, a * 0.3, (W, W)).astype(np.float32)
    def save(n, rgb, arm=None, nrm_h=None, rgba=None):
        if rgba is not None:
            cv2.imwrite(str(d / f"{n}_albedo.png"), cv2.cvtColor((np.clip(rgba, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGBA2BGRA))
        else:
            cv2.imwrite(str(d / f"{n}_albedo.jpg"), (np.clip(rgb, 0, 1) * 255).astype(np.uint8)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90])
        if arm is not None:
            cv2.imwrite(str(d / f"{n}_arm.jpg"), (np.clip(arm, 0, 1) * 255).astype(np.uint8)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90])
        if nrm_h is not None:
            gx = cv2.Sobel(nrm_h, cv2.CV_32F, 1, 0, ksize=3) / 8; gy = cv2.Sobel(nrm_h, cv2.CV_32F, 0, 1, ksize=3) / 8
            nm = np.dstack([-gx, gy, np.ones_like(gx)]); nm /= np.linalg.norm(nm, axis=-1, keepdims=True)
            cv2.imwrite(str(d / f"{n}_normal.jpg"), ((nm * 0.5 + 0.5) * 255).astype(np.uint8)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 92])
    one = np.ones((W, W), np.float32)
    # powder-coated green steel (orange-peel micro relief, edge wear specks), 1 m tile
    g = np.array([0.13, 0.34, 0.22], np.float32)
    n = noise(W, 0.03, 4)
    wear = (noise(W, 1, 3) > 2.1).astype(np.float32)
    rgb = g * (1 + n)[..., None] * (1 - 0.0 * wear)[..., None] + wear[..., None] * np.array([0.35, 0.36, 0.34]) * 0.6
    save("powder_green", rgb, np.dstack([one * 0.95, 0.42 + n * 2 + wear * 0.2, wear * 0.7]), cv2.GaussianBlur(noise(W, 1, 2), (0, 0), 1.2) * 2)
    # perforated green sheet (5 mm holes at 12 mm pitch, 0.5 m tile) - holes read dark (liner behind)
    y, x = np.mgrid[0:W, 0:W].astype(np.float32); p = W / (0.5 / 0.012)
    hole = (((x % p) - p / 2) ** 2 + ((y % p) - p / 2) ** 2) < (p * 0.21) ** 2
    rgb = np.where(hole[..., None], np.array([0.03, 0.03, 0.03]), g * (1 + n)[..., None])
    save("perforated_green", rgb, np.dstack([np.where(hole, 0.4, 0.95), np.where(hole, 0.9, 0.45), one * 0.0]), np.where(hole, -1.5, 0.0).astype(np.float32) * 3)
    # HDPE green (container), 1 m tile, mould texture + grime
    h = np.array([0.09, 0.30, 0.16], np.float32)
    grime = np.clip(cv2.GaussianBlur(noise(W, 1, 64), (0, 0), 10) * 0.08, -0.08, 0.08)
    rgb = h * (1 + noise(W, 0.015, 2) - grime)[..., None]
    save("hdpe_green", rgb, np.dstack([one, 0.62 + grime * 0.4, one * 0]), noise(W, 0.6, 2))
    # galvanised steel (spangle), 1 m tile
    sp = cv2.GaussianBlur(noise(W, 1, 6), (0, 0), 1.5)
    save("galvanised", np.dstack([0.58 + sp * 0.06] * 3) * np.array([1, 1.01, 1.02]), np.dstack([one, 0.38 + sp * 0.12, one * 0.85]), sp * 0.5)
    # cast iron (black paint), 1 m tile
    save("cast_iron", np.dstack([0.045 + noise(W, 0.01, 4)] * 3), np.dstack([one, 0.5 + noise(W, 0.05, 6), one * 0.4]), noise(W, 0.4, 2))
    # backboard: white acrylic-faced board 1.80 x 1.05 with 50 mm black border and 0.59 x 0.45 target box (UV 0..1 = board)
    bw, bh = 1024, 600; b = np.ones((bh, bw, 3), np.float32) * 0.93
    m2p = bw / 1.80; lw = int(0.05 * m2p)
    b[:lw] = b[-lw:] = 0.05; b[:, :lw] = b[:, -lw:] = 0.05
    tx0, tx1 = int((0.9 - 0.295) * m2p), int((0.9 + 0.295) * m2p); ty1 = bh - int(0.15 * m2p); ty0 = ty1 - int(0.45 * m2p)
    b[ty0:ty0 + lw, tx0:tx1] = 0.05; b[ty0:ty1, tx0:tx0 + lw] = 0.05; b[ty0:ty1, tx1 - lw:tx1] = 0.05; b[ty1 - lw:ty1, tx0:tx1] = 0.05
    b *= (1 + cv2.resize(noise(W, 0.01, 16), (bw, bh)))[..., None]
    b[int(bh * 0.6):] *= np.linspace(1, 0.9, bh - int(bh * 0.6))[:, None, None]          # rain grime at the bottom
    cv2.imwrite(str(d / "backboard_albedo.jpg"), (np.clip(b, 0, 1) * 255).astype(np.uint8)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 92])
    # chain net (alpha), UV: u around, v down; 12 links around, 8 down
    N = np.zeros((256, 256, 4), np.float32)
    yy, xx = np.mgrid[0:256, 0:256].astype(np.float32)
    a = np.abs(((xx + yy) % 32) - 16); c = np.abs(((xx - yy) % 32) - 16)
    wire = (np.minimum(a, c) < 1.6)
    N[..., :3] = 0.78; N[..., 3] = wire
    save("net", None, rgba=N)
    # Turkish flag (official proportions: crescent / star geometry per Law 2893, simplified) and a blue university banner
    fh, fw = 340, 512; f = np.zeros((fh, fw, 3), np.float32); f[:] = (0.89, 0.04, 0.09)
    G_ = fh; yy, xx = np.mgrid[0:fh, 0:fw].astype(np.float32)
    c1 = ((xx - 0.5 * G_) ** 2 + (yy - G_ / 2) ** 2) < (0.25 * G_) ** 2
    c2 = ((xx - 0.5625 * G_) ** 2 + (yy - G_ / 2) ** 2) < (0.2 * G_) ** 2
    f[c1 & ~c2] = 1.0
    cx_, cy_, R_ = 0.5 * G_ + 0.333 * G_ + 0.125 * G_ * 0.0, G_ / 2, 0.125 * G_
    ang = np.arctan2(yy - cy_, xx - cx_); rr = np.hypot(xx - cx_, yy - cy_)
    k = np.cos(2 * np.pi / 5) / np.cos(((ang + np.pi) % (2 * np.pi / 5)) - np.pi / 5)
    star = rr < R_ * (0.38 + 0.62 * np.clip((k - np.cos(np.pi / 5)) / (1 - np.cos(np.pi / 5)), 0, 1))
    f[star] = 1.0
    cv2.imwrite(str(d / "flag_albedo.jpg"), (f * 255).astype(np.uint8)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 92])
    bn = np.zeros((512, 256, 3), np.float32); bn[:] = (0.05, 0.22, 0.50); bn[40:60] = 0.95; bn[452:472] = 0.95
    cv2.imwrite(str(d / "banner_albedo.jpg"), (bn * 255).astype(np.uint8)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 92])
    # opal glass + emissive mask
    save("opal", np.dstack([one * 0.95] * 3), np.dstack([one, one * 0.15, one * 0]))
    # timber slats: CC0 Poly Haven painted_wooden_bench colour (stained wood) re-tinted to the observed natural teak tone
    wd = cv2.imread(str(LIBSRC / "painted_wooden_bench/textures/painted_wooden_bench_diff_1k.jpg"))
    if wd is not None:
        wd = cv2.resize(wd, (512, 512))[..., ::-1].astype(np.float32) / 255
        lum = wd.mean(-1, keepdims=True)
        rgb = (lum / lum.mean()) * np.array([0.47, 0.32, 0.2])
        save("timber", rgb, np.dstack([one, 0.72 + noise(W, 0.05, 8), one * 0]), cv2.GaussianBlur(lum[..., 0], (0, 0), 1) * 4)
    # concrete (planter)
    cc = cv2.imread(str(LIBSRC / "tex_concrete_floor_02/Diffuse.jpg"))
    cv2.imwrite(str(d / "concrete_albedo.jpg"), cv2.resize(cc, (512, 512)), [cv2.IMWRITE_JPEG_QUALITY, 90])
    cv2.imwrite(str(d / "concrete_normal.jpg"), cv2.resize(cv2.imread(str(LIBSRC / "tex_concrete_floor_02/nor_gl.jpg")), (512, 512)), [cv2.IMWRITE_JPEG_QUALITY, 92])
    cv2.imwrite(str(d / "concrete_arm.jpg"), cv2.resize(cv2.imread(str(LIBSRC / "tex_concrete_floor_02/arm.jpg")), (512, 512)), [cv2.IMWRITE_JPEG_QUALITY, 90])


MATS = {
    "powder_green": dict(tex="powder_green", rough=1.0, metal=1.0, normal=True, arm=True),
    "perforated_green": dict(tex="perforated_green", rough=1.0, metal=1.0, normal=True, arm=True),
    "hdpe_green": dict(tex="hdpe_green", rough=1.0, metal=1.0, normal=True, arm=True),
    "galvanised": dict(tex="galvanised", rough=1.0, metal=1.0, normal=True, arm=True),
    "cast_iron": dict(tex="cast_iron", rough=1.0, metal=1.0, normal=True, arm=True),
    "timber": dict(tex="timber", rough=1.0, metal=1.0, normal=True, arm=True),
    "concrete": dict(tex="concrete", rough=1.0, metal=1.0, normal=True, arm=True),
    "backboard": dict(tex="backboard", rough=0.35, metal=0.0, ds=True),
    "net": dict(tex="net", png=True, rough=0.6, metal=0.3, alpha="MASK", cutoff=0.5, ds=True),
    "opal": dict(tex="opal", rough=1.0, metal=1.0, arm=True, emissive_night=[1.0, 0.86, 0.62]),
    "flag": dict(tex="flag", rough=0.8, metal=0.0, ds=True),
    "banner": dict(tex="banner", rough=0.8, metal=0.0, ds=True),
    "rubber": dict(color=[0.03, 0.03, 0.03, 1], rough=0.85),
    "rim_orange": dict(color=[0.80, 0.16, 0.03, 1], rough=0.45, metal=0.5),
    "liner": dict(color=[0.02, 0.02, 0.02, 1], rough=0.4),
    "foliage": dict(color=[0.20, 0.30, 0.13, 1], rough=0.9),
    "soil": dict(color=[0.16, 0.12, 0.09, 1], rough=1.0),
}


def mats_list():
    out, idx = [], {}
    for k, m in MATS.items():
        e = {"name": k, "color": m.get("color", [1, 1, 1, 1]), "rough": m.get("rough", 0.8), "metal": m.get("metal", 0.0)}
        if m.get("tex"):
            e["tex"] = f"../tex/{m['tex']}_albedo." + ("png" if m.get("png") else "jpg")
            if m.get("normal"): e["ntex"] = f"../tex/{m['tex']}_normal.jpg"
            if m.get("arm"): e["otex"] = f"../tex/{m['tex']}_arm.jpg"
        if m.get("alpha"): e["alpha"] = m["alpha"]; e["alphaCutoff"] = m["cutoff"]
        if m.get("ds"): e["doubleSided"] = True
        if m.get("emissive_night"): e["extras"] = {"night_emissive": m["emissive_night"], "night_emissive_strength": 3.0}; e["emissive"] = [0, 0, 0]
        idx[k] = len(out); out.append(e)
    return out, idx


# ----------------------------------------------------------------------------- geometry kit
class G:
    def __init__(self): self.parts = {}

    def add(self, mat, m: trimesh.Trimesh, uv=None, tile=1.0):
        if uv is None: uv = boxuv(m, tile)
        self.parts.setdefault(mat, []).append((m, uv))

    def tris(self): return sum(len(m.faces) for v in self.parts.values() for m, _ in v)

    def prims(self, mi):
        out = []
        for k, L in self.parts.items():
            V, I, N, U = [], [], [], []; o = 0
            for m, uv in L:
                v = np.asarray(m.vertices, np.float32); f = np.asarray(m.faces, np.uint32)
                n = np.asarray(m.vertex_normals, np.float32)
                V.append(v); I.append(f.ravel() + o); N.append(n); U.append(np.asarray(uv, np.float32)); o += len(v)
            out.append({"pos": np.concatenate(V), "idx": np.concatenate(I).astype(np.uint32), "nrm": np.concatenate(N), "uv": np.concatenate(U), "mat": mi[k]})
        return out


def boxuv(m, tile):
    """per-vertex planar UV by dominant normal (needs unshared faces for clean seams: callers pass split meshes)"""
    v = np.asarray(m.vertices); n = np.abs(np.asarray(m.vertex_normals))
    ax = n.argmax(1)
    u = np.where(ax == 0, v[:, 2], v[:, 0]); w = np.where(ax == 1, v[:, 2], v[:, 1])
    return np.c_[u, w] / tile


def split(m):
    m = m.copy(); m.unmerge_vertices(); return m


def smooth(m, angle=0.6):
    return trimesh.graph.smooth_shade(m, angle=angle) if hasattr(trimesh.graph, "smooth_shade") else m


def bbox(sx, sy, sz, c=(0, 0, 0), bevel=0.0):
    if bevel <= 0:
        m = trimesh.creation.box((sx, sy, sz))
    else:
        b = bevel
        parts = [trimesh.creation.box((sx, sy - 2 * b, sz - 2 * b)), trimesh.creation.box((sx - 2 * b, sy, sz - 2 * b)), trimesh.creation.box((sx - 2 * b, sy - 2 * b, sz))]
        m = trimesh.util.concatenate(parts).convex_hull
    m.apply_translation(c); return split(m)


def cyl(r, h, y0=0.0, sec=16, r_top=None, cap=True):
    r_top = r if r_top is None else r_top
    prof = [(0, 0), (r, 0), (r_top, h), (0, h)] if cap else [(r, 0), (r_top, h)]
    return lathe(prof, sec, y0)


def lathe(prof, sec=24, y0=0.0, smooth_=True):
    P = np.array(prof, float); n = len(P)
    a = np.linspace(0, 2 * np.pi, sec + 1)
    V = np.array([[p[0] * math.cos(t), p[1] + y0, p[0] * math.sin(t)] for t in a for p in P])
    UV = np.array([[t / (2 * np.pi), (i / max(1, n - 1))] for t in a for i, _ in enumerate(P)])
    F = []
    for j in range(sec):
        for i in range(n - 1):
            p0 = j * n + i; p1 = p0 + 1; q0 = p0 + n; q1 = q0 + 1
            F += [[p0, p1, q0], [p1, q1, q0]]
    m = trimesh.Trimesh(V, F, process=False)
    m.fix_normals() if False else None
    return m, UV


def tube(path, r, sec=10, closed=False):
    """swept circle along a 3-D polyline (rails, arms, handles)"""
    P = np.asarray(path, float); n = len(P)
    T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True)
    up = np.array([0, 1.0, 0]) if abs(T[0][1]) < 0.9 else np.array([1.0, 0, 0])
    V, UV = [], []; s = 0.0
    for i in range(n):
        if i: s += float(np.linalg.norm(P[i] - P[i - 1]))
        b = np.cross(T[i], up); b /= np.linalg.norm(b) + 1e-9; c = np.cross(b, T[i])
        for k in range(sec + 1):
            t = 2 * np.pi * k / sec
            V.append(P[i] + r * (math.cos(t) * b + math.sin(t) * c)); UV.append((k / sec * 2 * np.pi * r, s))
    F = []
    for i in range(n - 1):
        for k in range(sec):
            a0 = i * (sec + 1) + k; a1 = a0 + 1; b0 = a0 + sec + 1; b1 = b0 + 1
            F += [[a0, b0, a1], [a1, b0, b1]]
    return trimesh.Trimesh(np.array(V), F, process=False), np.array(UV)


def T(m, x=0, y=0, z=0, yaw=0.0):
    M = trimesh.transformations.rotation_matrix(yaw, [0, 1, 0]); M[:3, 3] = [x, y, z]
    m = m.copy(); m.apply_transform(M); return m


def addm(g, mat, mu, x=0, y=0, z=0, yaw=0.0, tile=1.0):
    if isinstance(mu, tuple):
        m, uv = mu; g.add(mat, T(m, x, y, z, yaw), uv / 1.0)
    else:
        g.add(mat, T(mu, x, y, z, yaw), None, tile)


# ----------------------------------------------------------------------------- props (origin at ground, front = +Z)
def bin_post(lod):
    g = G(); sec = 24 if lod == 0 else 10
    addm(g, "powder_green", cyl(0.03, 1.05, 0, 12 if lod == 0 else 6))
    # body: slightly tapered perforated cylinder, rolled top rim, solid base
    body = lathe([(0.0, 0.0), (0.19, 0.0), (0.2, 0.02), (0.21, 0.55)], sec, 0.42)
    m, uv = body; m.apply_translation([0, 0, 0.24]); g.add("perforated_green", m, uv * np.array([2 * np.pi * 0.21 / 0.5, 0.55 / 0.5]))
    inner = lathe([(0.205, 0.54), (0.2, 0.06)], sec, 0.42); mi_, uvi = inner; mi_.apply_translation([0, 0, 0.24]); g.add("liner", mi_, uvi)
    rim, ruv = tube([(0.215 * math.cos(t), 0.97, 0.24 + 0.215 * math.sin(t)) for t in np.linspace(0, 2 * np.pi, sec + 1)], 0.014, 8 if lod == 0 else 4)
    g.add("powder_green", rim, ruv)
    if lod == 0:
        addm(g, "powder_green", bbox(0.08, 0.06, 0.06, (0, 0.62, 0.06), 0.01))   # mounting brackets
        addm(g, "powder_green", bbox(0.08, 0.06, 0.06, (0, 0.88, 0.06), 0.01))
        bag, buv = lathe([(0.212, 0.0), (0.225, -0.06), (0.2, -0.1)], sec, 0.97); bag.apply_translation([0, 0, 0.24]); g.add("liner", bag, buv)
    return g


def dumpster(lod):
    """EN 840-3 1100 l: outer 1370 x 1070 (top), body height 1.08 m on 200 mm castors, lid to 1.33 m"""
    g = G(); be = 0.03 if lod == 0 else 0.0
    # tapered body as a hull of bottom and top slabs
    bot = trimesh.creation.box((1.22, 0.02, 0.92)); bot.apply_translation([0, 0.25, 0])
    top = trimesh.creation.box((1.34, 0.02, 1.02)); top.apply_translation([0, 1.24, 0])
    body = split(trimesh.util.concatenate([bot, top]).convex_hull)
    g.add("hdpe_green", body, None, 1.0)
    # top rim / lip
    addm(g, "hdpe_green", bbox(1.40, 0.07, 1.08, (0, 1.235, 0), be))
    # split lids (slightly domed), hinged at the back
    for s in (-1, 1):
        lid = trimesh.util.concatenate([trimesh.creation.box((0.66, 0.03, 1.10)).apply_translation([0, 0, 0]),
                                        trimesh.creation.box((0.6, 0.06, 0.9)).apply_translation([0, 0.03, -0.04])]).convex_hull
        lid.apply_translation([s * 0.345, 1.285, 0.01]); g.add("hdpe_green", split(lid), None, 1.0)
        if lod == 0:
            addm(g, "hdpe_green", bbox(0.16, 0.035, 0.05, (s * 0.345, 1.29, 0.565), 0.01))      # lid handle
    # vertical ribs on the front and back
    if lod == 0:
        for x in (-0.42, 0.0, 0.42):
            for zs in (-1, 1):
                rib = trimesh.util.concatenate([trimesh.creation.box((0.05, 0.02, 0.03)).apply_translation([x, 0.3, zs * 0.47]),
                                                trimesh.creation.box((0.05, 0.02, 0.03)).apply_translation([x, 1.17, zs * 0.52])]).convex_hull
                g.add("hdpe_green", split(rib), None, 1.0)
        # front grab bars (galvanised tube) and side trunnions
        for zs in (1,):
            bar, buv = tube([(-0.55, 1.05, 0.55), (-0.55, 1.12, 0.6), (0.55, 1.12, 0.6), (0.55, 1.05, 0.55)], 0.016, 8)
            g.add("galvanised", bar, buv)
        for xs in (-1, 1):
            tr, tuv = lathe([(0.0, 0.0), (0.05, 0.0), (0.05, 0.08), (0.06, 0.09), (0.06, 0.1), (0.0, 0.1)], 12)
            tr.apply_transform(trimesh.transformations.rotation_matrix(-xs * np.pi / 2, [0, 0, 1])); tr.apply_translation([xs * 0.655, 0.95, 0])
            g.add("galvanised", tr, tuv)
    # castors: fork plates + wheels (d 200 mm, width 50 mm)
    for x in (-0.5, 0.5):
        for z in (-0.36, 0.36):
            addm(g, "galvanised", bbox(0.1, 0.03, 0.1, (x, 0.235, z)))
            if lod == 0:
                for s in (-1, 1): addm(g, "galvanised", bbox(0.008, 0.12, 0.06, (x + s * 0.032, 0.165, z - 0.02)))
            w, wuv = lathe([(0.0, -0.025), (0.085, -0.025), (0.1, -0.015), (0.1, 0.015), (0.085, 0.025), (0.0, 0.025)], 16 if lod == 0 else 8)
            w.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 0, 1])); w.apply_translation([x, 0.1, z - 0.04])
            g.add("rubber", w, wuv)
    return g


def hoop(lod):
    """origin = post base; the board faces +Z; rim centre 3.05 m high, 1.2 m board offset + 0.15 m rim offset"""
    g = G()
    addm(g, "powder_green" if False else "galvanised", bbox(0.15, 3.35, 0.15, (0, 1.675, 0), 0.01 if lod == 0 else 0), tile=1.0)
    addm(g, "galvanised", bbox(0.12, 0.12, 1.12, (0, 3.05, 0.62), 0.008 if lod == 0 else 0))          # main arm
    if lod == 0:
        st, suv = tube([(0, 2.45, 0.08), (0, 3.0, 0.9)], 0.03, 8); g.add("galvanised", st, suv)        # strut
        addm(g, "galvanised", bbox(0.9, 0.08, 0.08, (0, 3.05, 1.16)))                                    # board frame cross
        addm(g, "galvanised", bbox(0.24, 0.24, 0.02, (0, 0.20, 0.0)))                                    # base plate
        pad = bbox(0.19, 1.8, 0.19, (0, 0.9, 0), 0.02); g.add("powder_green", pad, None, 1.0)                 # post padding (dark)
    # backboard 1.80 x 1.05 x 0.03, bottom edge 2.90 m, front face z = 1.215
    bz = 1.20
    V = np.array([(-0.9, 2.9, bz + 0.015), (0.9, 2.9, bz + 0.015), (0.9, 3.95, bz + 0.015), (-0.9, 3.95, bz + 0.015)])
    g.add("backboard", trimesh.Trimesh(V, [[0, 1, 2], [0, 2, 3]], process=False), np.array([(0, 1), (1, 1), (1, 0), (0, 0)]))
    addm(g, "galvanised", bbox(1.82, 1.07, 0.03, (0, 3.425, bz - 0.005)))                               # board body / edge
    # rim: ring d 0.45 (inner) of 16 mm rod, at 3.05 m, centre 0.15 + 0.225 in front of the board
    rc = bz + 0.015 + 0.151 + 0.225
    ring, ruv = tube([(0.233 * math.cos(t), 3.05, rc + 0.233 * math.sin(t)) for t in np.linspace(0, 2 * np.pi, 33 if lod == 0 else 13)], 0.009, 8 if lod == 0 else 4)
    g.add("rim_orange", ring, ruv)
    addm(g, "rim_orange", bbox(0.16, 0.05, 0.16, (0, 3.03, bz + 0.1)))                                  # bracket
    # net: tapered open tube 0.40 m long (alpha chain pattern)
    n, nuv = lathe([(0.23, 0.0), (0.17, -0.25), (0.15, -0.42)], 16 if lod == 0 else 8, 3.05)
    n.apply_translation([0, 0, rc]); g.add("net", n, nuv * np.array([6, 1]))
    return g


def bench_slat(lod):
    g = G(); L = 1.8; be = 0.006 if lod == 0 else 0
    for k in range(4):
        addm(g, "timber", bbox(L, 0.035, 0.085, (0, 0.44, -0.18 + k * 0.105), be), tile=0.9)
    for k in range(3):
        addm(g, "timber", bbox(L, 0.085, 0.03, (0, 0.58 + k * 0.115, -0.24 - k * 0.025), be), tile=0.9)
    for sx in (-0.72, 0.72):                       # cast-iron end frame: front leg, back leg + back support, seat rail, armrest
        parts = [((0, 0.21, 0.13), (0.05, 0.42, 0.05)), ((0, 0.21, -0.2), (0.05, 0.42, 0.05)), ((0, 0.42, -0.03), (0.05, 0.04, 0.42)),
                 ((0, 0.66, -0.27), (0.045, 0.5, 0.04)), ((0, 0.64, -0.05), (0.04, 0.035, 0.4))]
        for c, s in parts:
            addm(g, "cast_iron", bbox(s[0], s[1], s[2], (sx, c[1], c[2]), 0.008 if lod == 0 else 0))
        if lod == 0:
            for c in ((sx, 0.015, 0.13), (sx, 0.015, -0.2)): addm(g, "cast_iron", bbox(0.08, 0.03, 0.08, c, 0.01))   # feet
    return g


def picnic_table(lod):
    g = G(); L = 2.0; be = 0.006 if lod == 0 else 0
    for k in range(5): addm(g, "timber", bbox(L, 0.045, 0.15, (0, 0.75, -0.32 + k * 0.16), be), tile=0.9)
    for s in (-1, 1):
        for k in range(2): addm(g, "timber", bbox(L, 0.045, 0.14, (0, 0.45, s * (0.64 + k * 0.15)), be), tile=0.9)
    for e in (-0.8, 0.8):
        for s in (-1, 1): addm(g, "cast_iron", bbox(0.05, 0.75, 0.05, (e, 0.375, s * 0.22), 0.005 if lod == 0 else 0))
        addm(g, "cast_iron", bbox(0.05, 0.05, 1.75, (e, 0.42, 0), 0.005 if lod == 0 else 0))
        addm(g, "cast_iron", bbox(0.05, 0.05, 0.6, (e, 0.72, 0)))
    return g


def globe_lamp(lod):
    g = G(); sec = 16 if lod == 0 else 8
    prof = [(0, 0), (0.15, 0), (0.15, 0.08), (0.12, 0.12), (0.11, 0.5), (0.085, 0.58), (0.06, 0.62), (0.05, 3.35), (0.07, 3.4), (0.09, 3.5), (0.06, 3.56), (0, 3.56)]
    m, uv = lathe(prof, sec); g.add("cast_iron", m, uv * np.array([1.0, 3.5]))
    if lod == 0:
        for k in range(8):                                             # flutes on the base
            t = 2 * np.pi * k / 8
            addm(g, "cast_iron", bbox(0.02, 0.38, 0.02, (0.118 * math.cos(t), 0.31, 0.118 * math.sin(t))))
    gl, guv = lathe([(0.0, 0.0), (0.06, 0.0), (0.16, 0.05), (0.24, 0.2), (0.24, 0.3), (0.18, 0.43), (0.08, 0.49), (0.0, 0.5)], 20 if lod == 0 else 8, 3.55)
    g.add("opal", gl, guv)
    return g


def bollard_light(lod):
    g = G(); sec = 12 if lod == 0 else 6
    m, uv = lathe([(0, 0), (0.09, 0), (0.09, 0.03), (0.08, 0.05), (0.08, 0.6), (0, 0.6)], sec); g.add("cast_iron", m, uv)
    m, uv = lathe([(0, 0.6), (0.075, 0.6), (0.075, 0.7), (0, 0.7)], sec); g.add("opal", m, uv)
    m, uv = lathe([(0, 0.7), (0.105, 0.7), (0.105, 0.73), (0.06, 0.76), (0, 0.77)], sec); g.add("cast_iron", m, uv)
    return g


def planter(lod):
    g = G(); be = 0.02 if lod == 0 else 0
    W, D, H, t = 1.2, 0.6, 0.5, 0.06
    for (sx, sz, cx, cz) in ((W, t, 0, D / 2 - t / 2), (W, t, 0, -D / 2 + t / 2), (t, D, W / 2 - t / 2, 0), (t, D, -W / 2 + t / 2, 0)):
        addm(g, "concrete", bbox(sx, H, sz, (cx, H / 2, cz), be), tile=1.0)
    addm(g, "soil", bbox(W - 2 * t, 0.02, D - 2 * t, (0, H - 0.06, 0)))
    if lod == 0:                                                      # low clipped shrub fill (lumpy hull)
        P = RNG.uniform([-W / 2 + 0.1, H - 0.05, -D / 2 + 0.1], [W / 2 - 0.1, H + 0.32, D / 2 - 0.1], (60, 3))
        sh = trimesh.convex.convex_hull(P); sh = trimesh.remesh.subdivide(sh)[0] if False else sh
        g.add("foliage", split(sh), None, 0.5)
    return g


def cafe_set(lod, seed=0):
    """square cafe table + three chairs (TMsyf4WBJ9Q 479-482 s); chair angles drawn as in the 21A builder (same seed)"""
    g = G(); rng = np.random.default_rng(seed); be = 0.005 if lod == 0 else 0
    addm(g, "timber", bbox(0.8, 0.03, 0.8, (0, 0.74, 0), be), tile=0.9)
    for ex, ez in ((-0.33, -0.33), (0.33, -0.33), (-0.33, 0.33), (0.33, 0.33)):
        addm(g, "cast_iron", bbox(0.03, 0.72, 0.03, (ex, 0.36, ez)))
    for a in (0, math.pi / 2, math.pi):
        a2 = a + rng.uniform(-0.25, 0.25); cx, cz = 0.62 * math.sin(a2), 0.62 * math.cos(a2)
        ch = G()
        for k in range(4): addm(ch, "timber", bbox(0.44, 0.022, 0.09, (0, 0.45, -0.15 + k * 0.1), be), tile=0.9)
        for k in range(3): addm(ch, "timber", bbox(0.42, 0.06, 0.018, (0, 0.6 + k * 0.1, 0.21), be), tile=0.9)
        for ex, ez in ((-0.2, -0.19), (0.2, -0.19), (-0.2, 0.19), (0.2, 0.19)):
            addm(ch, "cast_iron", bbox(0.022, 0.45 if ez < 0 else 0.86, 0.022, (ex, 0.225 if ez < 0 else 0.43, ez)))
        for mat, L in ch.parts.items():
            for m, uv in L: g.add(mat, T(T(m, 0, 0, 0, a2), cx, 0, cz), uv)
    return g


def flagpole(lod):
    g = G()
    addm(g, "concrete", bbox(0.9, 0.35, 0.9, (0, 0.175, 0), 0.02 if lod == 0 else 0))
    m, uv = lathe([(0, 0.35), (0.085, 0.35), (0.045, 11.9), (0, 11.9)], 16 if lod == 0 else 8); g.add("galvanised", m, uv)
    m, uv = lathe([(0, 11.85), (0.07, 11.9), (0.09, 11.98), (0.05, 12.06), (0, 12.08)], 12); g.add("galvanised", m, uv)
    W, H = 2.7, 1.8; P, UV = [], []
    nx = 12 if lod == 0 else 4
    for i in range(nx + 1):
        u = i / nx
        for v in (0, 1):
            P.append([0.06 + u * W, 11.6 - v * H, 0.14 * math.sin(u * 5 + v * 0.6) * u]); UV.append([u, v])
    F = []
    for i in range(nx):
        a, b, c, d = 2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1; F += [[a, b, c], [a, c, d]]
    g.add("flag", trimesh.Trimesh(P, F, process=False), np.array(UV))
    return g


def lamp_banner(lod):
    g = G(); sec = 14 if lod == 0 else 6
    m, uv = lathe([(0, 0), (0.15, 0), (0.15, 0.05), (0.11, 0.12), (0.09, 0.7), (0.065, 0.75), (0.05, 6.0), (0, 6.0)], sec); g.add("cast_iron", m, uv * np.array([1, 6]))
    for sd in (-1, 1):
        arm, auv = tube([(0, 5.75, 0), (sd * 0.45, 5.95, 0), (sd * 0.9, 5.95, 0)], 0.025, 8 if lod == 0 else 4); g.add("cast_iron", arm, auv)
        m, uv = lathe([(0, 0), (0.12, 0.0), (0.2, -0.3), (0.06, -0.42), (0, -0.42)], 12 if lod == 0 else 6, 5.92); m.apply_translation([sd * 0.9, 0, 0]); g.add("opal", m, uv)
    addm(g, "cast_iron", bbox(0.6, 0.03, 0.03, (0.3, 4.1, 0)))
    V = np.array([[0.06, 4.08, 0], [0.62, 4.08, 0], [0.62, 2.9, 0], [0.06, 2.9, 0]])
    g.add("banner", trimesh.Trimesh(V, [[0, 1, 2], [0, 2, 3]], process=False), np.array([[0, 0], [1, 0], [1, 1], [0, 1]]))
    return g


PROPS = {"bin_post": bin_post, "dumpster_1100": dumpster, "hoop": hoop, "bench_slat": bench_slat, "picnic_table": picnic_table,
         "globe_lamp": globe_lamp, "bollard_light": bollard_light, "planter": planter, "flagpole": flagpole, "lamp_banner": lamp_banner}


def railing(line, lod):
    """green steel railing in place (campus coordinates) along a 3-D polyline: posts <= 1.5 m, handrail at +1.0 m, mid rail +0.5 m"""
    g = G(); P = np.asarray(line, float)
    seg = [P[0]]
    for a, b in zip(P[:-1], P[1:]):
        n = max(1, int(math.ceil(np.linalg.norm((b - a)[[0, 2]]) / 1.5)))
        for k in range(1, n + 1): seg.append(a + (b - a) * k / n)
    seg = np.array(seg)
    for p in seg:
        addm(g, "powder_green", cyl(0.024, 1.02, p[1], 10 if lod == 0 else 5), x=p[0], z=p[2])
        if lod == 0: addm(g, "powder_green", bbox(0.12, 0.01, 0.12, (p[0], p[1] + 0.005, p[2])))
    for hgt, r in ((1.0, 0.024), (0.5, 0.017)):
        m, uv = tube(seg + [0, hgt, 0], r, 10 if lod == 0 else 5); g.add("powder_green", m, uv)
    return g


# ----------------------------------------------------------------------------- placements
def placements():
    import sys
    sys.path.insert(0, str(DATA.parent / "pipeline"))
    from guney.build import gy, yaw_to
    items = json.load(open(DATA / "guney_meydan/placements_final.json", encoding="utf-8"))
    kmap = {"bin": "bin_post", "dumpster": "dumpster_1100", "bench": "bench_slat", "picnic_table": "picnic_table",
            "globe_lamp": "globe_lamp", "bollard_light": "bollard_light", "flagpole": "flagpole", "lamp_banner": "lamp_banner", "cafe_set": "cafe_set"}
    out = []
    for n_, it in enumerate(items):
        k = kmap.get(it["kind"])
        if not k: continue
        if k == "cafe_set": k = f"cafe_set_{1000 + n_}"          # seeded chair layout (21A seed = 1000 + item index)
        x, z = it["xz"]; y = gy(x, z) - 0.03
        yaw = yaw_to(x, z, it["face"]) if it.get("face") else 0.0
        if k == "bin_post": yaw = yaw            # guney bin: body offset +Z toward the face point (same convention)
        out.append({"id": it["id"], "prop": k, "position": [round(x, 3), round(y, 3), round(z, 3)], "yaw": round(yaw, 4),
                    "evidence": it.get("status"), "source": it.get("source"), "replaces": "models/guney/furniture.glb (same id, 21A)"})
    # court hoops (court21 geometry: post 0.4 m inside the fence line at the middle of each short side, board facing the court)
    C = np.array([[230.47, 60.54], [210.07, 82.42], [223.16, 94.53], [243.56, 72.64]]); Y = -18.46; OFF = .35
    ctr = C.mean(0)
    for i in range(4):
        a, b = C[i], C[(i + 1) % 4]; d = b - a; L = np.linalg.norm(d); d = d / L; n = np.array([d[1], -d[0]])
        if (a + b) / 2 @ n < ctr @ n: n = -n
        if L >= 20: continue
        p = (a + b) / 2 + n * OFF - n * OFF; inw = -n; base = p + inw * 0.4
        yaw = math.atan2(inw[0], inw[1])
        out.append({"id": f"hoop-{i}", "prop": "hoop", "position": [round(base[0], 3), Y, round(base[1], 3)], "yaw": round(yaw, 4),
                    "evidence": "observed" if i == 1 else "inferred", "source": "r09_cafe_terrace / r10_cafe_summer frames (19A cameras); second hoop inferred",
                    "replaces": "production/garden/v21/court_fence.glb meshes hoop_steel / hoop_board / hoop_rim"})
    return out


def main():
    (OUT / "models").mkdir(parents=True, exist_ok=True)
    tex()
    mats, mi = mats_list()
    lib = {}
    for k, f in PROPS.items():
        lib[k] = {"lods": {}}
        for lod in (0, 1):
            g = f(lod)
            name = f"{k}_lod{lod}.glb"
            n = glbw24.write(OUT / "models" / name, [(f"{k}_lod{lod}", g.prims(mi), {"prop": k, "lod": lod})], mats)
            lib[k]["lods"][f"lod{lod}"] = {"file": f"models/{name}", "master_bytes": n, "triangles": g.tris()}
        print(k, lib[k]["lods"]["lod0"]["triangles"], lib[k]["lods"]["lod1"]["triangles"])
    for it in placements():
        if it["prop"].startswith("cafe_set_"):
            k = it["prop"]; seed = int(k.split("_")[-1]); lib[k] = {"lods": {}}
            for lod in (0, 1):
                g = cafe_set(lod, seed); name = f"{k}_lod{lod}.glb"
                n = glbw24.write(OUT / "models" / name, [(f"{k}_lod{lod}", g.prims(mi), {"prop": "cafe_set", "seed": seed, "lod": lod})], mats)
                lib[k]["lods"][f"lod{lod}"] = {"file": f"models/{name}", "master_bytes": n, "triangles": g.tris()}
    cam = json.load(open(CAMPUS / "campus.json", encoding="utf-8"))
    rails = []
    for st in cam.get("structures", []):
        if st.get("kind") != "railing": continue
        for lod in (0, 1):
            g = railing(st["line"], lod); name = f"railing_{st['id']}_lod{lod}.glb"
            n = glbw24.write(OUT / "models" / name, [(f"{st['id']}_lod{lod}", g.prims(mi), {"structure": st["id"], "lod": lod})], mats)
            rails.append({"id": st["id"], "lod": lod, "file": f"models/{name}", "master_bytes": n, "triangles": g.tris(), "evidence": st.get("status"),
                          "source": st.get("source"), "frame": "campus coordinates (absolute)", "replaces": "campus.json structure rendering (same line)"})
    pl = placements()
    info = {"schema": "bounverse.props.v24", "step": "24A", "frame": "prop models: origin at the ground contact point, +Y up, front +Z, metres; "
            "instance transform = translate(position) * rotateY(yaw)", "lod_distance_m": [25, 120], "props": lib, "railings": rails,
            "placements": pl, "colliders": "unchanged: keep the 21A furniture_collider.glb / campus.json structure colliders (the v24 props keep the same footprints)",
            "night": "material 'opal' extras.night_emissive: emissive = night_emissive x night_emissive_strength at night",
            "sources": "own procedural models; textures own procedural + CC0 scans (Poly Haven painted_wooden_bench colour, concrete_floor_02)"}
    json.dump(info, open(OUT / "props24.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(len(pl), "placements", len(rails), "railing meshes")


if __name__ == "__main__":
    main()
