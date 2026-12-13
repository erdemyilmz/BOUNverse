"""Material pass on the five historic building GLBs (geometry and alignment unchanged).

For each published model the original is kept in data/architecture/material_pass/originals/ and the pass is
re-applied from that copy, so it can be repeated or undone (copy the original back).

What changes
  stone / trim  per-vertex colour (glTF COLOR_0) from the building's own stone texture: the spread of its block
                colours (k-means of the photo-derived albedo) drives large-scale tone variation that breaks the
                texture repeat; rising damp near the ground and faint rain streaks under the eaves. Stone faces
                are split to <= 1.2 m edges first so the variation has vertices to live on (shape unchanged).
  roof          tone variation between slates/tiles and lichen/soot darkening towards the eaves.
  frames        each window frame gets a slightly different paint tone (per connected component).
  glass         replaced 64 px flat colour with old-glass material: dark tinted base, low roughness with small
                variation, faint waviness in the normal map; each pane a slightly different tint.
Nothing is added: no windows, doors or ornaments are created or moved.
"""
import json
import shutil

import numpy as np
import trimesh
from PIL import Image
from scipy import ndimage

from common import DATA_DIR, read_json

ROOT = DATA_DIR.parent
PUB = ROOT / "frontend/public/campus/models/architecture"
CAMPUS = ROOT / "frontend/public/campus/campus.json"
WORK = DATA_DIR / "architecture/material_pass"
ORIG = WORK / "originals"
BUILDINGS = ["BSC-057", "BSC-050", "BSC-023", "BSC-021", "BSC-018"]


# ----------------------------------------------------------------------------- noise
def _fbm3(P, scale, seed, octaves=3):
    rng = np.random.default_rng(seed)
    out = np.zeros(len(P))
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        k = rng.normal(size=(5, 3))
        k /= np.linalg.norm(k, axis=1, keepdims=True)
        ph = rng.random(5) * 6.283
        f = (2 ** o) / scale
        out += amp * sum(np.sin(P @ k[i] * f * 6.283 + ph[i]) for i in range(5)) / 5
        tot += amp
        amp *= 0.5
    return out / tot / 0.45                      # roughly -1..1


def _hash01(ids, seed):
    return (np.sin(ids * 12.9898 + seed * 78.233) * 43758.5453) % 1.0


# ----------------------------------------------------------------------------- reference palette
def stone_palette(img: Image.Image, k=4):
    """Block colours of the photo-derived stone albedo: k-means on a 64x64 median-filtered version."""
    a = np.asarray(img.convert("RGB").resize((128, 128))).astype(float)
    a = ndimage.median_filter(a, size=(5, 5, 1)).reshape(-1, 3)
    rng = np.random.default_rng(0)
    C = a[rng.choice(len(a), k, replace=False)]
    for _ in range(20):
        lab = np.argmin(((a[:, None] - C[None]) ** 2).sum(-1), 1)
        C = np.array([a[lab == i].mean(0) if np.any(lab == i) else C[i] for i in range(k)])
    w = np.bincount(lab, minlength=k) / len(lab)
    mean = (C * w[:, None]).sum(0)
    tints = C / (mean + 1e-6)                    # relative colour of each block family
    tints = 1 + np.clip((tints - 1) * 3.0, -0.15, 0.15)   # photo texture is de-lit; restore part of the block contrast
    return tints, w, mean


# ----------------------------------------------------------------------------- mesh helpers
def split_long(mesh: trimesh.Trimesh, max_edge=1.2):
    """Subdivide faces with long edges (UVs carried along); positions stay on the original planes."""
    V, F = mesh.vertices.copy(), mesh.faces.copy()
    uv = mesh.visual.uv.copy() if getattr(mesh.visual, "uv", None) is not None else None
    for _ in range(4):
        e = np.linalg.norm(V[F[:, [1, 2, 0]]] - V[F], axis=2).max(1)
        area = 0.5 * np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
        idx = np.nonzero((e > max_edge) & (area > max_edge * max_edge * 0.25))[0]
        if not len(idx):
            break
        attrs = {"uv": uv} if uv is not None else {}
        V, F, attrs = _subdivide(V, F, idx, attrs)
        uv = attrs.get("uv")
        if len(F) > 400000:
            break
    m = trimesh.Trimesh(V, F, process=False)
    m.visual = trimesh.visual.TextureVisuals(uv=uv, material=mesh.visual.material)
    return m


