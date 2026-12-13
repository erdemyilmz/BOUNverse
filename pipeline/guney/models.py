"""Custom low-poly PBR models for Güney Meydan plants and street furniture, built from guney/placements.json.

Each object is generated here (no third-party meshes); proportions follow the reference frames named in
placements.json. Objects are merged per group into one GLB with a simple collider GLB, positioned at the
group's anchor, so the frontend streams a handful of files instead of one per bench.
"""
import io
import json
import math

import numpy as np
import trimesh
from PIL import Image

from common import DATA_DIR

TEX = DATA_DIR / "guney_meydan/textures"
_MATS = {}


def _img(path, jpeg=True, size=None):
    im = Image.open(path)
    if size:
        im = im.resize((size, size), Image.LANCZOS)
    if not jpeg:
        im.load()
        return im
    b = io.BytesIO()
    im.convert("RGB").save(b, "JPEG", quality=88)
    b.seek(0)
    return Image.open(b)


def mat(name, size=256, alpha=False, double=False, emissive=None):
    key = (name, size, alpha, double)
    if key not in _MATS:
        d = TEX / name
        kw = {}
        if alpha:
            kw.update(alphaMode="MASK", alphaCutoff=0.5)
        if emissive is not None:
            kw["emissiveFactor"] = emissive
        _MATS[key] = trimesh.visual.material.PBRMaterial(
            name=name, baseColorTexture=_img(d / "albedo.png", jpeg=not alpha, size=size),
            normalTexture=_img(d / "normal.png", size=size), metallicRoughnessTexture=_img(d / "orm.png", size=size),
            occlusionTexture=_img(d / "orm.png", size=size), metallicFactor=1.0, roughnessFactor=1.0,
            doubleSided=double or alpha, **kw)
    return _MATS[key]


def tri_uv(m: trimesh.Trimesh, tile=1.0):
    """Unshared triangles with box-projected UVs (metres / tile)."""
    V, F = m.vertices, m.faces
    P = V[F]
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    a = np.argmax(np.abs(n), axis=1)
    uv = np.zeros((len(F), 3, 2))
    for ax, (i, j) in ((0, (2, 1)), (1, (0, 2)), (2, (0, 1))):
        s = a == ax
        uv[s] = P[s][:, :, [i, j]]
    out = trimesh.Trimesh(P.reshape(-1, 3), np.arange(len(F) * 3).reshape(-1, 3), process=False)
    return out, uv.reshape(-1, 2) / tile


def cyl_uv(m: trimesh.Trimesh, tile_u=1.0, tile_v=1.0):
    """Cylindrical UVs around the Y axis (bark, foliage columns)."""
    V = m.vertices
    ang = np.arctan2(V[:, 2], V[:, 0])
    r = np.hypot(V[:, 0], V[:, 2]).mean() + 1e-6
    return np.column_stack([(ang + math.pi) * r / tile_u, V[:, 1] / tile_v])


class Group:
    """Accumulates meshes per material; colliders separately."""

    def __init__(self):
        self.parts = {}
        self.cols = []

    def add(self, mesh, material, uv=None, tile=1.0):
        if uv is None:
            mesh, uv = tri_uv(mesh, tile)
        self.parts.setdefault(id(material), [material, [], []])
        self.parts[id(material)][1].append(mesh)
        self.parts[id(material)][2].append(uv)

    def collide(self, mesh):
        self.cols.append(mesh)

    def export(self, visual_path, collider_path, offset):
        sc = trimesh.Scene()
        tris = 0
        for i, (k, (material, ms, uvs)) in enumerate(self.parts.items()):
            m = trimesh.util.concatenate(ms)
            m.vertices -= offset
            m.visual = trimesh.visual.TextureVisuals(uv=np.vstack(uvs), material=material)
            sc.add_geometry(m, node_name=f"{material.name}_{i}", geom_name=f"{material.name}_{i}")
            tris += len(m.faces)
        sc.export(visual_path)
        c = trimesh.util.concatenate(self.cols)
        c.vertices -= offset
        c.export(collider_path)
        return tris, len(c.faces)


