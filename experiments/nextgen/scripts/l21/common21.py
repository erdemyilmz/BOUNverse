"""Step 21A shared helpers: support surface (Codex 20B export), campus layers, evidence items."""
import json
from functools import lru_cache
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
NG = ROOT / "experiments/nextgen"; W21 = NG / "work/v21"; EV21 = NG / "eval21"
CAMPUS = ROOT / "frontend/public/campus"
SUP = ROOT / "qa_review/iteration_20b/support20.json"


@lru_cache(None)
def support():
    s = json.load(open(SUP))
    x0, z0, x1, z1 = s["boundsXZ"]; H = np.array(s["heights"], float).reshape(s["depth"], s["width"])
    return s, (x0, z0), H


def sy(x, z):
    """support / terrain height (bilinear on Codex's 1 m grid)."""
    s, (x0, z0), H = support()
    fx = np.clip(np.asarray(x, float) - x0, 0, H.shape[1] - 1.001); fz = np.clip(np.asarray(z, float) - z0, 0, H.shape[0] - 1.001)
    i, j = fz.astype(int), fx.astype(int); a, b = fz - i, fx - j
    return (H[i, j] * (1 - a) * (1 - b) + H[i, j + 1] * (1 - a) * b + H[i + 1, j] * a * (1 - b) + H[i + 1, j + 1] * a * b)


@lru_cache(None)
def campus():
    return json.load(open(CAMPUS / "campus.json", encoding="utf-8"))


def floors(kind=None):
    s, _, _ = support()
    return [f for f in s["floors"] if kind is None or f["kind"] == kind]
