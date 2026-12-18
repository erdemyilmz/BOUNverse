"""Step 21A: Anderson Hall garden ("Stepler") visual reconstruction, static and runtime-lit, campus coordinates.
Evidence: Commons 'Boğaziçi Üniversitesi gece' (solved camera, work/v21/gece_pose.json), Commons December 2016 (solved,
20A), owner's night photo (solved, 20A), TMsyf4WBJ9Q 378-381 s. Physical support is NOT changed: the stepped seating is
drawn on exactly the existing collider boxes (models/guney/hardscape_collider.glb: 8 tiers, 1.5 m treads, 0.31 m risers,
x 62..74, z 42.8..57.2) and the stair cheek walls follow Codex's 20B stair floors.
Pieces: tier risers in coursed rubble with stone copings, treads of worn soil and thin grass, the kerb wall to the road,
tier end walls, cheek walls on both sides of both flights, the iron railing on the upper terrace edge."""
import json, sys, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from glb_writer import GLB
from meshkit import Kit, jpg, load
from common21 import sy, W21, ROOT, floors

MAT = ROOT / "data/architecture/materials"; LAWN = ROOT / "frontend/public/campus/production/lawn/v19/layers"
OUT = W21 / "garden"; OUT.mkdir(parents=True, exist_ok=True)
TIERS = [(-10.353, 62.0), (-10.662, 63.5), (-10.972, 65.0), (-11.281, 66.5), (-11.591, 68.0), (-11.9, 69.5), (-12.21, 71.0), (-12.519, 72.5)]
Z0, Z1, XB = 42.8, 57.2, 74.0
STAIRS = {"north": {"floor": "stair-osm-way-162852665", "edges": {"outer": [(80.99, 40.45), (60.24, 37.64)], "inner": [(80.65, 42.92), (59.91, 40.11)]}, "y": (-13.02, -9.84)},
          "south": {"floor": "stair-osm-way-162852674", "edges": {"inner": [(73.32, 61.89), (57.58, 57.37)], "outer": [(72.63, 64.29), (56.89, 59.78)]}, "y": (-13.07, -10.57)}}


def tread_tex(S=1024, seed=3):
    """worn tread: thin grass over soil, soil where people sit (front 40 %), from the 19A lawn layers (CC0)."""
    rng = np.random.default_rng(seed)
    g = load(LAWN / "thin_albedo.jpg", S).astype(np.float32); s = load(LAWN / "soil_albedo.jpg", S).astype(np.float32)
    from scipy import ndimage
    n = ndimage.gaussian_filter(rng.normal(size=(S, S)), 18, mode="wrap"); n = (n - n.min()) / (np.ptp(n) + 1e-9)
    v = np.linspace(0, 1, S)[:, None] * np.ones((1, S))                 # v = 0 front (stone edge) .. 1 back
    w = np.clip((v - .25) * 2.2 + (n - .5) * 1.4, 0, 1)[..., None]
    a = s * (1 - w) + g * w
    return np.clip(a * .92, 0, 255).astype(np.uint8)


def edge_line(e, t): a, b = np.array(e[0]), np.array(e[1]); return a + (b - a) * t


