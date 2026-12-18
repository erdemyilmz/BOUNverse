"""Step 21A foliage atlases (2x2 cells, RGBA colour + GL normal + roughness + translucency), from CC0 ambientCG scans:
  ovate   : LeafSet022 (ovate entire leaves) recoloured to summer green, alternate sprays: mature terrace broadleaves
  laurel  : LeafSet022, darker glossy evergreen, dense short sprays: bay/cherry-laurel-like ovoid trees and informal shrubs
  smallleaf: LeafSet022 at 1/4 size, packed clumps: clipped box/privet hedges, balls and columns (seen at canopy scale)
  ivy     : LeafSet016 (lobed) recoloured dark evergreen, small, packed: climbing ivy mats"""
import sys, json, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import foliage18 as F
from common_ng import NG
OUT = NG / "work/v21/foliage"; OUT.mkdir(parents=True, exist_ok=True)
SRC = {"ovate": "ambientCG LeafSet022 (CC0), recoloured summer green", "laurel": "ambientCG LeafSet022 (CC0), recoloured dark evergreen",
       "smallleaf": "ambientCG LeafSet022 (CC0), reduced and packed into clipped-shrub clumps", "ivy": "ambientCG LeafSet016 (CC0), recoloured dark evergreen ivy"}


def save(kind, cv_):
    import cv2
    from scipy import ndimage
    idx = ndimage.distance_transform_edt(cv_.a < .05, return_distances=False, return_indices=True)
    c = cv_.c[idx[0], idx[1]]; n = cv_.n[idx[0], idx[1]]
    rgba = (np.dstack([np.clip(c, 0, 1), cv_.a]) * 255 + .5).astype(np.uint8)
    cv2.imwrite(str(OUT / f"{kind}_color.png"), rgba)
    cv2.imwrite(str(OUT / f"{kind}_normal.png"), (np.clip(n, 0, 1) * 255 + .5).astype(np.uint8))
    cv2.imwrite(str(OUT / f"{kind}_rough.png"), (np.clip(cv_.r, 0, 1) * 255 + .5).astype(np.uint8))
    cv2.imwrite(str(OUT / f"{kind}_trans.png"), (np.clip(cv_.t, 0, 1) * 255 + .5).astype(np.uint8))
    print(kind, "coverage", round(float((cv_.a > .5).mean()), 3))


def compose(kind, S=1024, seed=5):
    rng = np.random.default_rng(seed); cv_ = F.Canvas(S); h = S // 2
    base = F.sprites_acg("LeafSet016" if kind == "ivy" else "LeafSet022")
    hue, sat, val = {"ovate": (88, .46, .86), "laurel": (96, .5, .62), "smallleaf": (92, .5, .7), "ivy": (100, .45, .55)}[kind]
    for cell in range(4):
        ox, oy = (cell % 2) * h, (cell // 2) * h
        leaves = [F.recolor(s, hue + rng.uniform(-6, 6), sat, val * rng.uniform(.9, 1.08), rng) for s in base]
        if kind in ("ovate", "laurel"):
            L = h * .92; x0, y0 = ox + h / 2 + rng.normal(0, h * .03), oy + h * .98; bend = rng.normal(0, .15)
            pts = [(x0 + bend * L * t * t, y0 - L * t * .85) for t in np.linspace(0, 1, 14)]
            for a, b in zip(pts[:-1], pts[1:]): cv_.stem(a, b, max(2, S / 512 * 2.5))
            n = int(rng.integers(9, 13)) if kind == "ovate" else int(rng.integers(12, 17))
            for k in range(n):
                t = .15 + .8 * k / n; p = pts[int(t * 13)]; side = 1 if k % 2 else -1
                ln = h * (rng.uniform(.24, .32) if kind == "ovate" else rng.uniform(.2, .27))
                cv_.put(leaves[int(rng.integers(len(leaves)))], p[0], p[1], ln, side * rng.uniform(30, 70), tint=rng.uniform(.88, 1.08, 3), trans=.55 if kind == "ovate" else .3)
            cv_.put(leaves[int(rng.integers(len(leaves)))], pts[-1][0], pts[-1][1] + h * .02, h * .3, rng.normal(0, 8), trans=.5)
        else:   # packed clumps of small leaves filling a disc (seen face-on on clipped surfaces)
            cx, cy = ox + h / 2, oy + h / 2
            for k in range(int(rng.integers(260, 300)) if kind == "smallleaf" else int(rng.integers(70, 90))):
                rr = h * (.42 if kind == "smallleaf" else .32) * np.sqrt(rng.random()); a = rng.uniform(0, 2 * np.pi)
                ln = h * (rng.uniform(.07, .1) if kind == "smallleaf" else rng.uniform(.1, .14))
                cv_.put(leaves[int(rng.integers(len(leaves)))], cx + rr * np.cos(a), cy + rr * np.sin(a), ln, rng.uniform(0, 360),
                        tint=rng.uniform(.8, 1.1, 3) * (.75 + .25 * (1 - rr / (h * .46))), trans=.25)
    save(kind, cv_)


if __name__ == "__main__":
    for k in SRC: compose(k)
    json.dump(SRC, open(OUT / "sources.json", "w"), indent=1)