def _place(m, x, y, z, yaw=0.0, s=1.0):
    m = m.copy()
    m.apply_scale(s)
    m.apply_transform(trimesh.transformations.rotation_matrix(yaw, [0, 1, 0]))
    m.apply_translation([x, y, z])
    return m


def _box(ex, ey, ez, cx=0, cy=0, cz=0):
    b = trimesh.creation.box([ex, ey, ez])
    b.apply_translation([cx, cy, cz])
    return b


def _cyl(r, h, y0=0, sections=12, r_top=None):
    if r_top is None:
        c = trimesh.creation.cylinder(radius=r, height=h, sections=sections)
    else:
        c = trimesh.creation.cone(radius=1, height=1, sections=sections)
        # frustum: lathe
        prof = np.array([[0, 0], [r, 0], [r_top, h], [0, h]])
        c = trimesh.creation.revolve(prof, sections=sections)
        c.vertices = c.vertices[:, [0, 2, 1]]
        c.faces = c.faces[:, ::-1]
        c.apply_translation([0, y0, 0])
        return c
    c.apply_transform(trimesh.transformations.rotation_matrix(-math.pi / 2, [1, 0, 0]))
    c.apply_translation([0, y0 + h / 2, 0])
    return c


def _lathe(profile, sections=24):
    """profile: [(r, y)...] bottom to top; returns closed Y-axis solid."""
    p = np.array(profile, float)
    m = trimesh.creation.revolve(p, sections=sections)
    m.vertices = m.vertices[:, [0, 2, 1]]
    m.faces = m.faces[:, ::-1]
    return m


def _lumpy(m, amp, seed, freq=1.6):
    rng = np.random.default_rng(seed)
    k = rng.normal(size=(6, 3)) * freq
    ph = rng.random(6) * 6.28
    V = m.vertices
    d = sum(np.sin(V @ k[i] + ph[i]) for i in range(6)) / 6
    n = m.vertex_normals
    m.vertices = V + n * (amp * d)[:, None]
    return m


# ----------------------------------------------------------------------------- plants
def shrub_ball(g, x, y, z, seed, r=0.85):
    s = trimesh.creation.icosphere(3, radius=1.0)
    s.vertices *= [r, r * 0.8, r]
    s.vertices[:, 1] = np.maximum(s.vertices[:, 1], -r * 0.55)
    s = _lumpy(s, r * 0.08, seed, 3.0)
    s.apply_translation([x, y + r * 0.55, z])
    g.add(s, mat("box_foliage", 256), tile=1.2)
    g.collide(_box(r * 1.5, r * 1.3, r * 1.5, x, y + r * 0.65, z))


def hedge(g, a, b, ya, yb, seed, h=1.1, w=0.9):
    a, b = np.array(a, float), np.array(b, float)
    L = np.linalg.norm(b - a)
    yaw = math.atan2(-(b[1] - a[1]), b[0] - a[0])
    n = max(2, int(L / 0.5))
    m = trimesh.creation.box([1, 1, 1])
    m = m.subdivide().subdivide().subdivide()
    m.vertices *= [L, h, w]
    top = m.vertices[:, 1] > h * 0.25
    m.vertices[top, 2] *= 1 - 0.25 * ((m.vertices[top, 1] - h * 0.25) / (h * 0.25)) ** 2
    m.vertices[:, 1] += h / 2
    m = _lumpy(m, 0.05, seed, 4.0)
    # follow the ground slope along the hedge
    t = m.vertices[:, 0] / L + 0.5
    m.vertices[:, 1] += ya + (yb - ya) * t - 0.05
    m.apply_transform(trimesh.transformations.rotation_matrix(yaw, [0, 1, 0]))
    m.apply_translation([(a[0] + b[0]) / 2, 0, (a[1] + b[1]) / 2])
    g.add(m, mat("privet_foliage", 256), tile=1.5)
    c = _box(L, h, w)
    c.apply_translation([0, (ya + yb) / 2 + h / 2, 0])
    c.apply_transform(trimesh.transformations.rotation_matrix(yaw, [0, 1, 0]))
    c.apply_translation([(a[0] + b[0]) / 2, 0, (a[1] + b[1]) / 2])
    g.collide(c)


