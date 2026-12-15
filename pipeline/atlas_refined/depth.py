"""Bring Atlas depth into the COLMAP-posed world W and check it.

Per images2PosedRGBD chunk:
  1. similarity Atlas -> W from camera centres (Umeyama), rms in metres; rotation agreement per frame.
  2. depth warped from Atlas's intrinsics to the calibrated K (same camera centre and rotation), x chunk scale.
  3. per-frame scale check against the COLMAP sparse points the frame observes (median ratio, robust spread).
  4. cross-view check: each depth map is reprojected into its neighbours; pixels that disagree by >8 % with
     both neighbours are set to NaN (no geometry) together with masked sky.
Outputs data/atlas_refined/depth/<frame>.exr (float32 linear z-depth in W units, NaN = no geometry),
.../confidence/<frame>.png and depth_report.json.
"""
from __future__ import annotations

import os

os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from scipy.spatial.transform import Rotation  # noqa: E402

from architecture.views import _umeyama  # noqa: E402
from common import log, read_json, write_json  # noqa: E402
from atlas_refined import exr, geometry as g  # noqa: E402
from atlas_refined.atlas_ops import OPS  # noqa: E402
from atlas_refined.select import OUT, H, W  # noqa: E402
from enhancement.atlas.client import DOWNLOAD_DIR  # noqa: E402


def read_exr(path) -> np.ndarray:
    return exr.read(path)


def write_exr(path, d):
    return exr.write(path, d)


def _atlas_c2w(cam):
    q = cam["extrinsics"]["quaternion"]
    R = Rotation.from_quat(q).as_matrix()
    if cam["extrinsics"].get("coordinateSystem", "rub") == "rub":
        R = R @ g.FLIP                     # -> RDF camera axes
    return R, np.array(cam["extrinsics"]["position"])


def _warp_to_K(d, intr, dR=None, is_depth=True):
    """Resample a depth/confidence map from the Atlas camera (its intrinsics, rotation offset dR = R_mine^T R_atlas
    = Atlas axes -> calibrated axes) onto the calibrated camera (nearest, NaN-safe). Depth is converted to the calibrated z-axis."""
    u, v = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    r = np.stack([(u - g.CX) / g.FX, (v - g.CY) / g.FY, np.ones_like(u)], -1)
    ra = r @ (np.eye(3) if dR is None else dR)          # rows: r^T dR = (dR^T r)^T  -> ray in Atlas camera axes
    ua = (ra[..., 0] / ra[..., 2] * intr["fx"] + intr["cx"]).astype(np.float32)
    va = (ra[..., 1] / ra[..., 2] * intr["fy"] + intr["cy"]).astype(np.float32)
    out = cv2.remap(d, ua, va, cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=np.nan)
    if is_depth:
        out = out / ra[..., 2]                            # z_atlas = ra_z * z_mine
    return out


def _backproject(name, d):
    R, C = g.cam_matrices(name)
    u, v = np.meshgrid(np.arange(W), np.arange(H))
    x = (u - g.CX) / g.FX * d
    y = (v - g.CY) / g.FY * d
    P = np.stack([x, y, d], -1).reshape(-1, 3)
    return P @ R + C                     # camera -> W (R is w2c)


