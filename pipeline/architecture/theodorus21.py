"""Step 21A: Theodorus Hall (BSC-014), add the gabled bays to the 19A model (nothing else changed).

Evidence (reference only, nothing used as texture):
  observed : five straight-sided stone gables rising above the eave of the long street facade - two large ones over
             projecting bays (one over the arched entrance) and three small dormer gables - each with a stone coping,
             kneelers at the shoulders and a window in the gable (Robert College photograph 'Theodorus Hall', 1922,
             public domain; university GIS POI photo geopoi/54/49: entrance under a gable, arched red-brown door)
  estimated: positions along the facade from the 1922 photograph (fractions of the facade length 0.115, 0.39, 0.57,
             0.72, 0.85 from the west end), widths 3.0 / 5.0 / 2.6 / 2.6 / 5.5 m, apex 2.8 m (small) and 4.2 m (large)
             above the 11.6 m eave (+-0.7 m)
  estimated: the gabled facade is the south (street) side, facing Anderson Hall: both photographs show it from a
             road with a stone retaining wall in front
  inferred : two-light mullioned gable windows, slate gable roofs running back into the main roof.
Collider unchanged (the gables are above the eave). usage: python -m architecture.theodorus21  (pipeline venv)"""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments/nextgen/scripts"))
from glb_io import Doc, rewrite                                     # noqa: E402

SRC = ROOT / "data/architecture/BSC-014/runtime/BSC-014.glb"; OUT = ROOT / "data/architecture/BSC-014/v21"
P0 = np.array([83.759, -18.117, 1.697])
FACADE = (np.array([64.2, 9.9]), np.array([100.3, 15.0]))          # south facade, west -> east (world x, z)
EAVE, RIDGE, HALF = 11.6, 16.4, 10.9
GABLES = [(.115, 3.0, 2.8, "small"), (.39, 5.0, 4.2, "large (entrance bay)"), (.57, 2.6, 2.8, "small"), (.72, 2.6, 2.8, "small"), (.85, 5.5, 4.2, "large")]


class Acc:
    def __init__(self): self.P, self.N, self.UV, self.I = [], [], [], []
    def quad(self, a, b, c, d, tile=1.0):
        a, b, c, d = map(np.asarray, (a, b, c, d)); n = np.cross(b - a, d - a); n = n / (np.linalg.norm(n) + 1e-9)
        e1 = (b - a) / (np.linalg.norm(b - a) + 1e-9); e2 = np.cross(n, e1)
        k = len(self.P); self.P += [a, b, c, d]; self.N += [n] * 4; self.UV += [[(q - a) @ e1 / tile, (q - a) @ e2 / tile] for q in (a, b, c, d)]
        self.I += [[k, k + 1, k + 2], [k, k + 2, k + 3]]
    def tri(self, a, b, c, tile=1.0):
        self.quad(a, b, c, c, tile)
    def box(self, c, ax, ay, az):
        """oriented box: centre c, half-axis vectors ax, ay, az."""
        c, ax, ay, az = map(np.asarray, (c, ax, ay, az))
        V = [c + sx * ax + sy * ay + sz * az for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        for f in ((0, 4, 6, 2), (1, 3, 7, 5), (0, 1, 5, 4), (2, 6, 7, 3), (0, 2, 3, 1), (4, 5, 7, 6)):
            self.quad(*[V[i] for i in f])
    def prim(self, node, mat):
        P = np.array(self.P, np.float32); I = np.array(self.I, np.int64)
        I = I[np.linalg.norm(np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]), axis=1) > 1e-8]
        return {"node": node, "material": mat, "pos": P, "nrm": np.array(self.N, np.float32), "uv": np.array(self.UV, np.float32),
                "uv1": None, "uv2": None, "color": None, "idx": I}


