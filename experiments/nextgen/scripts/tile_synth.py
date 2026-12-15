"""Seamless (wrap-around) masonry texture synthesis from the building's own rectified photo patches
(image quilting, Efros & Freeman 2001, with minimum-error boundary cuts on all four sides so the result tiles).
Inputs: work/tiles/<KEY>/patch_*.png at 220 px/m. Patches are first de-lit (divided by their own 0.4 m-scale
luminance, renormalised to the set's median), so blocks from different frames match.
Outputs work/tiles/<KEY>/tile_color.png (linear-light corrected sRGB), tile_height.png (from photo micro-relief,
mortar recessed), tile.json (size_m, px_per_m, sources). usage: tile_synth.py KEY [--mortar bright|dark] [--n 12]"""
import json
import sys
import glob

import cv2
import numpy as np

from common_ng import NG

PPM = 220.0
rng = np.random.default_rng(7)


def delight(im):
    f = (im.astype(np.float32) / 255.0) ** 2.2
    L = f @ np.array([0.0722, 0.7152, 0.2126], np.float32)
    big = cv2.GaussianBlur(L, (0, 0), 1.5 * PPM)
    return f / np.maximum(big, 1e-3)[..., None]


def wblur(x, sig):
    p = int(3 * sig) + 2
    y = cv2.copyMakeBorder(x, p, p, p, p, cv2.BORDER_WRAP)
    return cv2.GaussianBlur(y, (0, 0), sig)[p:-p, p:-p]


def mincut_cols(err):
    """err: (H, ov) -> per-row cut index (pixels left of cut keep EXISTING)."""
    H, W = err.shape
    E = err.copy(); back = np.zeros((H, W), int)
    for y in range(1, H):
        prev = np.pad(E[y - 1], 1, constant_values=np.inf)
        stack = np.stack([prev[:-2], prev[1:-1], prev[2:]])
        k = stack.argmin(0); back[y] = k - 1
        E[y] += stack.min(0)
    cut = np.zeros(H, int); cut[-1] = E[-1].argmin()
    for y in range(H - 1, 0, -1):
        cut[y - 1] = np.clip(cut[y] + back[y, cut[y]], 0, W - 1)
    return cut


def run(key, mortar="bright", n=12):
    d = NG / "work/tiles" / key
    srcs = sorted(glob.glob(str(d / "patch_*.png")))
    sharp = [cv2.Laplacian(cv2.cvtColor(cv2.imread(p), cv2.COLOR_BGR2GRAY).astype(np.float32), cv2.CV_32F).var() for p in srcs]
    srcs = [p for p, v in zip(srcs, sharp) if v >= 0.45 * max(sharp)]
    print("sharpness", [round(v) for v in sharp], "->", len(srcs), "patches")
    raw = [(cv2.imread(p).astype(np.float32) / 255.0) ** 2.2 for p in srcs]
    pats = [delight(cv2.imread(p)) for p in srcs]
    med = np.median(np.concatenate([r.reshape(-1, 3) for r in raw]), 0)      # original linear colour level
    pats = [p / np.median(p.reshape(-1, 3), 0) * med for p in pats]
    B, ov = 110, 22; step = B - ov; N = n * step
    canvas = np.zeros((N, N, 3), np.float32); filled = np.zeros((N, N), bool)
    Lmed = float(np.median(np.concatenate([(p @ np.array([.0722, .7152, .2126])).ravel() for p in pats])))
    # candidate pool (block positions in patches without dark outliers)
    pool = []
    for i, p in enumerate(pats):
        L = p @ np.array([.0722, .7152, .2126], np.float32)
        H, W = L.shape
        for _ in range(400):
            if H <= B or W <= B:
                break
            y, x = rng.integers(0, H - B), rng.integers(0, W - B)
            blk = L[y:y + B, x:x + B]
            if blk.min() > 0.35 * Lmed and blk.max() < 3 * Lmed:
                pool.append((i, y, x))
    print(len(pool), "candidate blocks from", len(pats), "patches")
    for by in range(n):
        for bx in range(n):
            ys = (np.arange(B) + by * step) % N; xs = (np.arange(B) + bx * step) % N
            cur = canvas[np.ix_(ys, xs)]; fm = filled[np.ix_(ys, xs)]
            cands = [pool[k] for k in rng.choice(len(pool), min(250, len(pool)), replace=False)]
            errs = []
            for (i, y, x) in cands:
                blk = pats[i][y:y + B, x:x + B]
                e = ((blk - cur) ** 2).sum(-1)
                errs.append(e[fm].mean() if fm.any() else 0.0)
            errs = np.array(errs)
            ok = np.where(errs <= errs.min() * 1.3 + 1e-9)[0]
            i, y, x = cands[rng.choice(ok)]
            blk = pats[i][y:y + B, x:x + B].copy()
            e = ((blk - cur) ** 2).sum(-1)
            keep = np.zeros((B, B), bool)
            if fm[:, :ov].any():                                   # left seam
                c = mincut_cols(e[:, :ov]); keep |= np.arange(B)[None, :] < c[:, None]
            if fm[:ov, :].any():                                   # top seam
                c = mincut_cols(e[:ov, :].T); keep |= np.arange(B)[:, None] < c[None, :]
            if bx == n - 1 and fm[:, -ov:].any():                  # wrap: right seam against column 0
                c = mincut_cols(e[:, -ov:][:, ::-1]); keep |= (B - 1 - np.arange(B))[None, :] < c[:, None]
            if by == n - 1 and fm[-ov:, :].any():                  # wrap: bottom seam against row 0
                c = mincut_cols(e[-ov:, :][::-1].T); keep |= (B - 1 - np.arange(B))[:, None] < c[None, :]
            keep &= fm
            # 2-px feather across the cut
            a = cv2.GaussianBlur((~keep).astype(np.float32), (5, 5), 1.0)
            a = np.where(fm, a, 1.0)[..., None]
            canvas[np.ix_(ys, xs)] = cur * (1 - a) + blk * a
            filled[np.ix_(ys, xs)] = True
    lin = canvas
    out = (np.clip(lin, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)
    cv2.imwrite(str(d / "tile_color.png"), out)
    L = lin @ np.array([.0722, .7152, .2126], np.float32)
    hp = L - wblur(L, 6)
    h = (-hp if mortar == "bright" else hp)
    h = wblur(h, 1.2)
    h = np.clip(h / (4 * h.std() + 1e-9) * 0.5 + 0.5, 0, 1)
    cv2.imwrite(str(d / "tile_height.png"), (h * 65535).astype(np.uint16))
    json.dump({"size_m": round(N / PPM, 3), "px": N, "px_per_m": PPM, "mortar": mortar,
               "sources": [json.load(open(p.replace(".png", ".json"))) for p in srcs],
               "method": "wrap-around image quilting with min-error boundary cuts from the building's own rectified photographs"},
              open(d / "tile.json", "w"), indent=1)
    # 2x2 repeat preview
    cv2.imwrite(str(d / "tile_preview.jpg"), cv2.resize(np.tile(out, (2, 2, 1)), (1024, 1024), interpolation=cv2.INTER_AREA))
    print(key, "tile", N, "px =", round(N / PPM, 2), "m")


if __name__ == "__main__":
    a = sys.argv
    run(a[1], a[a.index("--mortar") + 1] if "--mortar" in a else "bright", int(a[a.index("--n") + 1]) if "--n" in a else 12)
