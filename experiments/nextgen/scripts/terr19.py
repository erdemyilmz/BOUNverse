"""Clamped campus terrain height sampler (pipeline terrain_detail.npz)."""
import numpy as np
from atlas_refined import compare as Cm
_d = np.load(Cm.PROCESSED_DIR / "terrain_detail.npz"); _x0, _z0, _st, _Y = float(_d["x0"]), float(_d["z0"]), float(_d["step"]), _d["y"]
def ty(x, z):
    x = np.clip(np.asarray(x, float), _x0, _x0 + _st * (_Y.shape[1] - 2)); z = np.clip(np.asarray(z, float), _z0, _z0 + _st * (_Y.shape[0] - 2))
    return Cm.terrain_y(x, z)