def build():
    doc = Doc(SRC); prims = doc.prims(); mat = {p["node"].split("_")[-1]: p["material"] for p in prims}
    a, b = FACADE; L = float(np.linalg.norm(b - a)); d = (b - a) / L; n = np.array([-d[1], d[0]])
    if n[1] < 0: n = -n                                              # outward = south (+z)
    slope = (RIDGE - EAVE) / HALF
    # facade plane offset: where the 19A stone wall actually is (outermost stone vertices on this side)
    st = [p for p in prims if p["node"].endswith("stone")][0]["pos"]; w2 = st[:, [0, 2]] + P0[[0, 2]]
    off = float(np.percentile((w2 - a) @ n, 99.5))
    L3 = lambda u, y, t: np.array([*(a + d * u + n * (off - t)) - P0[[0, 2]], 0.0])[[0, 2, 1]] * 0 + np.array([(a + d * u + n * (off - t))[0] - P0[0], y, (a + d * u + n * (off - t))[1] - P0[2]])
    S, T, R, F, G = Acc(), Acc(), Acc(), Acc(), Acc(); spec = []
    for frac, w, h, kind in GABLES:
        u = frac * L; ya = EAVE + .6 + h; ys = EAVE + .6
        tr = (ya - EAVE) / slope; te = (ys - EAVE) / slope
        l, r = u - w / 2, u + w / 2
        # gable wall (front), from the eave line up: shoulders then the triangle; wall 0.45 m proud of the roof line
        S.quad(L3(l, EAVE - .2, 0), L3(r, EAVE - .2, 0), L3(r, ys, 0), L3(l, ys, 0), 2.0)
        S.tri(L3(l, ys, 0), L3(r, ys, 0), L3(u, ya, 0), 2.0)
        # side cheeks (shoulder strip down to the main roof)
        for s, sg in ((l, -1), (r, 1)):
            q = [L3(s, EAVE - .2, 0), L3(s, ys, 0), L3(s, ys, te)]
            S.tri(*(q if sg > 0 else q[::-1]), 2.0)
        # slate gable roof back into the main roof (ridge to the valley)
        for s, sg in ((l, -1), (r, 1)):
            q = [L3(s - sg * .25, ys - .12, -.15), L3(u, ya + .05, -.15), L3(u, ya + .05, tr), L3(s, ys, te)]
            R.quad(*(q[::-1] if sg < 0 else q), 1.0)
        # stone coping on both rakes, kneelers, apex finial
        for s in (l, r):
            p0, p1 = L3(s, ys, -.08), L3(u, ya, -.08); mid = (p0 + p1) / 2; ax = (p1 - p0) / 2
            nn = np.array([n[0], 0, n[1]]); up = np.cross(ax, nn); up = up / np.linalg.norm(up) * .09
            if up[1] < 0: up = -up
            T.box(mid + up, ax * 1.02, up, nn * .3)
            T.box(L3(s, ys - .05, -.08), np.array([d[0], 0, d[1]]) * .3, np.array([0, .22, 0]), np.array([n[0], 0, n[1]]) * .32)
        T.box(L3(u, ya + .35, -.08), np.array([d[0], 0, d[1]]) * .14, np.array([0, .32, 0]), np.array([n[0], 0, n[1]]) * .14)
        # gable window: two lights, stone surround and mullion
        ww, wh = (1.6, 1.5) if w >= 4 else (1.0, 1.2); y0 = EAVE + .15
        G.quad(L3(u - ww / 2, y0, -.02), L3(u + ww / 2, y0, -.02), L3(u + ww / 2, y0 + wh, -.02), L3(u - ww / 2, y0 + wh, -.02))
        for s in (u - ww / 2 - .08, u + ww / 2 + .08):
            T.box(L3(s, y0 + wh / 2, -.1), np.array([d[0], 0, d[1]]) * .1, np.array([0, wh / 2 + .1, 0]), np.array([n[0], 0, n[1]]) * .1)
        for yy in (y0 - .08, y0 + wh + .1):
            T.box(L3(u, yy, -.1), np.array([d[0], 0, d[1]]) * (ww / 2 + .18), np.array([0, .1, 0]), np.array([n[0], 0, n[1]]) * .12)
        F.box(L3(u, y0 + wh / 2, -.06), np.array([d[0], 0, d[1]]) * .05, np.array([0, wh / 2, 0]), np.array([n[0], 0, n[1]]) * .05)
        spec.append({"u_m": round(u, 2), "fraction": frac, "width_m": w, "apex_above_eave_m": round(ya - EAVE, 2), "kind": kind,
                     "status": "observed (presence, order) / estimated (position, size)"})
    new = [S.prim("BSC-014g_stone", mat["stone"]), T.prim("BSC-014g_trim", mat["trim"]), R.prim("BSC-014g_roof", mat["roof"]),
           F.prim("BSC-014g_frame", mat["frame"]), G.prim("BSC-014g_glass", mat["glass"])]
    OUT.mkdir(parents=True, exist_ok=True); fn = OUT / "BSC-014_v21_arch.glb"
    rewrite(doc, prims + new, fn, root_extras={"step": "21A", "registryId": "BSC-014", "change": "gabled bays added on the south facade"})
    json.dump({"registryId": "BSC-014", "step": "21A", "facade_offset_m": round(off, 3), "facade": "south (street) side, estimated", "gables": spec,
               "evidence": __doc__.split("\n", 2)[2]}, open(OUT / "spec21.json", "w"), indent=1, ensure_ascii=False)
    print(fn, sum(len(p["idx"]) for p in new), "new tris; facade offset", round(off, 2))


if __name__ == "__main__":
    build()
