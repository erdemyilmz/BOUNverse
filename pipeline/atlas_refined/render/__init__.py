"""Offline rendering of splats / campus meshes from calibrated cameras (node + Playwright + Spark)."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np

from common import CAMPUS_DIR, DATA_DIR, PIPELINE_DIR
from atlas_refined import geometry as g

PILOT_WEB = CAMPUS_DIR / "atlas_pilot"
SCRIPT = PIPELINE_DIR / "atlas_refined" / "render" / "render.mjs"
TMP = DATA_DIR / "atlas_refined" / "render_jobs"


def cam_local(name: str) -> dict:
    c = g.camera(name)
    p = np.array(c["extrinsics"]["position"]) + g.OFFSET
    i = c["intrinsics"]
    return {"name": name.replace(".jpg", ""), "position": p.tolist(), "quaternion": c["extrinsics"]["quaternion"],
            "fx": i["fx"], "fy": i["fy"], "cx": i["cx"], "cy": i["cy"]}


def stage_splat(src: Path, dst_name: str) -> str:
    PILOT_WEB.mkdir(parents=True, exist_ok=True)
    dst = PILOT_WEB / "work" / dst_name
    dst.parent.mkdir(exist_ok=True)
    if not dst.exists() or dst.stat().st_size != Path(src).stat().st_size:
        shutil.copy2(src, dst)
    return "/campus/atlas_pilot/work/" + dst_name


def render(setup: dict, cameras: list[dict], out: Path, settle: int = 12) -> Path:
    TMP.mkdir(parents=True, exist_ok=True)
    job = TMP / f"job_{out.name}.json"
    job.write_text(json.dumps({"setup": setup, "cameras": cameras, "out": str(out), "settle": settle}))
    r = subprocess.run(["node", str(SCRIPT), str(job)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600)
    if r.returncode:
        raise RuntimeError(r.stderr[-3000:])
    return out


def metrics(a: np.ndarray, b: np.ndarray, mask: np.ndarray | None = None) -> dict:
    """PSNR and SSIM (grey, 7x7 gaussian) over the kept pixels; mask True = evaluate."""
    a = a.astype(np.float64) / 255
    b = b.astype(np.float64) / 255
    m = np.ones(a.shape[:2], bool) if mask is None else mask
    mse = ((a - b) ** 2).mean(-1)[m].mean()
    ga, gb = cv2.cvtColor((a * 255).astype(np.uint8), cv2.COLOR_BGR2GRAY) / 255.0, \
        cv2.cvtColor((b * 255).astype(np.uint8), cv2.COLOR_BGR2GRAY) / 255.0
    k = (7, 7)
    mu1, mu2 = cv2.GaussianBlur(ga, k, 1.5), cv2.GaussianBlur(gb, k, 1.5)
    s11 = cv2.GaussianBlur(ga * ga, k, 1.5) - mu1 ** 2
    s22 = cv2.GaussianBlur(gb * gb, k, 1.5) - mu2 ** 2
    s12 = cv2.GaussianBlur(ga * gb, k, 1.5) - mu1 * mu2
    C1, C2 = 0.01 ** 2, 0.03 ** 2
    ssim = ((2 * mu1 * mu2 + C1) * (2 * s12 + C2)) / ((mu1 ** 2 + mu2 ** 2 + C1) * (s11 + s22 + C2))
    lap = lambda x: cv2.Laplacian((x * 255).astype(np.uint8), cv2.CV_64F)[m].var()
    return {"psnr": float(10 * np.log10(1 / max(mse, 1e-10))), "ssim": float(ssim[m].mean()),
            "sharpness_render": float(lap(ga)), "sharpness_photo": float(lap(gb)),
            "coverage": float(((a.sum(-1) > 0.02)[m]).mean())}
