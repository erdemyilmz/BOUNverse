"""Multi-video training dataset: a base W-frame dataset (TM pilot, RGBA transparent sky + clean plates) plus
frames from other videos registered by register_extra into the same calibrated frame.

Extra frames are
  * filtered: registration error < max_err px, >= min_obs 2D-3D observations;
  * de-duplicated by pose (a kept frame within dedupe_m metres and dedupe_deg degrees of heading drops the next);
  * split: every `val_every`-th kept frame becomes an independent validation view; its neighbours (+-val_gap kept
    frames) are dropped from training too, and nothing derived from validation frames enters training;
  * undistorted from their own OPENCV camera to a PINHOLE camera with the same fx, fy, cx, cy;
  * colour-normalised (optional): one per-channel gain per video (exposure + white balance), the median of per-frame
    fits against a render of a reference splat, using only frames within 30 deg of a pilot view;
  * masked with a masks/ file (0 = ignore): transient objects (Mask R-CNN), undistortion border, and bright
    unsaturated regions (overcast sky, snow, glare). Base frames keep alpha-sky and have no mask file.
Base images are hard-linked, not copied. New sparse points from the extended model are appended to the init cloud.

usage: python -m local_reconstruction.extra_dataset NAME BASE_DATASET REG_NAME [--prefixes KM,HW] [--normalise REF.spz]
"""
from __future__ import annotations

import argparse
import os
import shutil
from pathlib import Path

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

from common import DATA_DIR, read_json, write_json
from atlas_refined import geometry as g
from atlas_refined import masks as M
from local_reconstruction import extra_cams as XC

ROOT = DATA_DIR / "local_reconstruction"


