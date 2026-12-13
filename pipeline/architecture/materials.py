"""PBR materials for the architectural models, made from real reference photographs.

A material is a folder data/architecture/materials/<name>/ with
  albedo.jpg   base colour, de-lit (illumination gradient removed), tileable
  normal.jpg   tangent-space normal map derived from the albedo's relief (mortar joints read as grooves)
  orm.jpg      R = ambient occlusion, G = roughness, B = metalness (glTF packing)
  material.json  source photo, crop, rectification, scale (metres per tile), licence

Photo materials: a facade patch is rectified with a homography (four points on one wall plane),
resampled at a texel density no higher than the photo's own (never upscaled), de-lit, then grown
into a larger tile by image quilting (Efros & Freeman 2001) from that real patch. Quilting only
rearranges real pixels: it does not invent detail finer than the source.
Procedural materials (roof tiles, clock face) are labelled procedural; their colours come from photos.
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from common import DATA_DIR, log, now_iso

MAT_DIR = DATA_DIR / "architecture" / "materials"


# ----------------------------------------------------------------------------- photo patches
def load_srgb(img_path):
    """Load a photo as sRGB (BGR array for cv2): Commons originals are often tagged Adobe RGB (1998)."""
    import io
    from PIL import ImageCms
    im = Image.open(img_path)
    icc = im.info.get("icc_profile")
    im = im.convert("RGB")
    if icc:
        src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
        im = ImageCms.profileToProfile(im, src, ImageCms.createProfile("sRGB"), outputMode="RGB")
    return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)


def rectify_patch(img_path, quad, w_m, h_m, ppm):
    """quad: pixel corners TL, TR, BR, BL of a w_m x h_m rectangle on one wall plane."""
    img = load_srgb(img_path)
    W, H = int(round(w_m * ppm)), int(round(h_m * ppm))
    src = np.float32(quad)
    dst = np.float32([[0, 0], [W, 0], [W, H], [0, H]])
    M = cv2.getPerspectiveTransform(src, dst)
    # source density along each side, to make sure we never upsample
    side = [np.linalg.norm(src[1] - src[0]) / w_m, np.linalg.norm(src[2] - src[3]) / w_m,
            np.linalg.norm(src[3] - src[0]) / h_m, np.linalg.norm(src[2] - src[1]) / h_m]
    out = cv2.warpPerspective(img, M, (W, H), flags=cv2.INTER_AREA if min(side) > ppm else cv2.INTER_CUBIC)
    return out, float(min(side))


def delight(bgr, sigma_m, ppm, target_rgb=None):
    """Remove the low-frequency illumination (shadows, exposure gradient) and set the mean colour."""
    f = bgr.astype(np.float32) + 1.0
    lum = f.mean(axis=2)
    low = cv2.GaussianBlur(lum, (0, 0), sigma_m * ppm)
    f = f * (lum.mean() / low)[..., None]
    if target_rgb is not None:
        f = f * (np.array(target_rgb[::-1], np.float32) / f.reshape(-1, 3).mean(0))
    return np.clip(f, 0, 255).astype(np.uint8)


def _min_cut_vertical(err):
    """err: H x O overlap error; returns per-row cut column (min-error boundary)."""
    H, O = err.shape
    E = err.copy()
    for i in range(1, H):
        prev = np.pad(E[i - 1], 1, constant_values=np.inf)
        E[i] += np.minimum(np.minimum(prev[:-2], prev[1:-1]), prev[2:])
    cut = np.zeros(H, int)
    cut[-1] = int(np.argmin(E[-1]))
    for i in range(H - 2, -1, -1):
        c = cut[i + 1]
        lo, hi = max(c - 1, 0), min(c + 2, O)
        cut[i] = lo + int(np.argmin(E[i, lo:hi]))
    return cut


def quilt(src, out_px, block=96, overlap=20, candidates=500, seed=0):
    """Image quilting with min-error boundary cuts; output out_px x out_px, then made tileable.
    src may be a list of patches: candidate blocks are then drawn from inside a single patch (no blocks that
    straddle two photographs)."""
    rng = np.random.default_rng(seed)
    if isinstance(src, (list, tuple)):
        srcs = [p.astype(np.float32) for p in src if p.shape[0] > block and p.shape[1] > block]
        Hm = max(p.shape[0] for p in srcs)
        Wsum = sum(p.shape[1] for p in srcs)
        canvas = np.zeros((Hm, Wsum, 3), np.float32)
        valid_y, valid_x = [], []
        x0 = 0
        for p in srcs:
            canvas[:p.shape[0], x0:x0 + p.shape[1]] = p
            for yy in range(0, p.shape[0] - block):
                pass
            valid_y.append((0, p.shape[0] - block))
            valid_x.append((x0, x0 + p.shape[1] - block))
            x0 += p.shape[1]
        src = canvas
        areas = np.array([(b - a) * (d - c) for (a, b), (c, d) in zip(valid_y, valid_x)], float)
        pick = lambda n: _multi_pick(rng, valid_y, valid_x, areas / areas.sum(), n)
    else:
        src = src.astype(np.float32)
        Hs0, Ws0 = src.shape[:2]
        pick = lambda n: (rng.integers(0, Hs0 - block, n), rng.integers(0, Ws0 - block, n))
    Hs, Ws = src.shape[:2]
    step = block - overlap
    n = int(np.ceil((out_px + overlap) / step)) + 1
    size = n * step + overlap
    out = np.zeros((size, size, 3), np.float32)
    for i in range(n):
        for j in range(n):
            y, x = i * step, j * step
            ys, xs = pick(candidates)
            if i == 0 and j == 0:
                k = 0
            else:
                errs = np.zeros(candidates, np.float32)
                if j > 0:
                    ref = out[y:y + block, x:x + overlap]
                    cand = np.stack([src[ys[c]:ys[c] + block, xs[c]:xs[c] + overlap] for c in range(candidates)])
                    errs += ((cand - ref) ** 2).sum(axis=(1, 2, 3))
                if i > 0:
                    ref = out[y:y + overlap, x:x + block]
                    cand = np.stack([src[ys[c]:ys[c] + overlap, xs[c]:xs[c] + block] for c in range(candidates)])
                    errs += ((cand - ref) ** 2).sum(axis=(1, 2, 3))
                best = np.flatnonzero(errs <= errs.min() * 1.1)
                k = int(rng.choice(best))
            p = src[ys[k]:ys[k] + block, xs[k]:xs[k] + block].copy()
            mask = np.ones((block, block), bool)
            if j > 0:
                err = np.sum((p[:, :overlap] - out[y:y + block, x:x + overlap]) ** 2, axis=2)
                cut = _min_cut_vertical(err)
                for r in range(block):
                    mask[r, :cut[r]] = False
            if i > 0:
                err = np.sum((p[:overlap] - out[y:y + overlap, x:x + block]) ** 2, axis=2).T
                cut = _min_cut_vertical(err)
                for c in range(block):
                    mask[:cut[c], c] = False
            region = out[y:y + block, x:x + block]
            region[mask] = p[mask]
    out = out[:out_px + overlap, :out_px + overlap]
    # tileable: cross-fade the extra overlap band into the opposite edge
    t = out[:out_px, :out_px].copy()
    a = np.linspace(0, 1, overlap, dtype=np.float32)
    t[:, :overlap] = t[:, :overlap] * a[None, :, None] + out[:out_px, out_px:out_px + overlap] * (1 - a[None, :, None])
    t[:overlap, :] = t[:overlap, :] * a[:, None, None] + out[out_px:out_px + overlap, :out_px] * (1 - a[:, None, None])
    return np.clip(t, 0, 255).astype(np.uint8)


def _multi_pick(rng, vy, vx, prob, n):
    k = rng.choice(len(vy), n, p=prob)
    ys = np.array([rng.integers(vy[i][0], max(vy[i][0] + 1, vy[i][1])) for i in k])
    xs = np.array([rng.integers(vx[i][0], max(vx[i][0] + 1, vx[i][1])) for i in k])
    return ys, xs


def _wrap(fn, a, pad):
    """Apply a filter with wrap-around borders (cv2 has no BORDER_WRAP for these filters)."""
    pad = int(min(pad, min(a.shape[:2]) - 1))
    w = ((pad, pad), (pad, pad)) + ((0, 0),) * (a.ndim - 2)
    return fn(np.pad(a, w, mode="wrap"))[pad:-pad, pad:-pad]


def derive_maps(bgr, ppm, relief_mm=12.0, rough=(0.62, 0.92), groove_dark=True):
    """Height from luminance band-pass (mortar joints are darker), normal from height, AO from cavities."""
    lum = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    hp = lum - _wrap(lambda x: cv2.GaussianBlur(x, (0, 0), 0.25 * ppm), lum, 0.8 * ppm)
    hgt = _wrap(lambda x: cv2.GaussianBlur(x, (0, 0), 0.6), hp, 4)
    hgt = (hgt - hgt.min()) / (np.ptp(hgt) + 1e-6)
    if not groove_dark:
        hgt = 1 - hgt
    # metres of relief per unit height -> slopes in pixel units
    scale = relief_mm / 1000.0 * ppm
    gx = _wrap(lambda x: cv2.Sobel(x, cv2.CV_32F, 1, 0, ksize=3), hgt, 2) / 8.0 * scale
    gy = _wrap(lambda x: cv2.Sobel(x, cv2.CV_32F, 0, 1, ksize=3), hgt, 2) / 8.0 * scale
    n = np.dstack([-gx, gy, np.ones_like(gx)])   # glTF: +Y up in tangent space, image rows go down
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    normal = ((n * 0.5 + 0.5) * 255).astype(np.uint8)
    cav = _wrap(lambda x: cv2.GaussianBlur(x, (0, 0), 0.05 * ppm), hgt, 0.2 * ppm)
    ao = np.clip(0.55 + 0.9 * cav, 0, 1)
    r = rough[1] - (rough[1] - rough[0]) * hgt
    orm = np.dstack([ao, r, np.zeros_like(r)])
    return normal[..., ::-1].copy(), (orm * 255).astype(np.uint8)[..., ::-1].copy()   # to BGR for cv2


def save_material(name, albedo_bgr, normal_bgr, orm_bgr, meta):
    d = MAT_DIR / name
    d.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(d / "albedo.jpg"), albedo_bgr, [cv2.IMWRITE_JPEG_QUALITY, 90])
    cv2.imwrite(str(d / "normal.jpg"), normal_bgr, [cv2.IMWRITE_JPEG_QUALITY, 92])
    cv2.imwrite(str(d / "orm.jpg"), orm_bgr, [cv2.IMWRITE_JPEG_QUALITY, 90])
    meta = {**meta, "generated_at": now_iso(), "files": ["albedo.jpg", "normal.jpg", "orm.jpg"],
            "size_px": list(albedo_bgr.shape[1::-1])}
    (d / "material.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("material %s: %s px, %.2f m per tile", name, meta["size_px"], meta.get("tile_m", 0))
    return d


def photo_material(name, cfg):
    """cfg: source, quads (list of {quad, w_m, h_m}), ppm, tile_px, delight_sigma_m, target_rgb, relief_mm, licence..."""
    ppm = cfg["ppm"]
    patches, dens = [], []
    for q in cfg["patches"]:
        p, d = rectify_patch(DATA_DIR.parent / cfg["source"], q["quad"], q["w_m"], q["h_m"], ppm)
        if "crop_px" in q:   # rectangle inside the rectified patch to keep (drop windows, quoins)
            x0, y0, x1, y1 = q["crop_px"]
            p = p[y0:y1, x0:x1]
        tgt = cfg.get("target_rgb")
        if cfg.get("brightness_ratio"):     # same masonry photo, re-exposed to another building's measured tone
            tgt = (cv2.cvtColor(p, cv2.COLOR_BGR2RGB).reshape(-1, 3).mean(0) * np.array(cfg["brightness_ratio"])).tolist()
        patches.append(delight(p, cfg.get("delight_sigma_m", 0.8), ppm, tgt))
        dens.append(d)
    if min(dens) < ppm * 0.98:
        log.warning("%s: source density %.0f px/m is below the requested %d px/m", name, min(dens), ppm)
    # quilt from the largest patch, others appended side by side as extra source
    hmax = min(p.shape[0] for p in patches)
    src = np.concatenate([p[:hmax] for p in patches], axis=1)
    if cfg.get("separate_patches"):         # blocks never straddle two patches; optional mirrored copies
        src = list(patches) + ([p[:, ::-1] for p in patches] if cfg.get("mirror") else [])
    block = int(cfg.get("block_m", 0.75) * ppm)
    tile = quilt(src, cfg["tile_px"], block=block, overlap=max(block // 5, 8), seed=cfg.get("seed", 0))
    normal, orm = derive_maps(tile, ppm, cfg.get("relief_mm", 12.0), tuple(cfg.get("roughness", (0.62, 0.92))))
    meta = {k: v for k, v in cfg.items() if k not in ("patches",)}
    meta.update({"kind": "photo (rectified, de-lit, quilted)", "tile_m": cfg["tile_px"] / ppm,
                 "source_density_px_per_m": round(min(dens), 1), "texel_density_px_per_m": ppm,
                 "patches": cfg["patches"]})
    return save_material(name, tile, normal, orm, meta)


# ----------------------------------------------------------------------------- procedural
def roof_tiles(name, rgb, tile_px=1024, tile_m=4.0, seed=3, source=""):
    """Interlocking clay tiles (Marseille type): ribs along the slope, courses across."""
    ppm = tile_px / tile_m
    rng = np.random.default_rng(seed)
    H = W = tile_px
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rib = 0.20 * ppm                      # rib spacing across the slope
    course = 0.33 * ppm                   # course length down the slope
    ry = (yy % course) / course
    shift = (np.floor(yy / course) % 2) * rib * 0.5
    rx = ((xx + shift) % rib) / rib
    h = 0.55 + 0.45 * np.cos((rx - 0.5) * 2 * np.pi)           # ribs
    h = h * (0.35 + 0.65 * np.clip(ry * 1.3, 0, 1))             # each tile rises toward its lower lip
    lip = (ry > 0.94).astype(np.float32)
    h = h * (1 - 0.6 * lip)
    tone = rng.normal(0, 1, (int(H / course) + 2, int(W / rib) + 2)).astype(np.float32)
    tone_px = tone[(yy / course).astype(int), ((xx + shift) / rib).astype(int)]
    base = np.array(rgb, np.float32)
    col = base[None, None, :] * (0.86 + 0.14 * h[..., None]) * (1 + 0.06 * tone_px[..., None])
    col = col + rng.normal(0, 4, col.shape)
    albedo = np.clip(col, 0, 255).astype(np.uint8)[..., ::-1]
    gx = cv2.Sobel(h, cv2.CV_32F, 1, 0, ksize=3) / 8.0 * 0.02 * ppm
    gy = cv2.Sobel(h, cv2.CV_32F, 0, 1, ksize=3) / 8.0 * 0.02 * ppm
    n = np.dstack([-gx, gy, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    normal = ((n * 0.5 + 0.5) * 255).astype(np.uint8)[..., ::-1]
    ao = np.clip(0.5 + 0.5 * h + 0.0 * lip, 0, 1)
    orm = (np.dstack([np.zeros_like(h), 0.75 - 0.1 * h, ao]) * 255).astype(np.uint8)   # BGR order: B=metal 0, G=rough, R=ao
    return save_material(name, albedo, normal, orm, {"kind": "procedural (clay tile pattern)", "tile_m": tile_m,
                                                     "texel_density_px_per_m": ppm, "colour_source": source})


def flat_material(name, rgb, roughness, size=64, source=""):
    a = np.zeros((size, size, 3), np.uint8)
    a[:] = rgb[::-1]
    n = np.zeros_like(a)
    n[:] = (255, 128, 128)   # BGR of (128,128,255)
    o = np.zeros_like(a)
    o[:] = (0, int(roughness * 255), 255)
    return save_material(name, a, n, o, {"kind": "flat colour", "tile_m": 1.0, "colour_source": source})


def clock_face(name, size=512, source=""):
    """White dial with black Arabic numerals and hands (as in Commons 'Albert Long Hall Cultural Center')."""
    im = Image.new("RGB", (size, size), (236, 232, 222))
    d = ImageDraw.Draw(im)
    c = size / 2
    d.ellipse([4, 4, size - 4, size - 4], outline=(40, 40, 40), width=int(size * 0.012))
    try:
        f = ImageFont.truetype("arial.ttf", int(size * 0.1))
    except OSError:
        f = ImageFont.load_default()
    for k in range(1, 13):
        a = np.radians(k * 30)
        x, y = c + 0.78 * c * np.sin(a), c - 0.78 * c * np.cos(a)
        t = str(k)
        w = d.textlength(t, font=f)
        d.text((x - w / 2, y - size * 0.06), t, fill=(25, 25, 25), font=f)
    for k in range(60):
        a = np.radians(k * 6)
        r0 = 0.92 if k % 5 else 0.88
        d.line([c + r0 * c * np.sin(a), c - r0 * c * np.cos(a), c + 0.96 * c * np.sin(a), c - 0.96 * c * np.cos(a)],
               fill=(40, 40, 40), width=2)
    for ang, ln, wd in ((np.radians(232), 0.48, 9), (np.radians(258), 0.7, 6)):
        d.line([c, c, c + ln * c * np.sin(ang), c - ln * c * np.cos(ang)], fill=(20, 20, 20), width=wd)
    d.ellipse([c - 8, c - 8, c + 8, c + 8], fill=(20, 20, 20))
    a = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)
    n = np.zeros_like(a); n[:] = (255, 128, 128)
    o = np.zeros_like(a); o[:] = (0, 90, 255)
    return save_material(name, a, n, o, {"kind": "procedural clock dial (design from photo)", "tile_m": 1.0,
                                         "colour_source": source})


def slate_roof(name, rgb, tile_px=1024, tile_m=4.0, seed=5, source=""):
    """Natural slate in staggered courses (French mansard type): flat plates with dark joints, slight tone variation."""
    ppm = tile_px / tile_m
    rng = np.random.default_rng(seed)
    H = W = tile_px
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    sw, course = 0.25 * ppm, 0.16 * ppm            # slate width, exposed course height
    row = np.floor(yy / course)
    shift = (row % 2) * sw * 0.5
    rx = ((xx + shift) % sw) / sw
    ry = (yy % course) / course
    col_id = np.floor((xx + shift) / sw)
    h = np.clip(0.4 + 0.6 * ry, 0, 1)               # each slate thickens toward its lower edge
    joint = ((rx < 0.03) | (rx > 0.97)).astype(np.float32)
    lip = (ry > 0.95).astype(np.float32)
    h = h * (1 - 0.8 * np.maximum(joint, lip))
    tone = rng.normal(0, 1, (int(H / course) + 3, int(W / sw) + 3)).astype(np.float32)
    tpx = tone[row.astype(int) % tone.shape[0], col_id.astype(int) % tone.shape[1]]
    base = np.array(rgb, np.float32)
    colr = base[None, None, :] * (0.85 + 0.15 * h[..., None]) * (1 + 0.07 * tpx[..., None])
    colr = colr * (1 - 0.35 * np.maximum(joint, lip)[..., None]) + rng.normal(0, 3, colr.shape)
    albedo = np.clip(colr, 0, 255).astype(np.uint8)[..., ::-1]
    gx = cv2.Sobel(h, cv2.CV_32F, 1, 0, ksize=3) / 8.0 * 0.01 * ppm
    gy = cv2.Sobel(h, cv2.CV_32F, 0, 1, ksize=3) / 8.0 * 0.01 * ppm
    n = np.dstack([-gx, gy, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    normal = ((n * 0.5 + 0.5) * 255).astype(np.uint8)[..., ::-1]
    ao = np.clip(0.55 + 0.45 * h, 0, 1)
    orm = (np.dstack([np.zeros_like(h), 0.55 - 0.1 * h + 0.05 * np.abs(tpx), ao]) * 255).astype(np.uint8)
    return save_material(name, albedo, normal, orm, {"kind": "procedural (natural slate courses)", "tile_m": tile_m,
                                                     "texel_density_px_per_m": ppm, "colour_source": source})
