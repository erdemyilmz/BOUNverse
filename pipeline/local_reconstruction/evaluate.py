"""Evaluation of local splats against the Atlas reconstructions with the same renderer (Spark, headless) and the
same metrics as the refined pilot.

Per representation LABEL (an SPZ in the W frame):
  heldout  - the 13 held-out photographs (never trained on): PSNR / SSIM over the full frame (as the pilot) and
             over non-sky pixels (sky mask of the photo), split Güney Meydan (< 452 s) / passage (>= 452 s);
             render sharpness (Laplacian variance) vs photo.
  designed - the 10 designed QA views (close-ups of Hamlin stone / Washburn entrance, reverse views, oblique).
  extraval - independent validation photographs from the other videos (extra_dataset), masked PSNR / SSIM, split
             forward / oblique / reverse relative to the pilot walk.
  route    - continuous walking routes through the passage: forward, reverse (walking back facing backwards) and
             both 3 m to the side; sharpness, holes, frame-to-frame change.
  sweep    - 4 anchors x sideways 0/3/8/15 m + turns 90/180 (free movement); sharpness and hole share
             (pixels left at the background colour).
  floaters - opaque splats inside the walked tube (where the camera physically passed, so nothing can be there),
             near-camera splats, statistics from atlas_refined.clean.stats.
  alignment- signed distance of opaque wall splats from the GIS footprints of Hamlin and Washburn (1-9 m above
             ground, within 3 m of the facade) and of ground splats from the corrected terrain under the walk.
Results: data/local_reconstruction/eval/<LABEL>/... and eval/metrics.json (merged per label).
usage: python -m local_reconstruction.evaluate LABEL=path.spz [...] [--only heldout,designed,sweep,geom]
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import cv2
import numpy as np
from scipy.spatial import cKDTree

from common import CAMPUS_DIR, DATA_DIR, read_json, write_json
from atlas_refined import compare as C, geometry as g, masks as M, render as R, spz
from scipy.spatial.transform import Rotation
from atlas_refined.select import OUT as REFINED

EVAL = DATA_DIR / "local_reconstruction" / "eval"
BG = 0x9fc3e6
BG_BGR = np.array([0xe6, 0xc3, 0x9f])
SEAM_T = 452.0


def _t(name):
    return int(name.split("_t")[1][:8]) / 1000


ANCHORS = ["TMsyf4WBJ9Q_t00411000.jpg", "TMsyf4WBJ9Q_t00439333.jpg", "TMsyf4WBJ9Q_t00466333.jpg", "TMsyf4WBJ9Q_t00483333.jpg"]


def qa_sweep_cams():
    """Same free-movement cameras as atlas_refined/render/qa_sweep.py."""
    out = []
    for a in ANCHORS:
        c = R.cam_local(a)
        q = Rotation.from_quat(c["quaternion"])
        right = q.apply([1, 0, 0]); right[1] = 0; right /= np.linalg.norm(right)
        for off in (0, 3, 8, 15):
            out.append({**c, "name": f"{a[13:21]}_side{off:02d}m", "position": (np.array(c["position"]) + right * off).tolist()})
        for turn in (90, 180):
            out.append({**c, "name": f"{a[13:21]}_turn{turn}", "quaternion": (Rotation.from_euler("y", turn, degrees=True) * q).as_quat().tolist()})
    return out


def route_cams(step_m=1.0, t0=440.0, t1=500.0):
    """Continuous walking routes through the passage region (pilot walk 440-500 s): the walk itself (forward),
    the same line walked back facing backwards (reverse), and both offset 3 m to the right of the walk direction.
    Eye height and pitch follow the pilot cameras; heading is the direction of motion, so turns are smooth."""
    names = [n for n in g.views().names if t0 <= _t(n) <= t1]
    C = np.array([g.cam_matrices(n)[1] for n in names])
    k = np.ones(9) / 9
    Cs = np.column_stack([np.convolve(np.pad(C[:, i], 4, mode="edge"), k, "valid") for i in range(3)])
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Cs[:, [0, 2]], axis=0), axis=1))]
    s = np.arange(0, seg[-1], step_m)
    P = np.column_stack([np.interp(s, seg, Cs[:, i]) for i in range(3)])
    out = []
    for name, rev, side in (("fwd", False, 0), ("rev", True, 0), ("fwd_r3", False, 3), ("rev_r3", True, 3)):
        Q = P[::-1] if rev else P
        for i in range(len(Q)):
            d = Q[min(i + 2, len(Q) - 1)] - Q[max(i - 2, 0)]
            d[1] = 0; d /= np.linalg.norm(d)
            right = np.array([-d[2], 0, d[0]])                       # y-up: right of the walking direction
            pos = Q[i] + right * side + g.OFFSET
            fwd = d * np.cos(np.radians(-5)) + np.array([0, np.sin(np.radians(-5)), 0])   # 5 deg down
            z = -fwd / np.linalg.norm(fwd)                            # RUB: camera looks along -z
            x = np.cross([0, 1, 0], z); x /= np.linalg.norm(x)
            y = np.cross(z, x)
            q = Rotation.from_matrix(np.column_stack([x, y, z])).as_quat()
            out.append({"name": f"{name}_{i:03d}", "position": pos.tolist(), "quaternion": q.tolist(),
                        "fx": g.FX, "fy": g.FY, "cx": g.CX, "cy": g.CY})
    return out


def route(label: str, path: Path | None) -> dict:
    """Sharpness, transparent-hole share and frame-to-frame change along the routes (lower change = steadier)."""
    out = EVAL / label / "route"
    cams = route_cams()
    if path is not None:
        R.render(_setup(path, label), cams, out)
    res = {}
    for key in ("fwd", "rev", "fwd_r3", "rev_r3"):
        fr = [cv2.imread(str(out / f"{c['name']}.png")) for c in cams if c["name"].rsplit("_", 1)[0] == key]
        gr = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in fr]
        sharp = [float(cv2.Laplacian(x, cv2.CV_64F).var()) for x in gr]
        holes = [float((np.abs(f.astype(int) - BG_BGR).sum(-1) < 6).mean()) for f in fr]
        small = [cv2.resize(x, (320, 180), interpolation=cv2.INTER_AREA).astype(np.float32) for x in gr]
        change = [float(np.abs(a - b).mean()) for a, b in zip(small[:-1], small[1:])]
        res[key] = {"frames": len(fr), "sharpness": round(float(np.mean(sharp)), 1), "hole_share": round(float(np.mean(holes)), 4),
                    "frame_change_mean": round(float(np.mean(change)), 2), "frame_change_p95": round(float(np.percentile(change, 95)), 2)}
    return res


def _setup(path: Path, label: str) -> dict:
    url = R.stage_splat(path, f"local_{label}.spz")
    return {"background": BG, "splats": [{"url": url, "transform": {"position": g.OFFSET.tolist()}}]}


def heldout(label: str, path: Path | None) -> dict:
    sel = read_json(REFINED / "selection.json")
    out = EVAL / label / "heldout"
    if path is not None:
        R.render(_setup(path, label), [R.cam_local(n) for n in sel["validation"]], out)
    rows = {}
    for n in sel["validation"]:
        stem = n.replace(".jpg", "")
        a = cv2.imread(str(out / f"{stem}.png"))
        b = cv2.imread(str(REFINED / "frames" / f"{stem}.png"))
        full = R.metrics(a, b, None)
        nonsky = R.metrics(a, b, M.sky_mask(b) > 0)
        rows[stem] = {"t": _t(n), "psnr": full["psnr"], "ssim": full["ssim"], "psnr_nonsky": nonsky["psnr"],
                      "ssim_nonsky": nonsky["ssim"], "sharpness_render": full["sharpness_render"],
                      "sharpness_photo": full["sharpness_photo"]}
    def agg(f):
        r = [v for v in rows.values() if f(v["t"])]
        return {k: round(float(np.mean([x[k] for x in r])), 4) for k in r[0] if k != "t"} | {"n": len(r)}
    return {"per_frame": rows, "all": agg(lambda t: True), "guney_meydan": agg(lambda t: t < SEAM_T),
            "passage": agg(lambda t: t >= SEAM_T)}


def designed(label: str, path: Path | None) -> dict:
    out = EVAL / label / "designed"
    if path is not None:
        R.render(_setup(path, label), C.designed(), out)
    res = {}
    for c in C.designed():
        im = cv2.imread(str(out / f"{c['name']}.png"))
        gr = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        res[c["name"]] = {"sharpness": round(float(cv2.Laplacian(gr, cv2.CV_64F).var()), 1),
                          "hole_share": round(float((np.abs(im.astype(int) - BG_BGR).sum(-1) < 6).mean()), 4)}
    return res


def sweep(label: str, path: Path | None) -> dict:
    out = EVAL / label / "sweep"
    cams = qa_sweep_cams()
    if path is not None:
        R.render(_setup(path, label), cams, out)
    res = {}
    for c in cams:
        im = cv2.imread(str(out / f"{c['name']}.png"))
        gr = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        res[c["name"]] = {"sharpness": round(float(cv2.Laplacian(gr, cv2.CV_64F).var()), 1),
                          "hole_share": round(float((np.abs(im.astype(int) - BG_BGR).sum(-1) < 6).mean()), 4)}
    summ = {}
    for key in ("side00m", "side03m", "side08m", "side15m", "turn90", "turn180"):
        v = [r for k, r in res.items() if k.endswith(key)]
        summ[key] = {"sharpness": round(float(np.mean([x["sharpness"] for x in v])), 1),
                     "hole_share": round(float(np.mean([x["hole_share"] for x in v])), 4)}
    return {"per_view": res, "summary": summ}


EXTRA_VAL = "mv_khw"          # fixed independent validation set (other videos), see extra_dataset.select


def extraval(label: str, path: Path | None, valset: str = EXTRA_VAL) -> dict:
    """Independent validation photographs from the other videos (never trained on, nor their +-2 neighbours):
    PSNR / SSIM over the pixels their mask keeps (no people, sky, snow, undistortion border), after the same per-video
    colour gain the training frames get. Split by heading relative to the nearest pilot camera."""
    vd = DATA_DIR / "local_reconstruction/extra/validation" / valset
    frames = read_json(vd / "validation.json")["frames"]
    out = EVAL / label / f"extraval_{valset}"
    cams = []
    for f in frames:
        w, h, fx, fy, cx, cy = f["pinhole"]
        s = 1280 / w
        q = Rotation.from_matrix(np.array(f["R_w2c"]).T @ g.FLIP).as_quat()
        cams.append({"name": f["stem"], "position": (np.array(f["C_W"]) + g.OFFSET).tolist(), "quaternion": q.tolist(),
                     "fx": fx * s, "fy": fy * s, "cx": cx * s, "cy": cy * s})
    if path is not None:
        R.render(_setup(path, label), cams, out)
    tc = np.array([g.cam_matrices(n)[1] for n in g.views().names])
    tf = np.array([g.cam_matrices(n)[0][2] for n in g.views().names])
    rows = {}
    for f in frames:
        b = cv2.imread(str(vd / "images" / f"{f['stem']}.png"))
        k = cv2.imread(str(vd / "masks" / f"{f['stem']}.png"), cv2.IMREAD_GRAYSCALE) > 0
        a = cv2.resize(cv2.imread(str(out / f"{f['stem']}.png")), (b.shape[1], b.shape[0]), interpolation=cv2.INTER_AREA)
        m = R.metrics(a, b, k)
        j = int(np.argmin(np.linalg.norm(tc - np.array(f["C_W"]), axis=1)))
        ang = float(np.degrees(np.arccos(np.clip(tf[j] @ np.array(f["R_w2c"])[2], -1, 1))))
        rows[f["stem"]] = {"video": f["video"], "heading_vs_pilot_deg": round(ang, 1), "psnr": m["psnr"], "ssim": m["ssim"],
                           "sharpness_render": m["sharpness_render"], "sharpness_photo": m["sharpness_photo"]}
    def agg(sel):
        r = [v for v in rows.values() if sel(v)]
        return {k: round(float(np.mean([x[k] for x in r])), 4) for k in ("psnr", "ssim", "sharpness_render")} | {"n": len(r)} if r else {"n": 0}
    return {"valset": valset, "per_frame": rows, "all": agg(lambda v: True),
            "forward_lt30": agg(lambda v: v["heading_vs_pilot_deg"] < 30),
            "oblique_30_90": agg(lambda v: 30 <= v["heading_vs_pilot_deg"] < 90),
            "reverse_ge90": agg(lambda v: v["heading_vs_pilot_deg"] >= 90)}


def geometry(path: Path) -> dict:
    from shapely.geometry import Point, Polygon
    from atlas_refined import clean
    sp = spz.read(path)
    L = sp.xyz + g.OFFSET                                    # campus local
    sc = np.exp(sp.log_scale).max(1)
    opaque = (sp.alpha > 0.5) & (sc < 0.5)
    cams = np.array([g.cam_matrices(n)[1] for n in g.views().names]) + g.OFFSET
    # walked tube: within 0.6 m (plan) of the camera path, from 0.4 m above the floor under the camera to 0.3 m above it
    tree = cKDTree(cams[:, [0, 2]])
    d, j = tree.query(L[:, [0, 2]], k=1)
    floor = cams[j, 1] - 1.24
    tube = (d < 0.6) & (L[:, 1] > floor + 0.4) & (L[:, 1] < cams[j, 1] + 0.3)
    near_cam = np.linalg.norm(L[:, None, :] - cams[None, ::10, :], axis=2).min(1) < 1.0 if len(L) < 3_000_000 else tube
    camp = read_json(CAMPUS_DIR / "campus.json")
    fps = {b["registryId"]: np.array(b["footprint"]) for b in camp["buildings"] if b.get("registryId") in ("BSC-021", "BSC-018")}
    from common import PROCESSED_DIR
    td = np.load(PROCESSED_DIR / "terrain_detail.npz")
    x0, z0, st, ny, nx = float(td["x0"]), float(td["z0"]), float(td["step"]), *td["y"].shape
    ins = (L[:, 0] > x0) & (L[:, 0] < x0 + st * (nx - 2)) & (L[:, 2] > z0) & (L[:, 2] < z0 + st * (ny - 2))
    ty = np.full(len(L), np.nan)
    ty[ins] = C.terrain_y(L[ins, 0], L[ins, 2])
    h = L[:, 1] - ty
    walls = {}
    for rid, fp in fps.items():
        P = Polygon(fp)
        ring = P.exterior
        cand = np.where(opaque & (h > 1) & (h < 9) & (np.abs(L[:, 0] - fp[:, 0].mean()) < 40) & (np.abs(L[:, 2] - fp[:, 1].mean()) < 40))[0]
        dist = np.array([ring.distance(Point(x, z)) * (-1 if P.contains(Point(x, z)) else 1) for x, z in L[cand][:, [0, 2]]])
        near = np.abs(dist) < 3
        # only facades seen from the walk (within 25 m of the camera path)
        seen = tree.query(L[cand][:, [0, 2]], k=1)[0] < 25
        k = near & seen
        walls[rid] = {"n": int(k.sum()), "signed_offset_m_p25_50_75": np.percentile(dist[k], [25, 50, 75]).round(3).tolist() if k.any() else None,
                      "abs_offset_median_m": round(float(np.median(np.abs(dist[k]))), 3) if k.any() else None}
    # ground under the walk: opaque splats within 3 m (plan) of the path and 0.7-2.2 m below the camera
    gmask = opaque & (d < 3) & (L[:, 1] < cams[j, 1] - 0.7) & (L[:, 1] > cams[j, 1] - 2.2)
    gr = L[gmask, 1] - ty[gmask]
    return {"stats": clean.stats(path), "walked_tube_opaque_splats": int((tube & (sp.alpha > 0.3)).sum()),
            "walked_tube_all_splats": int(tube.sum()), "within_1m_of_cameras": int(near_cam.sum()),
            "wall_alignment_vs_gis": walls,
            "ground_minus_terrain_m_p5_50_95": np.percentile(gr, [5, 50, 95]).round(3).tolist() if gmask.any() else None,
            "ground_splats": int(gmask.sum()), "file_bytes": path.stat().st_size, "splats": len(sp), "sh_degree": sp.sh_degree}


def run(label: str, path: Path | None, only=("heldout", "extraval", "designed", "sweep", "geom")) -> dict:
    mp = EVAL / "metrics.json"
    met = read_json(mp) if mp.exists() else {}
    m = met.get(label, {})
    t0 = time.time()
    if "heldout" in only:
        m["heldout"] = heldout(label, path)
    if "designed" in only:
        m["designed"] = designed(label, path)
    if "sweep" in only:
        m["sweep"] = sweep(label, path)
    if "extraval" in only:
        m["extraval"] = extraval(label, path)
    if "route" in only:
        m["route"] = route(label, path)
    if "geom" in only and path is not None:
        m["geometry"] = geometry(path)
    m["source"] = str(path) if path else m.get("source")
    met = read_json(mp) if mp.exists() else {}
    met[label] = m
    write_json(mp, met)
    print(label, "heldout", m.get("heldout", {}).get("all"), "extraval", {k: m.get("extraval", {}).get(k) for k in
          ("forward_lt30", "oblique_30_90", "reverse_ge90")}, f"({time.time() - t0:.0f}s)")
    return m


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    only = next((a.split("=", 1)[1].split(",") for a in sys.argv[1:] if a.startswith("--only=")), ("heldout", "extraval", "designed", "sweep", "geom"))
    for a in args:
        lab, p = a.split("=", 1)
        run(lab, Path(p), only)
