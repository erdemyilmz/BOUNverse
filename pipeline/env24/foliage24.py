"""Step 24A: foliage card atlas (alpha-tested twig and clump cards) and bark textures for the v24 trees.

Every card is composited here from CC0 scans: individual leaves from ambientCG LeafSet016 (oak), LeafSet024
(round broadleaf), LeafSet022 (elongate broadleaf / laurel), LeafSet019 (scale-leaf sprays, used for cypress),
and the Poly Haven pine_tree_01 twig sheet (needle tufts).  No photograph of the campus or Istanbul is used.

Atlas 2048 x 2048, 4 x 4 slots of 512 px (u right, v down in the image; glTF UV = image space):
  row 0  oak_twig        broad_twig      long_twig      laurel_twig
  row 1  cypress_spray   pine_tuft_side  pine_tuft_top  pine_pad
  row 2  oak_clump       broad_clump     pine_clump     cypress_clump
  row 3  shrub_clump     forb_tuft       dry_tuft       bramble_clump
Clumps (row 2/3) are many twigs composited into one dense blob: the mid / far LODs use them as big cards.
Outputs (WORK/foliage): foliage_albedo.png (sRGB, straight alpha, alpha-bled for mips), foliage_normal.png
(tangent-space, a domed per-card normal so cards shade as rounded masses), slots.json, bark_*.jpg.
usage: python -m env24.foliage24"""
from __future__ import annotations

import json
import math

import cv2
import numpy as np

from env24.common24 import CARDS, LIBSRC, WORK

OUT = WORK / "foliage"
S = 512
SLOTS = [["oak_twig", "broad_twig", "long_twig", "laurel_twig"],
         ["cypress_spray", "pine_tuft_side", "pine_tuft_top", "pine_pad"],
         ["oak_clump", "broad_clump", "pine_clump", "cypress_clump"],
         ["shrub_clump", "forb_tuft", "dry_tuft", "bramble_clump"]]


