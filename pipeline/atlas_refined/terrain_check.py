"""Compare terrain variants against the photographic walker ground (used by the terrain-fix report)."""
import numpy as np

from common import DATA_DIR, read_json
from geospatial.terrain import Heightfield

SNAP = DATA_DIR / "snapshots" / "20261214T1030_before_terrain_collider_alignment" / "processed"


def sampler(proc_dir):
    base = Heightfield.from_npz(proc_dir / "heightfield.npz")
    d = np.load(proc_dir / "terrain_detail.npz")
    det = Heightfield(float(d["x0"]), float(d["z0"]), float(d["step"]), d["y"], np.zeros(d["y"].shape, bool))
    from topo.refine import DetailedHeightfield
    return DetailedHeightfield.wrap(base, det)


def before():
    return sampler(SNAP)


def after():
    return sampler(DATA_DIR / "processed")


def photo():
    g = read_json(DATA_DIR / "atlas_refined" / "terrain" / "ground_samples_gis.json")
    return np.array(g["samples"]), np.array(g["walk_time_s"])


def by_time(width=8):
    S, T = photo()
    b, a = before(), after()
    rows = []
    for t0 in range(385, 500, width):
        m = (T >= t0) & (T < t0 + width)
        if not m.any():
            continue
        x, y, z = S[m].T
        rows.append({"t": t0, "n": int(m.sum()), "x": round(float(x.mean()), 1), "z": round(float(z.mean()), 1),
                     "photo_minus_before_m": round(float(np.median(y - b.sample(x, z))), 2),
                     "photo_minus_after_m": round(float(np.median(y - a.sample(x, z))), 2)})
    return rows
