"""Before/after figures for the terrain and collider correction (2026-12-14)."""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from shapely.geometry import LineString, Polygon

from common import CAMPUS_DIR, DATA_DIR, PROCESSED_DIR, read_json
from atlas_refined import geometry as g, hybrid
from atlas_refined.terrain_check import after, before
from atlas_refined.terrain_fix import gem_sampler, OUTD

SNAP = DATA_DIR / "snapshots/20261214T1030_before_terrain_collider_alignment"
INK, MUTED, GRID = "#1f2328", "#6e7781", "#d8dee4"
C_BEFORE, C_AFTER, C_PHOTO, C_GEM, C_PROBE = "#b35c00", "#0b6bcb", "#1a7f37", "#8250df", "#cf222e"


def _style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(True, color=GRID, lw=0.6)
    ax.tick_params(colors=MUTED, labelsize=8)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(MUTED)


def profiles(out=PROCESSED_DIR / "terrain_profiles_before_after.png"):
    hb, ha = before(), after()
    gem, ged, _ = gem_sampler()
    off = read_json(OUTD / "guney_basin.json")["offset_m"]
    tt, P = hybrid.path()
    P = P + g.OFFSET
    gs = read_json(OUTD / "ground_samples_gis.json")
    S, T = np.array(gs["samples"])[: gs["samples_colmap"]], np.array(gs["walk_time_s"])[: gs["samples_colmap"]]
    pr = {}
    try:
        for (x, z, y), m in zip(read_json(OUTD / "probe/out.json"), read_json(OUTD / "probe/meta.json")):
            if m["kind"] == "photo_ground":
                pr[m["t"]] = y
    except FileNotFoundError:
        pass
    fig, axs = plt.subplots(3, 1, figsize=(11, 11), dpi=150)
    ax = axs[0]
    x, z = P[:, 0], P[:, 2]
    ax.plot(tt, hb.sample(x, z), color=C_BEFORE, lw=1.6, label="game terrain before (GEDTM30 30 m + old samples)")
    ax.plot(tt, ha.sample(x, z), color=C_AFTER, lw=1.8, label="game terrain after correction")
    ax.plot(tt, gem(x, z) + off, color=C_GEM, lw=1, ls="--", label=f"GEM-15 DTM + {off:.2f} m (independent)")
    ax.scatter(T, S[:, 1], s=5, color=C_PHOTO, alpha=0.6, label="photographed ground (COLMAP, 1 m cells)", zorder=3)
    if pr:
        k = np.array(sorted(pr))
        ax.scatter(k, [pr[v] for v in k], s=14, marker="x", color=C_PROBE, label="in-game physics floor (probe)", zorder=4)
    ax.plot(tt, P[:, 1], color=MUTED, lw=0.8, label="camera")
    ax.axvspan(385, 445, color="#f6f8fa", zorder=0)
    ax.text(388, ax.get_ylim()[1] - 0.5, "Güney Meydan", color=MUTED, fontsize=8, va="top")
    ax.text(455, ax.get_ylim()[1] - 0.5, "Hamlin–Washburn passage, court approach", color=MUTED, fontsize=8, va="top")
    ax.set_xlabel("walk time (s), TMsyf4WBJ9Q", color=MUTED, fontsize=8)
    ax.set_ylabel("y (m, campus local)", color=MUTED, fontsize=8)
    ax.set_title("Elevation along the recorded walk", loc="left", color=INK, fontsize=11)
    ax.legend(fontsize=7, frameon=False, ncol=2, loc="lower left")
    _style(ax)
    # cross sections
    for ax, (a, b, name) in zip(axs[1:], [((140, 10), (140, 120), "N–S section through Güney Meydan, x = 140"),
                                          ((60, 58), (250, 82), "W–E section along Güney Meydan to the court")]):
        L = LineString([a, b])
        s = np.linspace(0, L.length, 400)
        Q = np.array([L.interpolate(v).coords[0] for v in s])
        ax.plot(s, hb.sample(Q[:, 0], Q[:, 1]), color=C_BEFORE, lw=1.6, label="before")
        ax.plot(s, ha.sample(Q[:, 0], Q[:, 1]), color=C_AFTER, lw=1.8, label="after")
        ax.plot(s, gem(Q[:, 0], Q[:, 1]) + off, color=C_GEM, lw=1, ls="--", label="GEM-15 + offset")
        d = np.array([L.distance(__import__("shapely.geometry", fromlist=["Point"]).Point(p)) for p in S[:, [0, 2]]])
        near = d < 3
        if near.any():
            sp = np.array([L.project(__import__("shapely.geometry", fromlist=["Point"]).Point(p)) for p in S[near][:, [0, 2]]])
            ax.scatter(sp, S[near, 1], s=6, color=C_PHOTO, label="photographed ground within 3 m", zorder=3)
        ax.set_title(name + f"  ({a} → {b})", loc="left", color=INK, fontsize=10)
        ax.set_xlabel("distance along section (m)", color=MUTED, fontsize=8)
        ax.set_ylabel("y (m)", color=MUTED, fontsize=8)
        ax.legend(fontsize=7, frameon=False, loc="best")
        _style(ax)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return out