def rgba(path_color, path_alpha=None, scale=1.0):
    c = cv2.imread(str(path_color), cv2.IMREAD_UNCHANGED)
    if c.shape[2] == 4 and path_alpha is None:
        a = c[..., 3]; c = c[..., :3]
    else:
        c = c[..., :3]; a = cv2.imread(str(path_alpha), cv2.IMREAD_GRAYSCALE)
    im = np.dstack([c[..., ::-1], a]).astype(np.float32) / 255.0
    if scale != 1.0:
        im = cv2.resize(im, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return im


def sprites(sheet, min_area=400):
    """split a leaf sheet into individual leaves (connected alpha components), petiole at the bottom"""
    a = (sheet[..., 3] > 0.35).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(a, 8)
    out = []
    for k in range(1, n):
        x, y, w, h, ar = st[k]
        if ar < min_area: continue
        sp = sheet[y:y + h, x:x + w].copy(); sp[..., 3] *= (lab[y:y + h, x:x + w] == k)
        out.append(sp)
    return out


def over(dst, src, x, y):
    """alpha-composite src (h,w,4 straight alpha) onto dst at top-left (x, y), clipped"""
    h, w = src.shape[:2]; H, W = dst.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x0 >= x1 or y0 >= y1: return
    s = src[y0 - y:y1 - y, x0 - x:x1 - x]; d = dst[y0:y1, x0:x1]
    sa = s[..., 3:4]; da = d[..., 3:4]; oa = sa + da * (1 - sa)
    d[..., :3] = np.where(oa > 1e-6, (s[..., :3] * sa + d[..., :3] * da * (1 - sa)) / np.maximum(oa, 1e-6), d[..., :3])
    d[..., 3:4] = oa


def place(dst, sp, base, angle_deg, size_px, tint, rng):
    """paste a leaf sprite with its petiole (bottom centre) at `base`, rotated (0 = pointing up), scaled to size_px long"""
    h, w = sp.shape[:2]; s = size_px / max(h, w)
    sp = cv2.resize(sp, (max(2, int(w * s)), max(2, int(h * s))), interpolation=cv2.INTER_AREA)
    h, w = sp.shape[:2]
    D = int(math.hypot(w, h) * 2) + 4
    can = np.zeros((D, D, 4), np.float32)
    cx, cy = D // 2, D // 2
    can[cy - h:cy, cx - w // 2:cx - w // 2 + w] = sp           # petiole at the canvas centre
    M = cv2.getRotationMatrix2D((cx, cy), -angle_deg, 1.0)
    can = cv2.warpAffine(can, M, (D, D), flags=cv2.INTER_LINEAR, borderValue=0)
    can[..., :3] *= np.asarray(tint, np.float32) * rng.uniform(0.86, 1.1)
    over(dst, can, int(base[0] - cx), int(base[1] - cy))


def stem(dst, pts, width, col=(0.24, 0.18, 0.12)):
    m = np.zeros(dst.shape[:2], np.float32)
    cv2.polylines(m, [np.round(np.asarray(pts) * 4).astype(np.int32)], False, 1.0, max(1, int(width * 4)), cv2.LINE_AA, shift=2)
    src = np.dstack([np.broadcast_to(np.asarray(col, np.float32), dst.shape[:2] + (3,)), m])
    over(dst, src, 0, 0)


def curve(p0, ang, length, bend, n=24):
    pts = [np.array(p0, float)]; a = math.radians(ang)
    for i in range(n):
        a += math.radians(bend) / n
        pts.append(pts[-1] + length / n * np.array([math.sin(a), -math.cos(a)]))
    return np.array(pts)


def twig(leaves, rng, tint, leaf_px=(70, 110), nodes=11, spread=(35, 70), side_twigs=2, size=S):
    """one leafy twig: curved stem from the bottom, alternate leaves, a couple of side shoots"""
    img = np.zeros((size, size, 4), np.float32)
    main = curve((size * 0.5 + rng.uniform(-30, 30), size * 0.97), rng.uniform(-12, 12), size * 0.86, rng.uniform(-30, 30))
    branches = [main]
    for _ in range(side_twigs):
        k = int(rng.uniform(0.25, 0.6) * len(main)); sgn = rng.choice([-1, 1])
        branches.append(curve(main[k], sgn * rng.uniform(30, 55), size * rng.uniform(0.32, 0.48), sgn * rng.uniform(5, 25), 16))
    for b in branches:
        stem(img, b, 3.0 if b is main else 2.0)
    for bi, b in enumerate(branches):
        n = nodes if bi == 0 else max(4, nodes // 2)
        for i in range(n):
            t = 0.12 + 0.88 * (i + rng.uniform(-0.2, 0.2)) / n
            k = min(int(t * (len(b) - 1)), len(b) - 2)
            d = b[k + 1] - b[k]; a0 = math.degrees(math.atan2(d[0], -d[1]))
            side = 1 if (i % 2) else -1
            ang = a0 + side * rng.uniform(*spread)
            shade = 0.72 + 0.28 * t                      # older (inner) leaves darker
            place(img, leaves[rng.integers(len(leaves))], b[k], ang, rng.uniform(*leaf_px) * (0.75 + 0.35 * t), np.asarray(tint) * shade, rng)
        # terminal leaf
        d = b[-1] - b[-2]; place(img, leaves[rng.integers(len(leaves))], b[-1], math.degrees(math.atan2(d[0], -d[1])), leaf_px[1], tint, rng)
    return img


def spray(sprigs, rng, tint, n=26, size=S):
    """cypress: dense overlapping scale-leaf sprays fanning upward (flame-like)"""
    img = np.zeros((size, size, 4), np.float32)
    for i in range(n):
        base = (size * 0.5 + np.clip(rng.normal(0, size * 0.07), -60, 60), size * rng.uniform(0.6, 0.98))
        place(img, sprigs[rng.integers(len(sprigs))], base, rng.normal(0, 18), rng.uniform(0.4, 0.62) * size, np.asarray(tint) * rng.uniform(0.7, 1.05), rng)
    return img


def clump(parts, rng, n, size=S, scale=(0.34, 0.52), dome=True, tint_jit=0.12):
    """many twig cards scaled down and composited into a roughly round dense mass (mid/far LOD card)"""
    img = np.zeros((size, size, 4), np.float32)
    order = sorted(range(n), key=lambda _: rng.random())
    for i in order:
        r = math.sqrt(rng.random()) * 0.24 * size; th = rng.uniform(0, 2 * math.pi)
        cx, cy = size * 0.5 + r * math.cos(th), size * 0.53 + r * math.sin(th) * 0.8
        p = parts[rng.integers(len(parts))]
        s = rng.uniform(*scale) * size
        q = cv2.resize(p, (int(s), int(s)), interpolation=cv2.INTER_AREA)
        ang = math.degrees(math.atan2(cx - size * 0.5, -(cy - size * 0.75))) + rng.normal(0, 25)
        M = cv2.getRotationMatrix2D((s / 2, s / 2), -ang, 1.0)
        q = cv2.warpAffine(q, M, (int(s), int(s)), borderValue=0)
        lit = 1.0 - 0.18 * (cy / size) if dome else 1.0     # self-shading: lower part of the mass darker
        q[..., :3] *= lit * rng.uniform(1 - tint_jit, 1 + tint_jit)
        over(img, q, int(cx - s / 2), int(cy - s / 2))
    return img


def bleed(img, it=24):
    """dilate colour into transparent texels so mipmaps do not pick up black fringes"""
    c = img[..., :3].copy(); a = img[..., 3] > 0.02
    k = np.ones((3, 3), np.uint8)
    for _ in range(it):
        m = a.astype(np.uint8); d = cv2.dilate(m, k) > 0
        ring = d & ~a
        if not ring.any(): break
        blur = cv2.blur(c * a[..., None], (3, 3)); w = cv2.blur(a.astype(np.float32), (3, 3))[..., None]
        c[ring] = (blur / np.maximum(w, 1e-6))[ring]; a = d
    c[~a] = c[a].mean(0)
    return np.dstack([c, img[..., 3]])


def dome_normal(alpha):
    """tangent-space normal of a soft dome over the card's own silhouette (rounded-mass shading)"""
    d = cv2.distanceTransform((alpha > 0.3).astype(np.uint8), cv2.DIST_L2, 5).astype(np.float32)
    d = cv2.GaussianBlur(d, (0, 0), 6)
    gy, gx = np.gradient(d)
    n = np.dstack([-gx * 0.35, gy * 0.35, np.ones_like(d)])        # glTF: +X right, +Y up (v increases downward)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(2401)
    L = lambda k: LIBSRC / f"acg_LeafSet{k}" / f"LeafSet{k}_2K-PNG_Color.png"
    A = lambda k: LIBSRC / f"acg_LeafSet{k}" / f"LeafSet{k}_2K-PNG_Opacity.png"
    oak = sprites(rgba(L("016"), A("016")))
    rnd = sprites(rgba(L("024"), A("024")))
    lng = sprites(rgba(L("022"), A("022")))
    cyp = sprites(rgba(L("019"), A("019")))
    print("sprites", len(oak), len(rnd), len(lng), len(cyp))
    # summer foliage of Bosphorus groves reads deep green in the 2015 photos: scans are pale spring leaves -> tint
    T_OAK, T_RND, T_LNG, T_LAU, T_CYP = (0.52, 0.64, 0.42), (0.55, 0.67, 0.44), (0.52, 0.63, 0.43), (0.46, 0.58, 0.41), (0.50, 0.64, 0.48)
    slot = {}
    slot["oak_twig"] = twig(oak, rng, T_OAK, (80, 120), 9, (30, 75))
    slot["broad_twig"] = twig(rnd, rng, T_RND, (70, 105), 11)
    slot["long_twig"] = twig(lng, rng, T_LNG, (90, 140), 9, (25, 55))
    slot["laurel_twig"] = twig(lng, rng, T_LAU, (70, 100), 12, (20, 45), side_twigs=3)
    slot["cypress_spray"] = spray(cyp, rng, T_CYP)
    pine = {k: rgba(CARDS / f"{k}.png") for k in ("pine_tuft_side", "pine_tuft_top", "pine_pad", "conifer_card")}
    for k in ("pine_tuft_side", "pine_tuft_top", "pine_pad"):
        im = cv2.resize(pine[k], (S, S), interpolation=cv2.INTER_AREA); im[..., :3] *= np.array([0.86, 0.92, 0.84], np.float32)
        slot[k] = im
    slot["oak_clump"] = clump([slot["oak_twig"], slot["broad_twig"]], rng, 46)
    slot["broad_clump"] = clump([slot["broad_twig"], slot["long_twig"]], rng, 46)
    slot["pine_clump"] = clump([slot["pine_tuft_side"], slot["pine_tuft_top"]], rng, 34, scale=(0.4, 0.58))
    slot["cypress_clump"] = clump([slot["cypress_spray"]], rng, 30, scale=(0.36, 0.52))
    slot["shrub_clump"] = clump([slot["laurel_twig"], slot["long_twig"]], rng, 40, scale=(0.35, 0.55))
    # ground-layer tufts from the ambientCG grass/foliage strips
    def tuft(sheet_id, tint, n, h=(0.45, 0.85)):
        sh = sprites(rgba(LIBSRC / f"acg_{sheet_id}" / f"{sheet_id.split('_')[0]}_2K-PNG_Color.png",
                          LIBSRC / f"acg_{sheet_id}" / f"{sheet_id.split('_')[0]}_2K-PNG_Opacity.png"), 200)
        img = np.zeros((S, S, 4), np.float32)
        for i in range(n):
            place(img, sh[rng.integers(len(sh))], (S * 0.5 + rng.normal(0, S * 0.13), S * 0.99), rng.normal(0, 22), rng.uniform(*h) * S, tint, rng)
        return img
    slot["forb_tuft"] = tuft("Foliage003", (0.70, 0.80, 0.55), 30)
    slot["dry_tuft"] = tuft("Foliage001", (1.05, 0.92, 0.62), 40)
    slot["bramble_clump"] = clump([slot["broad_twig"], slot["laurel_twig"]], rng, 26, scale=(0.3, 0.5), tint_jit=0.2)
    atlas = np.zeros((4 * S, 4 * S, 4), np.float32); nrm = np.zeros((4 * S, 4 * S, 3), np.float32)
    info = {}
    for r, row in enumerate(SLOTS):
        for c, name in enumerate(row):
            im = bleed(slot[name]); atlas[r * S:(r + 1) * S, c * S:(c + 1) * S] = im
            nrm[r * S:(r + 1) * S, c * S:(c + 1) * S] = dome_normal(im[..., 3])
            a = slot[name][..., 3] > 0.5
            ys, xs = np.nonzero(a)
            info[name] = {"uv_rect": [c / 4, r / 4, (c + 1) / 4, (r + 1) / 4],   # u0 v0 u1 v1, glTF UV (v down)
                          "coverage": round(float(a.mean()), 3),
                          "content_px": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if len(xs) else None}
    a8 = np.clip(atlas * 255 + 0.5, 0, 255).astype(np.uint8)
    cv2.imwrite(str(OUT / "foliage_albedo.png"), cv2.cvtColor(a8, cv2.COLOR_RGBA2BGRA))
    cv2.imwrite(str(OUT / "foliage_normal.png"), (np.clip(nrm, 0, 1) * 255 + 0.5).astype(np.uint8)[..., ::-1])
    # preview on grey
    prev = a8[..., :3].astype(np.float32) * (a8[..., 3:] / 255) + 128 * (1 - a8[..., 3:] / 255)
    cv2.imwrite(str(OUT / "foliage_preview.jpg"), cv2.resize(prev.astype(np.uint8)[..., ::-1], (1024, 1024)))
    # bark: CC0 Poly Haven scans re-saved at 1024 (broadleaf: island_tree_02 trunk; conifer: pine_tree_01 bark)
    for name, src, nsrc in (("bark_broadleaf", LIBSRC / "island_tree_02/textures/island_tree_02_diff_1k.jpg", LIBSRC / "island_tree_02/textures/island_tree_02_nor_gl_1k.jpg"),
                            ("bark_pine", LIBSRC / "maps_pine_tree_01/bark_diff.png", LIBSRC / "maps_pine_tree_01/bark_nor_gl.png")):
        for suf, p in (("", src), ("_normal", nsrc)):
            im = cv2.imread(str(p), cv2.IMREAD_COLOR); im = cv2.resize(im, (1024, 1024), interpolation=cv2.INTER_AREA)
            cv2.imwrite(str(OUT / f"{name}{suf}.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 88])
    json.dump({"atlas_px": 4 * S, "slot_px": S, "slots": info,
               "sources": {"leaves": "ambientCG LeafSet016/019/022/024, Foliage001/003 (CC0)",
                           "needles": "Poly Haven pine_tree_01 twig sheet via the 18A pine cards (CC0)",
                           "bark": "Poly Haven island_tree_02, pine_tree_01 (CC0)"},
               "note": "cards composited procedurally (twigs, sprays, clumps); colours tinted to the darker summer greens of the 2015 Bosphorus photos (inferred)"},
              open(OUT / "slots.json", "w"), indent=1)
    print("atlas written", OUT)


if __name__ == "__main__":
    main()