def juniper_bed(g, a, b, ground, seed):
    a, b = np.array(a, float), np.array(b, float)
    rng = np.random.default_rng(seed)
    L = np.linalg.norm(b - a)
    for k in range(max(2, int(L / 1.6))):
        p = a + (b - a) * (k + 0.5) / max(2, int(L / 1.6)) + rng.normal(0, 0.4, 2)
        r = rng.uniform(1.1, 1.6)
        s = trimesh.creation.icosphere(2, radius=1.0)
        s.vertices *= [r, 0.45, r * 0.9]
        s.vertices[:, 1] = np.maximum(s.vertices[:, 1], -0.1)
        s = _lumpy(s, 0.08, seed + k, 3.0)
        s.apply_translation([p[0], ground(p[0], p[1]), p[1]])
        g.add(s, mat("juniper_foliage", 256), tile=1.2)


def cypress(g, x, y, z, seed, h=14.0, r=1.5):
    """Italian cypress: narrow flame-shaped column built from a few overlapping lumpy lobes."""
    rng = np.random.default_rng(seed)
    h *= rng.uniform(0.85, 1.1)
    fol = mat("cypress_foliage", 256)
    for k, (dx, dz, hs, rs) in enumerate([(0, 0, 1.0, 1.0)] + [(rng.normal(0, 0.35), rng.normal(0, 0.35), rng.uniform(0.55, 0.85), rng.uniform(0.6, 0.8)) for _ in range(3)]):
        hh, rr = h * hs, r * rs
        prof = [(0.0, 1.0)] + [(rr * (1 - t) ** 0.6 * (0.8 + 0.2 * math.sin(t * 2.6 + k)) + 0.04, 1.0 + t * (hh - 1.0))
                               for t in np.linspace(0.03, 0.97, 26)] + [(0.0, hh)]
        m = _lathe(prof, 26)
        m = _lumpy(m, 0.28 * rs, seed + 7 * k, 0.9)
        m = _lumpy(m, 0.1, seed + 7 * k + 3, 3.2)
        m.apply_translation([x + dx, y, z + dz])
        g.add(m, fol, tile=1.6)
    t = _cyl(0.2, 1.5, sections=8)
    t.apply_translation([x, y, z])
    g.add(t, mat("bark_grey", 128), tile=1.0)
    g.collide(_box(0.7, 2.4, 0.7, x, y + 1.2, z))


def weeping_tree(g, x, y, z, seed, crown_r=2.6, h=4.2):
    """Weeping (umbrella-trained) tree: short bent trunk, domed crown, curtain of hanging twigs to ~0.4 m."""
    rng = np.random.default_rng(seed)
    s = rng.uniform(0.9, 1.1)
    crown_r *= s
    h *= s
    trunk = _cyl(0.17, h - 0.9, sections=10, r_top=0.11)
    trunk.vertices[:, 0] += 0.08 * np.sin(trunk.vertices[:, 1] * 1.3)
    trunk.apply_translation([x, y, z])
    g.add(trunk, mat("bark_grey", 128), uv=cyl_uv(trunk.copy().apply_translation([-x, -y, -z]), 0.6, 0.6))
    # dome
    d = trimesh.creation.icosphere(3, radius=1.0)
    d.vertices *= [crown_r * 0.92, 1.25, crown_r * 0.92]
    d.vertices[:, 1] = np.maximum(d.vertices[:, 1], -0.15)
    d = _lumpy(d, 0.32, seed, 1.3)
    d = _lumpy(d, 0.1, seed + 1, 3.5)
    d.apply_translation([x, y + h - 1.15, z])
    g.add(d, mat("weeping_crown", 256), tile=1.4)
    # hanging curtain: two rings of alpha cards
    cm = mat("weeping_strands", 512, alpha=True)
    for ring_r, n, top, bot in ((crown_r * 0.97, 36, h - 1.05, 0.35), (crown_r * 0.75, 26, h - 0.8, 0.7), (crown_r * 0.45, 14, h - 0.6, 1.1)):
        for k in range(n):
            a0 = 2 * math.pi * (k + rng.uniform(-0.15, 0.15)) / n
            w = 2 * math.pi * ring_r / n * rng.uniform(1.3, 1.9)
            c = np.array([math.cos(a0), math.sin(a0)]) * ring_r
            tdir = np.array([-math.sin(a0), math.cos(a0)])
            bott = bot + rng.uniform(-0.2, 0.9)
            flare = rng.uniform(0.15, 0.5)
            P = np.array([[*(c - tdir * w / 2), top], [*(c + tdir * w / 2), top],
                          [*((c + tdir * w / 2) * (1 + flare / ring_r)), bott], [*((c - tdir * w / 2) * (1 + flare / ring_r)), bott]])
            V = np.column_stack([P[:, 0] + x, P[:, 2] + y, P[:, 1] + z])
            q = trimesh.Trimesh(V, [[0, 1, 2], [0, 2, 3]], process=False)
            u0 = rng.uniform(0, 0.5)
            g.add(q, cm, uv=np.array([[u0, 1], [u0 + 0.5, 1], [u0 + 0.5, 0], [u0, 0]]))
    g.collide(_box(0.5, 2.2, 0.5, x, y + 1.1, z))


