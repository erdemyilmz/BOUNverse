"""Hybrid architectural reconstruction of individual buildings.

Geometry: the runtime (official GIS) footprint, split into massing blocks given in a
facade-aligned (u, v) frame; each block has a measured or inferred eave height and roof.
Detail:   facades seen in the video carry rectified video frames ("observed"); the other
          facades carry a procedural texture drawn from the observed stone, trim and window
          motifs ("inferred"). String courses, cornice and plinth are real geometry.
Output:   data/architecture/<BSC>/runtime/<BSC>.glb (visual), <BSC>_collider.glb,
          data/architecture/<BSC>/metadata.json, and an entry in
          data/processed/architecture_assets.json that the exporter merges into campus.json.

Spec: pipeline/config/architecture/<BSC>.json (every number there carries a status and source).
"""
from __future__ import annotations

import io
import json
import math
import shutil
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFilter
from shapely.geometry import LineString, Polygon, box
from shapely.geometry.polygon import orient

from common import CAMPUS_DIR, DATA_DIR, PIPELINE_DIR, PROCESSED_DIR, log, now_iso, read_json, write_json

SPEC_DIR = PIPELINE_DIR / "config" / "architecture"
ARCH_DIR = DATA_DIR / "architecture"
ASSETS_JSON = PROCESSED_DIR / "architecture_assets.json"
RUNTIME_SUBDIR = "models/architecture"
VIDEOS = DATA_DIR / "videos"


# ----------------------------------------------------------------------------- frame
class UV:
    def __init__(self, origin, u_dir):
        self.o = np.asarray(origin, float)
        u = np.asarray(u_dir, float)
        self.u = u / np.linalg.norm(u)
        self.v = np.array([-self.u[1], self.u[0]])

    def to_uv(self, xz):
        d = np.asarray(xz, float) - self.o
        return np.stack([d @ self.u, d @ self.v], axis=-1)

    def to_xz(self, uv):
        uv = np.asarray(uv, float)
        return self.o + uv[..., :1] * self.u + uv[..., 1:2] * self.v


# ----------------------------------------------------------------------------- textures
def _rgb(c):
    return tuple(int(v) for v in c)


def _stone(w, h, ppm, base, rng, course_m=0.42, jitter=14):
    """Coursed rubble stone: rows of blocks with random lengths and slight tone changes."""
    im = Image.new("RGB", (w, h), _rgb(base))
    d = ImageDraw.Draw(im)
    ch = max(int(course_m * ppm), 3)
    y = h
    while y > 0:
        x = -rng.integers(0, ch * 2)
        while x < w:
            L = int(rng.uniform(0.6, 1.5) * ch * 2)
            t = rng.integers(-jitter, jitter + 1)
            col = tuple(int(np.clip(c + t + rng.integers(-4, 5), 0, 255)) for c in base)
            d.rectangle([x + 1, y - ch + 1, x + L - 1, y - 1], fill=col)
            x += L
        y -= ch
    return im.filter(ImageFilter.GaussianBlur(0.6))


