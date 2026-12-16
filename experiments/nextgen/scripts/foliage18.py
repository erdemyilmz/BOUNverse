"""Step 18A photographic foliage cluster atlases. Sprites are cut from CC0 photographic leaf/needle atlases
(ambientCG LeafSet019/024/027, Poly Haven pine_tree_01 twig maps) and composed into small natural clusters (sprays,
needle tufts) with consistent colour, GL normal (rotated with each sprite), roughness and a translucency map.
Output: work/v18/foliage/<kind>_{color.png (RGBA), normal.png, rough.png, trans.png}, 2x2 cells (4 variants)."""
import json

import cv2
import numpy as np

from common_ng import NG

SRC = NG / "library/src"; OUT = NG / "work/v18/foliage"


def acg(aid, ch):
    p = SRC / f"acg_{aid}" / f"{aid}_2K-PNG_{ch}.png"
    im = cv2.imread(str(p), cv2.IMREAD_UNCHANGED if ch != "Color" else cv2.IMREAD_COLOR)
    if im.dtype == np.uint16:
        im = (im.astype(np.float32) / 257.0 + .5).astype(np.uint8)
    return im


def sprites_acg(aid, pick=None, min_area=2000):
    col, op, nr, ro = acg(aid, "Color"), acg(aid, "Opacity"), acg(aid, "NormalGL"), acg(aid, "Roughness")
    op = op if op.ndim == 2 else op[..., 0]
    n, lab, st, _ = cv2.connectedComponentsWithStats((op > 100).astype(np.uint8), 8)
    out = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a < min_area:
            continue
        m = 8; x0, y0, x1, y1 = max(0, x - m), max(0, y - m), min(op.shape[1], x + w + m), min(op.shape[0], y + h + m)
        msk = (lab[y0:y1, x0:x1] == i).astype(np.uint8)
        msk = cv2.dilate(msk, np.ones((5, 5), np.uint8))
        out.append(dict(c=col[y0:y1, x0:x1], a=(op[y0:y1, x0:x1] * msk), n=nr[y0:y1, x0:x1, :3] if nr.ndim == 3 else nr[y0:y1, x0:x1],
                        r=ro[y0:y1, x0:x1] if ro.ndim == 2 else ro[y0:y1, x0:x1, 0]))
    if pick is not None:
        out = [out[k] for k in pick if k < len(out)]
    return out