def bright_mask(bgr, v_min=0.80, s_max=0.14):
    """1 where pixels are bright and unsaturated (overcast sky, snow, specular glare)."""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV_FULL).astype(np.float32) / 255
    m = ((hsv[..., 2] >= v_min) & (hsv[..., 1] <= s_max)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    return cv2.dilate(m, np.ones((7, 7), np.uint8))


def veg_mask(bgr, s_min=0.22, v_min=0.12):
    """1 on green vegetation (leaves, ivy, grass): its appearance changes with the season between the videos."""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV_FULL).astype(np.float32)
    h = hsv[..., 0] * 360 / 256
    m = ((h > 60) & (h < 170) & (hsv[..., 1] / 255 >= s_min) & (hsv[..., 2] / 255 >= v_min)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    return cv2.dilate(m, np.ones((9, 9), np.uint8))


def novelty(c):
    """(heading difference in degrees, distance in metres) to the nearest pilot camera."""
    tc = np.array([g.cam_matrices(n)[1] for n in g.views().names])
    tf = np.array([g.cam_matrices(n)[0][2] for n in g.views().names])
    j = int(np.argmin(np.linalg.norm(tc - c["C"], axis=1)))
    return float(np.degrees(np.arccos(np.clip(tf[j] @ c["R_w2c"][2], -1, 1)))), float(np.linalg.norm(tc[j] - c["C"]))


def select(cams, max_err=2.0, min_obs=15, dedupe_m=0.2, dedupe_deg=5.0, val_every=12, val_gap=2,
           train_novel_deg=0.0, train_novel_m=1e9, train_novel_prefixes=("KM", "KM2")):
    """train_novel_*: for the low-resolution videos (train_novel_prefixes) keep a training frame only when it looks
    >= train_novel_deg away from, or stands >= train_novel_m from, the nearest pilot camera (forward views of the
    pilot's own surfaces at a third of its resolution blur them). Validation selection is unaffected."""
    ok = [c for c in cams if c["n_obs"] >= min_obs and np.isfinite(c["reproj_med_px"]) and c["reproj_med_px"] < max_err]
    ok.sort(key=lambda c: (c["prefix"], c["t_s"]))
    kept = []
    for c in ok:
        f = c["R_w2c"][2]
        dup = False
        for k in kept[-30:]:
            if k["prefix"] == c["prefix"] and np.linalg.norm(k["C"] - c["C"]) < dedupe_m and \
                    np.degrees(np.arccos(np.clip(k["R_w2c"][2] @ f, -1, 1))) < dedupe_deg:
                dup = True
                break
        if not dup:
            kept.append(c)
    train, val, drop = [], [], set()
    for pre in sorted({c["prefix"] for c in kept}):
        s = [c for c in kept if c["prefix"] == pre]
        vi = set(range(val_every // 2, len(s), val_every)) if val_every else set()
        near = {j for i in vi for j in range(i - val_gap, i + val_gap + 1)}
        for i, c in enumerate(s):
            if i in vi:
                val.append(c)
            elif i not in near:
                if train_novel_deg and pre in train_novel_prefixes:
                    dg, dm = novelty(c)
                    if dg < train_novel_deg and dm < train_novel_m:
                        continue
                train.append(c)
    return train, val, kept


def undistort(c, img, interp=cv2.INTER_LANCZOS4):
    p = c["camera"]["params"]
    K = np.array([[p[0], 0, p[2]], [0, p[1], p[3]], [0, 0, 1]])
    w, h = c["camera"]["w"], c["camera"]["h"]
    mx, my = cv2.initUndistortRectifyMap(K, np.array(p[4:8]), None, K, (w, h), cv2.CV_32FC1)
    return cv2.remap(img, mx, my, interp, borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def render_refs(cams, ref_spz, out: Path):
    """Render a reference splat at each extra camera (1280x720 viewport; intrinsics scaled to it)."""
    from atlas_refined import render as R
    url = R.stage_splat(ref_spz, "local_norm_ref.spz")
    rc = []
    for c in cams:
        p = c["camera"]["params"]
        s = 1280 / c["camera"]["w"]
        Rc2w = c["R_w2c"].T
        q = Rotation.from_matrix(Rc2w @ g.FLIP).as_quat()
        rc.append({"name": c["image"].replace("/", "__").replace(".jpg", ""), "position": (c["C"] + g.OFFSET).tolist(),
                   "quaternion": q.tolist(), "fx": p[0] * s, "fy": p[1] * s, "cx": p[2] * s, "cy": p[3] * s})
    R.render({"background": 0x9fc3e6, "splats": [{"url": url, "transform": {"position": g.OFFSET.tolist()}}]}, rc, out)
    (Path(R.PILOT_WEB) / "work" / "local_norm_ref.spz").unlink(missing_ok=True)
    return out


def fit_colour(img, ref, valid, min_frac=0.08, sigma=6):
    """Per-channel y = a x + b (img -> ref) by matching channel medians on blurred images over pixels both trust.
    Pixel regression is not used: the reference render is softer than the photo, which biases a towards 0.
    None when the overlap is small (the caller then uses the video's median)."""
    if valid.mean() < min_frac:
        return None
    v = cv2.erode(valid.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    if v.mean() < min_frac / 2:
        return None
    bi = cv2.GaussianBlur(img.astype(np.float32), (0, 0), sigma)[v]
    br = cv2.GaussianBlur(ref.astype(np.float32), (0, 0), sigma)[v]
    # gain only (exposure + white balance): the render's contrast is inflated by its own noise and floaters,
    # so matching spread over-sharpens; the median of each channel is robust to both
    return [(float(np.clip(np.median(br[:, ch]) / max(np.median(bi[:, ch]), 1.0), 0.6, 1.6)), 0.0) for ch in range(3)]


def export(name, base, reg, prefixes=("KM", "HW"), ref_spz=None, plate_spz=None, veg=True, **sel_kw):
    """plate_spz: instead of masks/ files, extra training frames become RGBA like the base frames: sky -> alpha 0,
    every other ignored pixel (people, vegetation, snow, glare, undistortion border) is replaced by a render of
    plate_spz from the same pose (a model trained with those pixels masked), feathered. No masks/ folder then."""
    d = ROOT / "datasets" / name
    if d.exists():
        shutil.rmtree(d)
    b = ROOT / "datasets" / base
    (d / "images").mkdir(parents=True); (d / "sparse/0").mkdir(parents=True)
    if not plate_spz:
        (d / "masks").mkdir()
    for p in (b / "images").glob("*.png"):
        os.link(p, d / "images" / p.name)                    # hard link: no extra disk
    cams = [c for c in XC.read(reg, prefixes) if c["prefix"] in prefixes]
    train, val, kept = select(cams, **sel_kw)
    fits = {}
    TM_C = np.array([g.cam_matrices(n)[1] for n in g.views().names])
    TM_F = np.array([g.cam_matrices(n)[0][2] for n in g.views().names])
    if ref_spz:
        rdir = ROOT / "extra/norm_renders" / name
        if rdir.exists():
            shutil.rmtree(rdir)
        render_refs(train + val, Path(ref_spz), rdir)
    if plate_spz:
        pdir = ROOT / "extra/plates" / name
        if pdir.exists():
            shutil.rmtree(pdir)
        render_refs(train, Path(plate_spz), pdir)          # validation frames never get plates
    cam_ids = {}
    cam_lines = [l for l in (b / "sparse/0/cameras.txt").read_text().splitlines() if l and l[0] != "#"]
    img_lines = [l for l in (b / "sparse/0/images.txt").read_text().splitlines() if l and l[0] != "#"]
    next_img = len(img_lines) + 1
    out_lines = [f"{l}\n\n" for l in img_lines]
    val_dir = ROOT / "extra/validation" / name
    if val_dir.exists():
        shutil.rmtree(val_dir)
    (val_dir / "images").mkdir(parents=True); (val_dir / "masks").mkdir()
    per_frame = []
    for split, group in (("train", train), ("val", val)):
        for c in group:
            pre = c["prefix"]
            key = (pre, tuple(c["camera"]["params"][:4]), c["camera"]["w"])
            if key not in cam_ids:
                cam_ids[key] = len(cam_lines) + 1
                p = c["camera"]["params"]
                cam_lines.append(f"{cam_ids[key]} PINHOLE {c['camera']['w']} {c['camera']['h']} {p[0]!r} {p[1]!r} {p[2]!r} {p[3]!r}")
            stem = c["image"].replace("/", "__").replace(".jpg", "")
            src = cv2.imread(str(XC.EX / "frames" / c["image"]))
            im = undistort(c, src)
            border = undistort(c, np.full(src.shape[:2], 255, np.uint8), cv2.INTER_NEAREST)
            tm = XC.EX / "masks_transient" / pre / (Path(c["image"]).stem + ".png")
            trans = undistort(c, cv2.imread(str(tm), cv2.IMREAD_GRAYSCALE), cv2.INTER_NEAREST) if tm.exists() \
                else np.full(src.shape[:2], 255, np.uint8)
            keep = (border > 0) & (trans > 0) & (bright_mask(im) == 0)
            if veg:
                keep &= veg_mask(im) == 0
            keep = cv2.erode(keep.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
            fit = None
            if ref_spz:
                ref = cv2.imread(str(ROOT / "extra/norm_renders" / name / f"{stem}.png"))
                ref = cv2.resize(ref, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_AREA)
                bg = np.abs(ref.astype(int) - [0xe6, 0xc3, 0x9f]).sum(-1) < 12
                fit = fit_colour(im, ref, keep & ~bg)
                # only views close to a pilot view feed the per-video estimate: elsewhere the reference render is
                # itself unreliable (that is what the new views are meant to fix)
                j = int(np.argmin(np.linalg.norm(TM_C - c["C"], axis=1)))
                if fit and float(TM_F[j] @ c["R_w2c"][2]) > np.cos(np.radians(30)):
                    fits.setdefault(pre, []).append(fit)
            per_frame.append({"stem": stem, "image": c["image"], "video": c["video"], "t_s": round(c["t_s"], 2),
                              "split": split, "C_W": [round(float(v), 3) for v in c["C"]],
                              "reproj_med_px": round(c["reproj_med_px"], 3), "n_obs": c["n_obs"], "fit": fit,
                              "R_w2c": np.round(c["R_w2c"], 9).tolist(),
                              "pinhole": [c["camera"]["w"], c["camera"]["h"]] + c["camera"]["params"][:4],
                              "_im": im, "_keep": keep, "_c": c,
                              "_sky": (M.sky_mask(im) == 0) & (border > 0)})
    med = {pre: [tuple(float(x) for x in np.median([f[ch] for f in fl if f], axis=0)) for ch in range(3)]
           for pre, fl in fits.items() if any(fl)}
    for f in per_frame:
        im = f.pop("_im"); keep = f.pop("_keep"); c = f.pop("_c"); sky = f.pop("_sky")
        ab = med.get(c["prefix"])                     # one gain per video: consistent across its frames
        if ab:
            im = np.clip(im.astype(np.float32) * [a for a, _ in ab] + [bb for _, bb in ab], 0, 255).astype(np.uint8)
            f["fit_used"] = "video_median"
        tgt = d if f["split"] == "train" else val_dir
        if plate_spz and f["split"] == "train":
            plate = cv2.resize(cv2.imread(str(ROOT / "extra/plates" / name / f"{f['stem']}.png")),
                               (im.shape[1], im.shape[0]), interpolation=cv2.INTER_AREA)
            rep = (~keep & ~sky).astype(np.uint8)
            empty = ((np.abs(plate.astype(int) - [0xe6, 0xc3, 0x9f]).sum(-1) < 12) & (rep > 0)).astype(np.uint8)
            if empty.any():
                plate[empty > 0] = cv2.inpaint(im, cv2.dilate(empty, np.ones((5, 5), np.uint8)), 7, cv2.INPAINT_TELEA)[empty > 0]
            wgt = np.maximum(cv2.GaussianBlur(rep.astype(np.float32), (0, 0), 2)[..., None], rep[..., None])
            im = (im * (1 - wgt) + plate * wgt).round().astype(np.uint8)
            cv2.imwrite(str(tgt / "images" / f"{f['stem']}.png"), np.dstack([im, np.where(sky, 0, 255).astype(np.uint8)]))
            f["plated_fraction"] = round(float(rep.mean()), 3)
            f["sky_fraction"] = round(float(sky.mean()), 3)
        else:
            cv2.imwrite(str(tgt / "images" / f"{f['stem']}.png"), im)
            cv2.imwrite(str(tgt / "masks" / f"{f['stem']}.png"), np.where(keep, 255, 0).astype(np.uint8))
        f["kept_fraction"] = round(float(keep.mean()), 3)
        if f["split"] == "train":
            R, C = c["R_w2c"], c["C"]
            t = -R @ C
            qx, qy, qz, qw = Rotation.from_matrix(R).as_quat()
            key = (c["prefix"], tuple(c["camera"]["params"][:4]), c["camera"]["w"])
            out_lines.append(f"{next_img} {qw:.12f} {qx:.12f} {qy:.12f} {qz:.12f} {t[0]:.9f} {t[1]:.9f} {t[2]:.9f} "
                             f"{cam_ids[key]} {f['stem']}.png\n\n")
            next_img += 1
    (d / "sparse/0/cameras.txt").write_text("\n".join(cam_lines) + "\n")
    (d / "sparse/0/images.txt").write_text("".join(out_lines))
    # init cloud: base points + points the extended model triangulated from the new videos
    base_pts = (b / "sparse/0/points3D.txt").read_text()
    n0 = sum(1 for l in base_pts.splitlines() if l)
    rows = [l.split() for l in (XC.EX / "colmap" / reg / "sparse_txt/points3D.txt").read_text().splitlines() if l and l[0] != "#"]
    img_names = {}
    for l in [l for l in (XC.EX / "colmap" / reg / "sparse_txt/images.txt").read_text().splitlines() if l and l[0] != "#"][0::2]:
        p = l.split(); img_names[int(p[0])] = p[9]
    new = []
    for r in rows:
        ids = [img_names.get(int(r[i])) for i in range(8, len(r), 2)]
        if float(r[7]) < 2.0 and len(ids) >= 3 and any(n and not n.startswith("TMs") for n in ids) \
                and sum(1 for n in ids if n and n.startswith("TMs")) == 0:
            new.append(r)
    X = g.colmap_to_W(np.array([[float(r[1]), float(r[2]), float(r[3])] for r in new])) if new else np.zeros((0, 3))
    extra = "".join(f"{n0 + j} {x:.6f} {y:.6f} {z:.6f} {r[4]} {r[5]} {r[6]} 0\n" for j, ((x, y, z), r) in enumerate(zip(X, new), 1))
    (d / "sparse/0/points3D.txt").write_text(base_pts + extra)
    info = read_json(b / "dataset.json")
    info.update({"name": name, "base_dataset": base, "registration": reg, "extra_prefixes": list(prefixes),
                 "extra_train_frames": sum(1 for f in per_frame if f["split"] == "train"),
                 "extra_validation_frames": sum(1 for f in per_frame if f["split"] == "val"),
                 "extra_points_added": len(new), "plates": str(plate_spz) if plate_spz else None, "vegetation_masked": veg, "colour_reference": str(ref_spz) if ref_spz else None,
                 "colour_video_median": {k: v for k, v in med.items()},
                 "masks_note": "masks/ only for extra frames (0 = ignore: transient objects, undistortion border, "
                               "bright unsaturated sky/snow/glare); base frames use RGBA transparent sky",
                 "validation_dir": str(val_dir), "selection": sel_kw, "extra_frames": per_frame})
    write_json(d / "dataset.json", info)
    write_json(val_dir / "validation.json", {"dataset": name, "frames": [f for f in per_frame if f["split"] == "val"]})
    return d, info


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("name"); ap.add_argument("base"); ap.add_argument("reg")
    ap.add_argument("--prefixes", default="KM,HW")
    ap.add_argument("--normalise")
    ap.add_argument("--plates")
    ap.add_argument("--no-veg", action="store_true")
    ap.add_argument("--val-every", type=int, default=12)
    ap.add_argument("--novel-deg", type=float, default=0.0)
    a = ap.parse_args()
    d, info = export(a.name, a.base, a.reg, tuple(a.prefixes.split(",")), a.normalise, a.plates, not a.no_veg,
                     val_every=a.val_every, train_novel_deg=a.novel_deg)
    print(d, "extra train", info["extra_train_frames"], "val", info["extra_validation_frames"],
          "points+", info["extra_points_added"], "median fits", info["colour_video_median"])
