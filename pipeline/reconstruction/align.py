"""Georeference a reconstruction with ground control points (similarity transform).

Control points file: data/processed/control_points/<group>.json
{
  "points": [
    {"name": "Albert Long Hall, NW roof corner",
     "recon": [x, y, z],            # picked in the COLMAP / mesh coordinates
     "local": [x, y, z],            # campus local metres (X east, Y up, Z south)
     "source": "how the local coordinate was obtained (OSM node id, survey, ...)"}
  ],
  "max_rms_m": 2.0
}
At least 3 non-collinear points are required (4+ recommended). Points must come from
identifiable features (building corners from OSM footprints, surveyed markers), never
from guessed camera positions. The transform is rejected when the RMS residual exceeds
max_rms_m. On success the densest mesh is transformed to campus coordinates and
registered as an asset for the export stage.
"""
from __future__ import annotations

import numpy as np

from pathlib import Path

from common import CAMPUS_DIR, PROCESSED_DIR, PROJECT_DIR, RECON_DIR, log, now_iso, read_json, write_json


def umeyama(src: np.ndarray, dst: np.ndarray):
    """Least-squares similarity transform dst ~ s * R @ src + t (Umeyama 1991)."""
    src, dst = np.asarray(src, float), np.asarray(dst, float)
    mu_s, mu_d = src.mean(0), dst.mean(0)
    xs, xd = src - mu_s, dst - mu_d
    cov = xd.T @ xs / len(src)
    U, S, Vt = np.linalg.svd(cov)
    D = np.eye(3)
    if np.linalg.det(U) * np.linalg.det(Vt) < 0:
        D[2, 2] = -1
    R = U @ D @ Vt
    var_s = (xs ** 2).sum() / len(src)
    s = np.trace(np.diag(S) @ D) / var_s
    t = mu_d - s * R @ mu_s
    return s, R, t


def apply(s, R, t, pts):
    return (s * (R @ np.asarray(pts, float).T)).T + t


def gps_control_points(group_id: str, camera_height_m: float = 1.6, max_rms_m: float = 6.0) -> Path | None:
    """Control points from GPS-tagged images (Mapillary): registered camera centre <-> GPS.

    Mapillary computed positions are typically a few metres off, so many cameras are used and
    a RANSAC-style trim keeps the best 70 %; max_rms is looser than for hand-picked points.
    Elevation = DEM terrain at the GPS position + camera_height_m."""
    from reconstruction.runner import _load_group
    from reconstruction.measure import qvec2rot, read_images_bin
    from geospatial.scene import load_scene
    g = _load_group(group_id)
    if not g.get("gps_file"):
        return None
    gps = read_json(PROJECT_DIR / g["gps_file"])["images"]
    a = read_json(RECON_DIR / group_id / "assessment.json")
    model = a.get("colmap", {}).get("best_model")
    if not model:
        return None
    _, hf = load_scene()
    pts = []
    for im in read_images_bin(Path(model) / "images.bin").values():
        info = gps.get(im["name"])
        if not info:
            continue
        c = -qvec2rot(im["q"]).T @ im["t"]
        x, z = info["xz"]
        pts.append({"recon": c.tolist(), "local": [x, float(hf.sample(x, z)) + camera_height_m, z],
                    "image": im["name"], "source": "mapillary computed_geometry"})
    if len(pts) < 6:
        return None
    src = np.array([p["recon"] for p in pts])
    dst = np.array([p["local"] for p in pts])
    rng = np.random.default_rng(0)
    best = None
    for _ in range(300):
        idx = rng.choice(len(pts), 3, replace=False)
        try:
            s_, R_, t_ = umeyama(src[idx], dst[idx])
        except Exception:  # noqa: BLE001 - degenerate sample
            continue
        r = np.linalg.norm(apply(s_, R_, t_, src) - dst, axis=1)
        k = int(0.7 * len(r))
        score = np.sort(r)[:k].mean()
        if best is None or score < best[0]:
            best = (score, r)
    keep = np.argsort(best[1])[: int(0.7 * len(pts))]
    cp_path = PROCESSED_DIR / "control_points" / f"{group_id}.json"
    cp_path.parent.mkdir(parents=True, exist_ok=True)
    write_json(cp_path, {"points": [pts[i] for i in keep], "max_rms_m": max_rms_m,
                         "_doc": f"Generated from GPS of {len(pts)} registered Mapillary images "
                                 f"(best 70 % kept). Edit or replace with surveyed points if needed."})
    log.info("Wrote %d GPS control points for %s", len(keep), group_id)
    return cp_path


