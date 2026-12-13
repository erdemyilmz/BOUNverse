"""Quad-wide registration of the TMsyf4WBJ9Q 385-500 s COLMAP model.

The accepted Atlas georeference (data/reconstructions/.../georef.json) was scaled on the 9.1 m passage
gap; over the whole walk it is about 0.82x too small (see data/architecture/hw/scale_check.json). For
Güney Meydan the camera path is re-fitted to the mapped footways it follows (ICP, 2D similarity,
310 cameras, median residual 0.76 m). The start of the walk then lies at the roundabout, as the frames
at 385-388 s show. This transform is used only to locate trees and small features in the quad; the
accepted splat registration is not changed."""
import json
import numpy as np
from architecture.views import Views
from common import DATA_DIR

_P = np.load(DATA_DIR / "guney_meydan/tm_icp_1.226.npy")
SC, R2, T2 = _P[0], _P[1:5].reshape(2, 2), _P[5:7]


class QuadViews(Views):
    def __init__(self):
        super().__init__("seg_TMsyf4WBJ9Q_385-500s")
        self.CL = self.colmap_to_local(self._colmap_centres()) if hasattr(self, "_colmap_centres") else self.CL

    def to_quad(self, L):
        """georef-local -> quad-corrected local (x, z similarity; y scaled about the camera height)."""
        L = np.atleast_2d(np.asarray(L, float))
        xz = (SC * (R2 @ L[:, [0, 2]].T)).T + T2
        return np.column_stack([xz[:, 0], L[:, 1] * SC, xz[:, 1]])

    def from_quad(self, Q):
        Q = np.atleast_2d(np.asarray(Q, float))
        xz = (R2.T @ ((Q[:, [0, 2]] - T2).T)).T / SC
        return np.column_stack([xz[:, 0], Q[:, 1] / SC, xz[:, 1]])

    def cam_quad(self):
        return self.to_quad(self.CL)

    def project_quad(self, i, Q):
        return self.project(i, self.from_quad(Q))


def ground_overlay(q: QuadViews, i, eye=1.6, step=5, extent=80, paths=None, out=None):
    """Frame i with the quad-local ground grid (plane at camera height - eye) and mapped paths drawn on it."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(q.image_path(i)).convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    f = ImageFont.truetype("arial.ttf", 13)
    c = q.cam_quad()[i]
    gy = c[1] - eye
    x0, z0 = int(c[0] // step * step) - extent, int(c[2] // step * step) - extent

    def draw_poly(P, col, w=1):
        P = np.asarray(P, float)
        uv, dep = q.project_quad(i, P)
        for a in range(len(P) - 1):
            if dep[a] > 0.5 and dep[a + 1] > 0.5:
                d.line([tuple(uv[a]), tuple(uv[a + 1])], fill=col, width=w)

    for gx in range(x0, x0 + 2 * extent + 1, step):
        zs = np.linspace(z0, z0 + 2 * extent, 200)
        draw_poly(np.column_stack([np.full(200, gx), np.full(200, gy), zs]), (255, 255, 0, 150 if gx % 10 == 0 else 60))
    for gz in range(z0, z0 + 2 * extent + 1, step):
        xs = np.linspace(x0, x0 + 2 * extent, 200)
        draw_poly(np.column_stack([xs, np.full(200, gy), np.full(200, gz)]), (0, 255, 255, 150 if gz % 10 == 0 else 60))
    for gx in range(x0, x0 + 2 * extent + 1, 10):
        for gz in range(z0, z0 + 2 * extent + 1, 10):
            uv, dep = q.project_quad(i, [[gx, gy, gz]])
            if 0.5 < dep[0] < 60 and 0 <= uv[0, 0] < im.width and 0 <= uv[0, 1] < im.height:
                d.text(tuple(uv[0]), f"{gx},{gz}", fill=(255, 255, 255), font=f, stroke_width=2, stroke_fill=(0, 0, 0))
    for P in paths or []:
        P = np.asarray(P, float)
        P = np.column_stack([P[:, 0], np.full(len(P), gy), P[:, -1]])
        dense = []
        for a in range(len(P) - 1):
            for t in np.linspace(0, 1, 20, endpoint=False):
                dense.append(P[a] * (1 - t) + P[a + 1] * t)
        dense.append(P[-1])
        draw_poly(dense, (255, 0, 0, 230), 2)
    if out:
        im.save(out, quality=88)
    return im


def ruler_frame(q: QuadViews, i, out):
    """Frame i with a pixel-column ruler (every 25 px, labelled every 100) for reading bearings."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(q.image_path(i)).convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    f = ImageFont.truetype("arial.ttf", 14)
    for u in range(0, im.width, 25):
        L = 18 if u % 100 == 0 else 8
        for y0 in (0, im.height - L):
            d.line([(u, y0), (u, y0 + L)], fill=(255, 0, 0, 255), width=2 if u % 100 == 0 else 1)
        if u % 100 == 0:
            d.text((u + 2, 18), str(u), fill=(255, 255, 0), font=f, stroke_width=2, stroke_fill=(0, 0, 0))
            d.text((u + 2, im.height - 36), str(u), fill=(255, 255, 0), font=f, stroke_width=2, stroke_fill=(0, 0, 0))
            d.line([(u, 0), (u, im.height)], fill=(255, 255, 0, 40), width=1)
    for v in range(0, im.height, 25):
        L = 18 if v % 100 == 0 else 8
        for x0 in (0, im.width - L):
            d.line([(x0, v), (x0 + L, v)], fill=(0, 255, 255, 255), width=2 if v % 100 == 0 else 1)
        if v % 100 == 0 and v:
            d.text((20, v - 8), str(v), fill=(0, 255, 255), font=f, stroke_width=2, stroke_fill=(0, 0, 0))
            d.text((im.width - 50, v - 8), str(v), fill=(0, 255, 255), font=f, stroke_width=2, stroke_fill=(0, 0, 0))
    d.text((10, 40), f"frame {i} {q.names[i]}", fill=(255, 255, 255), font=f, stroke_width=2, stroke_fill=(0, 0, 0))
    im.save(out, quality=90)


