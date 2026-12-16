"""Step 17A procedural trees: stone pine (Pinus pinea, 3 canopy variants) and oriental plane (Platanus orientalis,
2 variants), each with LOD0/LOD1. Simplified branching (trunk -> limbs -> branches -> twigs as tapered tubes),
foliage as alpha-tested cards rendered from CC0 geometry, CC0 Poly Haven bark. Card normals follow the crown shape
(standard soft-foliage shading). Custom vertex attribute _WIND (vec4, normalized u8): x = sway weight
(0 trunk .. 1 foliage), y = per-branch phase 0..1 (glTF custom attributes are ignored by viewers that do not use them).
Writes work/library/tree_stonepine/ and tree_plane/ plus entries in work/library/library.json."""
import io
import json

import cv2
import numpy as np
from PIL import Image

from common_ng import NG
from glb_writer import GLB

LIB = NG / "work/library"; CARDS = LIB / "_cards"; SRC = NG / "library/src"


def jpg(arr, q=88):
    b = io.BytesIO(); Image.fromarray(arr).save(b, "JPEG", quality=q, optimize=True); return b.getvalue(), "image/jpeg"


def png(im):
    b = io.BytesIO(); im.save(b, "PNG", optimize=True); return b.getvalue(), "image/png"


# ------------------------------------------------------------------ cards
def clean_card(name):
    a = np.asarray(Image.open(CARDS / f"{name}.png")).copy()
    n, lab, st, _ = cv2.connectedComponentsWithStats((a[..., 3] > 20).astype(np.uint8), 8)
    keep = np.zeros(n, bool); keep[1:] = st[1:, cv2.CC_STAT_AREA] > 0.01 * st[1:, cv2.CC_STAT_AREA].max()
    a[..., 3] = np.where(keep[lab], a[..., 3], 0)
    return a


