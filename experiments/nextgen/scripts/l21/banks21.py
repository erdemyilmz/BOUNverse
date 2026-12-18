"""Step 21A Anderson garden banks: a grass/planted skin over the unpaved terrain in front of Anderson Hall (the slopes
around the stepped seating and both flights), which the 19A lawn coverage does not include, so it rendered as pale bare
terrain. Evidence: gece, owner night photo and December 2016 photo show grass banks, shrubs and planted ground on all
of these slopes (no bare earth). Geometry: 0.25 m (LOD0) / 1 m (LOD1) cells on the 20B support surface + 8 mm, only
where nothing is paved (v21 paving rasterised), outside the stair flights (+0.45 m cheek walls), the seating and the
building. Paving (support + 15 mm) wins at the boundary. Visual only, no collider.
Also writes the groundcover scatter (bank_scatter.json) used by landscape21."""
import json, sys, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cv2, trimesh
from scipy import ndimage
from glb_writer import GLB
from meshkit import jpg, load
from common21 import sy, W21, ROOT
from garden21 import STAIRS
from landscape21 import O, U, N

LAWN = ROOT / "frontend/public/campus/production/lawn/v19/layers"; OUT = W21 / "garden"
X0, Z0, X1, Z1, R = 40.0, 14.0, 90.0, 80.0, 8          # raster px per metre


def masks():
    W, H = int((X1 - X0) * R), int((Z1 - Z0) * R)
    paved = np.zeros((H, W), np.uint8)
    g = trimesh.load(W21 / "ground/guney_ground_lod0.glb", force="scene")
    for name, m in g.geometry.items():
        T = m.vertices[m.faces]; n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        T = T[np.abs(n[:, 1]) > .3 * np.linalg.norm(n, axis=1)]                      # horizontal faces only
        sel = (T[:, :, 0].max(1) > X0) & (T[:, :, 0].min(1) < X1) & (T[:, :, 2].max(1) > Z0) & (T[:, :, 2].min(1) < Z1)
        for t in T[sel]:
            cv2.fillPoly(paved, [np.round((t[:, [0, 2]] - [X0, Z0]) * R).astype(np.int32)], 1)
    other = np.zeros_like(paved)
    for st in STAIRS.values():
        e = st["edges"]; poly = np.array([e["outer"][0], e["outer"][1], e["inner"][1], e["inner"][0]])
        c = poly.mean(0); poly = c + (poly - c) * 1.0
        cv2.fillPoly(other, [np.round((poly - [X0, Z0]) * R).astype(np.int32)], 1)
    other = cv2.dilate(other, np.ones((int(.9 * R), int(.9 * R)), np.uint8))       # cheek walls 0.32 m + margin
    camp = json.load(open(ROOT / "frontend/public/campus/campus.json", encoding="utf-8"))
    for p in camp["paths"]:                                                          # roads and paths drawn by the app
        pts = np.array([[q[0], q[2]] if len(q) == 3 else q[:2] for q in p["points"]], float)
        if len(pts) < 2: continue
        w = max(1, int(round((p.get("width", 2) + .4) * R)))
        cv2.polylines(other, [np.round((pts - [X0, Z0]) * R).astype(np.int32)], False, 1, w)
    for b in camp["buildings"]:
        fp = np.array([[q[0], q[-1]] for q in b["footprint"]], float)
        cv2.fillPoly(other, [np.round((fp - [X0, Z0]) * R).astype(np.int32)], 1)
    cv2.rectangle(other, (int((61.9 - X0) * R), int((42.7 - Z0) * R)), (int((74.1 - X0) * R), int((57.3 - Z0) * R)), 1, -1)
    # building and areaway: v < 0.4 m along the facade; zone limited to the garden in front (u -6..47, v < 34)
    yy, xx = np.mgrid[0:H, 0:W]; P = np.stack([X0 + (xx + .5) / R, Z0 + (yy + .5) / R], -1)
    u = (P - O) @ U; v = (P - O) @ N
    zone = (u > -6) & (u < 47) & (v > 2.6) & (v < 34) & (np.hypot(P[..., 0] - 85.2, P[..., 1] - 50.5) > 11.0)   # roundabout loop is asphalt (gece)
    bank = zone & (paved == 0) & (other == 0)
    bank = ndimage.binary_opening(bank, iterations=2)
    return bank, paved, P