def build():
    K = Kit()
    # ---------------------------------------------------------------- stepped seating on the existing collider
    for k, (y, x0) in enumerate(TIERS):
        x1 = x0 + 1.5; ylow = TIERS[k + 1][0] if k + 1 < len(TIERS) else None
        # tread: coping lip 0.38 m at the front in stone, the rest worn soil/grass
        K.quad("gdn_tread", (x0, y, Z0), (x0, y, Z1), (x1 - .38, y, Z1), (x1 - .38, y, Z0), tile=2.0)
        K.box("gdn_coping", (x1 - .38, y - .09, Z0), (x1 + .035, y + .015, Z1), tile=1.0, skip=("bottom",))
        # riser below the coping: rubble down to the next tread (or to the road for the kerb wall)
        if ylow is not None:
            K.quad("gdn_rubble", (x1, ylow, Z0), (x1, y - .09, Z0), (x1, y - .09, Z1), (x1, ylow, Z1), tile=2.5)
        else:
            zs = np.linspace(Z0, Z1, 25)
            for za, zb in zip(zs[:-1], zs[1:]):
                ya, yb = float(sy(XB + .3, za)) - .15, float(sy(XB + .3, zb)) - .15
                K.quad("gdn_rubble", (x1, ya, za), (x1, y - .09, za), (x1, y - .09, zb), (x1, yb, zb), tile=2.5)
        # end walls (tier sides) down to the terrain
        for zz, s in ((Z0, -1), (Z1, 1)):
            yb = min(float(sy(x0, zz + s * .3)), float(sy(x1, zz + s * .3))) - .2
            q = [(x0, yb, zz), (x1, yb, zz), (x1, y, zz), (x0, y, zz)]
            K.quad("gdn_rubble", *(q if s > 0 else q[::-1]), tile=2.5)
            K.box("gdn_coping", (x0, y - .06, zz - .16 if s < 0 else zz - .02), (x1 + .035, y + .04, zz + .02 if s < 0 else zz + .16), tile=1.0, skip=("bottom",))
    # ---------------------------------------------------------------- stair cheek walls (both sides, both flights)
    for name, st in STAIRS.items():
        ya, yb = st["y"]
        for side, e in st["edges"].items():
            a, b = np.array(e[0]), np.array(e[1]); d = (b - a) / np.linalg.norm(b - a); nrm = np.array([-d[1], d[0]])
            other = np.array(st["edges"]["inner" if side == "outer" else "outer"][0]); nrm = nrm if (a - other) @ nrm > 0 else -nrm
            n = 24; W = .32
            for i in range(n):
                t0, t1 = i / n, (i + 1) / n
                p0, p1 = edge_line(e, t0) + nrm * .02, edge_line(e, t1) + nrm * .02
                q0, q1 = p0 + nrm * W, p1 + nrm * W
                h0, h1 = ya + (yb - ya) * t0 + .55, ya + (yb - ya) * t1 + .55
                g0 = min(float(sy(*q0)), ya + (yb - ya) * t0) - .3; g1 = min(float(sy(*q1)), ya + (yb - ya) * t1) - .3
                P = lambda p, h: (float(p[0]), h, float(p[1]))
                K.quad("gdn_cheek", P(p0, h0), P(p1, h1), P(q1, h1), P(q0, h0), tile=1.0)          # top
                K.quad("gdn_cheek", P(p0, g0), P(p1, g1), P(p1, h1), P(p0, h0), tile=1.0, flip=True)   # stair side
                K.quad("gdn_cheek", P(q0, g0), P(q0, h0), P(q1, h1), P(q1, g1), tile=1.0, flip=True)   # outer side
            # end caps
    # ---------------------------------------------------------------- areaway railing in front of the ground storey (gece row ~705)
    O = np.array([55.76, 27.82]); U = np.array([-7.19, 40.87]) / np.hypot(-7.19, 40.87); Nn = np.array([U[1], -U[0]]); Nn = Nn if Nn[0] > 0 else -Nn
    P = lambda u: O + U * u + Nn * 2.2
    def bar(p0, p1, y0, y1, w):
        d = p1 - p0; L = np.linalg.norm(d); d = d / L; nn = np.array([-d[1], d[0]]) * w
        for (a_, b_) in ((p0 - nn, p1 - nn), (p1 + nn, p0 + nn)):
            K.quad("gdn_iron", (a_[0], y0[0], a_[1]), (b_[0], y0[1], b_[1]), (b_[0], y1[1], b_[1]), (a_[0], y1[0], a_[1]), tile=1.0)
        K.quad("gdn_iron", (p0[0] - nn[0], y1[0], p0[1] - nn[1]), (p1[0] - nn[0], y1[1], p1[1] - nn[1]), (p1[0] + nn[0], y1[1], p1[1] + nn[1]), (p0[0] + nn[0], y1[0], p0[1] + nn[1]), tile=1.0, flip=True)
    us = np.arange(13.0, 29.01, .13)
    for u in us:                                   # balusters
        p = P(u); y0 = float(sy(*p)); d = U * .008
        bar(p - d, p + d, (y0 + .06, y0 + .06), (y0 + .98, y0 + .98), .008)
    for u in np.arange(13.0, 29.01, 2.0):          # posts
        p = P(u); y0 = float(sy(*p)); d = U * .03
        bar(p - d, p + d, (y0, y0), (y0 + 1.05, y0 + 1.05), .03)
    for ua, ub in zip(np.arange(13.0, 29.0, 1.0), np.arange(14.0, 29.01, 1.0)):   # rails
        pa, pb = P(ua), P(ub); ya, yb = float(sy(*pa)), float(sy(*pb))
        for hh in (.08, .96):
            bar(pa, pb, (ya + hh, yb + hh), (ya + hh + .04, yb + hh + .04), .02)
    return K


