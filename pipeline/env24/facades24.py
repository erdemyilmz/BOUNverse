"""Step 24A: near-band facade material set for Istanbul building families (own procedural work over CC0 scans).

Per family an UPPER tile (4 bays x 4 storeys, 1024 px) and a GROUND tile (4 bays x 1 storey, 1024 x 256), each with
  albedo  (near-white plaster / timber so the per-building COLOR_0 tint sets the paint colour, as in 23A),
  normal  (OpenGL convention, from a relief height map: window reveals 0.18 m, frames, sills, shutters with louvres,
           string courses, timber siding on yalis),
  arm     (R ambient occlusion from the relief, G roughness, B metalness) and
  night   (emissive lit-window mask, as 23A).
The bay / storey layout is the 23A layout (same proportions), so 23A and 24A chunks of one building match; balcony
bays are listed in facades24.json so buildings24 can place real balcony slabs and railings exactly on them.
Base surfaces: Poly Haven white_plaster_rough_02 (plaster), wood_peeling_paint_weathered (yali timber siding),
old_stone_wall (plinths / retaining walls), clay_roof_tiles_02 (terracotta roof, real 2.5 m tile), all CC0.
Proportions are inferred from typical Bosphorus street photographs (not measured).
usage: python -m env24.facades24"""
from __future__ import annotations

import json

import cv2
import numpy as np

from env24.common24 import WORK, LIBSRC
from bosphorus23.facades23 import FAM

OUT = WORK / "buildings/tex"
BAL = {}   # family -> list of (bay, storey) with real balconies (upper tile), storey 0 = top


def load(p, size):
    return cv2.resize(cv2.imread(str(p), cv2.IMREAD_COLOR), size, interpolation=cv2.INTER_AREA)[..., ::-1].astype(np.float32) / 255


