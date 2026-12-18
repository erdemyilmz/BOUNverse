"""Step 21A climbing vegetation (Boston-ivy / Parthenocissus habit) on Washburn Hall's court-facing walls.
Evidence: Commons 'Boğaziçi University South Campus Washburn Hall' (Ks2754, 2019-11-06, CC BY-SA 4.0), taken through
the basketball-court fence: dense climber over the court-facing (east) walls from the ground to about the top-floor
windows, windows left clear. Washburn's entrance side (Commons February 2017) shows no climber, so none is placed there.
Rectorate: Commons 2019 shows heavy climber around an entrance, but that view is not registered and the wall cannot be
identified with confidence, so it is not placed (asset ivy_mat21 is supplied for it).
Cards from the foliage21 'ivy' atlas (CC0 leaf scans), laid on the facade surface measured from the 20A production
model, glass openings (+0.15 m) kept clear, irregular top edge (noise) between 9 and 15.5 m, summer green."""
import json, sys, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import trimesh
from scipy import ndimage
from glb_writer import GLB
from shrubs21 import material
from common21 import sy, W21, CAMPUS
import wind_v1

BLD = {"arch-BSC-018": dict(glb=CAMPUS / "production/buildings/v20/BSC-018_lod0.glb", pos=np.array([209.121, -18.668, 59.818]), name="Washburn Hall",
                            walls=[((227.7, 56.8), (222.7, 62.5)), ((219.8, 59.8), (209.6, 71.3)), ((210.7, 72.4), (205.4, 78.4))])}


def model_points(b):
    s = trimesh.load(b["glb"], force="scene"); P, G = [], []
    for name in s.graph.nodes_geometry:
        T, gn = s.graph[name]; g = s.geometry[gn]; mn = g.visual.material.name
        v = trimesh.transformations.transform_points(g.vertices, T) + b["pos"]
        if "glass" in mn: G.append(v[g.faces])
        else: P.append(v)
    return np.vstack(P), np.vstack(G)


