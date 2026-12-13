"""Terrain heightfield in the local frame, sampled from the DEM."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.ndimage import gaussian_filter

from geospatial.projection import LocalFrame


@dataclass
class Heightfield:
    x0: float          # west edge (m)
    z0: float          # north edge (m, most negative z)
    step: float        # grid spacing (m)
    y: np.ndarray      # [nz, nx] local Y (m), row index increases southwards
    sea_mask: np.ndarray  # [nz, nx] bool, DEM says water/sea

    @property
    def nx(self): return self.y.shape[1]

    @property
    def nz(self): return self.y.shape[0]

    @property
    def extent(self):
        return (self.x0, self.z0, self.x0 + (self.nx - 1) * self.step,
                self.z0 + (self.nz - 1) * self.step)

    def sample(self, x, z):
        """Height at (x, z) interpolated on the *same triangles* as the exported terrain
        mesh (cell split along the b-c diagonal), so draped features sit exactly on it."""
        x = np.asarray(x, float)
        z = np.asarray(z, float)
        c = np.clip((x - self.x0) / self.step, 0, self.nx - 1.000001)
        r = np.clip((z - self.z0) / self.step, 0, self.nz - 1.000001)
        c0 = np.floor(c).astype(int)
        r0 = np.floor(r).astype(int)
        fc, fr = c - c0, r - r0
        y = self.y
        a, b = y[r0, c0], y[r0, c0 + 1]
        cc, d = y[r0 + 1, c0], y[r0 + 1, c0 + 1]
        upper = a + (b - a) * fc + (cc - a) * fr
        lower = d + (cc - d) * (1 - fc) + (b - d) * (1 - fr)
        return np.where(fc + fr <= 1.0, upper, lower)

    def to_npz(self, path):
        np.savez_compressed(path, x0=self.x0, z0=self.z0, step=self.step, y=self.y,
                            sea_mask=self.sea_mask)

    @classmethod
    def from_npz(cls, path):
        d = np.load(path)
        return cls(float(d["x0"]), float(d["z0"]), float(d["step"]), d["y"], d["sea_mask"])


def build_heightfield(dem, frame: LocalFrame, extent_xz, cfg: dict) -> Heightfield:
    """extent_xz = (xmin, zmin, xmax, zmax) in local metres."""
    step = cfg["dem"]["terrain_grid_m"]
    xmin, zmin, xmax, zmax = extent_xz
    nx = int(np.ceil((xmax - xmin) / step)) + 1
    nz = int(np.ceil((zmax - zmin) / step)) + 1
    xs = xmin + np.arange(nx) * step
    zs = zmin + np.arange(nz) * step
    X, Z = np.meshgrid(xs, zs)
    lon, lat = frame.xz_to_lonlat(X, Z)
    elev = dem.sample(lat, lon)
    sea_level = cfg["dem"]["sea_level_clamp_m"]
    sea = elev <= sea_level + 0.01
    sigma = cfg["dem"]["smoothing_sigma_cells"]
    if sigma > 0:
        elev = gaussian_filter(elev, sigma)
    # keep the sea flat and slightly below the water plane so water renders cleanly
    elev = np.where(sea, np.minimum(elev, sea_level - 1.5), np.maximum(elev, sea_level + 0.2))
    return Heightfield(xmin, zmin, step, frame.elev_to_y(elev).astype(np.float32), sea)


def conform_to_ground_samples(hf: Heightfield, samples, full_m: float = 4.0, fade_m: float = 14.0) -> int:
    """Blend the DEM heightfield toward measured walker-ground samples [[x, y, z], ...]
    (from an aligned reconstruction). Cells within `full_m` of a sample take the
    inverse-distance-weighted sample height; the weight fades to zero at `full_m + fade_m`.
    The coarse DEM (30 m) cannot represent terraces and stairs; the walk can."""
    from scipy.spatial import cKDTree
    S = np.asarray(samples, float)
    if len(S) < 3:
        return 0
    tree = cKDTree(S[:, [0, 2]])
    xs = hf.x0 + np.arange(hf.nx) * hf.step
    zs = hf.z0 + np.arange(hf.nz) * hf.step
    X, Z = np.meshgrid(xs, zs)
    q = np.column_stack([X.ravel(), Z.ravel()])
    d, i = tree.query(q, k=min(8, len(S)), distance_upper_bound=full_m + fade_m)
    d = np.atleast_2d(d); i = np.atleast_2d(i)
    ok = np.isfinite(d)
    w = np.where(ok, 1.0 / np.maximum(d, 0.5) ** 2, 0.0)
    ys = np.where(ok, S[np.minimum(i, len(S) - 1), 1], 0.0)
    target = (w * ys).sum(1) / np.maximum(w.sum(1), 1e-12)
    dmin = np.where(ok, d, np.inf).min(1)
    a = np.clip(1 - (dmin - full_m) / fade_m, 0, 1)
    a = a * a * (3 - 2 * a)   # smoothstep
    y = hf.y.ravel().astype(float)
    y = np.where(a > 0, (1 - a) * y + a * target, y)
    hf.y = y.reshape(hf.y.shape).astype(np.float32)
    return int((a > 0).sum())
