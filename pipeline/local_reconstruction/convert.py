"""Standard 3DGS PLY (Brush / gsplat / nerfstudio export) <-> the pilot's SPZ, without any coordinate change: the
dataset was trained in the W frame, so the splat is already georeferenced (W -> campus local = + [168, -13, 75])."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

from atlas_refined import spz

SH_N = {0: 0, 1: 3, 2: 8, 3: 15}


def read_ply(path: Path) -> dict:
    raw = Path(path).read_bytes()
    end = raw.index(b"end_header\n") + len(b"end_header\n")
    head = raw[:end].decode("ascii").splitlines()
    n = next(int(l.split()[2]) for l in head if l.startswith("element vertex"))
    props = [l.split()[2] for l in head if l.startswith("property float")]
    a = np.frombuffer(raw, dtype=np.dtype([(p, "<f4") for p in props]), count=n, offset=end)
    return {p: a[p].astype(np.float64) for p in props}


def ply_to_splats(path: Path) -> spz.Splats:
    p = read_ply(path)
    n_rest = sum(1 for k in p if k.startswith("f_rest_"))
    deg = {0: 0, 9: 1, 24: 2, 45: 3}[n_rest]
    k = SH_N[deg]
    xyz = np.column_stack([p["x"], p["y"], p["z"]])
    alpha = 1 / (1 + np.exp(-p["opacity"]))
    dc = np.column_stack([p["f_dc_0"], p["f_dc_1"], p["f_dc_2"]])
    ls = np.column_stack([p["scale_0"], p["scale_1"], p["scale_2"]])
    q = np.column_stack([p["rot_1"], p["rot_2"], p["rot_3"], p["rot_0"]])        # wxyz -> xyzw
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    sh = np.zeros((len(alpha), k, 3), np.uint8)
    for c in range(3):
        for j in range(k):
            sh[:, j, c] = np.clip(np.round(p[f"f_rest_{c * k + j}"] * 128) + 128, 0, 255)
    ok = np.isfinite(xyz).all(1) & np.isfinite(ls).all(1) & (np.abs(xyz).max(1) < 2000)
    s = spz.Splats(xyz, alpha, dc, np.clip(ls, -10, 5.9), q, sh, sh_degree=deg)
    return s.subset(ok)


def convert(ply: Path, out: Path, sh_degree: int | None = None) -> dict:
    s = ply_to_splats(ply)
    if sh_degree is not None and sh_degree < s.sh_degree:
        s.sh = s.sh[:, :SH_N[sh_degree]]
        s.sh_degree = sh_degree
    spz.write(s, out)
    return {"splats": len(s), "sh_degree": s.sh_degree, "bytes": out.stat().st_size}


if __name__ == "__main__":
    print(convert(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else None))