def align_group(group_id: str | None) -> int:
    if not group_id:
        raise SystemExit("--group is required")
    cp_path = PROCESSED_DIR / "control_points" / f"{group_id}.json"
    if not cp_path.exists() and gps_control_points(group_id):
        log.info("Using GPS-derived control points")
    if not cp_path.exists():
        cp_path.parent.mkdir(parents=True, exist_ok=True)
        write_json(cp_path, {"points": [], "max_rms_m": 2.0,
                             "_doc": "Fill with >=3 identifiable correspondences; see reconstruction/align.py"})
        log.error("Created empty %s; add control points and rerun", cp_path)
        return 2
    cp = read_json(cp_path)
    pts = cp["points"]
    if len(pts) < 3:
        log.error("Need at least 3 control points (have %d)", len(pts))
        return 2
    src = np.array([p["recon"] for p in pts])
    dst = np.array([p["local"] for p in pts])
    if np.linalg.matrix_rank(src - src.mean(0)) < 2:
        log.error("Control points are collinear")
        return 2
    s, R, t = umeyama(src, dst)
    res = np.linalg.norm(apply(s, R, t, src) - dst, axis=1)
    rms = float(np.sqrt((res ** 2).mean()))
    ws = RECON_DIR / group_id
    report = {"group": group_id, "at": now_iso(), "scale": s, "R": R.tolist(), "t": t.tolist(),
              "residuals_m": res.round(3).tolist(), "rms_m": round(rms, 3), "n": len(pts),
              "accepted": rms <= cp.get("max_rms_m", 2.0)}
    write_json(ws / "alignment.json", report)
    if not report["accepted"]:
        log.error("Alignment rejected: RMS %.2f m > %.2f m", rms, cp.get("max_rms_m", 2.0))
        return 1
    mesh_path = next((p for p in [ws / "atlas_mesh.glb", ws / "dense" / "meshed-poisson.ply",
                                  ws / "dense" / "fused.ply"]
                      if p.exists()), None)
    if mesh_path is None:
        log.warning("Alignment accepted but no dense mesh to place (run reconstruct --dense)")
        return 0
    import trimesh
    geom = trimesh.load(mesh_path)
    T = np.eye(4)
    T[:3, :3] = s * R
    T[:3, 3] = t
    geom.apply_transform(T)
    c = geom.bounds.mean(axis=0)
    geom.apply_translation([-c[0], 0, -c[2]])
    out = CAMPUS_DIR / "models" / "reconstructions" / f"{group_id}.glb"
    out.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(geom, trimesh.PointCloud):
        log.warning("Only a point cloud is available; exporting as GLB points (no collision)")
    trimesh.Scene(geom).export(out)
    url = f"models/reconstructions/{group_id}.glb"
    reg_path = PROCESSED_DIR / "reconstruction_assets.json"
    reg = read_json(reg_path) if reg_path.exists() else {"campusAssets": [], "metadata": {}}
    aid = f"recon-{group_id}"
    reg["campusAssets"] = [a for a in reg["campusAssets"] if a["id"] != aid] + [{
        "id": aid, "type": "reconstruction", "url": url,
        "position": [round(float(c[0]), 3), 0.0, round(float(c[2]), 3)],
        "rotation": [0, 0, 0], "scale": [1, 1, 1]}]
    method = ("World Labs Atlas images2PosedRGBD -> posedImages2Splats -> splats2Mesh"
              if mesh_path.name == "atlas_mesh.glb" else "COLMAP SfM+MVS")
    reg["metadata"][aid] = {"url": url, "status": "reconstructed", "method": method,
                            "alignment": {"rms_m": report["rms_m"], "controlPoints": len(pts)},
                            "confidence": "medium" if rms < 1.0 else "low",
                            "source": "user-supplied videos (creator permission)"}
    write_json(reg_path, reg)
    log.info("Placed %s (RMS %.2f m). Rerun `python main.py export` to publish.", url, rms)
    return 0
