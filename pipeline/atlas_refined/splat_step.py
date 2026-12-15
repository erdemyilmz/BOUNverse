"""posedImages2Splats requests of the pilot.

Every frame: re-extracted PNG on the 1280x720 grid, calibrated COLMAP camera in W (RUB), Atlas depth rescaled to
the COLMAP cameras and cleaned (depth.py), Atlas confidence, and the sky mask as maskAsset.
regionOfInterest: two oriented boxes (pilot zone), expressed in W with coordinateSystem rub (W is y-up).
"""
from __future__ import annotations

import numpy as np

from common import log, read_json, write_json
from atlas_refined import atlas_ops, geometry as g
from atlas_refined.select import OUT

PROMPT = ("Outdoor university campus on a clear early-spring morning. A paved pedestrian passage runs between two "
          "nineteenth-century three-storey buildings of grey rusticated stone with slate mansard roofs, dormers, "
          "arched windows and iron railings. Before it lies a large lawn square with cobblestone and concrete paths, "
          "bare deciduous trees, cedars, umbrella pines, trimmed shrubs, benches and green bins. Past the passage is a "
          "fenced basketball court and cafe tables, with the Bosphorus in the distance.")

# boxes in old-georef campus-local coordinates (converted with the GIS correction): centre x, y-above-ground, z; half extents; yaw about y (deg)
BOXES_LOCAL = [
    {"name": "hamlin_washburn_passage_court", "centre": (198.0, 9.0, 80.0), "half": (38.0, 16.0, 42.0), "yaw": 0.0},
    {"name": "guney_meydan_approach", "centre": (130.0, 7.0, 72.0), "half": (33.0, 14.0, 23.0), "yaw": 0.0},
]


def roi() -> list[dict]:
    from scipy.spatial.transform import Rotation
    cams = np.array([g.cam_matrices(n)[1] for n in read_json(OUT / "selection.json")["train"]])
    yg = float(np.median(cams[:, 1]) - 1.2)           # ground under the cameras in W (metric)
    sc = g.correction()[0]
    out = []
    for b in BOXES_LOCAL:
        cx, _, cz = b["centre"]
        centre = g.old_local_to_local([[cx, 0.0, cz]])[0] - g.OFFSET
        centre[1] = yg + b["centre"][1]
        q = Rotation.from_euler("y", -b["yaw"], degrees=True).as_quat()
        out.append({"frame": {"coordinateSystem": "rub", "position": centre.tolist(), "quaternion": q.tolist()},
                    "halfExtents": [float(h * sc) for h in b["half"]]})
    return out


MASK_DIR = "masks"      # "masks_v2" from C2 on (sun / glare / depthless pale sky excluded)


def frame_entry(name: str) -> dict:
    stem = name.replace(".jpg", "")
    return {"imageAsset": {"assetId": atlas_ops.upload(OUT / "frames" / f"{stem}.png")},
            "camera": g.camera(name),
            "depth": {"depthAsset": {"assetId": atlas_ops.upload(OUT / "depth" / f"{stem}.exr")},
                      "confidenceAsset": {"assetId": atlas_ops.upload(OUT / "confidence" / f"{stem}.png")}},
            "maskAsset": {"assetId": atlas_ops.upload(OUT / MASK_DIR / f"{stem}.png")}}


def body(names: list[str], refine: bool, use_roi: bool = True) -> dict:
    b = {"posedFrames": [frame_entry(n) for n in names], "prompt": PROMPT, "enhancePrompt": False}
    if use_roi:
        b["regionOfInterest"] = roi()
    if not refine:
        b["refine"] = False
    return b


def run(name: str, names: list[str], refine: bool, purpose: str, submit_only=False):
    kind = "posedImages2Splats:" + ("refined" if refine else "draft")
    op = atlas_ops.run(name, "posedImages2Splats", body(names, refine), kind, purpose, len(names),
                       submit_only=submit_only)
    if not op:
        return None
    resp = op["response"]
    files = {}
    if resp.get("draftSplat"):
        files["draft"] = str(atlas_ops.download(resp["draftSplat"], ".spz"))
    for k, a in (resp.get("refinedSplats") or {}).items():
        files[k] = str(atlas_ops.download(a, ".spz"))
    write_json(atlas_ops.OPS / name / "outputs.json", files)
    log.info("%s outputs %s", name, files)
    return files


def run_atlas_native(name: str, chunk_op: str, purpose: str, submit_only=False):
    """Refined run on one pose chunk with Atlas's OWN cameras and depth (as images2PosedRGBD returned them, isotropic
    fx = fy) instead of the calibrated COLMAP cameras: isolates whether the passage divergence comes from our inputs."""
    from common import read_json as _rj
    tr = _rj(OUT / "selection.json")["train"]
    lo, hi = chunk_op.split("_")[2:4]
    lo, hi = float(lo.strip(".")) / 1000, float(hi.strip(".")) / 1000
    from atlas_refined.select import t_of
    names = [n for n in tr if lo - 1e-6 <= t_of(n) <= hi + 1e-6]
    posed = _rj(atlas_ops.OPS / chunk_op / "posed_frames.json")
    assert len(posed) == len(names), (len(posed), len(names))
    frames = []
    for n, p in zip(names, posed):
        stem = n.replace(".jpg", "")
        frames.append({"imageAsset": {"assetId": atlas_ops.upload(OUT / "frames" / f"{stem}.png")},
                       "camera": p["camera"],
                       "depth": {"depthAsset": {"assetId": p["depth"]["depthAsset"]["assetId"]},
                                 "confidenceAsset": {"assetId": p["depth"]["confidenceAsset"]["assetId"]}},
                       "maskAsset": {"assetId": atlas_ops.upload(OUT / "masks_v2" / f"{stem}.png")}})
    body = {"posedFrames": frames, "prompt": PROMPT, "enhancePrompt": False}
    op = atlas_ops.run(name, "posedImages2Splats", body, "posedImages2Splats:refined", purpose, len(frames),
                       submit_only=submit_only)
    if not op:
        return None
    files = {k: str(atlas_ops.download(a, ".spz")) for k, a in (op["response"].get("refinedSplats") or {}).items()}
    write_json(atlas_ops.OPS / name / "outputs.json", {"files": files, "names": names, "chunk": chunk_op})
    return files
