"""Step 23A: tree crowns over the canopy (22A crown placements, re-shaped and recoloured; same instance layout).

22A instances (Float32 x y z yaw sx sy sz r g b, unit sphere 'crown') are kept in place (same evidence), and given
species-like proportions and colours so the woods stop reading as identical dark balls (inferred mix):
  broadleaf (oak, chestnut, linden, plane)  78 %: round ellipsoid, mid / yellow greens, +-12 % per tree
  stone pine (Pinus pinea)                    9 %: flat wide umbrella crown lifted on a clear trunk zone, dark green
  cypress (Cupressus sempervirens)            8 %: narrow column (cemeteries: 45 %), very dark green
  maritime / black pine                       5 %: ovoid, dark blue-green
Colours are sRGB like 22A.  Output data/bosphorus/v23/vegetation/crowns_*.bin + vegetation23.json (layout unchanged, so
the 22A loader renders it as is).
usage: python -m bosphorus23.crowns23"""
from __future__ import annotations
import json
import numpy as np
from common import DATA_DIR

SRC = DATA_DIR / "bosphorus/vegetation"; OUT = DATA_DIR / "bosphorus/v23/vegetation"


def main():
    rng = np.random.default_rng(2303)
    info = json.load(open(SRC / "vegetation.json"))
    OUT.mkdir(parents=True, exist_ok=True)
    counts = {"broadleaf": 0, "stone_pine": 0, "cypress": 0, "pine": 0}
    broad = np.array([[0.24, 0.31, 0.15], [0.28, 0.35, 0.17], [0.21, 0.28, 0.14], [0.32, 0.37, 0.18], [0.26, 0.30, 0.16]])
    for b in info["batches"]:
        A = np.fromfile(SRC / b["file"], np.float32).reshape(-1, 10).copy()
        n = len(A); u = rng.random(n)
        h = A[:, 5] / 0.45                               # 22A: sy = 0.45 h
        gy = A[:, 1] - 0.58 * h
        sp = np.where(u < 0.78, 0, np.where(u < 0.87, 1, np.where(u < 0.95, 2, 3)))
        r = A[:, 4]
        col = broad[rng.integers(0, len(broad), n)] * rng.uniform(0.88, 1.12, (n, 1))
        m = sp == 1   # stone pine: umbrella
        A[m, 4] = r[m] * 1.25; A[m, 6] = A[m, 4] * rng.uniform(0.9, 1.1, m.sum()); A[m, 5] = 0.16 * h[m]; A[m, 1] = gy[m] + 0.82 * h[m]
        col[m] = np.array([0.15, 0.21, 0.12]) * rng.uniform(0.9, 1.1, (m.sum(), 1))
        m = sp == 2   # cypress: column
        A[m, 4] = A[m, 6] = 0.11 * h[m] + 0.6; A[m, 5] = 0.55 * h[m] * 1.1; A[m, 1] = gy[m] + 0.55 * h[m]
        col[m] = np.array([0.10, 0.15, 0.10]) * rng.uniform(0.9, 1.1, (m.sum(), 1))
        m = sp == 3   # pine: ovoid
        A[m, 5] = 0.33 * h[m]; A[m, 1] = gy[m] + 0.66 * h[m]
        col[m] = np.array([0.13, 0.19, 0.15]) * rng.uniform(0.9, 1.1, (m.sum(), 1))
        A[:, 7:10] = col
        A.astype(np.float32).tofile(OUT / b["file"])
        for k, nm in enumerate(counts): counts[nm] += int((sp == k).sum())
    info = dict(info, step="23A", species_mix_inferred=counts,
                note="22A placements; proportions and colours by inferred species mix; same layout and geometry 'crown'")
    json.dump(info, open(OUT / "vegetation.json", "w"), indent=1)
    print(counts)


if __name__ == "__main__":
    main()
