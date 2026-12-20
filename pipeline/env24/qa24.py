"""Step 24A: QA render helpers (drive frontend/public/campus/atlas_pilot/render.html through atlas_refined.render)."""
from __future__ import annotations

import json
import math

import cv2
import numpy as np

from env24.common24 import EVAL, NG, ROOT, WORK
from atlas_refined import render as R

W, H = 1280, 720


def look(name, eye, target, vfov=50.0):
    """camera dict for render.html: RUB camera-to-world quaternion (camera looks down -Z), pinhole intrinsics"""
    e = np.asarray(eye, float); t = np.asarray(target, float)
    f = t - e; f /= np.linalg.norm(f)
    r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, f)
    M = np.c_[r, u, -f]
    q = quat(M)
    fy = (H / 2) / math.tan(math.radians(vfov) / 2)
    return {"name": name, "position": e.tolist(), "quaternion": q, "fx": fy, "fy": fy, "cx": W / 2, "cy": H / 2}


def quat(M):
    tr = M[0, 0] + M[1, 1] + M[2, 2]
    if tr > 0:
        s = math.sqrt(tr + 1) * 2; w = s / 4; x = (M[2, 1] - M[1, 2]) / s; y = (M[0, 2] - M[2, 0]) / s; z = (M[1, 0] - M[0, 1]) / s
    elif M[0, 0] > M[1, 1] and M[0, 0] > M[2, 2]:
        s = math.sqrt(1 + M[0, 0] - M[1, 1] - M[2, 2]) * 2; w = (M[2, 1] - M[1, 2]) / s; x = s / 4; y = (M[0, 1] + M[1, 0]) / s; z = (M[0, 2] + M[2, 0]) / s
    elif M[1, 1] > M[2, 2]:
        s = math.sqrt(1 + M[1, 1] - M[0, 0] - M[2, 2]) * 2; w = (M[0, 2] - M[2, 0]) / s; x = (M[0, 1] + M[1, 0]) / s; y = s / 4; z = (M[1, 2] + M[2, 1]) / s
    else:
        s = math.sqrt(1 + M[2, 2] - M[0, 0] - M[1, 1]) * 2; w = (M[1, 0] - M[0, 1]) / s; x = (M[0, 2] + M[2, 0]) / s; y = (M[1, 2] + M[2, 1]) / s; z = s / 4
    return [x, y, z, w]


def url(p):
    return "/" + p.resolve().relative_to(ROOT).as_posix().replace("frontend/public/", "")


def render(tag, setup, cams, settle=16):
    out = EVAL / tag
    R.render(setup, cams, out, settle=settle)
    return out


def sheet(rows, out, labels=None, w=640, font=0.55):
    """rows: list of lists of image paths (None = blank); labels: same shape strings"""
    ims = []
    for ri, row in enumerate(rows):
        cells = []
        for ci, p in enumerate(row):
            im = cv2.imread(str(p)) if p else None
            if im is None: im = np.full((int(w * 9 / 16), w, 3), 40, np.uint8)
            im = cv2.resize(im, (w, int(im.shape[0] * w / im.shape[1])), interpolation=cv2.INTER_AREA)
            if labels and labels[ri][ci]:
                cv2.rectangle(im, (0, 0), (w, 24), (0, 0, 0), -1)
                cv2.putText(im, labels[ri][ci], (6, 17), cv2.FONT_HERSHEY_SIMPLEX, font, (255, 255, 255), 1, cv2.LINE_AA)
            cells.append(im)
        hh = max(c.shape[0] for c in cells)
        cells = [np.vstack([c, np.zeros((hh - c.shape[0], w, 3), np.uint8)]) if c.shape[0] < hh else c for c in cells]
        ims.append(np.hstack(cells))
    ww = max(i.shape[1] for i in ims)
    ims = [np.hstack([i, np.zeros((i.shape[0], ww - i.shape[1], 3), np.uint8)]) if i.shape[1] < ww else i for i in ims]
    cv2.imwrite(str(out), np.vstack(ims), [cv2.IMWRITE_JPEG_QUALITY, 90])
    return out
