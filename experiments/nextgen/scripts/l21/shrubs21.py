"""Step 21A shrubs, clipped topiary, hedges, beds and ivy: photographic leaf-clump cards (foliage21 atlases, CC0) laid
almost tangent to an implicit crown surface (superellipsoids / lobed unions) in two shells (outer lit shell + darker
inner fill so clipped shapes read solid), crown-blended normals, COLOR_0 height/depth shading, LOD0/LOD1, and
bounverse.wind.v1 attributes (stiff: clipped shapes barely sway, leaves flutter).
Evidence for each form: see SHAPES[...]["evidence"]."""
import sys, json, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cv2
from glb_writer import GLB
from meshkit import png
from common_ng import NG
import wind_v1
FOL = NG / "work/v21/foliage"; OUT = NG / "work/v21/library"

SHAPES = {
    "topiary_ball": dict(kind="super", a=.8, b=.62, c=.8, cy=.6, n=2.0, m=2.0, noise=.012, dens=6.0, tilt=(4, 16), fol="smallleaf", card=.34, cat="shrub_clipped",
                         desc="clipped ball shrub 1.6 x 1.25 m", evidence="gece photo: clipped ball north of the north Anderson stair (observed form; species not identified)"),
    "topiary_column": dict(kind="super", a=.45, b=1.25, c=.45, cy=1.25, n=2.0, m=3.2, noise=.012, dens=6.0, tilt=(4, 16), fol="smallleaf", card=.3, cat="shrub_clipped",
                           desc="clipped column 0.9 x 2.5 m", evidence="gece photo: clipped column shrub at the north end of the stepped seating (observed form)"),
    "clipped_mound": dict(kind="lobed", lobes=[((0, .9, 0), (1.7, .95, 1.3)), ((.9, .7, .3), (1.0, .75, .9)), ((-.8, .75, -.2), (1.1, .8, .9))], noise=.012, dens=6.0, tilt=(4, 16),
                          fol="smallleaf", card=.42, cat="shrub_clipped", desc="large clipped shrub mound ~3.6 x 2.6 x 1.85 m",
                          evidence="Commons December 2016 Anderson photo: large clipped mounds on the lawn in front of the stepped seating (observed form)"),
    "hedge_box": dict(kind="super", a=1.05, b=.55, c=.42, cy=.55, n=6.0, m=5.0, noise=.012, dens=6.0, tilt=(4, 16), fol="smallleaf", card=.32, cat="hedge",
                      desc="clipped hedge module 2.1 x 0.84 x 1.1 m (tile at 2.0 m)", evidence="gece photo: clipped hedge band along the Anderson terrace edge; Güney Meydan hedges (19A refs)"),
    "shrub_informal": dict(kind="lobed", lobes=[((0, .75, 0), (1.0, .75, .9)), ((.6, .6, .4), (.7, .6, .6)), ((-.5, .55, -.3), (.75, .55, .6)), ((.1, 1.0, -.2), (.6, .5, .55))],
                           noise=.16, fol="laurel", card=.55, cat="shrub", desc="informal evergreen shrub ~2.2 x 1.5 m",
                           evidence="gece / December 2016 photos: loose evergreen shrubs on the garden banks (observed presence, species not identified)"),
    "shrub_bed": dict(kind="lobed", lobes=[((x, .35, z), (.75, .38, .6)) for x, z in ((-1.1, 0), (-.3, .2), (.5, -.1), (1.2, .15), (0, -.35))], noise=.1,
                      fol="laurel", card=.42, cat="shrub", desc="low mixed shrub bed ~3.2 x 1.5 x 0.7 m",
                      evidence="gece photo: low planted bed at the foot of the south stair (observed; flowering/species not determinable at night)"),
    "ivy_mat": dict(kind="wall", w=1.0, h=1.0, depth=.14, fol="ivy", card=.32, cat="climber",
                    desc="climbing ivy mat 1 x 1 m on a vertical wall (+Z out of the wall), tile/scale to coverage",
                    evidence="Rectorate (Commons 2019) ivy on the stone walls; use only where photographs show coverage"),
}


def surf_super(S, d):
    """radius along unit directions d for a superellipsoid ((|x|/a)^n+(|z|/c)^n)^(m/n)+(|y|/b)^m = 1."""
    a, b, c, n, m = S["a"], S["b"], S["c"], S["n"], S["m"]
    f = lambda r: ((np.abs(d[:, 0] * r) / a) ** n + (np.abs(d[:, 2] * r) / c) ** n) ** (m / n) + (np.abs(d[:, 1] * r) / b) ** m - 1
    lo, hi = np.zeros(len(d)), np.full(len(d), 4.0)
    for _ in range(40):
        mid = (lo + hi) / 2; o = f(mid) > 0; hi = np.where(o, mid, hi); lo = np.where(o, lo, mid)
    return lo