def tiled(img, W, H, ppm, tile_m):
    """repeat a square scan of tile_m metres over W x H px at ppm (u) x ppm (v) px per metre"""
    n = max(8, int(round(tile_m * ppm[0]))), max(8, int(round(tile_m * ppm[1])))
    t = cv2.resize(img, n, interpolation=cv2.INTER_AREA)
    reps = (H // n[1] + 2, W // n[0] + 2) + ((1,) if t.ndim == 3 else ())
    return np.tile(t, reps)[:H, :W]


def tile(name, f, ground, seed, plaster, plaster_n, wood, wood_n):
    rng = np.random.default_rng(seed)
    bays, sts = 4, (1 if ground else 4)
    sth = 3.4 if ground else f["st"]
    W = 1024; H = 256 if ground else 1024
    sx, sy = W / (bays * f["bay"]), H / (sts * sth)
    base = tiled(plaster, W, H, (sx, sy), 2.0)
    m0 = base.reshape(-1, 3).mean(0); base = 0.92 + (base - m0) * 0.3                  # near-white, low-contrast plaster grain
    g = base.mean(-1, keepdims=True); base = g + (base - g) * 0.25                     # tinted by COLOR_0
    nbase = tiled(plaster_n, W, H, (sx, sy), 2.0)
    img = base.copy(); hgt = np.zeros((H, W), np.float32); rough = np.full((H, W), 0.9, np.float32); metal = np.zeros((H, W), np.float32)
    emi = np.zeros((H, W, 3), np.float32)
    if f["siding"] and not ground:                                                     # yali: painted timber siding (boards 0.18 m)
        wd = tiled(wood, W, H, (sx, sy), 2.0); wg = wd.mean(-1, keepdims=True); wd = wg + (wd - wg) * 0.15
        img = 0.9 + (wd - wd.reshape(-1, 3).mean(0)) * 0.35
        nbase = tiled(wood_n, W, H, (sx, sy), 2.0)
        bh = max(3, int(0.18 * sy))
        for y in range(0, H, bh):
            hgt[y:y + bh] += np.linspace(0.012, 0.0, bh)[:len(hgt[y:y + bh]), None]; img[y:y + 1] *= 0.8
        rough[:] = 0.75

    def R(a, x0, y0, x1, y1, v):
        a[max(0, int(y0)):max(0, int(y1)), max(0, int(x0)):max(0, int(x1))] = v
    bal = []
    for s in range(sts):
        top = s * sth * sy; bot = (s + 1) * sth * sy
        if not ground:
            R(img, 0, bot - 0.18 * sy, W, bot - 0.06 * sy, np.array([0.82, 0.82, 0.8])); R(hgt, 0, bot - 0.18 * sy, W, bot - 0.06 * sy, 0.06)
        for b in range(bays):
            cx = (b + 0.5) * f["bay"] * sx
            if ground:
                gk = f["ground"]
                if gk == "shops":
                    ww = f["bay"] * 0.82 * sx; y0 = top + 0.35 * sy; y1 = bot - 0.15 * sy
                    R(img, cx - ww / 2, y0, cx + ww / 2, y1, np.array([0.14, 0.16, 0.18])); R(hgt, cx - ww / 2, y0, cx + ww / 2, y1, -0.12)
                    R(rough, cx - ww / 2, y0, cx + ww / 2, y1, 0.12)
                    R(img, cx - 1.5, y0, cx + 1.5, y1, np.array([0.35, 0.35, 0.36])); R(metal, cx - 1.5, y0, cx + 1.5, y1, 0.8)
                    aw = np.array([0.55, 0.18, 0.12]) if rng.random() < 0.5 else np.array([0.20, 0.30, 0.45])
                    R(img, cx - ww / 2 - 3, y0 - 0.3 * sy, cx + ww / 2 + 3, y0, aw); R(hgt, cx - ww / 2 - 3, y0 - 0.3 * sy, cx + ww / 2 + 3, y0, 0.05)
                    if rng.random() < 0.7: R(emi, cx - ww / 2, y0, cx + ww / 2, y1, np.array([1.0, 0.86, 0.62]) * rng.uniform(0.6, 1.0))
                elif gk == "civic":
                    R(img, cx - f["bay"] * 0.4 * sx, top + 0.5 * sy, cx + f["bay"] * 0.4 * sx, bot - 0.2 * sy, np.array([0.18, 0.21, 0.24]))
                    R(hgt, cx - f["bay"] * 0.4 * sx, top + 0.5 * sy, cx + f["bay"] * 0.4 * sx, bot - 0.2 * sy, -0.15); R(rough, cx - f["bay"] * 0.4 * sx, top + 0.5 * sy, cx + f["bay"] * 0.4 * sx, bot - 0.2 * sy, 0.12)
                    if rng.random() < 0.5: R(emi, cx - f["bay"] * 0.4 * sx, top + 0.5 * sy, cx + f["bay"] * 0.4 * sx, bot - 0.2 * sy, np.array([0.9, 0.92, 1.0]) * 0.7)
                else:                                                                      # house / yali: stone base, door on bay 1
                    R(img, 0, bot - 0.6 * sy, W, bot, np.array([0.66, 0.64, 0.6])); R(hgt, 0, bot - 0.6 * sy, W, bot, 0.04)
                    if b == 1:
                        R(img, cx - 0.62 * sx, top + 0.75 * sy, cx + 0.62 * sx, bot - 0.05 * sy, np.array([0.92, 0.92, 0.9])); R(hgt, cx - 0.62 * sx, top + 0.75 * sy, cx + 0.62 * sx, bot - 0.05 * sy, 0.03)
                        R(img, cx - 0.5 * sx, top + 0.85 * sy, cx + 0.5 * sx, bot - 0.05 * sy, np.array([0.30, 0.21, 0.15])); R(hgt, cx - 0.5 * sx, top + 0.85 * sy, cx + 0.5 * sx, bot - 0.05 * sy, -0.12)
                        for k in (0.33, 0.66): R(hgt, cx - 0.42 * sx, top + (0.85 + k * 2.4) * sy, cx + 0.42 * sx, top + (0.9 + k * 2.4) * sy, -0.1)
                    else:
                        ww = f["bay"] * f["ww"] * sx; y0 = top + 0.9 * sy; y1 = y0 + 1.5 * sy
                        win(img, hgt, rough, emi, rng, cx, ww, y0, y1, sx, sy, f["shutters"], 0.4)
                continue
            ww = f["bay"] * f["ww"] * sx; wh = sth * f["wh"] * sy
            y1 = bot - f["sill"] * sth * sy - 0.18 * sy; y0 = y1 - wh
            if f["balcony"] == "all" or (f["balcony"] == "some" and b in (1, 2) and s % 2 == 0):
                bal.append((b, s))
                ww2 = ww * (1.25 if f["balcony"] == "all" else 1.0); y1 = bot - 0.18 * sy; y0d = y1 - 2.35 * sy   # door sill on the slab
                R(img, cx - ww2 / 2 - 3, y0d - 3, cx + ww2 / 2 + 3, y1 + 2, np.array([0.95, 0.95, 0.93])); R(hgt, cx - ww2 / 2 - 3, y0d - 3, cx + ww2 / 2 + 3, y1 + 2, 0.03)
                R(img, cx - ww2 / 2, y0d, cx + ww2 / 2, y1, np.array([0.12, 0.14, 0.17]) * rng.uniform(0.9, 1.3)); R(hgt, cx - ww2 / 2, y0d, cx + ww2 / 2, y1, -0.16)
                R(rough, cx - ww2 / 2, y0d, cx + ww2 / 2, y1, 0.1)
                R(img, cx - 1.5, y0d, cx + 1.5, y1, np.array([0.85, 0.85, 0.83])); R(hgt, cx - 1.5, y0d, cx + 1.5, y1, -0.1)
                if rng.random() < 0.35: R(emi, cx - ww2 / 2, y0d, cx + ww2 / 2, y1, np.array([1.0, 0.85, 0.6]) * rng.uniform(0.5, 1))
                continue
            win(img, hgt, rough, emi, rng, cx, ww, y0, y1, sx, sy, f["shutters"], 0.30 if name != "civic" else 0.5)
            if name == "apartment_modern" and rng.random() < 0.3:                          # AC unit (relief)
                R(img, cx + ww / 2 + 8, y1 - 0.6 * sy, cx + ww / 2 + 8 + 0.8 * sx, y1 - 0.05 * sy, np.array([0.86, 0.86, 0.85])); R(hgt, cx + ww / 2 + 8, y1 - 0.6 * sy, cx + ww / 2 + 8 + 0.8 * sx, y1 - 0.05 * sy, 0.2)
    if not ground:
        gr = np.linspace(0.9, 1.0, max(1, int(0.5 * sy))); img[:len(gr)] *= gr[:, None, None]
    # vertical rain streaks (weathering), stronger under sills
    st = cv2.GaussianBlur(np.random.default_rng(seed + 7).normal(0, 1, (H // 8, W)).astype(np.float32), (0, 0), sigmaX=0.6, sigmaY=6)
    img *= (1 - 0.035 * np.clip(cv2.resize(st, (W, H)), 0, 2))[..., None]
    # relief -> normal (+ the scan's micro normal), cavity AO
    px_m = 0.5 * (sx + sy)
    hz = cv2.GaussianBlur(hgt, (0, 0), 0.8) * px_m
    gx = cv2.Sobel(hz, cv2.CV_32F, 1, 0, ksize=3) / 8; gy = cv2.Sobel(hz, cv2.CV_32F, 0, 1, ksize=3) / 8
    nm = np.dstack([-gx, gy, np.ones_like(gx)])                                   # image y down -> GL green up
    nb = nbase * 2 - 1
    nm[..., :2] += nb[..., :2] * 0.6
    nm /= np.linalg.norm(nm, axis=-1, keepdims=True)
    ao = np.clip(1 - np.clip(cv2.GaussianBlur(hgt, (0, 0), 0.12 * px_m) - hgt, 0, 1) * 4.5, 0.35, 1)
    img *= (0.55 + 0.45 * ao)[..., None]
    return dict(albedo=np.clip(img, 0, 1), normal=nm * 0.5 + 0.5, arm=np.dstack([ao, rough, metal]), night=emi, balconies=bal)


def win(img, hgt, rough, emi, rng, cx, ww, y0, y1, sx, sy, shutters, p_lit):
    def R(a, x0, y0_, x1, y1_, v):
        a[max(0, int(y0_)):max(0, int(y1_)), max(0, int(x0)):max(0, int(x1))] = v
    fr = 0.09 * sx
    R(img, cx - ww / 2 - fr, y0 - fr, cx + ww / 2 + fr, y1 + fr, np.array([0.97, 0.97, 0.95])); R(hgt, cx - ww / 2 - fr, y0 - fr, cx + ww / 2 + fr, y1 + fr, 0.03)
    glass = np.array([0.24, 0.28, 0.33]) * rng.uniform(0.8, 1.2)
    R(img, cx - ww / 2, y0, cx + ww / 2, y1, glass); R(hgt, cx - ww / 2, y0, cx + ww / 2, y1, -0.18); R(rough, cx - ww / 2, y0, cx + ww / 2, y1, 0.08)
    yy = np.arange(max(0, int(y0)), max(0, int(y1)))
    if len(yy):                                                                   # sky reflection gradient in the glass
        img[yy, max(0, int(cx - ww / 2)):int(cx + ww / 2)] *= np.linspace(1.35, 0.85, len(yy))[:, None, None]
    R(img, cx - 2, y0, cx + 2, y1, np.array([0.92, 0.92, 0.9])); R(hgt, cx - 2, y0, cx + 2, y1, -0.12)                       # mullion
    R(img, cx - ww / 2, y0 + (y1 - y0) * 0.32 - 2, cx + ww / 2, y0 + (y1 - y0) * 0.32 + 2, np.array([0.92, 0.92, 0.9])); R(hgt, cx - ww / 2, y0 + (y1 - y0) * 0.32 - 2, cx + ww / 2, y0 + (y1 - y0) * 0.32 + 2, -0.12)
    if rng.random() < 0.3:
        R(img, cx - ww / 2, y0, cx + ww / 2, y0 + (y1 - y0) * rng.uniform(0.2, 0.6), np.array([0.66, 0.62, 0.55]))
    if shutters:
        sc = np.array([0.42, 0.47, 0.40]) if rng.random() < 0.6 else np.array([0.40, 0.31, 0.25])
        open_ = rng.random() < 0.75
        for side in (-1, 1):
            xa = cx + side * (ww / 2 + fr) if open_ else cx + side * 0.0
            xb = xa + side * ww * 0.5
            x0_, x1_ = sorted((xa, xb))
            R(img, x0_, y0, x1_, y1, sc); R(hgt, x0_, y0, x1_, y1, 0.05); R(rough, x0_, y0, x1_, y1, 0.7)
            step = max(3, int(0.06 * sy))
            for yl in range(int(y0), int(y1), step):
                R(hgt, x0_ + 2, yl, x1_ - 2, yl + 1, 0.03); R(img, x0_ + 2, yl, x1_ - 2, yl + 1, sc * 0.75)
    R(img, cx - ww / 2 - fr * 1.6, y1 + fr, cx + ww / 2 + fr * 1.6, y1 + fr + 0.07 * sy, np.array([0.84, 0.83, 0.8])); R(hgt, cx - ww / 2 - fr * 1.6, y1 + fr, cx + ww / 2 + fr * 1.6, y1 + fr + 0.07 * sy, 0.07)
    if rng.random() < p_lit:
        emi[max(0, int(y0)):int(y1), max(0, int(cx - ww / 2)):int(cx + ww / 2)] = np.array([1.0, 0.84, 0.58]) * rng.uniform(0.45, 1.0)


def save(a, p, q=88):
    cv2.imwrite(str(p), (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, q])


def scan_set(name, src_dir, stem, tile_m, out_px=512, tint=None, sat=1.0):
    d = LIBSRC / src_dir
    a = load(d / f"{stem}_diff_2k.jpg", (out_px, out_px))
    if tint is not None: a *= np.array(tint, np.float32)
    g = a.mean(-1, keepdims=True); a = g + (a - g) * sat
    save(a, OUT / f"{name}_albedo.jpg"); save(load(d / f"{stem}_nor_gl_2k.jpg", (out_px, out_px)), OUT / f"{name}_normal.jpg", 92)
    save(load(d / f"{stem}_arm_2k.jpg", (out_px, out_px)), OUT / f"{name}_arm.jpg", 90)
    return {"albedo": f"{name}_albedo.jpg", "normal": f"{name}_normal.jpg", "arm": f"{name}_arm.jpg", "tile_m": tile_m,
            "source": f"Poly Haven {stem} (CC0)"}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pl = load(LIBSRC / "tex_white_plaster_rough_02/diff_2k.jpg", (1024, 1024)); pln = load(LIBSRC / "tex_white_plaster_rough_02/nor_gl_2k.jpg", (1024, 1024))
    wd = load(LIBSRC / "ph_wood_peeling_paint_weathered/wood_peeling_paint_weathered_diff_2k.jpg", (1024, 1024))
    wdn = load(LIBSRC / "ph_wood_peeling_paint_weathered/wood_peeling_paint_weathered_nor_gl_2k.jpg", (1024, 1024))
    meta = {"families": {}, "surfaces": {}}
    for i, (n, f) in enumerate(FAM.items()):
        ent = {"bay_m": f["bay"], "storey_m": f["st"], "ground_storey_m": 3.4, "tile_m": [4 * f["bay"], 4 * f["st"]], "ground_tile_m": [4 * f["bay"], 3.4]}
        for band, gnd, seed in (("upper", False, 10 + i), ("ground", True, 30 + i)):
            T = tile(n, f, gnd, seed, pl, pln, wd, wdn)
            for k in ("albedo", "normal", "arm"):           # memory budget: albedo full res, normal / arm half, night quarter
                a = T[k] if k == "albedo" else cv2.resize(T[k], (T[k].shape[1] // 2, T[k].shape[0] // 2), interpolation=cv2.INTER_AREA)
                save(a, OUT / f"{n}_{band}_{k}.jpg", 90 if k != "albedo" else 88)
            save(cv2.resize(T["night"], (T["night"].shape[1] // 4, T["night"].shape[0] // 4), interpolation=cv2.INTER_AREA), OUT / f"{n}_{band}_night.jpg", 80)
            ent[band] = {k: f"{n}_{band}_{k}.jpg" for k in ("albedo", "normal", "arm", "night")}
            if not gnd: ent["balcony_bays"] = T["balconies"]
        meta["families"][n] = ent
    meta["surfaces"]["roof_tile"] = scan_set("roof_tile", "ph_clay_roof_tiles_02", "clay_roof_tiles_02", 2.5, tint=(1.0, 0.92, 0.88), sat=0.9)
    meta["surfaces"]["stone"] = scan_set("stone", "ph_old_stone_wall", "old_stone_wall", 3.0, sat=0.6)
    meta["note"] = "albedo near-white: multiply by the per-building COLOR_0 (linear) for paint colour; roof_tile and stone are true colour"
    json.dump(meta, open(OUT / "facades24.json", "w"), indent=1)
    print("facade sets", len(meta["families"]))


if __name__ == "__main__":
    main()