def pad_card(rng, size=512):
    """Dense needle pad: several rotated copies of the top-view sapling tuft, alpha-over composited."""
    t = clean_card("pine_tuft_top").astype(np.float32) / 255
    out = np.zeros((size, size, 4), np.float32)
    for k in range(7):
        s = rng.uniform(.5, .78) if k else .85
        ang = rng.uniform(0, 360); M = cv2.getRotationMatrix2D((t.shape[1] / 2, t.shape[0] / 2), ang, s * size / t.shape[0])
        off = rng.normal(0, .12 * size, 2) if k else np.zeros(2)
        M[:, 2] += (size - t.shape[1]) / 2 + off
        w = cv2.warpAffine(t, M, (size, size), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
        tint = 1 + rng.uniform(-.08, .08)
        a = w[..., 3:]; out[..., :3] = w[..., :3] * tint * a + out[..., :3] * (1 - a); out[..., 3:] = a + out[..., 3:] * (1 - a)
    rgb = out[..., :3] / np.maximum(out[..., 3:], 1e-4)
    from scipy import ndimage
    idx = ndimage.distance_transform_edt(out[..., 3] < .05, return_distances=False, return_indices=True)
    rgb = rgb[idx[0], idx[1]]
    return Image.fromarray((np.dstack([np.clip(rgb, 0, 1), out[..., 3]]) * 255).astype(np.uint8), "RGBA")


# ------------------------------------------------------------------ geometry
def bezier(p0, p1, p2, n):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2


def tube(pts, r0, r1, sides, phase, w0, w1, flare=0.0):
    """Tapered tube along a polyline; UV u around (2 repeats), v along length (bark tiles every 1.2 m)."""
    n = len(pts); seg = np.linalg.norm(np.diff(pts, axis=0), axis=1); s = np.r_[0, np.cumsum(seg)]; L = s[-1]
    T = np.gradient(pts, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True)
    ref = np.array([1.0, 0, 0]) if abs(T[0, 1]) > .9 else np.array([0, 1.0, 0])
    N0 = np.cross(T[0], ref); N0 /= np.linalg.norm(N0)
    V, Nn, UV, C = [], [], [], []
    Nk = N0
    for i in range(n):
        Nk = Nk - T[i] * (Nk @ T[i]); Nk /= np.linalg.norm(Nk); B = np.cross(T[i], Nk)
        f = s[i] / L
        r = r0 + (r1 - r0) * f
        if flare and f < .08:
            r *= 1 + flare * (1 - f / .08) ** 2
        for k in range(sides + 1):
            a = 2 * np.pi * k / sides; d = np.cos(a) * Nk + np.sin(a) * B
            V.append(pts[i] + r * d); Nn.append(d); UV.append([2 * k / sides, s[i] / 1.2]); C.append([w0 + (w1 - w0) * f, phase, 0, 1])
    F = []
    for i in range(n - 1):
        for k in range(sides):
            a = i * (sides + 1) + k; b = a + sides + 1
            F += [[a, b, a + 1], [a + 1, b, b + 1]]
    return np.array(V), np.array(Nn), np.array(UV), np.array(F), np.array(C)


def cards(C, Nrm, S, rng, phase, uvq=None):
    V, F, UV, N, Col = [], [], [], [], []
    for i, (c, n, sz) in enumerate(zip(C, Nrm, S)):
        n = n / np.linalg.norm(n)
        t = np.cross(n, [0, 1, 0]) if abs(n[1]) < .95 else np.cross(n, [1, 0, 0]); t /= np.linalg.norm(t); bt = np.cross(n, t)
        a = rng.uniform(0, 2 * np.pi); u = np.cos(a) * t + np.sin(a) * bt; v = np.cross(n, u); h = sz / 2
        V += [c - u * h - v * h, c + u * h - v * h, c + u * h + v * h, c - u * h + v * h]
        q = uvq[i] if uvq is not None else (0, 0, 1, 1)
        UV += [[q[0], q[3]], [q[2], q[3]], [q[2], q[1]], [q[0], q[1]]]
        N += [n] * 4; Col += [[1, phase[i], 0, 1]] * 4
        F += [[4 * i, 4 * i + 1, 4 * i + 2], [4 * i, 4 * i + 2, 4 * i + 3]]
    return np.array(V), np.array(F), np.array(UV, float), np.array(N), np.array(Col, float)


class Acc:
    def __init__(self):
        self.parts = []

    def add(self, V, N, UV, F, C):
        self.parts.append((V, N, UV, F, C))

    def prim(self, mat):
        off = 0; I = []
        for V, N, UV, F, C in self.parts:
            I.append(F + off); off += len(V)
        cat = lambda k: np.vstack([p[k] for p in self.parts])
        return {"pos": cat(0).astype(np.float32), "nrm": cat(1).astype(np.float32), "uv": cat(2).astype(np.float32),
                "idx": np.vstack(I), "material": mat, "wind": np.clip(cat(4)[:, :2], 0, 1).astype(np.float32)}


# ------------------------------------------------------------------ species
def kmeans(P, k, rng, it=12):
    C = P[rng.choice(len(P), k, replace=False)]
    for _ in range(it):
        lab = np.argmin(((P[:, None] - C[None]) ** 2).sum(2), 1)
        C = np.array([P[lab == j].mean(0) if (lab == j).any() else C[j] for j in range(k)])
    return C, lab


def skeleton(sp, rng):
    """Crown pads are placed first (an umbrella cap for the stone pine, an ovoid shell for the plane); branches are then
    grown to cluster centres of the pads, limbs to centres of the branches, all from the fork of a curved trunk."""
    if sp == "stonepine":
        H = rng.uniform(12.0, 15.0); R = rng.uniform(5.2, 7.2); Hc = H - rng.uniform(1.6, 2.1)
        Hf = rng.uniform(.45, .58) * H; up, dn = rng.uniform(1.3, 1.8), rng.uniform(.6, .9)
        npad = int(rng.integers(70, 95)); nl = int(rng.integers(3, 6))
        r = R * np.sqrt(rng.uniform(0, 1, npad)) * rng.uniform(.88, 1.0, npad); a = rng.uniform(0, 2 * np.pi, npad)
        y = Hc + up * (1 - (r / R) ** 2) ** .7 * .55 + rng.normal(0, .25, npad)
        pads = np.c_[r * np.cos(a), y, r * np.sin(a)]
        prad = rng.uniform(1.05, 1.55, npad)
    else:
        H = rng.uniform(15.0, 19.0); R = rng.uniform(5.5, 7.0); Hf = rng.uniform(.30, .36) * H
        Hc = .64 * H; up, dn = H - Hc - .4, rng.uniform(3.4, 4.4)
        npad = int(rng.integers(80, 110)); nl = int(rng.integers(4, 6))
        d = rng.normal(0, 1, (npad, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True)
        sc = np.where(d[:, 1:2] > 0, [R, up, R], [R, dn, R]) * rng.uniform(.72, .98, (npad, 1))
        pads = d * sc + [0, Hc, 0]; prad = rng.uniform(1.1, 1.7, npad)
    lean = rng.normal(0, .06, 2)
    top = np.array([lean[0] * Hf, Hf, lean[1] * Hf])
    trunk = bezier(np.zeros(3), np.array([rng.normal(0, .35), Hf * .5, rng.normal(0, .35)]), top, 14)
    nb = nl * int(rng.integers(3, 5))
    bc, blab = kmeans(pads, nb, rng)
    lc, llab = kmeans(bc, nl, rng)
    limbs, branches, tips = [], [], []
    lim_end = []
    for i in range(nl):
        tgt = lc[i] * [.55, 0, .55] + [0, (Hc - dn * .9) if sp == "stonepine" else Hc - dn * .55, 0]
        start = top + rng.normal(0, .12, 3) * [1, 0, 1] - [0, rng.uniform(0, .6), 0]
        mid = start + (tgt - start) * [.35, .5, .35] + [0, rng.uniform(.4, 1.2), 0]
        L = bezier(start, mid, tgt, 10); limbs.append(L); lim_end.append(L)
    for j in range(nb):
        L = lim_end[llab[j]]
        b0 = L[int(rng.integers(6, 10))]
        e = bc[j] - [0, .55 if sp == "stonepine" else .3, 0]
        Bp = bezier(b0, (b0 + e) / 2 + [0, rng.uniform(.2, .8), 0], e, 7); branches.append(Bp)
        for k in np.nonzero(blab == j)[0]:
            tips.append((Bp[-1] if k % 2 else Bp[-2], pads[k] - [0, .25, 0]))
    return dict(H=H, Hf=Hf, R=R, Hc=Hc, up=up, dn=dn, trunk=trunk, limbs=limbs, branches=branches, tips=tips, pads=pads, prad=prad)


def crown_normal(p, sk):
    c = np.array([0, sk["Hc"] - (1.5 if sk["up"] < 3 else 0), 0]); d = p - c
    return d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)


def foliage_points(sk, sp, n, rng):
    """Card centres on the upper/outer shell of each pad."""
    pads, prad = sk["pads"], sk["prad"]
    pid = rng.integers(0, len(pads), n)
    d = rng.normal(0, 1, (n, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True)
    if sp == "stonepine":
        d[:, 1] = np.abs(d[:, 1]) * .8 + .1; d /= np.linalg.norm(d, axis=1, keepdims=True)
        P = pads[pid] + d * prad[pid, None] * np.array([1, .5, 1]) * rng.uniform(.5, 1, (n, 1))
    else:
        P = pads[pid] + d * prad[pid, None] * rng.uniform(.35, 1, (n, 1))
    return P, pid


def build(sp, seed, lod):
    rng = np.random.default_rng(seed)
    sk = skeleton(sp, rng)
    rng2 = np.random.default_rng(seed * 7 + lod)
    wood, leaf = Acc(), Acc()
    ph = lambda: float(rng2.uniform(0, 1))
    sides = (14, 9, 6, 4) if lod == 0 else (8, 5, 4, 0)
    r_base = .40 if sp == "stonepine" else .45
    wood.add(*tube(sk["trunk"], r_base, r_base * .66, sides[0], 0.0, 0.0, .05, flare=.35))
    for L in sk["limbs"]:
        wood.add(*tube(L, r_base * .52, r_base * .26, sides[1], ph(), .05, .3))
    for Bp in sk["branches"]:
        wood.add(*tube(Bp, r_base * .22, r_base * .08, sides[2], ph(), .3, .6))
    if lod == 0:
        for a, b in sk["tips"]:
            wood.add(*tube(bezier(a, (a + b) / 2 + [0, .15, 0], b, 4), .035, .012, sides[3], ph(), .6, .9))
    n = (3200 if sp == "stonepine" else 3400) if lod == 0 else (760 if sp == "stonepine" else 800)
    P, pid = foliage_points(sk, sp, n, rng2)
    Nrm = .55 * crown_normal(P, sk) + .45 * np.array([0, 1, 0]) if sp == "stonepine" else crown_normal(P, sk)
    Nrm += rng2.normal(0, .2, Nrm.shape)
    base = (1.15 if sp == "stonepine" else 1.0) * (1 if lod == 0 else 1.9)
    S = base * rng2.uniform(.8, 1.25, n)
    phase = (pid * .6180339 % 1.0)
    V, F, UV, N, C = cards(P, Nrm, S, rng2, phase)
    leaf.add(V, N / np.linalg.norm(N, axis=1, keepdims=True), UV, F, C)
    return sk, wood, leaf


SPECIES = {
    "stonepine": {"name": "stone pine (Pinus pinea)", "seeds": [17, 29, 43], "bark": "tex_pine_bark",
                  "bark_page": "https://polyhaven.com/a/pine_bark", "card_src": "pine_sapling_small",
                  "card_page": "https://polyhaven.com/a/pine_sapling_small", "cat": "tree_stonepine"},
    "plane": {"name": "oriental plane (Platanus orientalis)", "seeds": [5, 11], "bark": "tex_bark_platanus",
              "bark_page": "https://polyhaven.com/a/bark_platanus", "card_src": "tree_small_02", "card_page": "https://polyhaven.com/a/tree_small_02",
              "cat": "tree_plane"},
}


def main():
    lib = LIB / "library.json"; data = json.load(open(lib))
    rng = np.random.default_rng(3)
    padimg = pad_card(rng); padimg.save(CARDS / "pine_pad.png")
    leafy = Image.open(CARDS / "leafy_card.png")
    for sp, cfg in SPECIES.items():
        for vi, seed in enumerate(cfg["seeds"]):
            aid = f"{sp}_{'abc'[vi]}"; out = {}
            for lod in (0, 1):
                sk, wood, leaf = build(sp, seed, lod)
                G = GLB(); root = G.group(aid, extras={"license": "CC0-1.0", "lod": lod, "species": cfg["name"],
                                                        "wind": {"_WIND.x": "sway weight 0 (trunk) .. 1 (foliage)", "_WIND.y": "per-branch phase 0..1",
                                                                 "zones": {"trunk": [0, .05], "limbs": [.05, .3], "branches": [.3, .6], "twigs": [.6, .9], "foliage": [1, 1]}},
                                                        "pivot": "trunk base at the origin, +Y up, metres"})
                tsz = 1024 if lod == 0 else 512
                bk = SRC / cfg["bark"]
                bd = cv2.resize(cv2.imread(str(bk / "diff_1k.jpg"))[:, :, ::-1], (tsz // 2, tsz // 2), interpolation=cv2.INTER_AREA)
                bn = cv2.resize(cv2.imread(str(bk / "nor_gl_1k.jpg"))[:, :, ::-1], (tsz // 2, tsz // 2), interpolation=cv2.INTER_AREA)
                ba = cv2.resize(cv2.imread(str(bk / "arm_1k.jpg"))[:, :, ::-1], (tsz // 2, tsz // 2), interpolation=cv2.INTER_AREA)
                bm = G.material(f"{sp}_bark", base=G.texture(f"{sp}_bark_d", *jpg(bd)), normal=G.texture(f"{sp}_bark_n", *jpg(bn, 90)),
                                mr=G.texture(f"{sp}_bark_arm", *jpg(ba)), roughness=1.0, color=(.80, .70, .62, 1) if sp == "stonepine" else (1, 1, 1, 1))
                card = (padimg if sp == "stonepine" else leafy).resize((tsz // 2, tsz // 2), Image.LANCZOS)
                fm = G.material(f"{sp}_foliage", base=G.texture(f"{sp}_card", *png(card)), roughness=.85, alpha="MASK", cutoff=.42, double=True,
                                extras={"alphaTest": .42, "shading": "crown-shaped normals"})
                pw, pl = wood.prim(bm), leaf.prim(fm)
                G.mesh(f"{aid}_wood", [pw], parent=root); G.mesh(f"{aid}_foliage", [pl], parent=root)
                fn = LIB / cfg["cat"] / f"{aid}_lod{lod}.glb"; fn.parent.mkdir(parents=True, exist_ok=True)
                size = G.save(fn); tris = len(pw["idx"]) + len(pl["idx"])
                out[f"lod{lod}"] = {"file": f"{cfg['cat']}/{fn.name}", "bytes": size, "triangles": int(tris), "texture_px": tsz // 2}
                print(aid, lod, tris, "tris", round(size / 1e6, 2), "MB", f"H {sk['H']:.1f} m, crown R {sk['R']:.1f} m")
            data[aid] = {"id": aid, "category": cfg["cat"], "description": f"{cfg['name']}, {sk['H']:.0f} m, crown {2*sk['R']:.0f} m, procedural branching + alpha cards",
                         "license": "CC0-1.0", "license_url": "https://polyhaven.com/license", "authors": {"Poly Haven": "source textures and foliage geometry"},
                         "source_page": cfg["card_page"], "derived_from": [f"{cfg['card_src']} foliage geometry (rendered to alpha cards)", f"{cfg['bark']} ({cfg['bark_page']}, CC0)"],
                         "height_m": round(float(sk["H"]), 2), "crown_diameter_m": round(float(2 * sk["R"]), 2), "pivot": "trunk base", "alpha": "MASK 0.42, double-sided",
                         "wind": "_WIND.x sway weight, _WIND.y phase", "lods": out, "step": "17A"}
    json.dump(data, open(lib, "w"), indent=1)


if __name__ == "__main__":
    main()