# ----------------------------------------------------------------------------- furniture
def bin_post(g, x, y, z, yaw):
    m = mat("metal_green", 128)
    post = _cyl(0.04, 1.05, sections=8)
    body = _lathe([(0.0, 0.0), (0.19, 0.0), (0.21, 0.55), (0.2, 0.55), (0.18, 0.05), (0.0, 0.05)], 16)
    body.apply_translation([0, 0.42, 0.24])
    rim = _cyl(0.215, 0.04, y0=0.95, sections=16)
    rim.apply_translation([0, 0, 0.24])
    for p in (post, body, rim):
        g.add(_place(p, x, y, z, yaw), m, tile=0.5)
    g.collide(_place(_box(0.5, 1.05, 0.62, 0, 0.52, 0.14), x, y, z, yaw))


def bench(g, x, y, z, yaw):
    wood, iron = mat("bench_wood", 256), mat("metal_dark", 128)
    L = 1.8
    for k in range(4):
        g.add(_place(_box(L, 0.035, 0.09, 0, 0.44, -0.2 + k * 0.11), x, y, z, yaw), wood, tile=0.6)
    for k in range(3):
        b = _box(L, 0.09, 0.03, 0, 0.58 + k * 0.12, 0.17 + k * 0.025)
        g.add(_place(b, x, y, z, yaw), wood, tile=0.6)
    for sx in (-0.75, 0.75):
        for part in (_box(0.06, 0.44, 0.06, sx, 0.22, -0.2), _box(0.06, 0.44, 0.06, sx, 0.22, 0.17),
                     _box(0.06, 0.05, 0.48, sx, 0.4, -0.02), _box(0.06, 0.48, 0.05, sx, 0.66, 0.2),
                     _box(0.05, 0.05, 0.42, sx, 0.62, -0.1)):
            g.add(_place(part, x, y, z, yaw), iron, tile=0.4)
    g.collide(_place(_box(L, 0.5, 0.5, 0, 0.25, 0.0), x, y, z, yaw))


def bollard_light(g, x, y, z):
    iron = mat("metal_dark", 128)
    g.add(_place(_cyl(0.08, 0.62, sections=10), x, y, z), iron, tile=0.4)
    g.add(_place(_cyl(0.1, 0.1, y0=0.62, sections=10), x, y, z), mat("metal_white", 64), tile=0.4)
    g.add(_place(_cyl(0.11, 0.04, y0=0.72, sections=10), x, y, z), iron, tile=0.4)
    g.collide(_place(_box(0.2, 0.75, 0.2, 0, 0.375, 0), x, y, z))