def bearing_ray(q: QuadViews, i, u, v=None):
    """Horizontal ray (origin xz, unit direction xz) in quad-local coordinates through pixel column u."""
    v = q.cy if v is None else v
    dcam = np.array([(u - q.cx) / q.fx, (v - q.cy) / q.fy, 1.0])
    Xc = q.C[i]
    Xd = Xc + q.R[i].T @ dcam * 5.0
    A = q.to_quad(q.colmap_to_local(np.array([Xc, Xd])))
    o, d = A[0, [0, 2]], A[1, [0, 2]] - A[0, [0, 2]]
    return o, d / np.linalg.norm(d)


def triangulate(q: QuadViews, obs):
    """obs: [(frame, u), ...] -> least-squares xz intersection and per-ray residuals (m)."""
    rays = [bearing_ray(q, i, u) for i, u in obs]
    A, b = np.zeros((2, 2)), np.zeros(2)
    for o, d in rays:
        P = np.eye(2) - np.outer(d, d)
        A += P
        b += P @ o
    x = np.linalg.solve(A, b)
    res = [float(np.linalg.norm((np.eye(2) - np.outer(d, d)) @ (x - o))) for o, d in rays]
    behind = [float(np.dot(x - o, d)) < 0 for o, d in rays]
    return x, res, behind


def column_of(q: QuadViews, i, xz):
    """Pixel column(s) at which ground positions xz appear in frame i (nan when behind the camera)."""
    xz = np.atleast_2d(np.asarray(xz, float))
    c = q.cam_quad()[i]
    Q = np.column_stack([xz[:, 0], np.full(len(xz), c[1]), xz[:, 1]])
    uv, dep = q.project_quad(i, Q)
    u = uv[:, 0]
    u[dep <= 0] = np.nan
    return u


_HF = None


def _terrain():
    global _HF
    if _HF is None:
        from geospatial.scene import load_scene
        _HF = load_scene()[1]
    return _HF


def ground_point(q: QuadViews, i, u, v, eye=1.55):
    """Single-view ground intersection of pixel (u, v): ray marched against a ground surface that is the
    camera's own ground level (camera height - eye) plus the DEM slope relative to the camera position."""
    hf = _terrain()
    dcam = np.array([(u - q.cx) / q.fx, (v - q.cy) / q.fy, 1.0])
    Xc = q.C[i]
    A = q.to_quad(q.colmap_to_local(np.array([Xc, Xc + q.R[i].T @ dcam])))
    o, d = A[0], A[1] - A[0]
    d /= np.linalg.norm(d)
    g0 = o[1] - eye - float(hf.sample(o[0], o[2]))
    prev = 0.0
    for t in np.arange(0.5, 150, 0.25):
        p = o + d * t
        if p[1] <= float(hf.sample(p[0], p[2])) + g0:
            return p, t
        prev = t
    return None, None