def change_map(out=PROCESSED_DIR / "terrain_change_map.png"):
    hb, ha = before(), after()
    xs, zs = np.arange(40, 262, 1.0), np.arange(-20, 150, 1.0)
    X, Z = np.meshgrid(xs, zs)
    D = ha.sample(X, Z) - hb.sample(X, Z)
    fig, ax = plt.subplots(figsize=(10, 7.5), dpi=150)
    v = np.nanmax(np.abs(D))
    im = ax.imshow(D, extent=[xs[0], xs[-1], zs[-1], zs[0]], cmap="RdBu_r", vmin=-v, vmax=v)
    cb = fig.colorbar(im, ax=ax, shrink=0.8)
    cb.set_label("after − before (m); red = raised", fontsize=8, color=MUTED)
    poly = np.array(read_json(OUTD / "guney_basin.json")["polygon"])
    ax.plot(poly[:, 0], poly[:, 1], color=INK, lw=1, ls="--", label="DEM artefact region (GEM-15 patch)")
    tt, P = hybrid.path()
    P = P + g.OFFSET
    ax.plot(P[:, 0], P[:, 2], color=C_PHOTO, lw=1.5, label="recorded walk")
    camp, old = read_json(CAMPUS_DIR / "campus.json"), read_json(SNAP / "frontend_public_campus/campus.json")
    for bid in ("osm-way-162852679", "osm-way-162852663"):
        for c, col, lab in ((old, C_BEFORE, "collider footprint before (OSM)"), (camp, C_AFTER, "collider footprint after (GIS)")):
            f = np.array(next(b for b in c["buildings"] if b["id"] == bid)["footprint"])
            ax.plot(*np.vstack([f, f[:1]]).T, color=col, lw=1.2, label=lab if bid.endswith("679") else None)
    for b in camp["buildings"]:
        f = np.array(b["footprint"])
        if f[:, 0].max() > 40 and f[:, 0].min() < 262 and f[:, 1].max() > -20 and f[:, 1].min() < 150:
            ax.fill(*f.T, color="#000", alpha=0.06, lw=0)
    ax.set_xlim(xs[0], xs[-1]); ax.set_ylim(zs[-1], zs[0])
    ax.set_xlabel("x (m, east)", fontsize=8, color=MUTED); ax.set_ylabel("z (m, south)", fontsize=8, color=MUTED)
    ax.set_title("Terrain change and Hamlin/Washburn collider footprints", loc="left", fontsize=11, color=INK)
    ax.legend(fontsize=7, frameon=False, loc="lower left")
    ax.set_aspect("equal")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return out


def colliders(out=PROCESSED_DIR / "hamlin_washburn_colliders_before_after.png"):
    from atlas_refined.independent import frames
    C, X = frames()["gis"]
    from scipy.spatial import cKDTree
    _, gi = cKDTree(C[:, [0, 2]]).query(X[:, [0, 2]])
    h = X[:, 1] - (C[gi, 1] - 1.24)
    W = X[(h > 1) & (h < 9)]
    camp, old = read_json(CAMPUS_DIR / "campus.json"), read_json(SNAP / "frontend_public_campus/campus.json")
    fig, ax = plt.subplots(figsize=(9, 9), dpi=150)
    sel = (W[:, 0] > 150) & (W[:, 0] < 235) & (W[:, 2] > 40) & (W[:, 2] < 125)
    ax.scatter(W[sel, 0], W[sel, 2], s=0.3, color=C_PHOTO, alpha=0.35, label="photographed wall points (1–9 m above ground)")
    for bid in ("osm-way-162852679", "osm-way-162852663"):
        for c, col, lab in ((old, C_BEFORE, "collider before (OSM footprint)"), (camp, C_AFTER, "collider after (official GIS footprint)")):
            f = np.array(next(b for b in c["buildings"] if b["id"] == bid)["footprint"])
            ax.plot(*np.vstack([f, f[:1]]).T, color=col, lw=1.6, label=lab if bid.endswith("679") else None)
    ax.plot(C[:, 0], C[:, 2], color=INK, lw=1, label="camera walk")
    ax.set_xlim(150, 235); ax.set_ylim(125, 40); ax.set_aspect("equal")
    ax.set_title("Washburn (upper) and Hamlin (lower): colliders vs photographed walls", loc="left", fontsize=11, color=INK)
    ax.legend(fontsize=7, frameon=False, loc="upper left")
    _style(ax)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return out