def lamp_banner(g, x, y, z, yaw):
    iron = mat("metal_dark", 128)
    g.add(_place(_cyl(0.15, 0.7, sections=12, r_top=0.09), x, y, z), iron, tile=0.5)
    g.add(_place(_cyl(0.065, 5.6, y0=0.7, sections=10, r_top=0.05), x, y, z), iron, tile=0.5)
    for side in (-1, 1):
        g.add(_place(_box(0.9, 0.05, 0.05, side * 0.45, 5.9, 0), x, y, z, yaw), iron, tile=0.5)
        g.add(_place(_lathe([(0, 0), (0.12, 0.0), (0.2, 0.32), (0.05, 0.42), (0, 0.42)], 10).apply_translation([side * 0.9, 5.5, 0]),
                     x, y, z, yaw), mat("metal_white", 64), tile=0.4)
    g.add(_place(_box(0.6, 0.03, 0.03, 0.3, 4.1, 0), x, y, z, yaw), iron, tile=0.5)
    flag = trimesh.Trimesh([[0.06, 4.1, 0], [0.62, 4.1, 0], [0.62, 2.9, 0], [0.06, 2.9, 0]], [[0, 1, 2], [0, 2, 3]], process=False)
    g.add(_place(flag, x, y, z, yaw), mat("banner_blue", 256, double=True), uv=np.array([[0, 1], [1, 1], [1, 0], [0, 0]]))
    g.collide(_place(_cyl(0.16, 3.0, sections=8), x, y, z))


