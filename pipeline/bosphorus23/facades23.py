"""Step 23A: procedural facade / roof textures for the distant Istanbul building families (own work, CC0).

Each family has an UPPER tile (4 bays x 4 storeys, repeats in u and v) and a GROUND tile (4 bays x 1 storey), plus
night emissive tiles (lit windows).  Walls are near-white so the per-building vertex colour sets the plaster / paint
colour (multiply); windows, shutters, balconies and weathering streaks are baked in.  Roof tiles: terracotta
(Marseille / alaturka tile rows) and flat roof (concrete, bitumen patches).
Proportions (inferred from typical Bosphorus street photographs, not measured): storey 3.1 m (ground 3.4 m);
bays: yali 2.6 m, traditional 3.0 m, apartment_old 3.4 m, apartment_modern 3.6 m, civic 4.0 m.
usage: python -m bosphorus23.facades23"""
from __future__ import annotations

import io

import numpy as np
from PIL import Image, ImageFilter

from common import DATA_DIR

OUT = DATA_DIR / "bosphorus/v23/buildings/tex"
FAM = {  # bay m, storey m, window w/h fraction, kind
    "yali": dict(bay=2.6, st=3.1, ww=0.42, wh=0.62, sill=0.22, shutters=True, siding=True, balcony=False, ground="yali"),
    "traditional": dict(bay=3.0, st=3.1, ww=0.38, wh=0.52, sill=0.26, shutters=True, siding=False, balcony=False, ground="house"),
    "apartment_old": dict(bay=3.4, st=3.1, ww=0.40, wh=0.50, sill=0.28, shutters=False, siding=False, balcony="some", ground="shops"),
    "apartment_modern": dict(bay=3.6, st=3.1, ww=0.55, wh=0.55, sill=0.22, shutters=False, siding=False, balcony="all", ground="shops"),
    "civic": dict(bay=4.0, st=3.6, ww=0.80, wh=0.45, sill=0.30, shutters=False, siding=False, balcony=False, ground="civic"),
}
PX = 32  # pixels per metre


