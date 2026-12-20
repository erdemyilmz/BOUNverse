"""Step 24A: shared paths and helpers for the next-generation environment assets."""
from __future__ import annotations

import hashlib
import json
import subprocess
import shutil
import sys
from pathlib import Path

import numpy as np

PIPE = Path(__file__).resolve().parents[1]
ROOT = PIPE.parent
if str(PIPE) not in sys.path:
    sys.path.insert(0, str(PIPE))

NG = ROOT / "experiments/nextgen"
LIBSRC = NG / "library/src"
CARDS = NG / "work/library/_cards"
WORK = NG / "work/v24"                       # masters (uncompressed), intermediate renders
EVAL = NG / "eval24"
CAMPUS = ROOT / "frontend/public/campus"
PROD = CAMPUS / "production"
PUB = PROD / "env/v24"                       # published v24 environment (vegetation, terrain, buildings, props)
DATA = ROOT / "data"
GLTFPACK = NG / "tools/gltfpack/gltfpack.exe"
BLENDER = Path("C:/Program Files/Blender Foundation/Blender 4.5/blender.exe")
SEA_Y = -101.118
for p in (WORK, EVAL):
    p.mkdir(parents=True, exist_ok=True)


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rec(path, rel_to=CAMPUS) -> dict:
    p = Path(path)
    return {"url": p.relative_to(rel_to).as_posix(), "bytes": p.stat().st_size, "sha256": sha(p)}


def pack(src, dst, extra=()):
    """meshopt-compress a master GLB (named nodes/materials/extras kept)."""
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    args = [str(GLTFPACK), "-i", str(src), "-o", str(dst), "-cc", "-kn", "-km", "-ke", "-vp", "14", *extra]
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode or not Path(dst).exists():
        shutil.copyfile(src, dst)
        return "raw (gltfpack failed: " + (r.stderr or r.stdout)[-160:] + ")"
    return "meshopt (gltfpack -cc -kn -km -ke -vp 14" + (" " + " ".join(extra) if extra else "") + ")"


def dump(obj, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    json.dump(obj, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)


def srgb_to_lin(c):
    c = np.asarray(c, np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