def build() -> dict:
    chunks = read_json(OUT / "pose_chunks.json")
    ids, X, err, tl = g.points3d()
    idmap = {k: i for i, k in enumerate(ids)}
    obs = g.observations()
    (OUT / "depth").mkdir(exist_ok=True)
    (OUT / "confidence").mkdir(exist_ok=True)
    rep = {"chunks": {}, "frames": {}}
    raw = {}
    for cname, names in chunks.items():
        fr = read_json(OPS / cname / "posed_frames.json")
        A = np.array([_atlas_c2w(f["camera"])[1] for f in fr])
        Cw = np.array([g.cam_matrices(n)[1] for n in names])
        # chunk rotation by rotation averaging (a near-straight path leaves the roll about it undetermined by
        # camera centres alone), then scale/translation from the centres with that rotation fixed
        Mr = sum(np.linalg.inv(g.cam_matrices(n)[0]) @ _atlas_c2w(f["camera"])[0].T for n, f in zip(names, fr))
        U, _, Vt = np.linalg.svd(Mr)
        Rs = U @ np.diag([1, 1, np.linalg.det(U @ Vt)]) @ Vt
        Am, Cm = A.mean(0), Cw.mean(0)
        RA = (Rs @ (A - Am).T).T
        s = float(((Cw - Cm) * RA).sum() / (RA ** 2).sum())
        T = Cm - s * Rs @ Am
        res = np.linalg.norm((s * (Rs @ A.T)).T + T - Cw, axis=1)
        angs, fxr = [], []
        for n, f in zip(names, fr):
            Ra, _ = _atlas_c2w(f["camera"])
            Rw2c, _ = g.cam_matrices(n)
            dR = Rw2c @ (Rs @ Ra)                         # Atlas camera axes -> calibrated camera axes
            angs.append(float(np.degrees(Rotation.from_matrix(dR).magnitude())))
            intr = f["camera"]["intrinsics"]
            fxr.append(intr["fx"] / g.FX)
            d = read_exr(DOWNLOAD_DIR / f"{f['depth']['depthAsset']['assetId']}.exr")
            assert d.shape == (H, W), d.shape
            dK = _warp_to_K(d, intr, dR) * s
            conf = None
            if f["depth"].get("confidenceAsset"):
                cp = DOWNLOAD_DIR / f"{f['depth']['confidenceAsset']['assetId']}.png"
                conf = _warp_to_K(cv2.imread(str(cp), cv2.IMREAD_GRAYSCALE).astype(np.float32), intr, dR, False)
            raw[n] = (dK, conf)
        rep["chunks"][cname] = {"frames": len(names), "scale_atlas_to_W": float(s),
                                "centre_rms_W": float(np.sqrt((res ** 2).mean())),
                                "centre_max_W": float(res.max()),
                                "rotation_disagreement_deg_median": float(np.median(angs)),
                                "rotation_disagreement_deg_max": float(np.max(angs)),
                                "fx_atlas_over_calibrated_median": float(np.median(fxr))}
        log.info("chunk %s: scale %.3f, centre rms %.3f, rot median %.2f deg, fx ratio %.3f", cname, s,
                 rep["chunks"][cname]["centre_rms_W"], np.median(angs), np.median(fxr))
    # per-frame scale against COLMAP points
    names = list(raw)
    for n in names:
        d, _ = raw[n]
        uv, pid = obs[n]
        keep = np.array([p in idmap for p in pid])
        uv, pid = uv[keep], pid[keep]
        P = X[[idmap[p] for p in pid]]
        good = (err[[idmap[p] for p in pid]] < 1.5) & (tl[[idmap[p] for p in pid]] >= 3)
        _, z = g.project(n, P[good])
        ui = np.clip(np.round(uv[good]).astype(int), 0, [W - 1, H - 1])
        da = d[ui[:, 1], ui[:, 0]]
        ok = np.isfinite(da) & (z > 0.3) & (da > 0.3)
        lr = np.log(z[ok] / da[ok])
        med = float(np.median(lr)) if ok.sum() > 20 else 0.0
        mad = float(np.median(np.abs(lr - med)) * 1.4826) if ok.sum() > 20 else None
        rep["frames"][n] = {"sparse_points": int(ok.sum()), "scale_vs_colmap": float(np.exp(med)),
                            "log_ratio_robust_sd": mad,
                            "share_within_10pct": float((np.abs(lr - med) < 0.0953).mean()) if ok.sum() else None}
    # apply the per-frame correction (consistent geometry with the COLMAP cameras)
    for n in names:
        d, c = raw[n]
        raw[n] = (d * rep["frames"][n]["scale_vs_colmap"], c)
    # cross-view consistency with the previous/next frame
    for k, n in enumerate(names):
        d, conf = raw[n]
        sky = cv2.imread(str(OUT / "masks" / n.replace(".jpg", ".png")), cv2.IMREAD_GRAYSCALE) == 0
        bad_votes = np.zeros(H * W, int)
        votes = np.zeros(H * W, int)
        P = _backproject(n, d)
        for j in (k - 2, k - 1, k + 1, k + 2):
            if not 0 <= j < len(names):
                continue
            m = names[j]
            uv, z = g.project(m, P)
            ui = np.round(uv).astype(int)
            inside = (ui[:, 0] >= 0) & (ui[:, 0] < W) & (ui[:, 1] >= 0) & (ui[:, 1] < H) & (z > 0.3) & np.isfinite(z)
            dm = np.full(len(z), np.nan, np.float32)
            dm[inside] = raw[m][0][ui[inside, 1], ui[inside, 0]]
            valid = inside & np.isfinite(dm)
            rel = np.abs(dm - z) / np.maximum(z, 1e-3)
            votes += valid
            bad_votes += valid & (rel > 0.08) & (dm > z)  # neighbour sees *further*: this depth is a floater
        bad = ((bad_votes >= 2) & (bad_votes * 2 > votes)).reshape(H, W)
        out = d.copy()
        out[sky | bad | ~np.isfinite(out) | (out <= 0)] = np.nan
        write_exr(OUT / "depth" / n.replace(".jpg", ".exr"), out)
        cimg = np.where(np.isfinite(out), conf if conf is not None else 255, 0)
        cimg = np.nan_to_num(cimg, nan=0)
        cv2.imwrite(str(OUT / "confidence" / n.replace(".jpg", ".png")), np.clip(cimg, 0, 255).astype(np.uint8))
        rep["frames"][n].update({"nan_share": float(np.isnan(out).mean()), "sky_share": float(sky.mean()),
                                 "inconsistent_share": float(bad.mean())})
    fr = rep["frames"].values()
    sc = np.array([f["scale_vs_colmap"] for f in fr])
    rep["summary"] = {"frames": len(names),
                      "per_frame_scale_vs_colmap_pct": np.percentile(sc, [5, 50, 95]).round(4).tolist(),
                      "robust_log_sd_median": float(np.median([f["log_ratio_robust_sd"] for f in fr if f["log_ratio_robust_sd"] is not None])),
                      "within_10pct_median": float(np.median([f["share_within_10pct"] for f in fr if f["share_within_10pct"] is not None])),
                      "inconsistent_share_median": float(np.median([f["inconsistent_share"] for f in fr]))}
    write_json(OUT / "depth_report.json", rep)
    log.info("depth summary %s", rep["summary"])
    return rep