def _arched(d, x0, x1, y_top, y_bot, frame, glass, ppm, arch=True):
    fw = max(int(0.14 * ppm), 2)
    r = (x1 - x0) / 2
    if arch:
        d.pieslice([x0 - fw, y_top - fw, x1 + fw, y_top + 2 * r + fw], 180, 360, fill=frame)
        d.rectangle([x0 - fw, y_top + r, x1 + fw, y_bot + fw], fill=frame)
        d.pieslice([x0, y_top, x1, y_top + 2 * r], 180, 360, fill=glass)
        d.rectangle([x0, y_top + r, x1, y_bot], fill=glass)
    else:
        d.rectangle([x0 - fw, y_top - fw, x1 + fw, y_bot + fw], fill=frame)
        d.rectangle([x0, y_top, x1, y_bot], fill=glass)
    # glazing bars
    bar = tuple(max(0, c - 25) for c in frame)
    xm = (x0 + x1) // 2
    d.line([xm, y_top + (r if arch else 0), xm, y_bot], fill=bar, width=max(1, fw // 2))
    for yy in np.linspace(y_top + (r if arch else 0), y_bot, 4)[1:-1]:
        d.line([x0, yy, x1, yy], fill=bar, width=max(1, fw // 2))


def procedural_bay(spec, height_m, ppm=48, seed=1):
    """One bay (bay_m wide, height_m tall) of the inferred facade, tiled horizontally in the mesh."""
    pf = spec["procedural_facade"]
    m = spec["materials"]
    bw = pf["bay_m"]
    W, H = int(bw * ppm), int(height_m * ppm)
    rng = np.random.default_rng(seed)
    im = _stone(W, H, ppm, m["stone"]["rgb"], rng)
    d = ImageDraw.Draw(im)
    trim = _rgb(m["trim"]["rgb"])
    glass = _rgb(m["window"]["rgb"])
    Y = lambda y_m: int(H - y_m * ppm)
    # plinth and string courses (painted; the geometry adds relief on top)
    d.rectangle([0, Y(pf["plinth_m"]), W, H], fill=tuple(int(c * 0.92) for c in trim))
    for sc in pf["string_courses_m"]:
        if sc < height_m - 0.2:
            d.rectangle([0, Y(sc + 0.22), W, Y(sc)], fill=trim)
    # quoin-like pilaster strips at the bay edges
    q = max(int(0.35 * ppm), 2)
    for yy in range(Y(height_m), Y(pf["plinth_m"]), int(0.5 * ppm)):
        d.rectangle([0, yy, q, yy + int(0.25 * ppm)], fill=trim)
        d.rectangle([W - q, yy + int(0.25 * ppm), W, yy + int(0.5 * ppm)], fill=trim)
    for st in pf["storeys"]:
        y0, y1 = st["sill_m"], st["head_m"]
        if y1 > height_m - 0.3:
            continue
        n = st["windows_per_bay"]
        ww = st["window_w_m"] * ppm
        gap = st.get("gap_m", 0.35) * ppm
        tot = n * ww + (n - 1) * gap
        x = (W - tot) / 2
        for _ in range(n):
            _arched(d, int(x), int(x + ww), Y(y1), Y(y0), trim, glass, ppm, arch=st.get("arched", False))
            x += ww + gap
    return im


def lower_texture(face, spec, ppm=32, seed=4):
    """Storeys of a photographed facade that no frame shows (trees in front), drawn in the
    observed style: windows on the axes of the observed windows above, light stone bays."""
    lo = face["lower"]
    pf = spec["procedural_facade"]
    m = spec["materials"]
    u0, u1 = face["u_range"]
    H_m = face["photo_from_m"]
    W, H = int((u1 - u0) * ppm), int(H_m * ppm)
    rng = np.random.default_rng(seed)
    im = _stone(W, H, ppm, m["stone"]["rgb"], rng)
    d = ImageDraw.Draw(im)
    trim, glass = _rgb(m["trim"]["rgb"]), _rgb(m["window"]["rgb"])
    X = lambda u: int((u - u0) * ppm)
    Y = lambda y: int(H - y * ppm)
    for a, b in lo.get("trim_columns_u", []):
        d.rectangle([X(a), 0, X(b), H], fill=trim)
    q = max(int(0.3 * ppm), 2)
    for uq in lo.get("quoins_u", []):
        for yy in range(0, H, int(0.5 * ppm)):
            o = q if (yy // int(0.5 * ppm)) % 2 else 0
            d.rectangle([X(uq) - q + o // 2, yy, X(uq) + o // 2, yy + int(0.25 * ppm)], fill=trim)
    d.rectangle([0, Y(pf["plinth_m"]), W, H], fill=tuple(int(c * 0.92) for c in trim))
    for sc in pf["string_courses_m"]:
        if sc < H_m:
            d.rectangle([0, Y(sc + 0.25), W, Y(sc)], fill=trim)
    for st in pf["storeys"]:
        if st["head_m"] > H_m - 0.1:
            continue
        for uc in lo["window_axes_u"]:
            w = st["window_w_m"] * ppm
            _arched(d, int(X(uc) - w / 2), int(X(uc) + w / 2), Y(st["head_m"]), Y(st["sill_m"]), trim, glass, ppm, arch=st.get("arched", False))
        for uc in lo.get("bay_axes_u", []):
            for du in (-0.75, 0.75):
                w = 1.0 * ppm
                _arched(d, int(X(uc + du) - w / 2), int(X(uc + du) + w / 2), Y(st["head_m"]), Y(st["sill_m"]), trim, glass, ppm)
    return im


def plain_stone(spec, w_m=4.0, h_m=4.0, ppm=48, seed=2):
    m = spec["materials"]
    return _stone(int(w_m * ppm), int(h_m * ppm), ppm, m["stone"]["rgb"], np.random.default_rng(seed))


def roof_tiles(spec, ppm=64, size_m=2.0):
    base = spec["materials"]["roof"]["rgb"]
    W = int(size_m * ppm)
    im = Image.new("RGB", (W, W), _rgb(base))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(3)
    row = int(0.33 * ppm)
    for i, y in enumerate(range(0, W, row)):
        off = (i % 2) * int(0.12 * ppm)
        for x in range(-off, W, int(0.24 * ppm)):
            t = int(rng.integers(-12, 12))
            d.rectangle([x + 1, y + 1, x + int(0.24 * ppm) - 1, y + row - 2],
                        fill=tuple(int(np.clip(c + t, 0, 255)) for c in base))
        d.line([0, y, W, y], fill=tuple(int(c * 0.65) for c in base), width=2)
    return im


def rectify(face, src_dir, out_png, ppm=40, fill=None):
    """Map a near-fronto-parallel facade from a video frame onto (u, height) space.

    The frame is near-orthographic (long focal length, verticals parallel), so the mapping is
    affine per facade plane: x_px is linear in u between the two measured edge columns, y_px
    is linear in height with the measured vertical scale. Occluder polygons (trees, people,
    shrubs in front of the wall) are inpainted from the surrounding wall."""
    import cv2
    img = cv2.imread(str(src_dir / face["frame"]))
    px = face["px"]
    u0, u1 = face["u_range"]
    top = face["top_m"]
    W, H = int((u1 - u0) * ppm), int(top * ppm)
    jj, ii = np.mgrid[0:H, 0:W].astype(np.float32)
    u = u0 + ii / ppm
    y = top - jj / ppm
    sx = px["x_at_u0"] + (u - u0) * (px["x_at_u1"] - px["x_at_u0"]) / (u1 - u0)
    sy = px["y_ground"] - y * px["px_per_m_vertical"]
    if "y_ground_at_u1" in px:   # slight tilt of the base line across the facade
        sy = sy + (u - u0) / (u1 - u0) * (px["y_ground_at_u1"] - px["y_ground"])
    out = cv2.remap(img, sx.astype(np.float32), sy.astype(np.float32), cv2.INTER_CUBIC,
                    borderMode=cv2.BORDER_REPLICATE)
    def to_mask(poly):
        P = np.asarray(poly, float)
        uu = u0 + (P[:, 0] - px["x_at_u0"]) * (u1 - u0) / (px["x_at_u1"] - px["x_at_u0"])
        yy = (px["y_ground"] - P[:, 1]) / px["px_per_m_vertical"]
        q = np.stack([(uu - u0) * ppm, (top - yy) * ppm], 1).astype(np.int32)
        m = np.zeros(out.shape[:2], np.uint8)
        cv2.fillPoly(m, [q], 255)
        return m
    inp = np.zeros(out.shape[:2], np.uint8)
    stone = np.zeros(out.shape[:2], np.uint8)
    mirror = np.zeros(out.shape[:2], np.uint8)
    for occ in face.get("occluders", []):
        m = to_mask(occ["px"])
        {"stone": stone, "mirror": mirror}.get(occ.get("fill"), inp)[:] |= m
    if mirror.any():
        # symmetric facade: copy the same storey from the other half (u -> u0 + u1 - u)
        out = np.where(mirror[..., None] > 0, out[:, ::-1], out)
    mask = inp | stone | mirror
    filled = float(mask.mean() / 255) if mask.any() else 0.0
    if inp.any():
        out = cv2.inpaint(out, inp, 9, cv2.INPAINT_TELEA)
    if stone.any() and (fill is not None or face.get("wall_patch_px")):
        if face.get("wall_patch_px"):
            # tile a clean patch of the same wall, taken from the frame (observed masonry)
            x0, y0, x1, y1 = face["wall_patch_px"]
            f = img[y0:y1, x0:x1].astype(np.float32)
            f = cv2.resize(f, (max(int(f.shape[1] * ppm / px["px_per_m_vertical"]), 4), max(int(f.shape[0] * ppm / px["px_per_m_vertical"]), 4)))
            f = np.concatenate([f, f[:, ::-1]], 1)   # mirror tiling hides seams
            f = np.concatenate([f, f[::-1]], 0)
        else:
            f = np.asarray(fill.convert("RGB"))[:, :, ::-1].astype(np.float32)
        f = np.tile(f, (int(np.ceil(H / f.shape[0])) + 1, int(np.ceil(W / f.shape[1])) + 1, 1))[:H, :W]
        vis = mask == 0
        gain = (np.median(out[vis].reshape(-1, 3), 0) + 1) / (np.median(f.reshape(-1, 3), 0) + 1)
        f = np.clip(f * (gain if not face.get("wall_patch_px") else 1.0), 0, 255)
        a = cv2.GaussianBlur(stone.astype(np.float32) / 255, (0, 0), 2)[..., None]
        out = (out * (1 - a) + f * a).astype(np.uint8)
    for feat in face.get("redraw", []):
        # an observed opening hidden behind a tree: its outline was read from the frame
        m = to_mask(feat["px"])
        col = np.array(feat.get("bgr", [40, 40, 42]), np.float32)
        a = cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), 1)[..., None]
        out = (out * (1 - a) + col * a).astype(np.uint8)
    cv2.imwrite(str(out_png), out)
    cv2.imwrite(str(out_png.with_name(out_png.stem + "_occluders.png")), mask)
    return {"size_px": [W, H], "ppm": ppm, "occluded_fraction_replaced": round(filled, 3),
            "occluder_fill": "thin occluders inpainted; trees and shrubs replaced by a tiled patch of the same wall from the same frame (masonry observed, what lies behind the occluder inferred)",
            "redrawn_openings": [r["id"] for r in face.get("redraw", [])]}


# ----------------------------------------------------------------------------- geometry
def _extrude(poly: Polygon, y0, y1):
    m = trimesh.creation.extrude_polygon(poly, y1 - y0)
    # extrude_polygon builds along +Z in (x, y): map (x, y, z) -> (x, z + y0, y)
    v = m.vertices.copy()
    m.vertices = np.column_stack([v[:, 0], v[:, 2] + y0, v[:, 1]])
    if m.volume < 0:
        m.invert()
    return m


def _ring(poly: Polygon, out_m, y0, y1):
    outer = poly.buffer(out_m, join_style=2)
    ring = outer.difference(poly.buffer(-0.02, join_style=2))
    parts = [ring] if ring.geom_type == "Polygon" else list(ring.geoms)
    return [_extrude(p, y0, y1) for p in parts if p.area > 0.01]


def _quad(a, b, c, d, uv, out=None):
    """Two triangles over a, b, c, d with given UVs; faces turned to point along `out` (x, z)."""
    V = np.array([a, b, c, d], float)
    F = np.array([[0, 1, 2], [0, 2, 3]])
    if out is not None:
        n = np.cross(V[1] - V[0], V[2] - V[0])
        if n[0] * out[0] + n[2] * out[1] < 0:
            F = F[:, ::-1]
    m = trimesh.Trimesh(V, F, process=False)
    m.visual = trimesh.visual.TextureVisuals(uv=np.asarray(uv, float))
    return m


def _tri(a, b, c, uv, out=None):
    V = np.array([a, b, c], float)
    F = np.array([[0, 1, 2]])
    if out is not None:
        n = np.cross(V[1] - V[0], V[2] - V[0])
        if n[0] * out[0] + n[2] * out[1] < 0:
            F = F[:, ::-1]
    m = trimesh.Trimesh(V, F, process=False)
    m.visual = trimesh.visual.TextureVisuals(uv=np.asarray(uv, float))
    return m


def _material(name, img: Image.Image, rough=0.9):
    return trimesh.visual.material.PBRMaterial(name=name, baseColorTexture=img, metallicFactor=0.0,
                                               roughnessFactor=rough, doubleSided=False)


def _with(mesh_list, mat):
    if not mesh_list:
        return None
    uvs = [m.visual.uv for m in mesh_list]
    m = trimesh.util.concatenate([trimesh.Trimesh(x.vertices, x.faces, process=False) for x in mesh_list])
    m.visual = trimesh.visual.TextureVisuals(uv=np.vstack(uvs), material=mat)
    return m


def _uv_planar(mesh, scale_m):
    v = mesh.vertices
    n = mesh.face_normals
    uv = np.zeros((len(v), 2))
    # roofs: project on x/z; good enough for a tile texture
    uv[:, 0] = v[:, 0] / scale_m
    uv[:, 1] = v[:, 2] / scale_m
    mesh.visual = trimesh.visual.TextureVisuals(uv=uv)
    return mesh


def _roof(rect_xz, frame: UV, eave, roof, overhang=0.35):
    """rect given in uv bounds [u0, v0, u1, v1]; returns (mesh_parts, gable_triangles)."""
    u0, v0, u1, v1 = rect_xz
    u0, v0, u1, v1 = u0 - overhang, v0 - overhang, u1 + overhang, v1 + overhang
    def pt(u, v, y):
        xz = frame.to_xz(np.array([u, v]))
        return np.array([xz[0], y, xz[1]])
    t = roof["type"]
    tris, gables = [], []
    if t == "flat":
        a, b, c, d = pt(u0, v0, eave + 0.3), pt(u1, v0, eave + 0.3), pt(u1, v1, eave + 0.3), pt(u0, v1, eave + 0.3)
        tris += [(a, b, c), (a, c, d)]
        return tris, gables
    ridge = roof["ridge_m"]
    if t == "pyramid":
        apex = pt((u0 + u1) / 2, (v0 + v1) / 2, ridge)
        c = [pt(u0, v0, eave), pt(u1, v0, eave), pt(u1, v1, eave), pt(u0, v1, eave)]
        for i in range(4):
            tris.append((c[i], c[(i + 1) % 4], apex))
        return tris, gables
    along = roof.get("ridge_axis")
    if along is None:
        along = "u" if (u1 - u0) >= (v1 - v0) else "v"
    if t == "hip":
        if along == "u":
            h = (v1 - v0) / 2
            r0, r1 = pt(min(u0 + h, (u0 + u1) / 2), (v0 + v1) / 2, ridge), pt(max(u1 - h, (u0 + u1) / 2), (v0 + v1) / 2, ridge)
            A, B, C, D = pt(u0, v0, eave), pt(u1, v0, eave), pt(u1, v1, eave), pt(u0, v1, eave)
            tris += [(A, B, r1), (A, r1, r0), (C, D, r0), (C, r0, r1), (B, C, r1), (D, A, r0)]
        else:
            h = (u1 - u0) / 2
            r0, r1 = pt((u0 + u1) / 2, min(v0 + h, (v0 + v1) / 2), ridge), pt((u0 + u1) / 2, max(v1 - h, (v0 + v1) / 2), ridge)
            A, B, C, D = pt(u0, v0, eave), pt(u1, v0, eave), pt(u1, v1, eave), pt(u0, v1, eave)
            tris += [(B, C, r1), (B, r1, r0), (D, A, r0), (D, r0, r1), (A, B, r0), (C, D, r1)]
        return tris, gables
    if t == "gable":
        ov = overhang
        if along == "v":   # ridge runs along v: gable ends face -v and +v
            um = (u0 + u1) / 2
            r0, r1 = pt(um, v0, ridge), pt(um, v1, ridge)
            A, B, C, D = pt(u0, v0, eave), pt(u1, v0, eave), pt(u1, v1, eave), pt(u0, v1, eave)
            tris += [(A, r0, r1), (A, r1, D), (B, C, r1), (B, r1, r0)]
            gables += [("-v", (u0 + ov, v0 + ov), (u1 - ov, v0 + ov), um), ("+v", (u1 - ov, v1 - ov), (u0 + ov, v1 - ov), um)]
        else:
            vm = (v0 + v1) / 2
            r0, r1 = pt(u0, vm, ridge), pt(u1, vm, ridge)
            A, B, C, D = pt(u0, v0, eave), pt(u1, v0, eave), pt(u1, v1, eave), pt(u0, v1, eave)
            tris += [(A, B, r1), (A, r1, r0), (C, D, r0), (C, r0, r1)]
            gables += [("-u", (u0 + ov, v1 - ov), (u0 + ov, v0 + ov), vm), ("+u", (u1 - ov, v0 + ov), (u1 - ov, v1 - ov), vm)]
        return tris, gables
    raise ValueError(t)


def _fix_winding(tris, centre):
    out = []
    for a, b, c in tris:
        n = np.cross(b - a, c - a)
        m = (a + b + c) / 3
        if n[1] < -1e-9 or (abs(n[1]) < 1e-9 and np.dot(n, m - centre) < 0):
            b, c = c, b
        out.append((a, b, c))
    return out


# ----------------------------------------------------------------------------- build
def _footprint(spec, scene):
    b = next(x for x in scene["buildings"] if x["id"] == spec["runtimeId"])
    return b, orient(Polygon(b["footprint"]), 1.0)


def _ground(hf, poly: Polygon, step=0.5):
    ring = LineString(poly.exterior.coords)
    pts = [ring.interpolate(d) for d in np.arange(0, ring.length, step)]
    ys = np.array([float(hf.sample(p.x, p.y)) for p in pts])
    return float(ys.min()), float(ys.max())


def build(bsc: str) -> dict:
    from geospatial.scene import load_scene
    spec = read_json(SPEC_DIR / f"{bsc}.json")
    scene, hf = load_scene()
    rb, fp = _footprint(spec, scene)
    work = ARCH_DIR / bsc
    (work / "runtime").mkdir(parents=True, exist_ok=True)
    (work / "textures").mkdir(parents=True, exist_ok=True)
    frame = UV(spec["frame"]["origin_xz"], spec["frame"]["u_dir_xz"])
    gmin, gmax = _ground(hf, fp)
    base_y = gmin
    centre = np.array(fp.centroid.coords[0])
    found = (gmax - gmin) + spec.get("foundation_extra_m", 0.6)

    # ---- massing blocks clipped to the official footprint, in priority order
    remaining = fp
    blocks = []
    for blk in spec["blocks"]:
        u0, v0, u1, v1 = blk["rect_uv"]
        corners = frame.to_xz(np.array([[u0, v0], [u1, v0], [u1, v1], [u0, v1]]))
        cell = Polygon(corners).intersection(remaining)
        if blk.get("is_rest"):
            cell = remaining
        cell = cell.buffer(0)
        if cell.is_empty or cell.area < 0.5:
            continue
        if cell.geom_type != "Polygon":
            cell = max(cell.geoms, key=lambda g: g.area)
        remaining = remaining.difference(cell).buffer(0)
        uvb = frame.to_uv(np.array(cell.exterior.coords))
        rect = [float(uvb[:, 0].min()), float(uvb[:, 1].min()), float(uvb[:, 0].max()), float(uvb[:, 1].max())]
        blocks.append({**blk, "poly": orient(cell, 1.0), "rect": rect})
    left = remaining.area if not remaining.is_empty else 0.0
    if left > 1.0:
        log.warning("%s: %.1f m2 of footprint not covered by blocks", bsc, left)

    # ---- textures
    ppm = spec.get("texture_ppm", 40)
    src_dir = work / "frames"
    photo = {}
    for face in spec.get("photo_facades", []):
        png = work / "textures" / f"{face['id']}.png"
        fill = plain_stone(spec, ppm=ppm)
        info = rectify(face, src_dir, png, ppm, fill)
        photo[face["id"]] = {"face": face, "img": Image.open(png).convert("RGB"), "info": info}
    bay_imgs = {}
    plain = plain_stone(spec)
    tiles = roof_tiles(spec)

    def to_local(p):   # world xz,y -> local (origin = footprint centroid at base_y)
        return np.array([p[0] - centre[0], p[1] - base_y, p[2] - centre[1]])

    walls = {"plain": []}
    for k in photo:
        walls[k] = []
        walls[k + "_lower"] = []
    bands, roofs = [], []
    collider = []
    meta_faces = []
    for blk in blocks:
        eave = blk["eave_m"]
        key = f"bay_{round(eave, 1)}"
        if key not in bay_imgs:
            bay_imgs[key] = procedural_bay(spec, eave)
            walls[key] = []
        P = np.array(blk["poly"].exterior.coords)
        for a, b in zip(P[:-1], P[1:]):
            L = float(np.hypot(*(b - a)))
            if L < 0.05:
                continue
            mid = (a + b) / 2
            on_boundary = fp.exterior.distance(LineString([a, b]).interpolate(0.5, normalized=True)) < 0.05
            # walls inside the footprint only matter where this block is taller than its neighbour
            ylo = -found
            if not on_boundary:
                neigh = [o for o in blocks if o is not blk and o["poly"].distance(LineString([a, b])) < 0.05]
                if not neigh:
                    continue
                ylo = max(o["eave_m"] for o in neigh)
                if ylo >= eave - 0.01:
                    continue
            ua, va = frame.to_uv(a)
            ub, vb = frame.to_uv(b)
            dn = np.array([b[1] - a[1], -(b[0] - a[0])]) / L   # outward normal for CCW polygon (x, z)
            def _wall(a, b, y0, y1):
                return (to_local([a[0], base_y + y0, a[1]]), to_local([b[0], base_y + y0, b[1]]),
                        to_local([b[0], base_y + y1, b[1]]), to_local([a[0], base_y + y1, a[1]]))
            A, B, C, D = _wall(a, b, ylo, eave)
            # match to a photographed facade plane
            hit = None
            for k, ph in photo.items():
                f = ph["face"]
                n_uv = frame.to_uv(frame.o + dn) - frame.to_uv(frame.o)
                if f["faces"] == "-v" and n_uv[1] < -0.9 and abs((va + vb) / 2 - f["v"]) < f.get("v_tol", 0.8) \
                        and min(ua, ub) >= f["u_range"][0] - 0.3 and max(ua, ub) <= f["u_range"][1] + 0.3:
                    hit = k
                    break
            if hit:
                f = photo[hit]["face"]
                U = lambda uu: (uu - f["u_range"][0]) / (f["u_range"][1] - f["u_range"][0])
                Vv = lambda y: y / f["top_m"]
                y_ph = max(ylo, f.get("photo_from_m", 0.0))
                walls[hit].append(_quad(*_wall(a, b, y_ph, eave), [[U(ua), Vv(y_ph)], [U(ub), Vv(y_ph)], [U(ub), Vv(eave)], [U(ua), Vv(eave)]], dn))
                if f.get("photo_from_m", 0.0) > max(ylo, 0.0):
                    # lower storeys hidden by trees in every frame: inferred texture in the observed style
                    y0 = max(ylo, 0.0)
                    hf_ = f["photo_from_m"]
                    walls[hit + "_lower"].append(_quad(*_wall(a, b, y0, y_ph), [[U(ua), y0 / hf_], [U(ub), y0 / hf_], [U(ub), y_ph / hf_], [U(ua), y_ph / hf_]], dn))
                if ylo < 0:   # foundation below the lowest ground point: plain stone, mostly buried
                    walls["plain"].append(_quad(*_wall(a, b, ylo, 0.0), [[0, ylo / 4], [L / 4, ylo / 4], [L / 4, 0], [0, 0]], dn))
                status = "observed"
            else:
                bw = spec["procedural_facade"]["bay_m"]
                s0 = 0.0
                walls[key].append(_quad(A, B, C, D, [[s0, ylo / eave], [L / bw, ylo / eave], [L / bw, 1], [s0, 1]], dn))
                status = "inferred"
            meta_faces.append({"block": blk["id"], "length_m": round(L, 2), "status": status, "photo": hit})
        # relief: plinth, string courses, cornice
        poly = blk["poly"]
        pf = spec["procedural_facade"]
        rel = []
        rel += _ring(poly, 0.08, base_y - found, base_y + pf["plinth_m"])
        for sc in pf["string_courses_m"]:
            if sc < eave - 0.3:
                rel += _ring(poly, 0.12, base_y + sc, base_y + sc + 0.22)
        rel += _ring(poly, 0.28, base_y + eave - 0.35, base_y + eave)
        for m in rel:
            m.vertices = np.array([to_local([x, y, z]) for x, y, z in m.vertices])
            bands.append(m)
        # roof
        tris, gables = _roof(blk["rect"], frame, base_y + eave, {**blk["roof"], "ridge_m": base_y + blk["roof"].get("ridge_m", eave)}
                             if blk["roof"]["type"] != "flat" else blk["roof"], overhang=blk["roof"].get("overhang", 0.35))
        bc = frame.to_xz(np.array([(blk["rect"][0] + blk["rect"][2]) / 2, (blk["rect"][1] + blk["rect"][3]) / 2]))
        tris = _fix_winding([(np.asarray(a), np.asarray(b), np.asarray(c)) for a, b, c in tris],
                            np.array([bc[0], base_y + eave - 5.0, bc[1]]))
        rm = trimesh.Trimesh(np.array([to_local(p) for t in tris for p in t]), np.arange(len(tris) * 3).reshape(-1, 3), process=False)
        roofs.append(_uv_planar(rm, 2.0))
        # gable triangles: wall texture (photo where the gable faces the camera)
        for side, (ua_, va_), (ub_, vb_), mid in gables:
            ridge_y = blk["roof"]["ridge_m"]
            a3 = frame.to_xz(np.array([ua_, va_]))
            b3 = frame.to_xz(np.array([ub_, vb_]))
            if side in ("-v", "+v"):
                m3 = frame.to_xz(np.array([mid, va_]))
            else:
                m3 = frame.to_xz(np.array([ua_, mid]))
            A = to_local([a3[0], base_y + eave, a3[1]])
            B = to_local([b3[0], base_y + eave, b3[1]])
            M = to_local([m3[0], base_y + ridge_y, m3[1]])
            sgn = -1.0 if side[0] == "-" else 1.0
            gout = (frame.v if side[1] == "v" else frame.u) * sgn
            hit = None
            for k, ph in photo.items():
                f = ph["face"]
                if side == "-v" and f["faces"] == "-v" and f["u_range"][0] - 0.5 <= min(ua_, ub_) and max(ua_, ub_) <= f["u_range"][1] + 0.5 \
                        and abs(va_ - f["v"]) < f.get("v_tol", 0.8) + 0.4:
                    hit = k
            if hit:
                f = photo[hit]["face"]
                U = lambda uu: (uu - f["u_range"][0]) / (f["u_range"][1] - f["u_range"][0])
                uvs = [[U(ua_), eave / f["top_m"]], [U(ub_), eave / f["top_m"]], [U(mid if side[1] == 'v' else ua_), ridge_y / f["top_m"]]]
                walls[hit].append(_tri(A, B, M, uvs, gout))
            else:
                w = float(np.hypot(*(b3 - a3)))
                walls["plain"].append(_tri(A, B, M, [[0, 0], [w / 4, 0], [w / 8, (ridge_y - eave) / 4]], gout))
            meta_faces.append({"block": blk["id"], "gable": side, "status": "observed" if hit else "inferred", "photo": hit})
        # collider: block prism to eave (+ roof volume is covered by the visual roof; players cannot reach it)
        col = _extrude(poly, base_y - found, base_y + eave)
        col.vertices = np.array([to_local(p) for p in col.vertices])
        collider.append(col)

    # ---- extras (belvedere, chimneys, finials): simple boxes, status recorded in spec
    extras = []
    for ex in spec.get("extras", []):
        u0, v0, u1, v1 = ex["rect_uv"]
        poly = Polygon(frame.to_xz(np.array([[u0, v0], [u1, v0], [u1, v1], [u0, v1]])))
        m = _extrude(orient(poly, 1.0), base_y + ex["base_m"], base_y + ex["top_m"])
        m.vertices = np.array([to_local(p) for p in m.vertices])
        extras.append(m)

    # ---- assemble scene
    sc = trimesh.Scene()

    def add(name, meshes, mat):
        m = _with(meshes, mat) if isinstance(meshes, list) else meshes
        if m is not None:
            sc.add_geometry(m, node_name=f"{bsc}_{name}", geom_name=f"{bsc}_{name}")
    for k, ph in photo.items():
        add(f"facade_{k}", walls[k], _material(f"photo_{k}", ph["img"]))
        if walls[k + "_lower"]:
            low = lower_texture(ph["face"], spec, ppm=ppm)
            low.save(work / "textures" / f"{k}_lower_inferred.png")
            add(f"facade_{k}_lower", walls[k + "_lower"], _material(f"inferred_{k}_lower", low))
    for k, img in bay_imgs.items():
        add(f"facade_{k}", walls[k], _material(f"inferred_{k}", img))
    add("gables_plain", walls["plain"], _material("inferred_stone", plain))
    trim_rgb = spec["materials"]["trim"]["rgb"]
    if bands:
        tm = trimesh.util.concatenate([trimesh.Trimesh(m.vertices, m.faces, process=False) for m in bands])
        tm.visual = trimesh.visual.TextureVisuals(uv=np.full((len(tm.vertices), 2), 0.5),
                                                  material=_material("trim_stone", Image.new("RGB", (4, 4), _rgb(trim_rgb))))
        sc.add_geometry(tm, node_name=f"{bsc}_relief", geom_name=f"{bsc}_relief")
    rm = trimesh.util.concatenate(roofs)
    uv = np.column_stack([rm.vertices[:, 0] / 2.0, rm.vertices[:, 2] / 2.0])
    rm.visual = trimesh.visual.TextureVisuals(uv=uv, material=_material("roof_tiles", tiles, 0.8))
    sc.add_geometry(rm, node_name=f"{bsc}_roof", geom_name=f"{bsc}_roof")
    if extras:
        em = trimesh.util.concatenate(extras)
        em.visual = trimesh.visual.TextureVisuals(uv=np.column_stack([em.vertices[:, 0] / 4, em.vertices[:, 1] / 4]),
                                                  material=_material("extras_stone", plain))
        sc.add_geometry(em, node_name=f"{bsc}_extras", geom_name=f"{bsc}_extras")
    out_glb = work / "runtime" / f"{bsc}.glb"
    sc.export(out_glb)
    colm = trimesh.util.concatenate(collider + [r.copy() for r in roofs])
    colm.visual = trimesh.visual.ColorVisuals(colm)
    trimesh.Scene(colm).export(work / "runtime" / f"{bsc}_collider.glb")

    # ---- publish into the runtime asset folder and record
    pub = CAMPUS_DIR / RUNTIME_SUBDIR
    pub.mkdir(parents=True, exist_ok=True)
    shutil.copy2(out_glb, pub / f"{bsc}.glb")
    shutil.copy2(work / "runtime" / f"{bsc}_collider.glb", pub / f"{bsc}_collider.glb")
    n_obs = sum(1 for f in meta_faces if f["status"] == "observed")
    meta = {
        "registryId": bsc, "runtimeId": spec["runtimeId"], "name": spec["name"], "generated_at": now_iso(),
        "method": spec["method"],
        "position": [round(centre[0], 3), round(base_y, 3), round(centre[1], 3)],
        "footprint": {"source": rb.get("footprintSource", "runtime"), "status": rb.get("footprintStatus"),
                      "area_m2": round(fp.area, 1), "uncovered_by_blocks_m2": round(left, 2)},
        "ground": {"min_y": round(gmin, 2), "max_y": round(gmax, 2), "foundation_below_base_m": round(found, 2)},
        "blocks": [{k: blk[k] for k in ("id", "eave_m", "roof", "status", "source") if k in blk} | {"area_m2": round(blk["poly"].area, 1)} for blk in blocks],
        "faces": meta_faces,
        "observed_face_count": n_obs, "inferred_face_count": len(meta_faces) - n_obs,
        "photo_textures": {k: {"frame": ph["face"]["frame"], "video": ph["face"].get("video"), "t_s": ph["face"].get("t_s"), **ph["info"]} for k, ph in photo.items()},
        "extras": spec.get("extras", []),
        "materials": spec["materials"],
        "sources": spec.get("sources", []),
        "files": {"visual": f"{RUNTIME_SUBDIR}/{bsc}.glb", "collider": f"{RUNTIME_SUBDIR}/{bsc}_collider.glb"},
    }
    write_json(work / "metadata.json", meta)
    reg = read_json(ASSETS_JSON) if ASSETS_JSON.exists() else {"campusAssets": [], "metadata": {}, "replacesAssets": []}
    aid = f"arch-{bsc}"
    reg["campusAssets"] = [a for a in reg["campusAssets"] if a["id"] != aid] + [{
        "id": aid, "type": "building", "url": f"{RUNTIME_SUBDIR}/{bsc}.glb",
        "position": meta["position"], "rotation": [0, 0, 0], "scale": [1, 1, 1],
        "colliderUrl": f"{RUNTIME_SUBDIR}/{bsc}_collider.glb"}]
    reg["metadata"][aid] = {"status": "reconstructed (hybrid)", "registryId": bsc, "buildingId": spec["runtimeId"],
                           "method": spec["method"], "observedFaces": n_obs, "inferredFaces": len(meta_faces) - n_obs,
                           "details": f"data/architecture/{bsc}/metadata.json",
                           "note": "Photo textures on observed facades; other facades use an inferred texture in the same style."}
    rep = f"bldg-{spec['runtimeId']}"
    if rep not in reg["replacesAssets"]:
        reg["replacesAssets"].append(rep)
    write_json(ASSETS_JSON, reg)
    log.info("%s %s: %d blocks, %d observed / %d inferred faces, base y %.2f", bsc, spec["name"], len(blocks), n_obs,
             len(meta_faces) - n_obs, base_y)
    return meta
