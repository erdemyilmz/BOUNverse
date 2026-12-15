"""Shared helpers for the next-generation asset experiments (experiments/nextgen).
Frames: campus local (X east, Y up, Z south, metres) <-> COLMAP frame of the calibrated pilot model
(seg_TMsyf4WBJ9Q_385-500s, also the frame of the km_hw multi-video registration)."""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
NG = ROOT / "experiments/nextgen"
sys.path.insert(0, str(ROOT / "pipeline"))
from atlas_refined import geometry as g  # noqa: E402

CAMPUS = ROOT / "frontend/public/campus"
ZONE = {"x": (140.0, 245.0), "z": (30.0, 135.0)}      # Hamlin + Washburn + passage + ~30 m surroundings
BUILDINGS = {"BSC-018": "Washburn Hall", "BSC-021": "Hamlin Hall"}


def local_to_colmap(L):
    w = g.world()
    return ((np.atleast_2d(L) - w["o_local"]) @ w["R"]) / w["scale"]


def colmap_to_local(X):
    return g._colmap_to_local(np.atleast_2d(X))


def asset(asset_id):
    import json
    c = json.loads((CAMPUS / "campus.json").read_text(encoding="utf-8"))
    return next(a for a in c["assets"] if a["id"] == asset_id)


def load_local(url, position):
    """GLB -> list of (name, trimesh.Trimesh in campus local) with node transforms applied."""
    import trimesh
    sc = trimesh.load(CAMPUS / url, force="scene")
    out = []
    for node in sc.graph.nodes_geometry:
        T, gname = sc.graph[node]
        m = sc.geometry[gname].copy()
        m.apply_transform(T)
        m.apply_translation(position)
        out.append((gname, m))
    return out


if __name__ == "__main__":
    X = np.random.rand(5, 3) * 10
    print(np.abs(local_to_colmap(colmap_to_local(X)) - X).max())