def sprites_pine():
    d = SRC / "maps_pine_tree_01"
    c = cv2.imread(str(d / "twig_diff.png")); a = cv2.imread(str(d / "twig_alpha.png"), 0)
    nr = cv2.imread(str(d / "twig_nor_gl.png")); arm = cv2.imread(str(d / "twig_arm.png"))
    out = []
    for (x0, y0, x1, y1), rot in [((0, 60, 500, 920), 0), ((1290, 660, 2040, 1060), 90)]:
        aa = a[y0:y1, x0:x1].copy()
        n_, lab, st, _ = cv2.connectedComponentsWithStats((aa > 40).astype(np.uint8), 8)
        big = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
        keep = cv2.dilate((lab == big).astype(np.uint8), np.ones((3, 3), np.uint8))
        aa = aa * keep
        cc = c[y0:y1, x0:x1].copy(); hsv = cv2.cvtColor(cc, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[..., 0] = hsv[..., 0] * .35 + 52 * .65; hsv[..., 1] *= .85; hsv[..., 2] = np.clip(hsv[..., 2] * 1.08, 0, 255)   # Pinus pinea: grey-green needles
        cc = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
        s = dict(c=cc, a=aa, n=nr[y0:y1, x0:x1], r=arm[y0:y1, x0:x1, 1])   # arm: G = roughness (BGR -> index 1)
        if rot:      # right twig grows to the right: rotate so its base is at the bottom
            s = {k: np.ascontiguousarray(np.rot90(v, 1)) for k, v in s.items()}
            n = s["n"].astype(np.float32) / 127.5 - 1      # BGR: x=R(2) y=G(1)
            x, y = n[..., 2].copy(), n[..., 1].copy(); n[..., 2], n[..., 1] = -y, x          # rotate vectors by +90 deg
            s["n"] = np.clip((n + 1) * 127.5, 0, 255).astype(np.uint8)
        out.append(s)
    return out


class Canvas:
    def __init__(self, S):
        self.S = S; self.c = np.zeros((S, S, 3), np.float32); self.a = np.zeros((S, S), np.float32)
        self.n = np.zeros((S, S, 3), np.float32); self.n[..., 0] = 1.0; self.n[..., 1] = 0.5; self.n[..., 2] = 0.5   # BGR (b=z)
        self.r = np.full((S, S), .6, np.float32); self.t = np.zeros((S, S), np.float32)

    def put(self, sp, cx, cy, length, ang_deg, tint=(1, 1, 1), trans=.55, base_at_center=True):
        """place sprite so its base (bottom centre) is at (cx,cy), pointing along ang (deg, 0 = up, CCW)."""
        h, w = sp["a"].shape; s = length / h
        M = cv2.getRotationMatrix2D((w / 2, h), ang_deg, s)       # rotate about the base
        M[:, 2] += (cx - w / 2, cy - h)
        warp = lambda im, interp=cv2.INTER_LINEAR: cv2.warpAffine(im, M, (self.S, self.S), flags=interp, borderValue=0)
        a = warp(sp["a"].astype(np.float32) / 255)
        if a.max() < .01:
            return
        c = warp(sp["c"].astype(np.float32) / 255) * np.array(tint, np.float32)[::-1]
        n = warp(sp["n"].astype(np.float32) / 127.5 - 1)
        th = np.deg2rad(ang_deg); x, y = n[..., 2].copy(), n[..., 1].copy()
        n[..., 2] = x * np.cos(th) - y * np.sin(th); n[..., 1] = x * np.sin(th) + y * np.cos(th)
        r = warp(sp["r"].astype(np.float32) / 255)
        lum = (c @ np.array([.114, .587, .299], np.float32))
        t = np.clip(trans * (0.55 + 1.6 * lum), 0, 1)
        A = a[..., None]
        self.c = c * A + self.c * (1 - A); self.n = (n * .5 + .5) * A + self.n * (1 - A)
        self.r = r * a + self.r * (1 - a); self.t = t * a + self.t * (1 - a); self.a = a + self.a * (1 - a)

    def stem(self, p0, p1, w, col=(60, 75, 90)):
        cv2.line(self.c, tuple(map(int, p0)), tuple(map(int, p1)), tuple(x / 255 for x in col), int(w), cv2.LINE_AA)
        cv2.line(self.a, tuple(map(int, p0)), tuple(map(int, p1)), 1.0, int(w), cv2.LINE_AA)


def recolor(sp, hue_deg, sat=0.55, val=1.0, rng=None):
    """photographic leaf -> summer green: keep the luminance structure, set hue/saturation."""
    c = sp["c"]; hsv = cv2.cvtColor(c, cv2.COLOR_BGR2HSV).astype(np.float32)
    jitter = rng.uniform(-4, 4) if rng is not None else 0
    hsv[..., 0] = (hue_deg + jitter) / 2; hsv[..., 1] = np.clip(hsv[..., 1] * 0 + 255 * sat * (0.8 + 0.4 * hsv[..., 2] / 255), 0, 255)
    hsv[..., 2] = np.clip(hsv[..., 2] * val, 0, 255)
    return dict(sp, c=cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR))


