"""Procedural PBR textures for Güney Meydan props and plants (generated here, no third-party images).
Each texture set is albedo (sRGB), normal (OpenGL), ORM (R occlusion, G roughness, B metal)."""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage

from common import DATA_DIR

TEX = DATA_DIR / "guney_meydan/textures"


def _noise(n, scale, seed, octaves=4):
    rng = np.random.default_rng(seed)
    out = np.zeros((n, n))
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        s = max(2, int(n / scale * 2 ** o))
        g = rng.random((s + 1, s + 1))
        g[-1, :], g[:, -1] = g[0, :], g[:, 0]          # tileable
        up = ndimage.zoom(g, (n + 1) / (s + 1), order=3)[:n, :n]
        out += amp * up
        tot += amp
        amp *= 0.5
    out /= tot
    return (out - out.min()) / (np.ptp(out) + 1e-9)


def _normal_from_height(h, strength):
    gy, gx = np.gradient(h)
    nx, ny, nz = -gx * strength, gy * strength, np.ones_like(h)
    L = np.sqrt(nx * nx + ny * ny + nz * nz)
    return Image.fromarray((np.stack([nx / L, ny / L, nz / L], -1) * 127.5 + 127.5).astype(np.uint8))


def _save(name, alb, height, strength, rough, metal=0.0, ao=None, alpha=None):
    d = TEX / name
    d.mkdir(parents=True, exist_ok=True)
    a = np.clip(alb, 0, 255).astype(np.uint8)
    if alpha is not None:
        Image.fromarray(np.dstack([a, (alpha * 255).astype(np.uint8)]), "RGBA").save(d / "albedo.png")
    else:
        Image.fromarray(a).save(d / "albedo.png")
    _normal_from_height(height, strength).save(d / "normal.png")
    n = alb.shape[0]
    occ = np.ones((n, n)) if ao is None else ao
    r = rough if np.ndim(rough) else np.full((n, n), rough)
    Image.fromarray((np.stack([occ, r, np.full((n, n), metal)], -1) * 255).astype(np.uint8)).save(d / "orm.png")
    return d


def foliage_dense(name, rgb, seed, n=512, leaf=7.0):
    """Clipped evergreen surface (box, privet, cypress, juniper): small leaves with shadowed gaps."""
    h = _noise(n, 40, seed, 5)
    rng = np.random.default_rng(seed + 1)
    spots = ndimage.gaussian_filter(rng.random((n, n)), 1.2)
    spots = (spots - spots.min()) / np.ptp(spots)
    hh = 0.6 * h + 0.4 * spots
    shade = 0.45 + 0.75 * hh
    hue = _noise(n, 120, seed + 2, 3)[..., None]
    base = np.array(rgb, float)
    alb = base * shade[..., None] * (0.85 + 0.3 * hue)
    alb[..., 0] += 12 * (spots - 0.5)
    ao = 0.55 + 0.45 * hh
    return _save(name, alb, hh, leaf, 0.8 + 0.15 * (1 - hh), ao=ao)


def weeping_strands(name, rgb, seed, n=512):
    """Alpha card of hanging twigs with small leaves (weeping tree curtain)."""
    rng = np.random.default_rng(seed)
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for k in range(150):
        x = rng.uniform(0, n)
        sway = rng.uniform(-14, 14)
        L = rng.uniform(0.55, 1.0) * n
        pts = [(x + sway * math.sin(t / L * 2.2) + rng.normal(0, 0.6), t) for t in np.linspace(0, L, 40)]
        c = tuple(int(v * rng.uniform(0.6, 1.1)) for v in rgb)
        d.line(pts, fill=c + (255,), width=1)
        for (px, py) in pts[2::3]:
            r = rng.uniform(1.8, 4.0)
            cc = tuple(int(np.clip(v * rng.uniform(0.7, 1.25), 0, 255)) for v in rgb)
            ox = rng.normal(0, 3)
            d.ellipse([px + ox - r * 0.6, py - r, px + ox + r * 0.6, py + r], fill=cc + (255,))
    a = np.asarray(im).astype(float)
    alb = a[..., :3]
    alpha = (a[..., 3] > 127).astype(float)
    h = ndimage.gaussian_filter(alpha, 1.5)
    return _save(name, alb, h, 4.0, 0.85, alpha=alpha)


