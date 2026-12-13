"""Low-level mesh builders. All builders return trimesh.Trimesh in Y-up, metres."""
from __future__ import annotations

import math

import numpy as np
import trimesh
from shapely.geometry import Polygon

# X east, Y up, Z south.  Footprints are given as (x, z).
# trimesh.creation.extrude_polygon works in (u, v) with extrusion along +w.
# Using (u, v) = (x, -z) and the rotation (u, v, w) -> (u, w, -v) maps the
# extrusion to +Y while preserving triangle winding (det = +1).
_UVW_TO_XYZ = np.array([[1, 0, 0, 0],
                        [0, 0, 1, 0],
                        [0, -1, 0, 0],
                        [0, 0, 0, 1]], dtype=float)


def pbr(name: str, rgba, roughness=0.9, metallic=0.0, double_sided=False):
    return trimesh.visual.material.PBRMaterial(
        name=name, baseColorFactor=[int(c) for c in rgba], roughnessFactor=roughness,
        metallicFactor=metallic, doubleSided=double_sided)


def with_material(mesh: trimesh.Trimesh, mat) -> trimesh.Trimesh:
    uv = np.zeros((len(mesh.vertices), 2))
    mesh.visual = trimesh.visual.TextureVisuals(uv=uv, material=mat)
    return mesh


def extrude_footprint(exterior_xz, holes_xz, y0: float, y1: float) -> trimesh.Trimesh:
    poly = Polygon([(x, -z) for x, z in exterior_xz], [[(x, -z) for x, z in h] for h in holes_xz])
    if not poly.is_valid:
        poly = poly.buffer(0)
        if poly.geom_type == "MultiPolygon":
            poly = max(poly.geoms, key=lambda p: p.area)
    m = trimesh.creation.extrude_polygon(poly, height=y1 - y0)
    m.apply_transform(_UVW_TO_XYZ)
    m.apply_translation([0, y0, 0])
    return m


def rectangularity(exterior_xz) -> float:
    p = Polygon(exterior_xz)
    r = p.minimum_rotated_rectangle
    return p.area / max(r.area, 1e-9)


def pitched_roof(exterior_xz, eave_y: float, shape: str, pitch_deg: float,
                 roof_height: float | None = None):
    """Gabled / hipped / pyramidal roof over the footprint's minimum rotated rectangle.
    Returns (mesh, ridge_height)."""
    rect = np.array(Polygon(exterior_xz).minimum_rotated_rectangle.exterior.coords)[:4]
    e0, e1 = rect[1] - rect[0], rect[2] - rect[1]
    if np.linalg.norm(e0) >= np.linalg.norm(e1):
        a, b = e0, e1
    else:
        a, b = e1, e0
    L, W = np.linalg.norm(a) / 2, np.linalg.norm(b) / 2
    a, b = a / (2 * L), b / (2 * W)
    c = rect.mean(axis=0)
    rh = roof_height if roof_height else W * math.tan(math.radians(pitch_deg))

    def P(p2, y):
        return [p2[0], y, p2[1]]

    c1, c2, c3, c4 = c - a * L - b * W, c + a * L - b * W, c + a * L + b * W, c - a * L + b * W
    v, f = [], []
    if shape == "pyramidal" or (shape == "hipped" and L <= W):
        apex = P(c, eave_y + rh)
        v = [P(c1, eave_y), P(c2, eave_y), P(c3, eave_y), P(c4, eave_y), apex]
        f = [[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]]
    elif shape == "hipped":
        r1, r2 = c - a * (L - W), c + a * (L - W)
        v = [P(c1, eave_y), P(c2, eave_y), P(c3, eave_y), P(c4, eave_y),
             P(r1, eave_y + rh), P(r2, eave_y + rh)]
        f = [[0, 1, 5], [0, 5, 4], [2, 3, 4], [2, 4, 5], [1, 2, 5], [3, 0, 4]]
    else:  # gabled (default for any other pitched tag)
        r1, r2 = c - a * L, c + a * L
        v = [P(c1, eave_y), P(c2, eave_y), P(c3, eave_y), P(c4, eave_y),
             P(r1, eave_y + rh), P(r2, eave_y + rh)]
        f = [[0, 1, 5], [0, 5, 4], [2, 3, 4], [2, 4, 5], [1, 2, 5], [3, 0, 4]]
    v = np.array(v, float)
    f = np.array(f, int)
    inner = np.array([c[0], eave_y + rh * 0.3, c[1]])
    for i, tri in enumerate(f):
        p0, p1, p2 = v[tri]
        n = np.cross(p1 - p0, p2 - p0)
        if np.dot(n, (p0 + p1 + p2) / 3 - inner) < 0:
            f[i] = tri[::-1]
    return trimesh.Trimesh(v, f, process=False), rh