def _subdivide(V, F, idx, attrs):
    out = trimesh.remesh.subdivide(V, F, face_index=idx, vertex_attributes=attrs)
    if len(out) == 3:
        return out
    v, f = out
    return v, f, {}


def ground_fn(asset_pos):
    from guney.tmreg import _terrain
    hf = _terrain()
    return lambda X, Z: np.array([float(hf.sample(x + asset_pos[0], z + asset_pos[2])) for x, z in zip(X, Z)]) - asset_pos[1]


# ----------------------------------------------------------------------------- per-surface colour
def stone_colours(m, tints, w, ground, seed, base_mean):
    P = m.vertices
    n1 = _fbm3(P, 7.0, seed)                      # large tone patches (several blocks wide)
    n2 = _fbm3(P, 2.2, seed + 1, 2)               # smaller patches
    # choose a tint family by noise, weighted by how common it is in the reference
    t = (n1 * 0.5 + 0.5)
    cdf = np.cumsum(w)
    fam = np.searchsorted(cdf, np.clip(t, 0, 0.999))
    col = tints[fam] * (1 + 0.08 * n2)[:, None]
    h = P[:, 1] - ground(P[:, 0], P[:, 2])
    damp = np.clip(1 - h / 1.4, 0, 1) ** 1.5
    col *= (1 - 0.26 * damp)[:, None]
    col[:, 2] *= 1 - 0.03 * damp                  # slightly greenish-brown at the base
    top = P[:, 1].max()
    streak = np.clip(_fbm3(P * np.array([1, 0.08, 1]), 0.9, seed + 2, 2), 0, 1)
    under_eaves = np.clip(1 - (top - P[:, 1]) / 6.0, 0, 1)
    col *= (1 - 0.1 * streak * under_eaves)[:, None]
    return np.clip(col, 0.55, 1.12)


def roof_colours(m, seed):
    P = m.vertices
    n = _fbm3(P, 3.0, seed)
    y0, y1 = P[:, 1].min(), P[:, 1].max()
    eave = np.clip(1 - (P[:, 1] - y0) / max(0.5, (y1 - y0) * 0.35), 0, 1)
    col = np.ones((len(P), 3)) * (1 + 0.08 * n)[:, None]
    col *= (1 - 0.12 * eave)[:, None]
    col[:, 0] *= 1 + 0.02 * eave
    return np.clip(col, 0.6, 1.1)


def component_colours(m, seed, amp):
    lab = trimesh.graph.connected_component_labels(m.face_adjacency, node_count=len(m.faces))
    vlab = np.zeros(len(m.vertices), int)
    vlab[m.faces.reshape(-1)] = np.repeat(lab, 3)
    r = _hash01(vlab.astype(float), seed)
    col = np.ones((len(m.vertices), 3)) * (1 + amp * (r - 0.5) * 2)[:, None]
    return col, r


def old_glass_material(name):
    n = 256
    rng = np.random.default_rng(7)
    h = ndimage.gaussian_filter(rng.random((n, n)), 9)
    h = (h - h.min()) / np.ptp(h)
    gy, gx = np.gradient(h)
    nx, ny = -gx * 6, -gy * 6
    L = np.sqrt(nx ** 2 + ny ** 2 + 1)
    nrm = Image.fromarray((np.stack([nx / L, ny / L, 1 / L], -1) * 127.5 + 127.5).astype(np.uint8))
    alb = Image.fromarray(np.full((8, 8, 3), (34, 40, 44), np.uint8))
    orm = Image.fromarray((np.stack([np.ones((n, n)), 0.05 + 0.08 * h, np.zeros((n, n))], -1) * 255).astype(np.uint8))
    return trimesh.visual.material.PBRMaterial(name=name, baseColorTexture=alb, normalTexture=nrm,
                                               metallicRoughnessTexture=orm, metallicFactor=1.0, roughnessFactor=1.0)


