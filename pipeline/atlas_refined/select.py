"""Frame selection and lossless re-extraction for the refined Atlas pilot.

Source: TMsyf4WBJ9Q 385-500 s (spring walk, 1280x720 30 fps, the 310 COLMAP-calibrated frames at 3 fps).
* Sharpness: variance of the Laplacian on the lower 70 % of the frame (sky excluded), per calibrated frame.
* Training frames: the sharpest frame in every `window_s` window.
* Validation frames: whole windows held out every `holdout_every` windows (their sharpest frame), so the
  nearest training view is >= one window away. They are never sent to Atlas.
* Frames are re-extracted from the video as PNG (no second JPEG generation) and undistorted with the
  calibrated OPENCV model straight onto the 1280x720 Atlas grid. The pinhole K keeps COLMAP's focal lengths;
  the grid is a crop of COLMAP's 1348x731 undistorted grid offset by (34, 5.5) px.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import cv2
import numpy as np

from common import DATA_DIR, RECON_DIR, VIDEOS_DIR, log, now_iso, write_json

GROUP = "seg_TMsyf4WBJ9Q_385-500s"
OUT = DATA_DIR / "atlas_refined"
W, H = 1280, 720


def camera_model():
    l = [x for x in (RECON_DIR / GROUP / "sparse_txt0/cameras.txt").read_text().splitlines() if x and x[0] != "#"][0].split()
    fx, fy, cx, cy, k1, k2, p1, p2 = map(float, l[4:12])
    K = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1]])
    return K, np.array([k1, k2, p1, p2])


def t_of(name: str) -> float:
    return int(re.search(r"_t(\d{8})", name).group(1)) / 1000


def sharpness(path: Path) -> float:
    g = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    g = g[int(g.shape[0] * 0.3):]
    return float(cv2.Laplacian(g, cv2.CV_64F).var())


def select(window_s: float = 0.667, holdout_every: int = 12, holdout_offset: int = 6, dense_from: float = 0,
           dense_to: float = 0) -> dict:
    names = sorted(p.name for p in (RECON_DIR / GROUP / "dense/images").iterdir())
    sh = {n: sharpness(RECON_DIR / GROUP / "dense/images" / n) for n in names}
    t0 = t_of(names[0])
    wins: dict[int, list[str]] = {}
    for n in names:
        t = t_of(n)
        w = window_s / 2 if dense_from <= t < dense_to else window_s
        k = int((t - t0) / w + 1e-6) if not (dense_from <= t < dense_to) else 10000 + int((t - dense_from) / w + 1e-6)
        wins.setdefault(k, []).append(n)
    keys = sorted(wins, key=lambda k: t_of(wins[k][0]))
    train, val = [], []
    for i, k in enumerate(keys):
        best = max(wins[k], key=lambda n: sh[n])
        (val if i % holdout_every == holdout_offset else train).append(best)
    sel = {"group": GROUP, "video": "TMsyf4WBJ9Q", "created_at": now_iso(), "window_s": window_s,
           "holdout_every": holdout_every, "train": train, "validation": val,
           "sharpness": {n: round(sh[n], 1) for n in train + val},
           "median_sharpness_all": float(np.median(list(sh.values()))),
           "median_sharpness_train": float(np.median([sh[n] for n in train]))}
    OUT.mkdir(parents=True, exist_ok=True)
    write_json(OUT / "selection.json", sel)
    log.info("selected %d training and %d validation frames (median sharpness %.0f vs %.0f overall)",
             len(train), len(val), sel["median_sharpness_train"], sel["median_sharpness_all"])
    return sel


def extract(sel: dict) -> list[Path]:
    """Lossless frames from the video at the selected timestamps, undistorted onto the 1280x720 grid."""
    video = next(VIDEOS_DIR.glob("TMsyf4WBJ9Q.*"))
    K, D = camera_model()
    Knew = K.copy()            # same focal lengths and principal point as the 1280x720 source
    m1, m2 = cv2.initUndistortRectifyMap(K, D, None, Knew, (W, H), cv2.CV_32FC1)
    raw = OUT / "raw_png"
    fr = OUT / "frames"
    raw.mkdir(parents=True, exist_ok=True)
    fr.mkdir(parents=True, exist_ok=True)
    out = []
    for n in sel["train"] + sel["validation"]:
        dst = fr / n.replace(".jpg", ".png")
        out.append(dst)
        if dst.exists():
            continue
        # the 3 fps COLMAP frames sit one video frame after t (NCC 0.997 at +1 frame vs 0.94 at 0)
        t = t_of(n) + 1 / 30
        rp = raw / dst.name
        if not rp.exists():
            # accurate seek: -ss after -i decodes from the previous keyframe; frame index = round(t*30)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(t - 2, 0):.4f}", "-i", str(video),
                            "-ss", "2" if t >= 2 else f"{t:.4f}", "-frames:v", "1", str(rp)], check=True)
        im = cv2.imread(str(rp), cv2.IMREAD_COLOR)
        cv2.imwrite(str(dst), cv2.remap(im, m1, m2, cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT))
    return out


def check_alignment(sel: dict, n: int = 6) -> dict:
    """Re-extracted frames must match COLMAP's frames: compare to the dense image crop (NCC)."""
    res = {}
    for name in (sel["train"][:: max(1, len(sel["train"]) // n)])[:n]:
        a = cv2.imread(str(OUT / "frames" / name.replace(".jpg", ".png")), cv2.IMREAD_GRAYSCALE).astype(float)
        b = cv2.imread(str(RECON_DIR / GROUP / "dense/images" / name), cv2.IMREAD_GRAYSCALE).astype(float)
        b = cv2.warpAffine(b, np.float32([[1, 0, -34], [0, 1, -5.5]]), (W, H))
        a, b = a[50:-50, 50:-50], b[50:-50, 50:-50]
        a, b = (a - a.mean()) / a.std(), (b - b.mean()) / b.std()
        res[name] = round(float((a * b).mean()), 4)
    return res
