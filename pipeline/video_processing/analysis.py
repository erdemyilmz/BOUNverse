"""Per-frame image measures used by the video pipeline (pure functions, unit tested)."""
from __future__ import annotations

import cv2
import numpy as np


def resize_width(img, width):
    h, w = img.shape[:2]
    if w <= width:
        return img
    return cv2.resize(img, (width, int(round(h * width / w))), interpolation=cv2.INTER_AREA)


def sharpness(gray) -> float:
    """Variance of the Laplacian: low values mean motion blur / defocus."""
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def dhash(gray, size=8) -> int:
    small = cv2.resize(gray, (size + 1, size), interpolation=cv2.INTER_AREA)
    bits = (small[:, 1:] > small[:, :-1]).flatten()
    return int(sum(1 << i for i, b in enumerate(bits) if b))


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def hsv_hist(bgr):
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h = cv2.calcHist([hsv], [0, 1], None, [30, 16], [0, 180, 0, 256])
    cv2.normalize(h, h, 0, 1, cv2.NORM_MINMAX)
    return h


def hist_corr(h1, h2) -> float:
    return float(cv2.compareHist(h1, h2, cv2.HISTCMP_CORREL))


def view_features(bgr) -> dict:
    """Cheap cues for aerial vs ground-level classification.

    sky_top     fraction of sky-like pixels (bright & low saturation or blue) in the top 25 %
    sky_total   same over the whole frame
    horizon     relative row where sky-like pixels stop dominating (0 top .. 1 bottom), None if
                no sky band
    vert_edges  share of near-vertical edge energy (facades seen from street level give
                strong verticals; nadir/oblique drone views have more isotropic edges)
    """
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    sky = ((v > 150) & (s < 60)) | ((h > 90) & (h < 130) & (s > 40) & (v > 110))
    H = sky.shape[0]
    rows = sky.mean(axis=1)
    sky_top = float(rows[: H // 4].mean())
    horizon = None
    if rows[: max(1, H // 10)].mean() > 0.5:
        below = np.nonzero(rows < 0.3)[0]
        horizon = float(below[0] / H) if len(below) else 1.0
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.abs(gx) + np.abs(gy) + 1e-6
    vert = float((np.abs(gx)[np.abs(gx) > 2 * np.abs(gy)]).sum() / mag.sum())
    return {"sky_top": round(sky_top, 3), "sky_total": round(float(sky.mean()), 3),
            "horizon": None if horizon is None else round(horizon, 3),
            "vert_edges": round(vert, 3)}


def aerial_score(feats: list[dict], motion_smoothness: float | None = None) -> float:
    """0 = ground-level, 1 = aerial. Heuristic, averaged over a shot.

    Drone shots typically have little or no sky in the upper frame or a high horizon,
    weak dominance of vertical edges, and very smooth camera motion. Hand-held or
    gimbal walking footage shows sky above buildings and strong facade verticals.
    """
    if not feats:
        return 0.5
    sky_top = np.mean([f["sky_top"] for f in feats])
    vert = np.mean([f["vert_edges"] for f in feats])
    hor = [f["horizon"] for f in feats if f["horizon"] is not None]
    score = 0.5
    score += 0.25 * (0.35 - sky_top) / 0.35          # little sky -> aerial
    score += 0.20 * (0.30 - vert) / 0.30              # weak verticals -> aerial
    if hor:
        score += 0.15 * (0.35 - np.mean(hor)) / 0.35  # horizon very high -> aerial
    if motion_smoothness is not None:
        score += 0.10 * (motion_smoothness - 0.5)
    return float(np.clip(score, 0, 1))


class OrbMatcher:
    def __init__(self, n_features=3000, ratio=0.75):
        self.orb = cv2.ORB_create(nfeatures=n_features)
        self.bf = cv2.BFMatcher(cv2.NORM_HAMMING)
        self.ratio = ratio

    def detect(self, gray):
        kp, des = self.orb.detectAndCompute(gray, None)
        pts = np.float32([k.pt for k in kp]) if kp else np.zeros((0, 2), np.float32)
        return pts, des

    def inliers(self, a, b) -> int:
        """Geometrically verified matches (fundamental matrix RANSAC)."""
        (pa, da), (pb, db) = a, b
        if da is None or db is None or len(da) < 8 or len(db) < 8:
            return 0
        raw = self.bf.knnMatch(da, db, k=2)
        good = [m[0] for m in raw if len(m) == 2 and m[0].distance < self.ratio * m[1].distance]
        if len(good) < 8:
            return 0
        A = pa[[m.queryIdx for m in good]]
        B = pb[[m.trainIdx for m in good]]
        F, mask = cv2.findFundamentalMat(A, B, cv2.FM_RANSAC, 1.5, 0.995)
        return int(mask.sum()) if mask is not None else 0


_FACE = None
YUNET = __import__("pathlib").Path(__file__).resolve().parents[1] / "tools" / "models" / "face_detection_yunet_2023mar.onnx"


def face_fraction(bgr) -> float:
    """Share of the frame covered by detected faces (OpenCV Zoo YuNet, MIT licence; file in
    pipeline/tools/models). Vlog frames dominated by people are poor SfM input and raise
    privacy issues. Returns 0.0 when the model file is absent (filter disabled)."""
    global _FACE
    if not YUNET.exists():
        return 0.0
    h, w = bgr.shape[:2]
    if _FACE is None:
        _FACE = cv2.FaceDetectorYN.create(str(YUNET), "", (w, h), 0.7)
    _FACE.setInputSize((w, h))
    _, faces = _FACE.detect(bgr)
    if faces is None:
        return 0.0
    return float(sum(f[2] * f[3] for f in faces) / (w * h))