def noise(h, w, rng, scale=6, amp=0.04):
    n = rng.normal(0, 1, (h // scale + 2, w // scale + 2)).astype(np.float32)
    n = np.array(Image.fromarray(n).resize((w, h), Image.BICUBIC))
    return n * amp + rng.normal(0, amp * 0.35, (h, w)).astype(np.float32)


def tile(name, f, ground=False, seed=0):
    rng = np.random.default_rng(seed)
    bays, sts = 4, (1 if ground else 4)
    sth = 3.4 if ground else f["st"]
    W, H = int(bays * f["bay"] * PX), int(sts * sth * PX)
    W = 512 if not ground else 512; H = 512 if not ground else 128     # power-of-two tiles (aspect stretched, UVs account for it)
    sx, sy = W / (bays * f["bay"]), H / (sts * sth)                      # px per metre in u / v
    img = np.ones((H, W, 3), np.float32) * 0.93
    img += noise(H, W, rng, 10, 0.025)[..., None]
    emi = np.zeros((H, W, 3), np.float32)
    if f["siding"] and not ground:                                       # horizontal timber siding (yali)
        for y in range(0, H, max(2, int(0.18 * sy))): img[y:y + 1] *= 0.86
    def rect(a, x0, y0, x1, y1, col):
        a[max(0, int(y0)):max(0, int(y1)), max(0, int(x0)):max(0, int(x1))] = col
    for s in range(sts):
        top = s * sth * sy; bot = (s + 1) * sth * sy                       # image y grows downwards: storey s from the top
        if not ground:
            rect(img, 0, bot - 0.18 * sy, W, bot - 0.06 * sy, np.array([0.80, 0.80, 0.79]))   # string course / slab edge
        for b in range(bays):
            cx = (b + 0.5) * f["bay"] * sx
            if ground:
                g = f["ground"]
                if g == "shops":
                    ww = f["bay"] * 0.82 * sx; y0 = top + 0.35 * sy; y1 = bot - 0.15 * sy
                    rect(img, cx - ww / 2, y0, cx + ww / 2, y1, np.array([0.16, 0.18, 0.20]))
                    rect(img, cx - ww / 2 - 2, y0 - 0.25 * sy, cx + ww / 2 + 2, y0, np.array([0.55, 0.18, 0.12]) if rng.random() < 0.5 else np.array([0.20, 0.30, 0.45]))  # awning / sign band
                    if rng.random() < 0.7: rect(emi, cx - ww / 2, y0, cx + ww / 2, y1, np.array([1.0, 0.86, 0.62]) * rng.uniform(0.6, 1.0))
                elif g == "civic":
                    rect(img, cx - f["bay"] * 0.4 * sx, top + 0.5 * sy, cx + f["bay"] * 0.4 * sx, bot - 0.2 * sy, np.array([0.20, 0.23, 0.26]))
                    if rng.random() < 0.5: rect(emi, cx - f["bay"] * 0.4 * sx, top + 0.5 * sy, cx + f["bay"] * 0.4 * sx, bot - 0.2 * sy, np.array([0.9, 0.92, 1.0]) * 0.7)
                else:  # house / yali ground floor: door on bay 1, windows elsewhere, stone base
                    rect(img, 0, bot - 0.6 * sy, W, bot, np.array([0.70, 0.68, 0.64]))
                    if b == 1:
                        rect(img, cx - 0.55 * sx, top + 0.8 * sy, cx + 0.55 * sx, bot - 0.05 * sy, np.array([0.30, 0.22, 0.16]))
                    else:
                        ww = f["bay"] * f["ww"] * sx; y0 = top + 0.9 * sy; y1 = y0 + 1.5 * sy
                        rect(img, cx - ww / 2 - 2, y0 - 2, cx + ww / 2 + 2, y1 + 2, np.array([0.97, 0.97, 0.95]))
                        rect(img, cx - ww / 2, y0, cx + ww / 2, y1, np.array([0.13, 0.15, 0.17]))
                        if rng.random() < 0.4: rect(emi, cx - ww / 2, y0, cx + ww / 2, y1, np.array([1.0, 0.82, 0.55]) * rng.uniform(0.5, 1))
                continue
            ww = f["bay"] * f["ww"] * sx; wh = sth * f["wh"] * sy
            y1 = bot - f["sill"] * sth * sy - 0.18 * sy; y0 = y1 - wh
            if f["balcony"] == "all" or (f["balcony"] == "some" and b in (1, 2) and s % 2 == 0):
                bw = (f["bay"] * 0.95 if f["balcony"] == "all" else f["bay"] * 0.75) * sx
                rect(img, cx - bw / 2, y1 - 0.05 * sy, cx + bw / 2, y1 + 0.16 * sy, np.array([0.86, 0.86, 0.85]))        # slab
                rect(img, cx - bw / 2, y1 - 0.95 * sy, cx + bw / 2, y1 - 0.05 * sy, np.array([0.55, 0.56, 0.57]) * 0.9)  # railing shadow band
                y0 = y1 - (sth - 0.5) * sy                                                                                  # balcony door height
                ww2 = ww * (1.25 if f["balcony"] == "all" else 1.0)
                rect(img, cx - ww2 / 2, y0, cx + ww2 / 2, y1 - 0.95 * sy, np.array([0.12, 0.14, 0.17]))
                if rng.random() < 0.35: rect(emi, cx - ww2 / 2, y0, cx + ww2 / 2, y1 - 0.95 * sy, np.array([1.0, 0.85, 0.6]) * rng.uniform(0.5, 1))
                continue
            rect(img, cx - ww / 2 - 3, y0 - 3, cx + ww / 2 + 3, y1 + 4, np.array([0.98, 0.98, 0.96]))       # frame / surround
            glass = np.array([0.30, 0.34, 0.39]) * rng.uniform(0.8, 1.15)
            rect(img, cx - ww / 2, y0, cx + ww / 2, y1, glass)
            rect(img, cx - 1, y0, cx + 1, y1, np.array([0.9, 0.9, 0.88]))                                    # mullion
            if rng.random() < 0.25:                                                                          # curtains / blinds
                rect(img, cx - ww / 2, y0, cx + ww / 2, y0 + (y1 - y0) * rng.uniform(0.2, 0.6), np.array([0.62, 0.58, 0.52]))
            if f["shutters"]:
                sc = np.array([0.48, 0.50, 0.46]) if rng.random() < 0.6 else np.array([0.40, 0.33, 0.28])
                rect(img, cx - ww / 2 - 3 - ww * 0.5, y0, cx - ww / 2 - 3, y1, sc)
                rect(img, cx + ww / 2 + 3, y0, cx + ww / 2 + 3 + ww * 0.5, y1, sc)
            rect(img, cx - ww / 2 - 5, y1 + 4, cx + ww / 2 + 5, y1 + 8, np.array([0.80, 0.79, 0.76]))       # sill
            # weathering: faint streak below the sill
            st_h = int(rng.uniform(0.3, 1.0) * sy)
            img[int(y1 + 8):int(y1 + 8 + st_h), int(cx - ww / 3):int(cx + ww / 3)] *= np.linspace(0.93, 1.0, max(1, min(st_h, H - int(y1 + 8))))[:, None, None] if int(y1 + 8) < H else 1
            if rng.random() < (0.30 if name != "civic" else 0.5):
                emi[int(y0):int(y1), int(cx - ww / 2):int(cx + ww / 2)] = np.array([1.0, 0.84, 0.58]) * rng.uniform(0.45, 1.0)
            if name == "apartment_modern" and rng.random() < 0.3:                                           # AC unit
                rect(img, cx + ww / 2 + 6, y1 - 0.6 * sy, cx + ww / 2 + 6 + 0.8 * sx, y1 - 0.05 * sy, np.array([0.85, 0.85, 0.85]))
    # roof-line grime and base darkening
    g = np.linspace(0.92, 1.0, max(1, int(0.4 * sy)))
    if not ground: img[:len(g)] *= g[:, None, None]
    img = np.clip(img, 0, 1)
    return img, emi * (emi > 0)


def roof_tiles(seed=1):
    rng = np.random.default_rng(seed); H = W = 256
    img = np.ones((H, W, 3), np.float32) * np.array([0.93, 0.93, 0.93])
    row = 8                                                   # px per tile row (~0.35 m at 0.044 m/px with 4 m UV tiles)
    for y in range(0, H, row):
        off = (y // row % 2) * 6
        for x in range(-12, W, 12):
            v = rng.uniform(0.75, 1.05)
            img[y:y + row, max(0, x + off):x + off + 11] *= v
        img[y + row - 2:y + row] *= 0.62                       # shadow under each course
    img *= (1 + noise(H, W, rng, 12, 0.06))[..., None]
    for _ in range(14):                                       # lichen / dirt patches
        cx, cy, r = rng.integers(0, W), rng.integers(0, H), rng.integers(8, 30)
        yy, xx = np.ogrid[:H, :W]; m = ((xx - cx) ** 2 + (yy - cy) ** 2) < r * r
        img[m] *= np.array([0.86, 0.86, 0.8])
    return np.clip(img, 0, 1)


def roof_flat(seed=2):
    rng = np.random.default_rng(seed); H = W = 256
    img = np.ones((H, W, 3), np.float32) * 0.9 * (1 + noise(H, W, rng, 16, 0.08))[..., None]
    for _ in range(10):
        x0, y0 = rng.integers(0, W - 40), rng.integers(0, H - 40); w, h = rng.integers(20, 90), rng.integers(20, 90)
        img[y0:y0 + h, x0:x0 + w] *= rng.uniform(0.6, 0.85)    # bitumen / repair patches
    return np.clip(img, 0, 1)


def save(a, name, q=88):
    im = Image.fromarray((np.clip(a, 0, 1) ** (1 / 1.0) * 255 + 0.5).astype(np.uint8))
    im = im.filter(ImageFilter.GaussianBlur(0.4))
    im.save(OUT / name, quality=q)
    return OUT / name


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    out = {}
    for i, (n, f) in enumerate(FAM.items()):
        up, upe = tile(n, f, False, 10 + i); gr, gre = tile(n, f, True, 30 + i)
        out[n] = {"upper": save(up, f"{n}_upper.jpg").name, "upper_night": save(upe, f"{n}_upper_night.jpg", 80).name,
                  "ground": save(gr, f"{n}_ground.jpg").name, "ground_night": save(gre, f"{n}_ground_night.jpg", 80).name,
                  "tile_m": [4 * f["bay"], 4 * f["st"]], "ground_tile_m": [4 * f["bay"], 3.4]}
    out["roof_tile"] = {"albedo": save(roof_tiles(), "roof_tile.jpg").name, "tile_m": [4.0, 4.0]}
    out["roof_flat"] = {"albedo": save(roof_flat(), "roof_flat.jpg").name, "tile_m": [8.0, 8.0]}
    print(out)
    return out


if __name__ == "__main__":
    main()
