"""Step 21A basketball court fence and hoops (visual, campus coordinates).
Evidence: r09_cafe_terrace and r10_cafe_summer reference frames (19A registered cameras) show a tall galvanised
chain-link fence with steel posts along the court on the cafe-terrace side, the fence continuing behind, and a hoop
with backboard. Court outline from the v21 paving (ground_court, flat at y -18.46).
observed: cafe-side fence, a hoop; inferred: the other three fence sides (continuation seen in r10), second hoop.
Height 4.0 m estimated from the frames (~2.3 x the height of standing people). No collider (Codex decides)."""
import json, sys, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from glb_writer import GLB
from meshkit import Kit, png, jpg
from common21 import W21

C = np.array([[230.47, 60.54], [210.07, 82.42], [223.16, 94.53], [243.56, 72.64]]); Y = -18.46; H = 4.0; OFF = .35


def chainlink(S=512, cell=32):
    """galvanised chain-link: diamond wire pattern, RGBA (alpha = wire)."""
    y, x = np.mgrid[0:S, 0:S].astype(np.float32)
    a = np.abs(((x + y) % cell) - cell / 2); b = np.abs(((x - y) % cell) - cell / 2)
    w = np.clip(1.6 - np.minimum(cell / 2 - a, cell / 2 - b) * 0, 0, 1)
    d = np.minimum(np.abs(((x + y) % cell)), np.abs(cell - ((x + y) % cell)))
    e = np.minimum(np.abs(((x - y) % cell)), np.abs(cell - ((x - y) % cell)))
    al = np.clip(np.clip(3.2 - np.minimum(d, e), 0, 1) + .04, 0, 1)   # wire + faint fill so the mesh reads as a haze at distance (BLEND)
    shade = 150 + 40 * np.sin(x * .3) * np.sin(y * .3)
    rgb = np.dstack([shade, shade + 3, shade + 6]).clip(0, 255)
    return np.dstack([rgb, al * 255]).astype(np.uint8)


def build():
    K = Kit(); ctr = C.mean(0); hoops = []
    for i in range(4):
        a, b = C[i], C[(i + 1) % 4]; d = b - a; L = np.linalg.norm(d); d /= L; n = np.array([d[1], -d[0]])
        if (a + b) / 2 @ n < ctr @ n: n = -n
        a, b = a + n * OFF, b + n * OFF
        K.quad("fence_mesh", (a[0], Y, a[1]), (b[0], Y, b[1]), (b[0], Y + H, b[1]), (a[0], Y + H, a[1]), uv=[[0, 0], [L / .5, 0], [L / .5, H / .5], [0, H / .5]])
        for t in np.linspace(0, L, int(np.ceil(L / 3.0)) + 1):
            p = a + d * t; K.box("fence_steel", (p[0] - .03, Y, p[1] - .03), (p[0] + .03, Y + H + .05, p[1] + .03))
        for hh in (H, 2.0):
            for k in range(int(np.ceil(L / 3.0))):
                p, q = a + d * (k * L / np.ceil(L / 3.0)), a + d * ((k + 1) * L / np.ceil(L / 3.0)); nn = n * .02
                K.quad("fence_steel", (p[0] - nn[0], Y + hh, p[1] - nn[1]), (q[0] - nn[0], Y + hh, q[1] - nn[1]), (q[0] - nn[0], Y + hh + .04, q[1] - nn[1]), (p[0] - nn[0], Y + hh + .04, p[1] - nn[1]))
        if L < 20: hoops.append(((a + b) / 2 - n * OFF, -n))
    for p, inw in hoops:                                     # pole 1.2 m outside the baseline... inside the fence, board facing the court
        base = p + inw * .4; board = p + inw * 1.6; t = np.array([inw[1], -inw[0]])
        K.box("hoop_steel", (base[0] - .07, Y, base[1] - .07), (base[0] + .07, Y + 3.3, base[1] + .07))
        arm = [base + inw * s for s in np.linspace(0, 1.2, 2)]
        K.box("hoop_steel", (min(arm[0][0], arm[1][0]) - .04, Y + 3.2, min(arm[0][1], arm[1][1]) - .04), (max(arm[0][0], arm[1][0]) + .04, Y + 3.28, max(arm[0][1], arm[1][1]) + .04))
        c0, c1 = board - t * .9, board + t * .9
        K.quad("hoop_board", (c0[0], Y + 2.9, c0[1]), (c1[0], Y + 2.9, c1[1]), (c1[0], Y + 3.95, c1[1]), (c0[0], Y + 3.95, c0[1]))
        K.quad("hoop_board", (c1[0], Y + 2.9, c1[1]), (c0[0], Y + 2.9, c0[1]), (c0[0], Y + 3.95, c0[1]), (c1[0], Y + 3.95, c1[1]))
        r = board + inw * .25
        for k in range(12):
            a0, a1 = 2 * np.pi * k / 12, 2 * np.pi * (k + 1) / 12
            p0 = r + .23 * np.array([np.cos(a0), np.sin(a0)]); p1 = r + .23 * np.array([np.cos(a1), np.sin(a1)])
            K.quad("hoop_rim", (p0[0], Y + 3.05, p0[1]), (p1[0], Y + 3.05, p1[1]), (p1[0], Y + 3.08, p1[1]), (p0[0], Y + 3.08, p0[1]))
    return K


def main():
    K = build(); G = GLB()
    root = G.group("court-fence", extras={"assetId": "court-fence", "step": "21A", "frame": "campus coordinates", "physics": "visual only; a fence collider is Codex's decision",
                                          "evidence": __doc__.split("\n", 1)[1]})
    cl = chainlink()
    M = {"fence_mesh": G.material("fence_mesh", base=G.texture("chainlink", *png(cl)), metallic=.8, roughness=.45, alpha="BLEND", double=True),
         "fence_steel": G.material("fence_steel", color=(.55, .57, .58, 1), metallic=.8, roughness=.45),
         "hoop_steel": G.material("hoop_steel", color=(.3, .32, .33, 1), metallic=.6, roughness=.5),
         "hoop_board": G.material("hoop_board", color=(.88, .88, .86, 1), roughness=.6, double=True),
         "hoop_rim": G.material("hoop_rim", color=(.85, .3, .08, 1), metallic=.5, roughness=.5, double=True)}
    for m in K.parts:
        A = K.arrays(m); G.mesh(m, [{"pos": A["pos"], "nrm": A["nrm"], "uv": A["uv"], "idx": A["idx"], "material": M[m]}], parent=root)
    fn = W21 / "garden/court_fence.glb"; G.save(fn); print(fn.name, round(fn.stat().st_size / 1e6, 2), "MB")


if __name__ == "__main__":
    main()
