"""Evidence-based corrections of the base terrain model (reversible: config/terrain_corrections.json, enabled=false).

* dem_patches, method "gem15_shape": inside a region where the game DEM (GEDTM30) has a local artefact, the base
  heightfield is replaced by GEM-15 + offset (offset from photographic ground samples on that ground), faded to
  the unchanged DEM over `fade_m` outside the region. Only applied where it lifts/lowers toward the evidence.
* ground_samples_override: per reconstruction folder, a replacement walker-ground sample file (e.g. the
  GIS-corrected photographic samples instead of the samples written by `integrate` with the old georeference).
Applied in geospatial.scene.process before the photographic conform and the 1 m refinement, so walkways, stairs,
level areas, banks and building seats are rebuilt on the corrected surface by the existing refinement.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from common import DATA_DIR, PIPELINE_DIR, PROJECT_DIR, log, read_json

CFG_PATH = PIPELINE_DIR / "config" / "terrain_corrections.json"


def config() -> dict:
    return read_json(CFG_PATH) if CFG_PATH.exists() else {"enabled": False}


def ground_sample_files(recon_dir: Path) -> list[Path]:
    """Sample files to use, honouring overrides (folder name -> file relative to the project root)."""
    cfg = config()
    out = []
    for f in sorted(recon_dir.glob("*/ground_samples.json")):
        ov = cfg.get("ground_samples_override", {}).get(f.parent.name) if cfg.get("enabled") else None
        out.append(PROJECT_DIR / ov if ov else f)
    return out


def apply_dem_patches(hf, frame) -> list[dict]:
    cfg = config()
    if not cfg.get("enabled"):
        return []
    done = []
    for p in cfg.get("dem_patches", []):
        if not p.get("enabled", True):
            continue
        if p["method"] != "gem15_shape":
            raise ValueError(p["method"])
        from topo.sources import samplers
        lo, la = frame.xz_to_lonlat(np.array([hf.x0, hf.x0 + hf.nx * hf.step]), np.array([hf.z0, hf.z0 + hf.nz * hf.step]))
        gem = samplers(frame, (float(lo.min()), float(la.min()), float(lo.max()), float(la.max())))["gem15_dtm"]
        poly = Polygon(p["polygon_xz"])
        xs = hf.x0 + np.arange(hf.nx) * hf.step
        zs = hf.z0 + np.arange(hf.nz) * hf.step
        X, Z = np.meshgrid(xs, zs)
        pp = prep(poly.buffer(p["fade_m"] + hf.step))
        near = np.array([pp.contains(Point(x, z)) for x, z in zip(X.ravel(), Z.ravel())]).reshape(X.shape)
        inside = np.array([poly.contains(Point(x, z)) for x, z in zip(X.ravel(), Z.ravel())]).reshape(X.shape)
        dist = distance_transform_edt(~inside) * hf.step
        a = np.clip(1 - dist / p["fade_m"], 0, 1)
        a = a * a * (3 - 2 * a)
        a[~near] = 0
        y = hf.y.astype(float)
        delta = np.zeros_like(y)
        target = frame.elev_to_y(gem(X[near], Z[near])) + p["offset_m"]
        if not np.all(np.isfinite(target)):
            raise ValueError(f"{p['id']}: GEM-15 has no data inside the patch")
        delta[near] = a[near] * (target - y[near])
        hf.y = (y + delta).astype(np.float32)
        rec = {"id": p["id"], "cells": int((a > 0).sum()), "max_lift_m": round(float(delta.max()), 2),
               "max_lower_m": round(float(-delta.min()), 2), "mean_inside_m": round(float(delta[inside].mean()), 2) if inside.any() else 0}
        log.info("Terrain correction %s: %s", p["id"], rec)
        done.append(rec)
    return done