def materials(G):
    def tex(mat, ch, q=88, S=1024): return G.texture(f"{mat}_{ch}", *jpg(load(MAT / mat / f"{ch}.jpg", S), q))
    M = {}
    M["gdn_rubble"] = G.material("gdn_rubble", base=tex("a20_rubble_coursed", "albedo"), normal=tex("a20_rubble_coursed", "normal", 92), mr=tex("a20_rubble_coursed", "orm"),
                                 occlusion=tex("a20_rubble_coursed", "orm"), color=(.86, .84, .8, 1), roughness=1.0,
                                 extras={"source": "data/architecture/materials/a20_rubble_coursed (Poly Haven castle_wall_slates, CC0)", "tile_m": 2.5,
                                         "evidence": "Commons December 2016: grey-brown coursed rubble risers of the stepped seating"})
    M["gdn_coping"] = G.material("gdn_coping", base=tex("a20_limestone_trim", "albedo"), normal=tex("a20_limestone_trim", "normal", 92), mr=tex("a20_limestone_trim", "orm"),
                                 color=(.66, .65, .62, 1), roughness=1.0, extras={"source": "a20_limestone_trim (Poly Haven sandstone_blocks_08, CC0), greyed", "tile_m": 1.0})
    M["gdn_cheek"] = G.material("gdn_cheek", base=tex("a20_limestone_trim", "albedo"), normal=tex("a20_limestone_trim", "normal", 92), mr=tex("a20_limestone_trim", "orm"),
                                color=(.74, .73, .7, 1), roughness=1.0, extras={"evidence": "Commons December 2016 and gece: light grey sloping cheek walls beside both flights"})
    tt = tread_tex()
    M["gdn_tread"] = G.material("gdn_tread", base=G.texture("gdn_tread_c", *jpg(tt)), normal=G.texture("gdn_tread_n", *jpg(load(LAWN / "thin_normal.jpg", 1024), 92)),
                                roughness=.95, extras={"source": "19A lawn layers thin + soil (ambientCG Grass003/Ground037, CC0)", "tile_m": 2.0})
    M["gdn_iron"] = G.material("gdn_iron", base=tex("a20_iron_paint", "albedo", S=512), mr=tex("a20_iron_paint", "orm", S=512), color=(.35, .36, .35, 1), metallic=.6, roughness=.7)
    return M


def main():
    K = build(); G = GLB()
    root = G.group("anderson_garden", extras={"assetId": "anderson-garden", "step": "21A", "frame": "campus coordinates (position 0,0,0)",
                                               "physics": "visual only: drawn on the existing Stepler collider (models/guney/hardscape_collider.glb) and Codex's 20B stair floors; no collider supplied or changed",
                                               "replaces": "guney-hardscape primitives turf_3 and stone_steps_4 (the plain Stepler boxes)"})
    M = materials(G); tri = 0
    for m in K.parts:
        A = K.arrays(m); G.mesh(m, [{"pos": A["pos"], "nrm": A["nrm"], "uv": A["uv"], "idx": A["idx"], "material": M[m]}], parent=root); tri += len(A["idx"])
    fn = OUT / "anderson_garden.glb"; G.save(fn); print(fn, tri, "tris", round(fn.stat().st_size / 1e6, 2), "MB")


if __name__ == "__main__":
    main()
