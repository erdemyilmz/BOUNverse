"""Turn the two Cycles bakes into the published lightmap.
E (linear irradiance, the unit of three.js light intensities) = pi * (sky + bounce).
Runtime file: 8-bit PNG holding (E / SCALE) with the sRGB transfer curve -> load with colorSpace = SRGBColorSpace,
flipY = false, channel = 2, and set lightMapIntensity = SCALE. Master: Radiance RGBE .hdr of E (linear float)."""
import os
os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"
import sys
import cv2
import numpy as np
from common_ng import NG

SCALE = 4.0
INSIDE_MAX = .25
D = NG / __import__("os").environ.get("BAKE_OUT", "work/bake17")


def lin2srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= .0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - .055)


def fill_empty(E, iters=24):
    """Texels no chart covers (Blender's 8 px margin already extends charts) get the neighbour mean, so bilinear and
    mip sampling never pull black in."""
    m = (E.max(2) > 0).astype(np.float32)
    acc, w = E * m[..., None], m.copy()
    for _ in range(iters):
        if w.min() > 0:
            break
        a = cv2.blur(acc, (3, 3)); b = cv2.blur(w, (3, 3))
        hole = w == 0
        acc[hole] = a[hole]; w[hole] = b[hole]
    return acc / np.maximum(w, 1e-6)[..., None]


def chart_ids(name, res):
    """Rasterise the lightmap charts (UV-connected triangle groups) to a texel -> chart id image."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    z = np.load(D / f"{name}_lm.npz"); UV, I = z["UV"], z["I"]
    q = np.round(UV * res * 4).astype(np.int64); _, w = np.unique(q, axis=0, return_inverse=True); w = w.ravel()
    T = w[I]; n = w.max() + 1
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]]])
    nc, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), directed=False)
    tl = lab[T[:, 0]]
    ids = np.zeros((res, res), np.int32)
    pts = (UV[I] * res * 16).astype(np.int32)                    # 4 fractional bits
    order = np.argsort(tl)
    bounds = np.searchsorted(tl[order], np.arange(nc + 1))
    for c in range(nc):
        sel = order[bounds[c]:bounds[c + 1]]
        if len(sel):
            cv2.fillPoly(ids, list(pts[sel]), int(c + 1), lineType=cv2.LINE_8, shift=4)
    return ids


def fill_in_chart(E, valid, ids, iters=96):
    """Invalid texels take the mean of valid 8-neighbours of the SAME chart, grown outward until done."""
    E = E.copy(); v = valid.copy()
    sh = [(dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx]
    for _ in range(iters):
        todo = (~v) & (ids > 0)
        if not todo.any():
            break
        acc = np.zeros_like(E); cnt = np.zeros(E.shape[:2], np.float32)
        for dy, dx in sh:
            vv = np.roll(np.roll(v, dy, 0), dx, 1); ii = np.roll(np.roll(ids, dy, 0), dx, 1); ee = np.roll(np.roll(E, dy, 0), dx, 1)
            ok = vv & (ii == ids) & todo
            acc[ok] += ee[ok]; cnt[ok] += 1
        new = cnt > 0
        if not new.any():
            break
        E[new] = acc[new] / cnt[new][:, None]; v = v | new
    return E, v


def post(name):
    s = np.load(D / f"{name}_sky.npy"); b = np.load(D / f"{name}_bounce.npy")
    E = np.pi * (s + b)
    cov = (s + b).max(2) > 0
    if (D / f"{name}_inside.npy").exists():
        ins = np.load(D / f"{name}_inside.npy")
        bad = cov & (ins > INSIDE_MAX)
        ids = chart_ids(name, E.shape[0])
        E, ok = fill_in_chart(E, cov & ~bad, ids)
        E[~ok] = 0
        print(f"  {name}: {100 * bad.sum() / max(cov.sum(), 1):.1f} % of texels see inside geometry -> refilled within their chart")
    E = fill_empty(E, iters=64)
    enc = (lin2srgb(E / SCALE) * 255 + .5).astype(np.uint8)
    cv2.imwrite(str(D / f"{name}_lightmap.png"), enc[:, :, ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 9])
    cv2.imwrite(str(D / f"{name}_lightmap.hdr"), E[:, :, ::-1].astype(np.float32))
    cv2.imwrite(str(D / f"{name}_lightmap.jpg"), enc[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 92])
    if (D / f"{name}_ao.npy").exists():
        ao = np.load(D / f"{name}_ao.npy")[..., None].repeat(3, 2)
        if (D / f"{name}_inside.npy").exists():
            ao, okk = fill_in_chart(ao, cov & ~bad, ids); ao[~okk] = 0
        ao = fill_empty(np.where(ao.max(2, keepdims=True) > 0, np.maximum(ao, 1e-3), 0), iters=64)[..., 0]
        cv2.imwrite(str(D / f"{name}_ao.jpg"), (np.clip(ao, 0, 1) * 255 + .5).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 90])
    m = (s + b).max(2) > 0
    print(name, "E p50/p99", np.percentile(E[m].mean(1), [50, 99]).round(3), "bounce share", round(float((np.pi * b)[m].mean() / E[m].mean()), 3),
          "png", os.path.getsize(D / f"{name}_lightmap.png") // 1000, "kB", "jpg", os.path.getsize(D / f"{name}_lightmap.jpg") // 1000, "kB")


if __name__ == "__main__":
    for n in sys.argv[1:]:
        post(n)