def build():
    bank, paved, P = masks()
    edge = ndimage.distance_transform_edt(bank) / R                       # metres to the bank edge
    ext = OUT / "bank_mask.png"; cv2.imwrite(str(ext), (bank * 255).astype(np.uint8))
    G = GLB(); root = G.group("anderson-banks", extras={"assetId": "anderson-banks", "step": "21A", "physics": "visual only (support + 8 mm)"})
    tex = bank_texture()
    mat = G.material("bank_grass", base=G.texture("bank_c", *jpg(tex[0])), normal=G.texture("bank_n", *jpg(tex[1], 92)), roughness=.95,
                     extras={"source": "19A lawn layers (ambientCG Grass / Ground scans, CC0) mixed for unmown bank grass with soil and litter", "tile_m": 3.0})
    for lod, cell in ((0, .25), (1, 1.0)):
        s = int(cell * R); Hc, Wc = bank.shape[0] // s, bank.shape[1] // s
        cm = bank[:Hc * s, :Wc * s].reshape(Hc, s, Wc, s).mean((1, 3)) > .5
        ed = edge[:Hc * s, :Wc * s].reshape(Hc, s, Wc, s).mean((1, 3))
        gx = X0 + np.arange(Wc + 1) * cell; gz = Z0 + np.arange(Hc + 1) * cell; GX, GZ = np.meshgrid(gx, gz)
        Y = sy(GX, GZ) + .008
        vid = -np.ones((Hc + 1, Wc + 1), int); pos = []; col = []
        idx = []
        def v(i, j):
            if vid[i, j] < 0:
                vid[i, j] = len(pos); pos.append((GX[i, j], Y[i, j], GZ[i, j]))
                e = ed[min(i, Hc - 1), min(j, Wc - 1)]
                k = .82 + .18 * min(1, e / 1.2)                            # darker, soil-ier at the paving edge
                col.append((k, k, k, 1))
            return vid[i, j]
        for i in range(Hc):
            for j in range(Wc):
                if cm[i, j]:
                    a, b, c, d = v(i, j), v(i, j + 1), v(i + 1, j + 1), v(i + 1, j)
                    idx += [[a, c, b], [a, d, c]]
        pos = np.array(pos, np.float32); idx = np.array(idx, np.uint32)
        tm = trimesh.Trimesh(pos, idx, process=False); nrm = tm.vertex_normals.astype(np.float32)
        if (nrm[:, 1] < 0).mean() > .5: idx = idx[:, [0, 2, 1]]; nrm = -nrm
        Gl = GLB(); r = Gl.group("anderson-banks", extras={"assetId": "anderson-banks", "lod": lod, "step": "21A", "physics": "visual only (support + 8 mm)"})
        m = Gl.material("bank_grass", base=Gl.texture("bank_c", *jpg(tex[0])), normal=Gl.texture("bank_n", *jpg(tex[1], 92)), roughness=.95,
                        extras={"source": "19A lawn layers (ambientCG Grass / Ground scans, CC0), mixed for unmown bank grass", "tile_m": 3.0})
        Gl.mesh("banks", [{"pos": pos, "nrm": nrm, "uv": pos[:, [0, 2]] / 3.0, "idx": idx, "material": m, "color": np.array(col, np.float32)}], parent=r)
        fn = OUT / f"anderson_banks_lod{lod}.glb"; Gl.save(fn); print(fn.name, len(idx), "tris", round(fn.stat().st_size / 1e6, 2), "MB", "area m2", round(float(cm.sum() * cell * cell), 1))
    scatter(bank, edge, P)


def bank_texture(S=1024, seed=21):
    rng = np.random.default_rng(seed)
    L = {k: load(LAWN / f"{k}_albedo.jpg", S).astype(np.float32) for k in ("base", "thin", "dry", "soil", "lush")}
    Nn = load(LAWN / "base_normal.jpg", S)
    def nz(sig):
        n = ndimage.gaussian_filter(rng.normal(size=(S, S)), sig, mode="wrap"); return (n - n.min()) / (np.ptp(n) + 1e-9)
    a, b, c = nz(60), nz(25), nz(9)
    w_dry = np.clip((a - .45) * 2.2, 0, 1) * .55; w_thin = np.clip((b - .55) * 2.5, 0, 1) * .6; w_soil = np.clip((c - .78) * 4, 0, 1) * .5
    w_lush = np.clip((.4 - a) * 2.5, 0, 1) * .5
    img = L["base"]
    for k, w in (("lush", w_lush), ("dry", w_dry), ("thin", w_thin), ("soil", w_soil)):
        img = img * (1 - w[..., None]) + L[k] * w[..., None]
    img = img * (.86 + .14 * nz(4)[..., None])
    return np.clip(img * .9, 0, 255).astype(np.uint8), Nn


def scatter(bank, edge, P, seed=7):
    rng = np.random.default_rng(seed); out = []
    ys, xs = np.nonzero(bank & (edge > .6))
    pick = rng.choice(len(ys), size=min(len(ys), 900), replace=False)
    for k in pick:
        x, z = P[ys[k], xs[k]]; e = edge[ys[k], xs[k]]; r = rng.random()
        a = ("veg_ground_cover" if r < .35 else "veg_grass_long" if r < .6 else "veg_clover" if r < .75 else "veg_litter_mixed" if r < .85 else "veg_shrub_low" if (r < .93 and e > 1.2) else "veg_weed_lanceolate")
        out.append({"asset": a, "xz": [round(float(x), 2), round(float(z), 2)], "yaw": round(float(rng.uniform(0, 6.283)), 2), "scale": round(float(rng.uniform(.8, 1.25)), 2)})
    json.dump({"note": "groundcover scatter on the Anderson garden banks (inferred density; plants of these kinds are visible on the banks in the December 2016 photo)",
               "status": "inferred", "items": out}, open(OUT / "bank_scatter.json", "w"), indent=0)
    print("scatter", len(out))


if __name__ == "__main__":
    build()
