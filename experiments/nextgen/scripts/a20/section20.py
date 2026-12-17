"""Step 20A: building + terrain cross-sections of Anderson Hall (before / after) perpendicular to the east facade.
python section20.py <out.png>  (pipeline venv)"""
import sys, json, numpy as np, trimesh, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
ROOT = __import__("pathlib").Path(__file__).resolve().parents[4]
P0 = np.array([43.458, -9.896, 46.773])
O = np.array([55.76, 27.82]); U = np.array([-7.19, 40.87]); U /= np.linalg.norm(U); N = np.array([U[1], -U[0]]); N = N if N[0] > 0 else -N
T = np.load(ROOT / "data/processed/terrain_detail.npz"); x0, z0, st, Y = float(T["x0"]), float(T["z0"]), float(T["step"]), T["y"]
def ty(x, z):
    fx, fz = (x - x0) / st, (z - z0) / st; ix, iz = int(fx), int(fz); ax, az = fx - ix, fz - iz
    return Y[iz, ix] * (1 - ax) * (1 - az) + Y[iz, ix + 1] * ax * (1 - az) + Y[iz + 1, ix] * (1 - ax) * az + Y[iz + 1, ix + 1] * ax * az
def load(p):
    s = trimesh.load(p, force="scene"); return s.dump(concatenate=True)
models = {"current (v17)": ROOT / "frontend/public/campus/models/architecture/BSC-050.glb", "Step 20A": ROOT / "data/architecture/BSC-050/v20/BSC-050_v20_arch.glb"}
fig, axs = plt.subplots(2, 1, figsize=(16, 13))
for ax, (u, lbl) in zip(axs, ((20.75, "centre axis u = 20.75 m (main wall)"), (10.55, "north bay axis u = 10.55 m (loggia, gable, entrance)"))):
    c = O + u * U
    t = np.linspace(-45, 30, 300)                  # distance east of the facade (+) / into the building (-)
    g = [ty(*(c + k * N)) for k in t]
    ax.fill_between(t, -20, g, color="#c9b48a", alpha=.6, label="terrain (refined DEM)")
    for (name, p), col in zip(models.items(), ("#9a9a9a", "#a3342b")):
        m = load(p); m.apply_translation(P0)
        segs = trimesh.intersections.mesh_plane(m, plane_normal=[U[0], 0, U[1]], plane_origin=[c[0], 0, c[1]])
        from matplotlib.collections import LineCollection
        k = (segs[:, :, [0, 2]] - c) @ N
        ax.add_collection(LineCollection(np.stack([k, segs[:, :, 1]], -1), colors=col, linewidths=1.1 if name.startswith("Step") else .8))
        ax.plot([], [], color=col, label=name)
    for h, txt in ((19.0, "cornice 19.0 (photos: 19.0 night / 19.2 day)"), (23.25, "ridge 23.25 (photos: 23.25 / 23.1)"), (15.9, "top-floor sill 15.9"), (10.75, "3rd-floor sill 10.75"), (6.45, "2nd-floor sill 6.45")):
        ax.axhline(-9.896 + h, color="#3060a0", lw=.5, ls="--"); ax.text(24, -9.896 + h + .15, txt, fontsize=8, color="#3060a0")
    # stairs (OSM) projected
    for a, b in (((60.3, 38.9, -9.9), (80.6, 41.7, -13.1)), ((57.5, 58.6, -10.6), (72.7, 63.0, -13.1))):
        ka, kb = (np.array(a)[[0, 1]] - c) @ N, (np.array(b)[[0, 1]] - c) @ N
        ax.plot([ka, kb], [a[2], b[2]], color="#406040", lw=2, ls=":")
    ax.plot([], [], color="#406040", ls=":", label="twin stairs (OSM ways 162852665 / 674, projected)")
    ax.set_xlim(-45, 30); ax.set_ylim(-16, 16); ax.set_aspect("equal"); ax.grid(alpha=.25)
    ax.set_title(f"Anderson Hall section, {lbl}; east (lawn) to the right"); ax.set_xlabel("m from the east facade (+ east)"); ax.set_ylabel("campus y (m)")
    ax.legend(loc="lower left", fontsize=8)
plt.tight_layout(); plt.savefig(sys.argv[1], dpi=110)