def to_rgba(col):
    c = np.clip(col, 0, 1.0) * 255
    return np.column_stack([c, np.full(len(c), 255)]).astype(np.uint8)


# ----------------------------------------------------------------------------- main
def process(bsc, positions, report):
    src = ORIG / f"{bsc}.glb"
    if not src.exists():
        shutil.copy2(PUB / f"{bsc}.glb", src)
    scene = trimesh.load(src, force="scene")
    pos = positions[bsc]
    ground = ground_fn(pos)
    seed = sum(map(ord, bsc))
    stats = {}
    glass_mat = None
    for gname, m in list(scene.geometry.items()):
        mat = m.visual.material
        name = getattr(mat, "name", "") or ""
        kind = ("stone" if name.endswith("_stone") else "trim" if name.endswith("_trim") else
                "roof" if name.endswith(("_roof", "_slate")) else "frame" if name.endswith("_frame") else
                "glass" if name.endswith("_glass") else None)
        if kind is None:
            continue
        faces0 = len(m.faces)
        if kind == "stone":
            img = mat.baseColorTexture
            tints, w, mean = stone_palette(img)
            m = split_long(m, 3.0)
            col = stone_colours(m, tints, w, ground, seed, mean)
            stats.setdefault("palette", {})[name] = {"tints": np.round(tints, 3).tolist(), "weights": np.round(w, 3).tolist()}
        elif kind == "trim":
            P = m.vertices
            col = np.ones((len(P), 3)) * (1 + 0.04 * _fbm3(P, 7.0, seed))[:, None]
            h = P[:, 1] - ground(P[:, 0], P[:, 2])
            col *= (1 - 0.15 * np.clip(1 - h / 1.4, 0, 1) ** 1.5)[:, None]
        elif kind == "roof":
            m = split_long(m, 4.0)
            col = roof_colours(m, seed)
        elif kind == "frame":
            col, _ = component_colours(m, seed, 0.06)
        else:
            col, r = component_colours(m, seed + 5, 0.12)
            col[:, 1] *= 1 + 0.04 * (r - 0.5)       # some panes greener, some bluer (old glass)
            if glass_mat is None:
                glass_mat = old_glass_material(name)
            uv = m.visual.uv if getattr(m.visual, "uv", None) is not None else np.zeros((len(m.vertices), 2))
            P = m.vertices
            uv = np.column_stack([P[:, 0] + P[:, 2], P[:, 1]]) * 0.6     # world-scale ripples
            m.visual = trimesh.visual.TextureVisuals(uv=uv, material=glass_mat)
        m.visual.vertex_attributes["color"] = to_rgba(col)
        scene.geometry[gname] = m
        stats[kind] = stats.get(kind, 0) + len(m.faces) - faces0
    out = PUB / f"{bsc}.glb"
    scene.export(out)
    report[bsc] = {"addedFaces": {k: v for k, v in stats.items() if k != "palette"}, "palette": stats.get("palette"),
                   "bytes": out.stat().st_size, "original": str(src.relative_to(ROOT)).replace("\\", "/")}


def main():
    ORIG.mkdir(parents=True, exist_ok=True)
    camp = json.loads(CAMPUS.read_text(encoding="utf-8"))
    positions = {a["id"].replace("arch-", ""): a["position"] for a in camp["assets"] if a["id"].startswith("arch-")}
    report = {}
    for b in BUILDINGS:
        process(b, positions, report)
        print(b, report[b]["addedFaces"], report[b]["bytes"])
    (WORK / "report.json").write_text(json.dumps({"_doc": __doc__, "buildings": report}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
