"""Tiny mesh accumulator for Step 21A static landscape pieces (world or local metres, world-scale UVs)."""
import io, numpy as np
from PIL import Image

class Kit:
    def __init__(self): self.parts = {}
    def _p(self, m): return self.parts.setdefault(m, {"pos": [], "nrm": [], "uv": [], "idx": [], "col": []})
    def quad(self, m, a, b, c, d, uv=None, tile=1.0, col=None, flip=False):
        """a-b-c-d counter-clockwise seen from the front; uv default: planar on the quad's own axes in metres / tile."""
        P = self._p(m); a, b, c, d = map(np.asarray, (a, b, c, d)); n = np.cross(b - a, d - a); ln = np.linalg.norm(n)
        if ln < 1e-9: return
        n = n / ln
        if flip: n = -n; a, b, c, d = a, d, c, b
        if uv is None:
            e1 = (b - a) / max(np.linalg.norm(b - a), 1e-9); e2 = np.cross(n, e1)
            uv = [[(q - a) @ e1 / tile, (q - a) @ e2 / tile] for q in (a, b, c, d)]
        k = len(P["pos"]); P["pos"] += [a, b, c, d]; P["nrm"] += [n] * 4; P["uv"] += list(uv)
        P["col"] += [col if col is not None else (1, 1, 1, 1)] * 4; P["idx"] += [[k, k + 1, k + 2], [k, k + 2, k + 3]]
    def box(self, m, lo, hi, tile=1.0, col=None, skip=()):
        x0, y0, z0 = lo; x1, y1, z1 = hi
        F = {"top": [(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)], "bottom": [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
             "x0": [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], "x1": [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
             "z0": [(x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)], "z1": [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]}
        for k, q in F.items():
            if k not in skip: self.quad(m, *q, tile=tile, col=col)
    def arrays(self, m):
        P = self.parts[m]
        return {"pos": np.array(P["pos"], np.float32), "nrm": np.array(P["nrm"], np.float32), "uv": np.array(P["uv"], np.float32),
                "idx": np.array(P["idx"], np.uint32), "color": np.array(P["col"], np.float32)}

def jpg(arr, q=88):
    b = io.BytesIO(); Image.fromarray(arr).save(b, "JPEG", quality=q, optimize=True); return b.getvalue(), "image/jpeg"
def png(arr):
    b = io.BytesIO(); Image.fromarray(arr).save(b, "PNG", optimize=True); return b.getvalue(), "image/png"
def load(path, size=None):
    im = Image.open(path).convert("RGB")
    if size: im = im.resize((size, size), Image.LANCZOS)
    return np.asarray(im)
