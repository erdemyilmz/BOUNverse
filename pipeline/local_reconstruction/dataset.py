"""Export a COLMAP-text dataset for local Gaussian-splat trainers (Brush, gsplat, nerfstudio) directly in the
georeferenced W frame of the refined pilot (W = GIS-corrected campus local - [168, -13, 75], metric, y-up).

Training on W-frame poses means the trained splat needs no post-transform: it drops into the same place as the Atlas
C2 / hybrid candidates (frontend transform = translation OFFSET). Cameras are the 1280x720 undistorted PINHOLE grid
used for Atlas (fx, fy, cx=640, cy=360); poses come from the calibrated COLMAP model through geometry.cam_matrices.
The 13 held-out validation frames are never written to a training dataset.

usage: python -m local_reconstruction.dataset NAME [--frames train|train+dense] [--no-masks] [--max-points N]
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

from common import DATA_DIR, read_json, write_json
from atlas_refined import geometry as g
from atlas_refined.select import OUT as REFINED, H, W

ROOT = DATA_DIR / "local_reconstruction"


def colmap_points(err_max=2.0, track_min=2):
    """COLMAP sparse points in W with their colours (init for the trainer)."""
    rows = [l.split() for l in (g.views().ws / "dense/sparse_txt/points3D.txt").read_text().splitlines()
            if l and l[0] != "#"]
    X = g.colmap_to_W(np.array([[float(r[1]), float(r[2]), float(r[3])] for r in rows]))
    rgb = np.array([[int(r[4]), int(r[5]), int(r[6])] for r in rows])
    err = np.array([float(r[7]) for r in rows])
    tl = np.array([(len(r) - 8) // 2 for r in rows])
    keep = (err < err_max) & (tl >= track_min)
    return X[keep], rgb[keep]


def held_out_windows(sel):
    t = lambda n: int(n.split("_t")[1][:8]) / 1000
    return [t(n) for n in sel["validation"]], sel["window_s"], t


def frame_list(mode: str):
    """[(name, image_path, mask_path|None, pixel_shift)]. 'train' = the 144 Atlas training frames.
    'train+dense' adds every calibrated COLMAP frame that is not inside a held-out window (+-1 window)."""
    sel = read_json(REFINED / "selection.json")
    out = [(n, REFINED / "frames" / n.replace(".jpg", ".png"), REFINED / "masks_v2" / n.replace(".jpg", ".png"), None)
           for n in sel["train"]]
    if mode == "train+dense":
        val_t, win, t = held_out_windows(sel)
        have = {n for n, *_ in out}
        for n in g.views().names:
            if n in have or n in sel["validation"]:
                continue
            if min(abs(t(n) - v) for v in val_t) < win:          # neighbours of a held-out frame stay out
                continue
            out.append((n, g.views().ws / "dense/images" / n, None, (34.0, 5.5)))
    return out


def export(name: str, mode: str = "train", masks: bool = True, max_points: int | None = None,
           alpha_sky: bool = False, ignore_dir: Path | None = None,
           plate_dir: Path | None = None) -> Path:
    """masks=True: masks/ folder, masked pixels are ignored by the loss (sky stays unconstrained -> sky floaters).
    alpha_sky=True: sky (mask_v2 = 0) is written as alpha 0 in RGBA images, so the trainer must make the sky
    transparent (Brush matches input transparency); ignore_dir: extra per-frame masks (0 = ignore, e.g. people),
    applied as a masks/ folder together with alpha_sky."""
    d = ROOT / "datasets" / name
    if d.exists():
        shutil.rmtree(d)
    (d / "images").mkdir(parents=True)
    (d / "sparse/0").mkdir(parents=True)
    n_plated = 0
    if (masks and not alpha_sky) or (ignore_dir and not plate_dir):
        (d / "masks").mkdir()
    frames = frame_list(mode)
    from atlas_refined import masks as M
    img_lines = []
    for i, (n, src, msk, shift) in enumerate(frames, 1):
        stem = n.replace(".jpg", "")
        im = cv2.imread(str(src))
        if shift is not None:                                    # dense 1348x731 grid -> the 1280x720 crop
            im = cv2.warpAffine(im, np.float32([[1, 0, -shift[0]], [0, 1, -shift[1]]]), (W, H),
                                flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)
        assert im.shape[:2] == (H, W), (n, im.shape)
        m = cv2.imread(str(msk), cv2.IMREAD_GRAYSCALE) if msk is not None else M.sky_mask(im)
        ign = None
        if ignore_dir is not None and (ignore_dir / f"{stem}.png").exists():
            ign = cv2.imread(str(ignore_dir / f"{stem}.png"), cv2.IMREAD_GRAYSCALE)
        if plate_dir is not None and ign is not None and (ign == 0).any():
            plate = cv2.imread(str(plate_dir / f"{stem}.png"))
            # where the masked model has nothing (render = background colour) fall back to image inpainting
            empty = ((np.abs(plate.astype(int) - [0xe6, 0xc3, 0x9f]).sum(-1) < 12) & (ign == 0)).astype(np.uint8)
            if empty.any():
                plate[empty > 0] = cv2.inpaint(im, cv2.dilate(empty, np.ones((5, 5), np.uint8)), 7, cv2.INPAINT_TELEA)[empty > 0]
            wgt = cv2.GaussianBlur((ign == 0).astype(np.float32), (0, 0), 3)[..., None]
            wgt = np.maximum(wgt, (ign == 0)[..., None])
            im = (im * (1 - wgt) + plate * wgt).round().astype(np.uint8)
            n_plated += 1
        if alpha_sky:
            im = np.dstack([im, m])
        cv2.imwrite(str(d / "images" / f"{stem}.png"), im)
        if masks and not alpha_sky:
            cv2.imwrite(str(d / "masks" / f"{stem}.png"), m if ign is None else np.minimum(m, ign))
        elif ignore_dir is not None and plate_dir is None:
            cv2.imwrite(str(d / "masks" / f"{stem}.png"), ign if ign is not None else np.full((H, W), 255, np.uint8))
        R, C = g.cam_matrices(n)                                 # W -> camera (RDF = COLMAP convention), centre
        t = -R @ C
        qx, qy, qz, qw = Rotation.from_matrix(R).as_quat()
        img_lines += [f"{i} {qw:.12f} {qx:.12f} {qy:.12f} {qz:.12f} {t[0]:.9f} {t[1]:.9f} {t[2]:.9f} 1 {stem}.png", ""]
    (d / "sparse/0/cameras.txt").write_text(f"1 PINHOLE {W} {H} {g.FX!r} {g.FY!r} {g.CX!r} {g.CY!r}\n")
    (d / "sparse/0/images.txt").write_text("\n".join(img_lines) + "\n")
    X, rgb = colmap_points()
    if max_points and len(X) > max_points:
        k = np.random.default_rng(0).choice(len(X), max_points, replace=False)
        X, rgb = X[k], rgb[k]
    (d / "sparse/0/points3D.txt").write_text("".join(
        f"{j} {x:.6f} {y:.6f} {z:.6f} {r} {gg} {b} 0\n" for j, ((x, y, z), (r, gg, b)) in enumerate(zip(X, rgb), 1)))
    info = {"plates": str(plate_dir) if plate_dir else None, "plated_frames": n_plated, "alpha_sky": alpha_sky, "ignore_masks": str(ignore_dir) if ignore_dir else None, "name": name, "frame": "W (campus local - [168,-13,75]); metric, y-up", "mode": mode, "masks": masks,
            "frames": len(frames), "masked_frames_sky_only": sum(1 for f in frames if f[2] is None) if masks else 0,
            "points": int(len(X)), "intrinsics": {"model": "PINHOLE", "w": W, "h": H, "fx": g.FX, "fy": g.FY, "cx": g.CX, "cy": g.CY},
            "held_out_excluded": read_json(REFINED / "selection.json")["validation"]}
    write_json(d / "dataset.json", info)
    return d


def verify(name: str, n: int = 6) -> dict:
    """Reprojection check of the exported poses: COLMAP observations vs projected W points (pixels)."""
    d = ROOT / "datasets" / name
    lines = [l for l in (d / "sparse/0/images.txt").read_text().splitlines() if l]
    ids, X, *_ = g.points3d()
    pos = {int(i): k for k, i in enumerate(ids)}
    obs = g.observations()
    res = {}
    for l in lines[:: max(1, len(lines) // n)][:n]:
        p = l.split()
        q = np.array([float(v) for v in p[1:5]])
        t = np.array([float(v) for v in p[5:8]])
        R = Rotation.from_quat([q[1], q[2], q[3], q[0]]).as_matrix()
        nm = p[9].replace(".png", ".jpg")
        uv, pid = obs[nm]
        k = [j for j, x in enumerate(pid) if int(x) in pos]
        P = X[[pos[int(pid[j])] for j in k]]
        c = P @ R.T + t
        pr = np.column_stack([g.FX * c[:, 0] / c[:, 2] + g.CX, g.FY * c[:, 1] / c[:, 2] + g.CY])
        e = np.linalg.norm(pr - uv[k], axis=1)
        res[nm] = {"n": len(k), "median_px": round(float(np.median(e)), 3), "p90_px": round(float(np.percentile(e, 90)), 3)}
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--frames", default="train", choices=["train", "train+dense"])
    ap.add_argument("--no-masks", action="store_true")
    ap.add_argument("--max-points", type=int)
    ap.add_argument("--alpha-sky", action="store_true")
    ap.add_argument("--ignore-dir")
    ap.add_argument("--plate-dir")
    a = ap.parse_args()
    d = export(a.name, a.frames, not a.no_masks, a.max_points, a.alpha_sky, Path(a.ignore_dir) if a.ignore_dir else None,
               Path(a.plate_dir) if a.plate_dir else None)
    print(d, read_json(d / "dataset.json")["frames"], "frames")
    print(verify(a.name))