def flagpole(g, x, y, z, yaw):
    g.add(_place(_box(0.9, 0.35, 0.9, 0, 0.175, 0), x, y, z), mat("concrete_light", 128), tile=0.8)
    g.add(_place(_cyl(0.085, 11.5, y0=0.35, sections=12, r_top=0.045), x, y, z), mat("metal_white", 64), tile=0.5)
    g.add(_place(trimesh.creation.icosphere(1, 0.09).apply_translation([0, 11.9, 0]), x, y, z), mat("metal_white", 64), tile=0.5)
    W, H = 2.7, 1.8
    P = []
    for i in range(9):
        u = i / 8
        P.append([0.06 + u * W, 11.6, 0.12 * math.sin(u * 5) * u])
        P.append([0.06 + u * W, 11.6 - H, 0.12 * math.sin(u * 5 + 0.6) * u])
    F = []
    for i in range(8):
        a, b, c, d = 2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1
        F += [[a, b, c], [a, c, d]]
    uv = np.array([[i // 2 / 8, 1 - (i % 2)] for i in range(18)])
    flag = trimesh.Trimesh(P, F, process=False)
    g.add(_place(flag, x, y, z, yaw), mat("flag_tr", 512, double=True), uv=uv)
    g.collide(_place(_box(0.9, 1.2, 0.9, 0, 0.6, 0), x, y, z))


BUILDERS = {"bin": bin_post, "bench": bench, "bollard_light": bollard_light, "lamp_banner": lamp_banner, "flagpole": flagpole}


def picnic_table(g, x, y, z, yaw):
    """Wooden table with two attached benches on a steel frame (TMsyf4WBJ9Q 452-455 s)."""
    wood, iron = mat("table_wood", 256), mat("metal_dark", 128)
    L = 2.0
    g.add(_place(_box(L, 0.05, 0.8, 0, 0.75, 0), x, y, z, yaw), wood, tile=0.6)
    for s in (-1, 1):
        g.add(_place(_box(L, 0.045, 0.3, 0, 0.45, s * 0.72), x, y, z, yaw), wood, tile=0.6)
        for e in (-0.8, 0.8):
            g.add(_place(_box(0.05, 0.75, 0.05, e, 0.375, s * 0.2), x, y, z, yaw), iron, tile=0.4)
    for e in (-0.8, 0.8):
        g.add(_place(_box(0.05, 0.05, 1.7, e, 0.42, 0), x, y, z, yaw), iron, tile=0.4)
    g.collide(_place(_box(L, 0.78, 1.75, 0, 0.39, 0), x, y, z, yaw))


def cafe_set(g, x, y, z, yaw, seed):
    """Square café table with three chairs (TMsyf4WBJ9Q 479-482 s): light wood top, dark metal frame."""
    rng = np.random.default_rng(seed)
    wood, iron = mat("table_wood", 256), mat("metal_dark", 128)
    g.add(_place(_box(0.8, 0.035, 0.8, 0, 0.74, 0), x, y, z, yaw), wood, tile=0.6)
    for ex, ez in ((-0.33, -0.33), (0.33, -0.33), (-0.33, 0.33), (0.33, 0.33)):
        g.add(_place(_box(0.035, 0.72, 0.035, ex, 0.36, ez), x, y, z, yaw), iron, tile=0.4)
    for k, a in enumerate((0, math.pi / 2, math.pi)):
        a2 = a + rng.uniform(-0.25, 0.25)
        cx, cz = 0.62 * math.sin(a2), 0.62 * math.cos(a2)
        ch = [_box(0.44, 0.03, 0.42, 0, 0.45, 0), _box(0.44, 0.42, 0.03, 0, 0.68, 0.21)]
        for ex, ez in ((-0.2, -0.19), (0.2, -0.19), (-0.2, 0.19), (0.2, 0.19)):
            ch.append(_box(0.025, 0.45, 0.025, ex, 0.225, ez))
        for p in ch:
            p = _place(p, 0, 0, 0, a2)
            p.apply_translation([cx, 0, cz])
            g.add(_place(p, x, y, z, yaw), iron, tile=0.4)
    g.collide(_place(_box(1.6, 0.8, 1.6, 0, 0.4, 0), x, y, z, yaw))


def dumpster(g, x, y, z, yaw):
    """Wheeled 1100 l refuse container, green (TMsyf4WBJ9Q 476-482 s)."""
    m = mat("dumpster_green", 256)
    body = _box(1.35, 1.0, 1.05, 0, 0.62, 0)
    g.add(_place(body, x, y, z, yaw), m, tile=0.8)
    g.add(_place(_box(1.42, 0.08, 1.12, 0, 1.16, 0.02), x, y, z, yaw), m, tile=0.8)
    for ex in (-0.55, 0.55):
        for ez in (-0.4, 0.4):
            g.add(_place(_cyl(0.08, 0.06, y0=0.0, sections=8).apply_translation([ex, 0.04, ez]), x, y, z, yaw), mat("metal_dark", 64), tile=0.3)
    g.collide(_place(_box(1.42, 1.2, 1.12, 0, 0.6, 0), x, y, z, yaw))


def floodlight(g, x, y, z, yaw):
    """Court floodlight mast with a two-lamp bracket (TMsyf4WBJ9Q 481.7 s)."""
    m = mat("metal_galv", 128)
    g.add(_place(_cyl(0.09, 8.0, sections=10, r_top=0.06), x, y, z), m, tile=0.5)
    g.add(_place(_box(1.0, 0.06, 0.06, 0, 8.0, 0), x, y, z, yaw), m, tile=0.5)
    for s in (-0.4, 0.4):
        g.add(_place(_box(0.4, 0.28, 0.14, s, 7.85, 0.08), x, y, z, yaw), mat("metal_dark", 64), tile=0.5)
    g.collide(_place(_cyl(0.12, 3.0, sections=8), x, y, z))


BUILDERS.update({"picnic_table": picnic_table, "dumpster": dumpster, "floodlight": floodlight})


def globe_lamp(g, x, y, z, yaw):
    """Dark lamp post with a white opal globe (Commons: Anderson Hall, Bogazici University; Quidditch photos)."""
    iron = mat("metal_dark", 128)
    g.add(_place(_cyl(0.11, 0.5, sections=10, r_top=0.07), x, y, z), iron, tile=0.5)
    g.add(_place(_cyl(0.05, 3.0, y0=0.5, sections=8), x, y, z), iron, tile=0.5)
    g.add(_place(_cyl(0.09, 0.08, y0=3.45, sections=10), x, y, z), iron, tile=0.5)
    globe = trimesh.creation.icosphere(2, 0.24)
    globe.apply_translation([0, 3.78, 0])
    g.add(_place(globe, x, y, z), mat("metal_white", 64), tile=0.5)
    g.collide(_place(_cyl(0.12, 2.5, sections=8), x, y, z))


BUILDERS["globe_lamp"] = globe_lamp
