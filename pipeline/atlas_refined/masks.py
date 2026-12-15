"""Sky masks for the posedImages2Splats `maskAsset` (8-bit PNG, 255 = kept, 0 = excluded).

The original Hamlin-Washburn run had no masks, so blue sky and the sun were trained as splats on a shell a
few tens of metres away ("reconstructed sky shells"). Sky is classified per pixel, conservatively:
* blue sky: hue 185-235 deg, saturation >= 0.18, value >= 0.45, low local texture;
* sun / bright cloud: value >= 0.86 and saturation < 0.25, low texture, and connected to the top border
  through sky pixels (so a sunlit stone wall in the lower frame is never removed);
* everything is limited to pixels above the lowest row where sky touches the frame edge + margin
  (rough horizon), and small islands are ignored.
Branches against the sky stay kept (texture test); the pixels between twigs are excluded where they are blue.
Masks are dilated by 2 px into the sky only (eroding kept regions would remove roof edges).
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np


def sky_mask(bgr: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV_FULL).astype(np.float32)
    h = hsv[..., 0] * 360 / 256
    s = hsv[..., 1] / 255
    v = hsv[..., 2] / 255
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    tex = cv2.GaussianBlur(np.hypot(gx, gy), (0, 0), 2.0)
    blue = ((h > 180) & (h < 240) & (s >= 0.12) & (v >= 0.70) & (tex < 10)) | \
        ((h > 190) & (h < 235) & (s >= 0.38) & (v >= 0.40) & (tex < 8))      # deep blue at the vignetted corners
    bright = (v >= 0.85) & (s < 0.30) & (tex < 14)
    cand = (blue | bright).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(cand, connectivity=4)
    hh = bgr.shape[0]
    edge = np.concatenate([lab[0], lab[: hh // 2, 0], lab[: hh // 2, -1]])
    ok = np.zeros(n, bool)
    for i in np.unique(edge[edge > 0]):
        ok[i] = stats[i, cv2.CC_STAT_AREA] > 400
    sky = ok[lab]
    # blue gaps between branches: only where the main sky dominates the neighbourhood
    dens = cv2.blur(sky.astype(np.float32), (61, 61))
    sky |= blue & (dens > 0.3)
    # textured cloud edges: bright, unsaturated, and surrounded by sky
    for _ in range(2):
        dens = cv2.blur(sky.astype(np.float32), (41, 41))
        sky |= (v >= 0.80) & (s < 0.30) & (tex < 30) & (dens > 0.5)
    sky = cv2.dilate(sky.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    return np.where(sky, 0, 255).astype(np.uint8)


def write_masks(frames: list[Path], out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    frac = {}
    for f in frames:
        dst = out_dir / f.name
        if not dst.exists():
            cv2.imwrite(str(dst), sky_mask(cv2.imread(str(f))))
        m = cv2.imread(str(dst), cv2.IMREAD_GRAYSCALE)
        frac[f.name] = round(float((m == 0).mean()), 4)
    return frac


def preview(frames: list[Path], mask_dir: Path, out: Path, n: int = 16):
    tiles = []
    for f in frames[:: max(1, len(frames) // n)][:n]:
        im = cv2.imread(str(f))
        m = cv2.imread(str(mask_dir / f.name), cv2.IMREAD_GRAYSCALE)
        ov = im.copy()
        ov[m == 0] = (0.4 * ov[m == 0] + 0.6 * np.array([255, 0, 255])).astype(np.uint8)
        tiles.append(cv2.resize(ov, (480, 270)))
    while len(tiles) % 4:
        tiles.append(np.zeros_like(tiles[0]))
    cv2.imwrite(str(out), np.vstack([np.hstack(tiles[i:i + 4]) for i in range(0, len(tiles), 4)]))


def refine_with_depth(frames: list[Path], mask_dir: Path, depth_dir: Path) -> dict:
    """Add sky the colour rules missed: pixels Atlas left without geometry (NaN depth) whose colour is sky-like
    (blue hue, or bright and unsaturated) and which lie above the lowest masked-sky row + 40 px."""
    from atlas_refined import exr
    frac = {}
    for f in frames:
        m = cv2.imread(str(mask_dir / f.name), cv2.IMREAD_GRAYSCALE)
        d = exr.read(depth_dir / f.name.replace(".png", ".exr"))
        bgr = cv2.imread(str(f))
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV_FULL).astype(np.float32)
        h, s, v = hsv[..., 0] * 360 / 256, hsv[..., 1] / 255, hsv[..., 2] / 255
        skyish = ((h > 175) & (h < 250) & (s > 0.08) & (v > 0.45)) | ((v > 0.85) & (s < 0.3))
        rows = np.where((m == 0).any(1))[0]
        lim = (np.percentile(np.where(m == 0)[0], 98) + 40) if len(rows) else bgr.shape[0] * 0.5
        add = np.isnan(d) & skyish & (np.arange(bgr.shape[0])[:, None] < lim)
        add = cv2.morphologyEx(add.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
        m[add] = 0
        cv2.imwrite(str(mask_dir / f.name), m)
        frac[f.name] = round(float((m == 0).mean()), 4)
    return frac


# ------------------------------------------------------------------ v2 (after refined run C1)
# C1 diverged into near-camera floaters in the passage/court (466-500 s), where the sun is in frame: the sun disk,
# its glare halo and the pale hazy sky were kept by the v1 mask but have no depth, so the photometric refinement
# explained the changing glare with splats in front of the cameras. v2 adds:
# * sun: saturated near-white blob(s) in the upper 60 % of the frame, excluded as a disk of 2.5x their radius + 40 px;
# * glare halo: within 320 px of the sun, bright (v >= 0.80), unsaturated (s < 0.40), smooth (tex < 18) pixels;
# * pale sky without depth: pixels the cleaned depth leaves undefined that are bright (v >= 0.62), smooth (tex < 10),
#   bluish or white (b >= r) and in the upper 75 % (trees and buildings have depth or texture and stay kept).
def sun_glare(bgr: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV_FULL).astype(np.float32)
    s, v = hsv[..., 1] / 255, hsv[..., 2] / 255
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    tex = cv2.GaussianBlur(np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)), (0, 0), 2.0)
    hh, ww = g.shape
    core = ((g >= 250) & (s < 0.15)).astype(np.uint8)
    core[int(hh * 0.6):] = 0
    out = np.zeros((hh, ww), bool)
    n, lab, st, cen = cv2.connectedComponentsWithStats(core, connectivity=8)
    yy, xx = np.mgrid[:hh, :ww]
    for i in range(1, n):
        a = st[i, cv2.CC_STAT_AREA]
        if a < 150:
            continue
        r = np.sqrt(a / np.pi)
        d = np.hypot(xx - cen[i][0], yy - cen[i][1])
        out |= d < 2.5 * r + 40
        out |= (d < 320) & (v >= 0.80) & (s < 0.40) & (tex < 18)
    return out


def mask_v2(bgr: np.ndarray, v1: np.ndarray, depth: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV_FULL).astype(np.float32)
    v = hsv[..., 2] / 255
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    tex = cv2.GaussianBlur(np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)), (0, 0), 2.0)
    hh = g.shape[0]
    b, r = bgr[..., 0].astype(np.int16), bgr[..., 2].astype(np.int16)
    pale = ~np.isfinite(depth) & (v >= 0.62) & (tex < 10) & (b >= r)
    pale[int(hh * 0.75):] = False
    excl = (v1 == 0) | sun_glare(bgr) | pale
    excl = cv2.morphologyEx(excl.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
    excl = cv2.dilate(excl.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    return np.where(excl, 0, 255).astype(np.uint8)


def write_masks_v2(names: list[str], out_root: Path) -> dict:
    from atlas_refined import exr
    dst = out_root / "masks_v2"
    dst.mkdir(exist_ok=True)
    rep = {}
    for n in names:
        s = n.replace(".jpg", "")
        f = cv2.imread(str(out_root / "frames" / f"{s}.png"))
        m1 = cv2.imread(str(out_root / "masks" / f"{s}.png"), cv2.IMREAD_GRAYSCALE)
        d = exr.read(out_root / "depth" / f"{s}.exr")
        m2 = mask_v2(f, m1, d)
        cv2.imwrite(str(dst / f"{s}.png"), m2)
        rep[s] = {"excluded_v1": float((m1 == 0).mean()), "excluded_v2": float((m2 == 0).mean())}
    return rep