def compose(kind, S=1024, seed=1):
    rng = np.random.default_rng(seed); cv_ = Canvas(S); h = S // 2
    if kind == "plane":
        base = sprites_acg("LeafSet027"); leaves = [recolor(s, rng.uniform(80, 90), .42, .88, rng) for s in base]
    elif kind == "broadleaf":
        leaves = sprites_acg("LeafSet024")
    elif kind == "cypress":
        leaves = sprites_acg("LeafSet019")
    else:
        twigs = sprites_pine()
    for cell in range(4):
        ox, oy = (cell % 2) * h, (cell // 2) * h
        if kind in ("plane", "broadleaf"):
            # spray: a twig from the bottom centre, alternating leaves, one terminal leaf
            L = h * .9; x0, y0 = ox + h / 2 + rng.normal(0, h * .03), oy + h * .98
            bend = rng.normal(0, .12)
            pts = [(x0 + bend * L * (t ** 2), y0 - L * t * .82) for t in np.linspace(0, 1, 12)]
            for a, b in zip(pts[:-1], pts[1:]):
                cv_.stem(a, b, max(2, S / 512 * 3))
            n = int(rng.integers(5, 8)) if kind == "plane" else int(rng.integers(7, 11))
            for k in range(n):
                t = .25 + .7 * k / n; p = pts[int(t * 11)]
                side = 1 if k % 2 else -1; ang = side * rng.uniform(35, 75)
                ln = h * (rng.uniform(.30, .42) if kind == "plane" else rng.uniform(.24, .32))
                cv_.put(leaves[int(rng.integers(len(leaves)))], p[0], p[1], ln, ang, tint=rng.uniform(.88, 1.08, 3) * [1, 1, 1], trans=.6)
            cv_.put(leaves[int(rng.integers(len(leaves)))], pts[-1][0], pts[-1][1] + h * .02, h * (.38 if kind == "plane" else .3), rng.normal(0, 8), trans=.6)
        elif kind == "cypress":
            for k in range(int(rng.integers(4, 7))):
                sp = leaves[int(rng.integers(len(leaves)))]
                sp = {kk: np.ascontiguousarray(np.rot90(v, -1)) if kk != "n" else v for kk, v in sp.items()} if sp["a"].shape[1] > sp["a"].shape[0] else sp
                if sp["n"].shape[:2] != sp["a"].shape:   # rotate normals with the sprite (-90 deg)
                    nn = np.ascontiguousarray(np.rot90(sp["n"], -1)).astype(np.float32) / 127.5 - 1
                    x, y = nn[..., 2].copy(), nn[..., 1].copy(); nn[..., 2], nn[..., 1] = y, -x
                    sp["n"] = np.clip((nn + 1) * 127.5, 0, 255).astype(np.uint8)
                cv_.put(sp, ox + h / 2 + rng.normal(0, h * .08), oy + h * .98, h * rng.uniform(.7, .95), rng.normal(0, 22), tint=rng.uniform(.85, 1.05, 3), trans=.35)
        else:   # stone pine needle tufts: cells 0,1 = top-view rosettes, cells 2,3 = side fans
            cx, cy = ox + h / 2, oy + h / 2
            if cell < 2:
                for k in range(int(rng.integers(9, 13))):
                    ang = k * 360 / 11 + rng.normal(0, 10)
                    cv_.put(twigs[k % 2], cx, cy, h * rng.uniform(.38, .5), ang, tint=rng.uniform(.9, 1.1, 3), trans=.4)
            else:
                for k in range(int(rng.integers(7, 10))):
                    cv_.put(twigs[k % 2], cx, oy + h * .97, h * rng.uniform(.6, .9), rng.uniform(-55, 55), tint=rng.uniform(.9, 1.1, 3), trans=.4)
    OUT.mkdir(parents=True, exist_ok=True)
    # bleed colour/normal under transparent pixels (mip-safe)
    from scipy import ndimage
    idx = ndimage.distance_transform_edt(cv_.a < .05, return_distances=False, return_indices=True)
    c = cv_.c[idx[0], idx[1]]; n = cv_.n[idx[0], idx[1]]
    rgba = np.dstack([np.clip(c, 0, 1), cv_.a]); rgba = (rgba * 255 + .5).astype(np.uint8)
    cv2.imwrite(str(OUT / f"{kind}_color.png"), rgba)
    cv2.imwrite(str(OUT / f"{kind}_normal.png"), (np.clip(n, 0, 1) * 255 + .5).astype(np.uint8))
    cv2.imwrite(str(OUT / f"{kind}_rough.png"), (np.clip(cv_.r, 0, 1) * 255 + .5).astype(np.uint8))
    cv2.imwrite(str(OUT / f"{kind}_trans.png"), (np.clip(cv_.t, 0, 1) * 255 + .5).astype(np.uint8))
    print(kind, "coverage", round(float((cv_.a > .5).mean()), 3))


SOURCES = {"plane": "ambientCG LeafSet027 (maple leaves, recoloured to summer green as a palmate Platanus proxy)",
           "broadleaf": "ambientCG LeafSet024", "cypress": "ambientCG LeafSet019 (scale-leaf sprays)",
           "stonepine": "Poly Haven pine_tree_01 twig maps (photographic pine twigs, arranged as needle tufts)"}

if __name__ == "__main__":
    for k in SOURCES:
        compose(k)
    json.dump(SOURCES, open(OUT / "sources.json", "w"), indent=1)
