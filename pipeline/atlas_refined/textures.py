"""Rectified facade textures from the photographs (not from the splat).

For each reconstructed facade line (control.walls, the planes the control-point fit uses) a vertical plane is
sampled on a 4 cm grid. Every training frame whose cleaned depth agrees with the plane at that pixel (within 6 %
and 0.6 m, i.e. the facade is not occluded by a tree, a person or the other building) contributes its colour,
weighted by how frontal and how close the view is; the result is a weighted median of the best views. The
coverage map marks texels no frame saw. Textures are photographic evidence of the facade as seen from the walk,
useful to retexture the architectural models or as reference.
"""
from __future__ import annotations

import cv2
import numpy as np

from common import log, read_json, write_json
from atlas_refined import control, exr, geometry as g
from atlas_refined.select import H, OUT, W

RES = 0.04
FACES = {"W_SW": ("Washburn passage face", 2.0, 15.0), "H_NE": ("Hamlin passage face", 2.0, 15.0),
         "W_NW": ("Washburn north-west face", 2.0, 15.0), "H_NW": ("Hamlin north-west face", 2.0, 15.0)}


def _plane(k, walls, yg):
    wl = walls[k]
    c, d = np.asarray(wl["c"]), np.asarray(wl["d"])
    t0, t1 = wl["t_range"]
    a_old = c + (t0 - 1.0) * d
    b_old = c + (t1 + 1.0) * d
    A = g.old_local_to_local([[a_old[0], 0, a_old[1]]])[0] - g.OFFSET
    B = g.old_local_to_local([[b_old[0], 0, b_old[1]]])[0] - g.OFFSET
    A[1] = B[1] = yg
    return A, B


def facade(k, top=6):
    walls, cams_old, yg_old = control.walls()
    cams = np.array([g.cam_matrices(n)[1] for n in g.views().names])
    yg = float(np.median(cams[:, 1]) - 1.2)
    _, lo, hi = FACES[k]
    A, B = _plane(k, walls, yg)
    u = B - A
    Lw = np.linalg.norm(u[[0, 2]])
    u = u / Lw
    nx, ny = int(Lw / RES), int((hi + lo) / RES)
    s = (np.arange(nx) + 0.5) * RES
    h = hi - (np.arange(ny) + 0.5) * RES
    P = A[None, None, :] + s[None, :, None] * u[None, None, :] + np.stack(
        [np.zeros((ny, nx)), np.broadcast_to(h[:, None], (ny, nx)), np.zeros((ny, nx))], -1)
    P = P.reshape(-1, 3)
    nrm = np.array([-u[2], 0, u[0]])
    tr = read_json(OUT / "selection.json")["train"]
    acc_c, acc_w = [], []
    used = []
    for n in tr:
        R, Cc = g.cam_matrices(n)
        to = P - Cc
        z = to @ R[2]
        ok = z > 1.0
        if ok.mean() < 0.02:
            continue
        uv = np.full((len(P), 2), -1.0)
        uv[ok] = np.column_stack([g.FX * (to[ok] @ R[0]) / z[ok] + g.CX, g.FY * (to[ok] @ R[1]) / z[ok] + g.CY])
        ins = ok & (uv[:, 0] >= 2) & (uv[:, 0] < W - 3) & (uv[:, 1] >= 2) & (uv[:, 1] < H - 3)
        if ins.mean() < 0.01:
            continue
        stem = n.replace(".jpg", "")
        D = exr.read(OUT / "depth" / f"{stem}.exr")
        iu, iv = uv[ins, 0].astype(int), uv[ins, 1].astype(int)
        dd = D[iv, iu]
        vis = np.isfinite(dd) & (np.abs(dd - z[ins]) < np.maximum(0.06 * z[ins], 0.6))
        if vis.sum() < 200:
            continue
        img = cv2.imread(str(OUT / "frames" / f"{stem}.png"))
        mx = uv[ins][vis].astype(np.float32)
        x0, y0 = np.floor(mx[:, 0]).astype(int), np.floor(mx[:, 1]).astype(int)
        ax, ay = (mx[:, 0] - x0)[:, None], (mx[:, 1] - y0)[:, None]
        im = img.astype(np.float32)
        col = (im[y0, x0] * (1 - ax) * (1 - ay) + im[y0, x0 + 1] * ax * (1 - ay)
               + im[y0 + 1, x0] * (1 - ax) * ay + im[y0 + 1, x0 + 1] * ax * ay)
        dist = np.linalg.norm(to[ins][vis], axis=1)
        cosang = np.abs((to[ins][vis] / dist[:, None]) @ nrm)
        w = np.where(cosang > 0.3, cosang ** 3, 0) / (1 + (dist / 12) ** 2)
        idx = np.where(ins)[0][vis]
        cc = np.zeros((len(P), 3), np.uint8)
        ww = np.zeros(len(P), np.float32)
        cc[idx] = col
        ww[idx] = w
        acc_c.append(cc)
        acc_w.append(ww)
        used.append(n)
    if not acc_w:
        return None
    Wt = np.stack(acc_w)          # (v, p)
    Cs = np.stack(acc_c)          # (v, p, 3)
    order = np.argsort(-Wt, 0)[:top]
    Wt_top = np.take_along_axis(Wt, order, 0)
    C_top = np.take_along_axis(Cs, order[..., None], 0)
    # weighted median per channel (robust to the odd misregistered view)
    out = np.zeros((len(P), 3), np.float32)
    for ch in range(3):
        vals = C_top[..., ch]
        o = np.argsort(vals, 0)
        v_s = np.take_along_axis(vals, o, 0)
        w_s = np.take_along_axis(Wt_top, o, 0)
        cw = np.cumsum(w_s, 0)
        half = cw[-1] / 2
        pick = (cw >= half[None]).argmax(0)
        out[:, ch] = np.take_along_axis(v_s, pick[None], 0)[0]
    cov = Wt.sum(0)
    tex = out.reshape(ny, nx, 3).astype(np.uint8)
    covm = (cov > 0).reshape(ny, nx)
    tex[~covm] = 0
    dst = OUT / "candidate" / "textures"
    dst.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dst / f"facade_{k}.jpg"), tex, [cv2.IMWRITE_JPEG_QUALITY, 92])
    cv2.imwrite(str(dst / f"facade_{k}_coverage.png"), (covm * 255).astype(np.uint8))
    A_loc, B_loc = (A + g.OFFSET), (B + g.OFFSET)
    meta = {"face": k, "label": FACES[k][0], "texel_m": RES, "size_px": [nx, ny],
            "plane_campus_local": {"bottom_left": (A_loc + [0, -lo, 0]).round(3).tolist(),
                                   "bottom_right": (B_loc + [0, -lo, 0]).round(3).tolist(), "height_m": hi + lo,
                                   "note": "image row 0 = top (bottom + height); column 0 = bottom_left end"},
            "frames_used": len(used), "coverage": float(covm.mean()),
            "evidence": "observed photographs (weighted median of up to 6 frontal, unoccluded views)"}
    write_json(dst / f"facade_{k}.json", meta)
    log.info("facade %s: %dx%d, %d frames, coverage %.2f", k, nx, ny, len(used), covm.mean())
    return meta


def all_faces():
    return {k: facade(k) for k in FACES}