def build(lod=0, seed=11):
    rng = np.random.default_rng(seed + lod); b = BLD["arch-BSC-018"]; Pm, Pg = model_points(b)
    D = {k: [] for k in ("pos", "nrm", "uv", "idx", "wind", "branch", "color")}; nv = 0; stats = []
    for a, c in b["walls"]:
        a, c = np.array(a), np.array(c); d = c - a; L = np.linalg.norm(d); d /= L; n = np.array([d[1], -d[0]])
        if (a + c) / 2 @ n < np.array([206.3, 63.0]) @ n: n = -n                      # outward from the building centre
        rel = lambda Q: np.c_[(Q[:, [0, 2]] - a) @ d, (Q[:, [0, 2]] - a) @ n]
        r = rel(Pm); sel = (r[:, 0] > 0) & (r[:, 0] < L) & (np.abs(r[:, 1]) < 1.5)
        face = float(np.percentile(r[sel, 1], 88)) if sel.sum() > 50 else 0.0
        tc = Pg.mean(1); rg = rel(tc); gs = (rg[:, 0] > -.5) & (rg[:, 0] < L + .5) & (np.abs(rg[:, 1] - face) < 1.2)
        # occupancy grid 0.1 m: glass openings blocked
        y0 = float(sy(*(a + c) / 2)); Hn = 16.0
        S = np.zeros((int(Hn / .1), int(L / .1) + 1), bool)
        if gs.any():
            import cv2
            Su = np.zeros(S.shape, np.uint8)
            for tri in Pg[gs]:
                q = np.c_[(tri[:, [0, 2]] - a) @ d / .1, (tri[:, 1] - y0) / .1]
                cv2.fillPoly(Su, [np.round(q).astype(np.int32)], 1)
            S = ndimage.binary_dilation(Su > 0, iterations=2)
        top = 9 + 6.5 * ndimage.gaussian_filter1d(rng.random(S.shape[1]), 12); top = (top - top.min()) / (np.ptp(top) + 1e-9) * 6.5 + 9
        hol = ndimage.gaussian_filter(rng.random(S.shape), 6) ; hol = hol > np.percentile(hol, 95)
        cs = .5 * (1 if lod == 0 else 1.7); dens = 26.0 if lod == 0 else 6.0
        N = int(L * 15.5 * dens); placed = 0
        for _ in range(N):
            sx, hy = rng.uniform(0, L), rng.uniform(0, 15.5)
            j, i = min(int(sx / .1), S.shape[1] - 1), min(int(hy / .1), S.shape[0] - 1)
            if hy > top[j] or S[i, j] or hol[i, j]: continue
            if hy > top[j] - 1.2 and rng.random() < (hy - top[j] + 1.2) / 1.2: continue
            p2 = a + d * sx + n * (face + rng.uniform(.03, .16)); p = np.array([p2[0], y0 + hy, p2[1]])
            nr = np.array([n[0], 0, n[1]]) + rng.normal(0, .25, 3); nr /= np.linalg.norm(nr)
            up = np.array([0, 1.0, 0]); t1 = np.cross(up, nr); t1 /= np.linalg.norm(t1); t2 = np.cross(nr, t1)
            ang = rng.uniform(0, 2 * np.pi); u = np.cos(ang) * t1 + np.sin(ang) * t2; v = np.cross(nr, u)
            s = cs * rng.uniform(.8, 1.2); Q = np.array([p - u * s / 2 - v * s / 2, p + u * s / 2 - v * s / 2, p + u * s / 2 + v * s / 2, p - u * s / 2 + v * s / 2])
            cell = int(rng.integers(0, 4)); cu, cv = (cell % 2) * .5, (cell // 2) * .5
            col = np.ones((4, 4)); col[:, :3] = np.clip(rng.uniform(.82, 1.08) * np.array([rng.uniform(.95, 1.05), 1, .97]) * (.8 + .2 * min(1, hy / 3)), 0, 1)
            w = np.c_[np.zeros(4), np.zeros(4), np.array([.4, .4, 1, 1]), np.full(4, rng.random())]
            br = np.c_[np.repeat(p[None], 4, 0), np.full(4, .95)]
            for k, val in zip(D, (Q, np.repeat(nr[None], 4, 0), np.array([[cu, cv + .5], [cu + .5, cv + .5], [cu + .5, cv], [cu, cv]]), np.array([[0, 1, 2], [0, 2, 3]]) + nv, w, br, col)):
                D[k].append(val)
            nv += 4; placed += 1
        stats.append({"wall": [a.tolist(), c.tolist()], "length_m": round(L, 1), "facade_offset_m": round(face, 2), "glass_triangles": int(gs.sum()), "glass_area_m2": round(float(S.sum()) * .01, 1), "cards": placed})
    return {k: np.vstack(v) for k, v in D.items()}, stats


def main():
    out = {}
    for lod in (0, 1):
        D, st = build(lod); G = GLB()
        root = G.group("washburn-climber", extras={"assetId": "washburn-climber", "lod": lod, "step": "21A", "frame": "campus coordinates", "wind": "bounverse.wind.v1 (flutter only)",
                                                   "evidence": __doc__.split("\n", 1)[1]})
        m = material(G, "ivy", 1024 if lod == 0 else 512)
        G.mesh("climber", [{"pos": D["pos"], "nrm": D["nrm"], "uv": D["uv"], "idx": D["idx"], "material": m, "color": D["color"],
                            "wind": wind_v1.remap_build(D["wind"], D["branch"]), "branch": D["branch"]}], parent=root)
        fn = W21 / f"garden/washburn_climber_lod{lod}.glb"; G.save(fn); out[f"lod{lod}"] = {"file": fn.name, "bytes": fn.stat().st_size, "triangles": int(len(D["idx"])), "walls": st}
        print(fn.name, len(D["idx"]), "tris", st)
    json.dump(out, open(W21 / "garden/washburn_climber.json", "w"), indent=1)


if __name__ == "__main__":
    main()