def sample(S, rng, N):
    if S["kind"] == "super":
        d = rng.normal(size=(N * 3, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True)
        P = d * surf_super(S, d)[:, None] + [0, S["cy"], 0]
        eps = 1e-3; g = []
        def F(Q):
            q = Q - [0, S["cy"], 0]; a, b, c, n, m = S["a"], S["b"], S["c"], S["n"], S["m"]
            return ((np.abs(q[:, 0]) / a) ** n + (np.abs(q[:, 2]) / c) ** n) ** (m / n) + (np.abs(q[:, 1]) / b) ** m
        Nn = np.stack([(F(P + e) - F(P - e)) for e in np.eye(3) * eps], 1)
    else:
        L = S["lobes"]; out = []
        for (c, r) in L:
            k = int(N * 3 * np.prod(r) ** (2 / 3) / sum(np.prod(rr) ** (2 / 3) for _, rr in L)) + 1
            d = rng.normal(size=(k, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True); out.append(np.array(c) + d * r)
        P = np.vstack(out)
        def F(Q): return np.max([1 - np.sqrt((((Q - c) / np.array(r)) ** 2).sum(1)) for c, r in L], 0)
        P = P[F(P) < 1e-6]                                   # keep points on the union's outer surface
        Nn = -np.stack([(F(P + e) - F(P - e)) for e in np.eye(3) * 1e-3], 1)
    Nn /= np.linalg.norm(Nn, axis=1, keepdims=True) + 1e-9
    keep = P[:, 1] > .04
    P, Nn = P[keep], Nn[keep]
    P = P + Nn * rng.normal(0, S["noise"], (len(P), 1))
    idx = rng.permutation(len(P))[:N]
    return P[idx], Nn[idx]


def cards(S, rng, lod):
    H = None
    if S["kind"] == "wall":
        n = int(S["w"] * S["h"] / (S["card"] ** 2) * (5 if lod == 0 else 1.6))
        P = np.c_[rng.uniform(-S["w"] / 2, S["w"] / 2, n), rng.uniform(0, S["h"], n), rng.uniform(.01, S["depth"], n)]
        Nn = np.tile([0, 0, 1.0], (n, 1)) + rng.normal(0, .25, (n, 3)); Nn /= np.linalg.norm(Nn, axis=1, keepdims=True)
        shells = [(P, Nn, 1.0)]
    else:
        # area estimate from a dense sample, then cards for ~2.6x coverage (outer) + 1x (inner, darker)
        Pd, _ = sample(S, rng, 4000)
        ext = np.ptp(Pd, 0); area = np.pi * (ext[0] * ext[2] / 4 + (ext[0] + ext[2]) / 2 * ext[1] * .9)
        s = S["card"] * (1 if lod == 0 else 1.6)
        dens = S.get("dens", 2.6); n_out = int(area / s ** 2 * (dens if lod == 0 else dens * .6)); n_in = int(n_out * (.45 if lod == 0 else .25))
        Po, No = sample(S, rng, n_out); Pi, Ni = sample(S, rng, n_in); Pi = Pi - Ni * s * .45
        shells = [(Po, No, 1.0), (Pi, Ni, .55)]
    s0 = S["card"] * (1 if lod == 0 else 1.6)
    Hmax = max(sh[0][:, 1].max() for sh in shells)
    D = {k: [] for k in ("pos", "nrm", "uv", "idx", "wind", "branch", "color")}; nv = 0
    for P, Nn, shade in shells:
        for p, nr in zip(P, Nn):
            s = s0 * rng.uniform(.8, 1.2)
            t1 = np.cross(nr, [0, 1, 0] if abs(nr[1]) < .9 else [1, 0, 0]); t1 /= np.linalg.norm(t1); t2 = np.cross(nr, t1)
            a = rng.uniform(0, 2 * np.pi); u = np.cos(a) * t1 + np.sin(a) * t2; v = np.cross(nr, u)
            tilt = np.deg2rad(rng.uniform(*S.get("tilt", (15, 35)))); v2 = v * np.cos(tilt) + nr * np.sin(tilt)
            Q = np.array([p - u * s / 2 - v2 * s / 2, p + u * s / 2 - v2 * s / 2, p + u * s / 2 + v2 * s / 2, p - u * s / 2 + v2 * s / 2])
            cell = int(rng.integers(0, 4)); cu, cv = (cell % 2) * .5, (cell // 2) * .5
            UV = np.array([[cu, cv + .5], [cu + .5, cv + .5], [cu + .5, cv], [cu, cv]])
            hgt = np.clip(p[1] / max(Hmax, .3), 0, 1)
            sh = shade * (.62 + .38 * hgt ** .6) * rng.uniform(.9, 1.08)
            tint = np.array([rng.uniform(.95, 1.04), 1, rng.uniform(.92, 1.02)])
            col = np.ones((4, 4)); col[:, :3] = np.clip(tint * sh, 0, 1)
            ph = rng.uniform()
            w = np.c_[np.clip(Q[:, 1] / max(Hmax, .3), 0, 1) ** 1.5 * .35, np.full(4, .2), np.array([.3, .3, 1, 1]), np.full(4, ph)]
            b = np.c_[np.zeros((4, 3)), np.full(4, .85)]
            for k, val in zip(D, (Q, np.repeat(nr[None], 4, 0), UV, np.array([[0, 1, 2], [0, 2, 3]]) + nv, w, b, col)): D[k].append(val)
            nv += 4
    return {k: np.vstack(v) for k, v in D.items()}, float(Hmax)


def material(G, fol, tsz):
    c = cv2.resize(cv2.imread(str(FOL / f"{fol}_color.png"), cv2.IMREAD_UNCHANGED), (tsz, tsz), interpolation=cv2.INTER_AREA)
    rgba = np.dstack([c[..., 2], c[..., 1], c[..., 0], c[..., 3]])
    n = cv2.resize(cv2.imread(str(FOL / f"{fol}_normal.png")), (tsz, tsz), interpolation=cv2.INTER_AREA)[:, :, ::-1]
    rough = cv2.resize(cv2.imread(str(FOL / f"{fol}_rough.png"), 0), (tsz, tsz), interpolation=cv2.INTER_AREA)
    rough = (165 + rough.astype(np.float32) * (245 - 165) / 255).astype(np.uint8)
    trans = cv2.resize(cv2.imread(str(FOL / f"{fol}_trans.png"), 0), (tsz, tsz), interpolation=cv2.INTER_AREA)
    m = G.material(f"{fol}_foliage", base=G.texture("fol_c", *png(rgba)), normal=G.texture("fol_n", *png(n)),
                   mr=G.texture("fol_mr", *png(np.dstack([np.full_like(rough, 255), rough, np.zeros_like(rough)]))), roughness=1.0, alpha="MASK", cutoff=.45,
                   double=True, color=({"smallleaf": (.8, .88, .74), "laurel": (.8, .88, .76), "ivy": (.78, .86, .72)}[fol] + (1,)),
                   extras={"source": json.load(open(FOL / "sources.json"))[fol], "license": "CC0-1.0"})
    ti = G.texture("fol_trans", *png(np.dstack([trans] * 4)))
    G.j["materials"][m]["extensions"] = {"KHR_materials_diffuse_transmission": {"diffuseTransmissionFactor": .25, "diffuseTransmissionTexture": {"index": ti},
                                                                               "diffuseTransmissionColorFactor": [.9, 1.0, .55]}}
    G.j.setdefault("extensionsUsed", []).append("KHR_materials_diffuse_transmission")
    return m


def main(only=None):
    OUT.mkdir(parents=True, exist_ok=True); lib = {}
    if (OUT / "shrubs21.json").exists(): lib = json.load(open(OUT / "shrubs21.json"))
    for sid, S in SHAPES.items():
        if only and sid not in only: continue
        aid = f"{sid}21"; lods = {}
        for lod in (0, 1):
            rng = np.random.default_rng(abs(hash(sid)) % 2 ** 31 + lod)
            D, Hm = cards(S, rng, lod)
            G = GLB(); root = G.group(aid, extras={"assetId": aid, "lod": lod, "wind": "bounverse.wind.v1", "pivot": "base centre at origin, +Y up, metres" if S["kind"] != "wall" else "wall foot centre, wall plane z=0, +Z out of the wall", "windLayout": "v1-final"})
            m = material(G, S["fol"], 1024 if lod == 0 else 512)
            G.mesh(f"{aid}_foliage", [{"pos": D["pos"], "nrm": D["nrm"], "uv": D["uv"], "idx": D["idx"], "material": m, "color": D["color"],
                                       "wind": wind_v1.remap_build(D["wind"], D["branch"]), "branch": D["branch"]}], parent=root)
            fn = OUT / S["cat"] / f"{aid}_lod{lod}.glb"; fn.parent.mkdir(parents=True, exist_ok=True); G.save(fn)
            lods[f"lod{lod}"] = {"file": f"{S['cat']}/{fn.name}", "bytes": fn.stat().st_size, "triangles": int(len(D["idx"]))}
            print(aid, lod, len(D["idx"]), "tris", round(fn.stat().st_size / 1e6, 2), "MB", "H", round(Hm, 2), flush=True)
        ext = None
        lib[aid] = {"id": aid, "category": S["cat"], "description": S["desc"], "height_m": round(Hm, 2), "lods": lods, "evidence": S["evidence"],
                    "foliage": S["fol"], "wind": {"schema": "bounverse.wind.v1", "heightM": round(Hm, 2), "trunkFrequencyHz": .3, "branchFrequencyHz": .9, "flutterFrequencyHz": 3.0,
                                                  "maxTrunkBendRad": .006, "maxBranchBendRad": .02, "flutterAmplitudeM": .02},
                    "alpha": "MASK 0.45, double-sided", "step": "21A", "license": "CC0-1.0 (ambientCG leaf scans), generated geometry"}
    json.dump(lib, open(OUT / "shrubs21.json", "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1:] or None)