def bark(name, rgb, seed, n=512):
    h = _noise(n, 30, seed, 4)
    stripes = _noise(n, 8, seed + 3, 3)
    stretch = ndimage.zoom(stripes[:, :64], (1, n / 64), order=1)[:n, :n]
    hh = 0.5 * h + 0.5 * stretch
    alb = np.array(rgb, float) * (0.6 + 0.6 * hh)[..., None]
    return _save(name, alb, hh, 6.0, 0.9, ao=0.6 + 0.4 * hh)


def wood_slats(name, rgb, seed, n=512):
    rng = np.random.default_rng(seed)
    y = np.linspace(0, 1, n)[:, None] * np.ones((1, n))
    grain = np.sin((y * 40 + _noise(n, 60, seed, 3) * 6) * math.pi) * 0.5 + 0.5
    h = 0.7 * grain + 0.3 * _noise(n, 20, seed + 1, 3)
    alb = np.array(rgb, float) * (0.75 + 0.35 * h)[..., None] * (0.92 + 0.08 * rng.random((n, n, 1)))
    return _save(name, alb, h, 2.0, 0.7)


def painted_metal(name, rgb, seed, n=256, rough=0.45, wear=0.15):
    h = _noise(n, 30, seed, 3)
    alb = np.array(rgb, float) * (0.92 + 0.12 * h)[..., None]
    w = _noise(n, 15, seed + 5, 4) > 1 - wear
    alb[w] = alb[w] * 0.75 + 15
    return _save(name, alb, h * 0.2, 1.0, rough + 0.25 * w, metal=0.35)


def concrete(name, rgb, seed, n=512):
    h = _noise(n, 25, seed, 5)
    alb = np.array(rgb, float) * (0.82 + 0.3 * h)[..., None]
    return _save(name, alb, h, 3.0, 0.9)


def flag_turkey(name, n=512):
    """Turkish national flag (proportions from the Turkish Flag Law, simplified)."""
    W, H = n, int(n / 1.5)
    im = Image.new("RGB", (W, H), (227, 10, 23))
    d = ImageDraw.Draw(im)
    G = H
    cx = 0.5 * G
    d.ellipse([cx - 0.25 * G, H / 2 - 0.25 * G, cx + 0.25 * G, H / 2 + 0.25 * G], fill=(255, 255, 255))
    c2 = cx + 0.0625 * G
    d.ellipse([c2 - 0.2 * G, H / 2 - 0.2 * G, c2 + 0.2 * G, H / 2 + 0.2 * G], fill=(227, 10, 23))
    sx, r = cx + 0.333 * G + 0.0625 * G * 0, 0.125 * G
    sx = c2 + 0.2 * G + 0.04 * G + r
    pts = [(sx + r * math.cos(math.radians(180 + 72 * k)) * (1 if k % 1 == 0 else 1), H / 2 + r * math.sin(math.radians(180 + 72 * k))) for k in range(5)]
    star = [pts[i] for i in (0, 2, 4, 1, 3)]
    d.polygon(star, fill=(255, 255, 255))
    alb = np.asarray(im.resize((n, n))).astype(float)
    return _save(name, alb, np.zeros((n, n)), 0.0, 0.8)


def banner(name, n=512):
    """Plain university-blue lamp banner with a white band (no logo)."""
    im = Image.new("RGB", (n, n), (0, 70, 140))
    d = ImageDraw.Draw(im)
    d.rectangle([0, int(n * 0.78), n, int(n * 0.84)], fill=(255, 255, 255))
    alb = np.asarray(im).astype(float)
    return _save(name, alb, np.zeros((n, n)), 0.0, 0.85)


