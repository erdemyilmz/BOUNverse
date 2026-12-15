"""PBR maps from the projected photographic texture (approximate, derived only from observed pixels; nothing invented).
 albedo_delit.png  baked lighting partly removed: luminance divided by a smooth illumination estimate (normalised
                   convolution over covered texels, sigma ~0.5 m), strength 0.6, ratio clamped to [0.7, 1.6].
                   Cast shadows and sun/shade differences are reduced, not eliminated.
 normal.png        tangent-space normal from photographic micro-relief (high-pass luminance as height: mortar joints
                   and stone edges are darker), weak strength. Lighting-dependent; documented as approximate.
 orm.png           R ambient occlusion (from the delighting illumination ratio, subtle), G roughness (stone 0.82-0.95,
                   smoother where brighter/smoother), B metallic 0.
usage: pbr.py GROUP"""
import sys
import json

import cv2
import numpy as np

from common_ng import NG


def nblur(img, w, sigma):
    num = cv2.GaussianBlur(img * w[..., None] if img.ndim == 3 else img * w, (0, 0), sigma)
    den = cv2.GaussianBlur(w, (0, 0), sigma)
    return num / np.maximum(den[..., None] if img.ndim == 3 else den, 1e-6)


def run(group):
    d = NG / "work/proj" / group
    st = json.loads((d / "stats.json").read_text())
    a = cv2.imread(str(d / "albedo_photo.png")).astype(np.float32) / 255.0
    cov = cv2.imread(str(d / "coverage.png"))
    observed = (cov[..., 2] > 0) | (cov[..., 1] > 0)
    tpm = st["texels_per_m"]
    lin = a ** 2.2
    L = lin @ np.array([0.0722, 0.7152, 0.2126], np.float32)       # BGR luminance
    w = observed.astype(np.float32)
    illum = nblur(L, w, max(4.0, 0.5 * tpm))
    target = float(np.median(L[observed])) if observed.any() else 0.2
    ratio = np.clip((target / np.maximum(illum, 1e-4)) ** 0.6, 0.7, 1.6)
    ratio = np.where(observed, ratio, 1.0)
    delit = np.clip(lin * ratio[..., None], 0, 1) ** (1 / 2.2)
    cv2.imwrite(str(d / "albedo_delit.png"), (delit * 255 + 0.5).astype(np.uint8))
    g = cv2.cvtColor((delit * 255).astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    h = g - cv2.GaussianBlur(g, (0, 0), max(2.0, 0.08 * tpm))
    h = cv2.GaussianBlur(h, (0, 0), 0.8)
    k = 2.5
    gx = cv2.Sobel(h, cv2.CV_32F, 1, 0, ksize=3) * k
    gy = cv2.Sobel(h, cv2.CV_32F, 0, 1, ksize=3) * k
    n = np.dstack([np.ones_like(gx), gy, -gx])        # BGR order: B = z, G = y, R = x
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    nm = np.where(observed[..., None], n, np.array([1.0, 0.0, 0.0]))
    cv2.imwrite(str(d / "normal.png"), ((nm * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8))
    tex = cv2.GaussianBlur(np.abs(h), (0, 0), 2.0)
    rough = np.clip(0.95 - 0.25 * g + 2.0 * tex, 0.78, 0.97)
    ao = np.clip(1.0 / ratio, 0.75, 1.0) ** 0.5
    orm = np.dstack([np.zeros_like(g), rough, ao])        # BGR: B metallic 0, G roughness, R occlusion
    cv2.imwrite(str(d / "orm.png"), (orm * 255 + 0.5).astype(np.uint8))
    print(group, "pbr maps written; observed share", round(float(observed.mean()), 3))


if __name__ == "__main__":
    run(sys.argv[1])