def grid_mesh(xs: np.ndarray, zs: np.ndarray, ys: np.ndarray, uv_extent=None) -> trimesh.Trimesh:
    """Regular grid terrain. ys[r, c] with rows along z (south) and cols along x (east)."""
    nz, nx = ys.shape
    X, Z = np.meshgrid(xs, zs)
    verts = np.column_stack([X.ravel(), ys.ravel(), Z.ravel()])
    idx = np.arange(nz * nx).reshape(nz, nx)
    a, b = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel()
    c, d = idx[1:, :-1].ravel(), idx[1:, 1:].ravel()
    faces = np.concatenate([np.column_stack([a, c, b]), np.column_stack([b, c, d])])
    m = trimesh.Trimesh(verts, faces, process=False)
    if uv_extent:
        x0, z0, x1, z1 = uv_extent
        u = (verts[:, 0] - x0) / (x1 - x0)
        v = 1.0 - (verts[:, 2] - z0) / (z1 - z0)  # trimesh uses bottom-left UV origin
        m._uv = np.column_stack([u, v])
    return m


def ribbon(points_xyz: np.ndarray, width: float, lift: float = 0.0) -> trimesh.Trimesh | None:
    p = np.asarray(points_xyz, float)
    if len(p) < 2:
        return None
    d = np.diff(p[:, [0, 2]], axis=0)
    lens = np.linalg.norm(d, axis=1)
    keep = np.concatenate([[True], lens > 1e-3])
    p = p[keep]
    if len(p) < 2:
        return None
    d = np.diff(p[:, [0, 2]], axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    seg_n = np.column_stack([-d[:, 1], d[:, 0]])  # left normal in (x,z)
    n = np.vstack([seg_n[:1], (seg_n[:-1] + seg_n[1:]) / 2, seg_n[-1:]])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-6)[:, None]
    hw = width / 2
    left = np.column_stack([p[:, 0] + n[:, 0] * hw, p[:, 1] + lift, p[:, 2] + n[:, 1] * hw])
    right = np.column_stack([p[:, 0] - n[:, 0] * hw, p[:, 1] + lift, p[:, 2] - n[:, 1] * hw])
    verts = np.empty((len(p) * 2, 3))
    verts[0::2], verts[1::2] = left, right
    faces = []
    for i in range(len(p) - 1):
        l0, r0, l1, r1 = 2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 3
        faces += [[l0, l1, r0], [r0, l1, r1]]
    faces = np.array(faces)
    m = trimesh.Trimesh(verts, faces, process=False)
    # ensure normals point up
    if m.face_normals[:, 1].mean() < 0:
        m.invert()
    return m


def stairs(points_xyz: np.ndarray, width: float, step_count: int | None,
           riser: float = 0.16) -> tuple[trimesh.Trimesh | None, dict]:
    """Stepped boxes along a polyline from its start to end elevation."""
    p = np.asarray(points_xyz, float)
    seg = np.diff(p[:, [0, 2]], axis=0)
    seglen = np.linalg.norm(seg, axis=1)
    total = float(seglen.sum())
    if total < 0.5:
        return None, {}
    rise = float(p[-1, 1] - p[0, 1])
    n = int(step_count) if step_count else max(2, int(round(abs(rise) / riser)))
    info = {"steps": n, "rise_m": round(rise, 2), "length_m": round(total, 2),
            "stepCountSource": "osm:step_count" if step_count else "dem_rise/0.16m"}
    if n > 400:
        n = 400
    cum = np.concatenate([[0], np.cumsum(seglen)])
    boxes = []
    base = min(p[0, 1], p[-1, 1]) - 0.4
    for i in range(n):
        s0, s1 = total * i / n, total * (i + 1) / n
        sm = (s0 + s1) / 2
        k = min(np.searchsorted(cum, sm, side="right") - 1, len(seg) - 1)
        t = (sm - cum[k]) / max(seglen[k], 1e-9)
        cx, cz = p[k, 0] + seg[k, 0] * t, p[k, 2] + seg[k, 1] * t
        top = p[0, 1] + rise * (i + 1) / n if rise >= 0 else p[0, 1] + rise * i / n
        h = max(top - base, 0.05)
        ang = math.atan2(seg[k, 1], seg[k, 0])
        T = trimesh.transformations.rotation_matrix(-ang, [0, 1, 0])
        T[:3, 3] = [cx, base + h / 2, cz]
        boxes.append(trimesh.creation.box(extents=[s1 - s0 + 0.02, h, width], transform=T))
    return trimesh.util.concatenate(boxes), info