def build_all():
    foliage_dense("box_foliage", (62, 96, 42), 11)
    foliage_dense("privet_foliage", (96, 120, 40), 12)
    foliage_dense("cypress_foliage", (38, 62, 36), 13, leaf=9.0)
    foliage_dense("juniper_foliage", (58, 86, 64), 14)
    weeping_strands("weeping_strands", (80, 118, 44), 15)
    foliage_dense("weeping_crown", (70, 106, 40), 16)
    bark("bark_grey", (96, 86, 74), 17)
    wood_slats("bench_wood", (138, 92, 56), 18)
    painted_metal("metal_green", (30, 92, 58), 19)
    painted_metal("metal_dark", (42, 44, 46), 20, rough=0.5)
    painted_metal("metal_white", (226, 226, 222), 21, rough=0.35, wear=0.05)
    concrete("concrete_light", (176, 172, 164), 22)
    flag_turkey("flag_tr")
    banner("banner_blue")


if __name__ == "__main__":
    build_all()
    build_extra()


def setts(name, rgb, seed, n=512, cells=10):
    """Granite setts (about 10 cm cubes, 1 m per texture tile), offset rows, dark joints."""
    rng = np.random.default_rng(seed)
    c = n // cells
    h = np.zeros((n, n))
    alb = np.zeros((n, n, 3))
    for r in range(cells):
        off = (c // 2) * (r % 2)
        for k in range(cells + 1):
            x0 = k * c - off
            tone = rng.uniform(0.75, 1.15)
            tint = rng.normal(0, 6, 3)
            ys, xs = slice(r * c + 2, (r + 1) * c - 2), np.arange(x0 + 2, x0 + c - 2) % n
            bump = 0.6 + 0.4 * rng.random()
            h[ys, xs] = bump
            alb[ys, xs] = np.array(rgb) * tone + tint
    h = ndimage.gaussian_filter(h, 1.5) + 0.15 * _noise(n, 30, seed, 3)
    joint = h < 0.3
    alb[joint] = np.array(rgb) * 0.45
    alb *= (0.9 + 0.2 * _noise(n, 40, seed + 1, 3))[..., None]
    return _save(name, alb, h, 5.0, 0.75 + 0.2 * joint, ao=0.6 + 0.4 * np.clip(h, 0, 1))


def ashlar(name, rgb, seed, n=512, rows=4, cols=3):
    """Dressed stone blocks for step risers and wall faces (1 m tile)."""
    rng = np.random.default_rng(seed)
    h = np.zeros((n, n))
    alb = np.zeros((n, n, 3))
    rh = n // rows
    for r in range(rows):
        cw = n // cols
        off = rng.integers(0, cw)
        for k in range(cols + 1):
            xs = np.arange(k * cw - off + 3, (k + 1) * cw - off - 3) % n
            ys = slice(r * rh + 3, (r + 1) * rh - 3)
            tone = rng.uniform(0.8, 1.12)
            h[ys, xs] = 0.8
            alb[ys, xs] = np.array(rgb) * tone + rng.normal(0, 5, 3)
    tex = _noise(n, 12, seed + 2, 5)
    h = ndimage.gaussian_filter(h, 2) + 0.25 * tex
    alb[h < 0.35] = np.array(rgb) * 0.5
    alb *= (0.85 + 0.3 * tex)[..., None]
    return _save(name, alb, h, 4.0, 0.85, ao=0.65 + 0.35 * np.clip(h, 0, 1))


def turf(name, seed, n=512):
    rng = np.random.default_rng(seed)
    h = _noise(n, 10, seed, 5)
    blades = ndimage.gaussian_filter(rng.random((n, n)), 0.7)
    blades = (blades - blades.min()) / np.ptp(blades)
    hh = 0.5 * h + 0.5 * blades
    alb = np.array([78, 112, 44], float) * (0.7 + 0.5 * hh)[..., None]
    alb[..., 0] += 20 * _noise(n, 80, seed + 1, 2) - 6
    return _save(name, alb, hh, 3.0, 0.92)


def build_extra():
    setts("setts_granite", (150, 146, 140), 31)
    ashlar("stone_steps", (168, 162, 150), 32)
    turf("turf", 33)
    painted_metal("metal_galv", (150, 154, 152), 34, rough=0.5, wear=0.1)
    wood_slats("table_wood", (160, 122, 80), 35)
    painted_metal("dumpster_green", (36, 98, 52), 36, rough=0.6, wear=0.25)
