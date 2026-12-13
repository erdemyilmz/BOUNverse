"""Before/after elevation maps and cross-sections for the 1 m terrain refinement."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import LineString, Polygon

from common import PROCESSED_DIR, read_json
from registry.report import _font

PROV_COL = {0: None, 1: (40, 150, 90), 2: (60, 110, 200), 3: (230, 160, 40), 4: (200, 40, 40)}
PROV_LABEL = {1: "photogrammetric (Atlas reconstruction ground)", 2: "constructed level (walkway, stair, court; inferred)",
              3: "bank / transition (inferred)", 4: "steep level change, likely retaining wall (inferred)"}

SECTIONS = [  # name, start xz, end xz
    ("A  Anderson Hall west-east (Perkins plaza - Anderson - Meydan)", (-40, 52), (120, 40)),
    ("B  Anderson stairs north-south (John Freely - Anderson - Van Millingen)", (44, -40), (66, 120)),
    ("C  Güney Meydan north-south", (113, -60), (113, 140)),
    ("D  QA-03 stair beside Gates Hall", (56, 157), (88, 120)),
    ("E  Hamlin-Washburn passage and court, west-east", (160, 80), (262, 72)),
]


def _hillshade(y, step, az=315, alt=40, z=1.6):
    gy, gx = np.gradient(y * z, step)
    slope = np.arctan(np.hypot(gx, gy))
    aspect = np.arctan2(-gx, gy)
    a, al = np.radians(az), np.radians(alt)
    hs = np.sin(al) * np.cos(slope) + np.cos(al) * np.sin(slope) * np.cos(a - aspect)
    return np.clip(hs, 0, 1)


def _elev_rgb(y, lo, hi):
    t = np.clip((y - lo) / max(hi - lo, 1e-6), 0, 1)
    stops = np.array([[38, 92, 60], [120, 160, 90], [214, 204, 140], [180, 130, 90], [240, 236, 230]], float)
    idx = t * (len(stops) - 1)
    i0 = np.clip(np.floor(idx).astype(int), 0, len(stops) - 2)
    f = (idx - i0)[..., None]
    return stops[i0] * (1 - f) + stops[i0 + 1] * f


def _map(y, prov, x0, z0, step, scene, title, lo, hi, show_prov, px=4):
    hs = _hillshade(y, step)
    rgb = _elev_rgb(y, lo, hi) * (0.45 + 0.55 * hs[..., None])
    # contours every 1 m
    q = np.floor(y / 1.0)
    edge = (np.diff(q, axis=0, prepend=q[:1]) != 0) | (np.diff(q, axis=1, prepend=q[:, :1]) != 0)
    q5 = np.floor(y / 5.0)
    edge5 = (np.diff(q5, axis=0, prepend=q5[:1]) != 0) | (np.diff(q5, axis=1, prepend=q5[:, :1]) != 0)
    rgb[edge] = rgb[edge] * 0.65
    rgb[edge5] = (30, 30, 30)
    img = Image.fromarray(rgb.astype(np.uint8)).resize((y.shape[1] * px, y.shape[0] * px), Image.NEAREST)
    H = img.height
    out = Image.new("RGB", (img.width, H + 150), (248, 247, 243))
    out.paste(img, (0, 0))
    d = ImageDraw.Draw(out, "RGBA")
    T = lambda x, z: ((x - x0) / step * px, (z - z0) / step * px)  # noqa: E731
    if show_prov:
        ov = np.zeros(prov.shape + (4,), np.uint8)
        for k, c in PROV_COL.items():
            if c:
                ov[prov == k] = (*c, 70 if k in (2, 3) else 110)
        out.paste(Image.fromarray(ov, "RGBA").resize(img.size, Image.NEAREST), (0, 0), Image.fromarray(ov, "RGBA").resize(img.size, Image.NEAREST))
    for b in scene["buildings"]:
        p = Polygon(b["footprint"])
        if p.bounds[2] < x0 or p.bounds[0] > x0 + y.shape[1] * step or p.bounds[3] < z0 or p.bounds[1] > z0 + y.shape[0] * step:
            continue
        d.polygon([T(x, z) for x, z in b["footprint"]], fill=(70, 70, 80, 170), outline=(20, 20, 20, 255))
    for p in scene["paths"]:
        pts = [T(q[0], q[2]) for q in p["points"]]
        if len(pts) > 1:
            d.line(pts, fill=(150, 60, 20, 255) if p["highway"] == "steps" else (255, 255, 255, 200), width=3 if p["highway"] == "steps" else 2)
    f, fb = _font(17), _font(22)
    for i, (name, a, b) in enumerate(SECTIONS):
        d.line([T(*a), T(*b)], fill=(0, 0, 0, 255), width=3)
        d.text(T(*a), name[0], fill=(0, 0, 0), font=fb, stroke_width=2, stroke_fill=(255, 255, 255))
    d.rectangle([0, H, out.width, out.height], fill=(248, 247, 243, 255))
    d.text((12, H + 8), title, fill=(15, 15, 15), font=fb)
    d.text((12, H + 40), f"Elevation {lo:.0f} to {hi:.0f} m (local Y). Contours 1 m (thin), 5 m (dark). Grey: buildings. White: paths. "
                          "Brown: stairs. Black: sections A-E.", fill=(30, 30, 30), font=f)
    if show_prov:
        for i, (k, lab) in enumerate(PROV_LABEL.items()):
            xx, yy = 12, H + 66 + i * 21
            d.rectangle([xx, yy, xx + 24, yy + 18], fill=PROV_COL[k])
            d.text((xx + 32, yy - 2), lab, fill=(20, 20, 20), font=f)
    else:
        d.text((12, H + 72), "Source: 30 m GEDTM30 terrain model on the game's 8 m grid,", fill=(30, 30, 30), font=f)
        d.text((12, H + 98), "with the passage reconstruction ground blended in.", fill=(30, 30, 30), font=f)
    return out


def _sections(before, after, sample_before, sample_after, scene, recon_samples):
    f, fb = _font(16), _font(20)
    W, rowh, pad = 1500, 300, 70
    img = Image.new("RGB", (W, rowh * len(SECTIONS) + 60), (250, 249, 246))
    d = ImageDraw.Draw(img, "RGBA")
    d.text((12, 12), "Terrain cross-sections, before (grey, game terrain from the 30 m model) and after (blue, 1 m refined). "
                     "Vertical exaggeration 2x. Dots: Atlas reconstruction ground samples within 3 m.", fill=(10, 10, 10), font=f)
    for k, (name, a, b) in enumerate(SECTIONS):
        oy = 50 + k * rowh
        line = LineString([a, b])
        n = int(line.length) * 2 + 1
        s = np.linspace(0, line.length, n)
        P = np.array([line.interpolate(v).coords[0] for v in s])
        yb, ya = sample_before(P[:, 0], P[:, 1]), sample_after(P[:, 0], P[:, 1])
        lo, hi = float(min(yb.min(), ya.min())) - 1, float(max(yb.max(), ya.max())) + 1
        sx = (W - 2 * pad) / line.length
        sy = min(sx * 2.0, (rowh - 80) / max(hi - lo, 1))
        base = oy + rowh - 40
        X = lambda v: pad + v * sx  # noqa: E731
        Y = lambda v: base - (v - lo) * sy  # noqa: E731
        d.text((pad, oy), name, fill=(10, 10, 10), font=fb)
        # buildings crossed
        for bd in scene["buildings"]:
            inter = Polygon(bd["footprint"]).intersection(line)
            if inter.is_empty or inter.length < 0.5:
                continue
            for g in getattr(inter, "geoms", [inter]):
                s0 = line.project(g.interpolate(0)); s1 = line.project(g.interpolate(g.length))
                y0 = bd["baseY"]
                d.rectangle([X(min(s0, s1)), Y(min(y0 + bd["height"], hi + 3)), X(max(s0, s1)), Y(y0)], fill=(90, 90, 100, 70), outline=(60, 60, 60, 200))
                d.text((X(min(s0, s1)) + 3, Y(min(y0 + bd["height"], hi + 3)) + 2), (bd.get("registryId") or "") + " " + bd["name"][:22], fill=(40, 40, 40), font=f)
        for p in scene["paths"]:
            inter = LineString([(q[0], q[2]) for q in p["points"]]).intersection(line.buffer(0.01))
            if inter.is_empty:
                continue
            sp = line.project(inter.centroid)
            col = (150, 60, 20, 255) if p["highway"] == "steps" else (120, 120, 120, 200)
            d.line([X(sp), Y(lo) + 2, X(sp), Y(lo) - 8], fill=col, width=3)
        d.line([(X(v), Y(w)) for v, w in zip(s, yb)], fill=(130, 130, 130, 255), width=3)
        d.line([(X(v), Y(w)) for v, w in zip(s, ya)], fill=(30, 90, 200, 255), width=3)
        if recon_samples is not None and len(recon_samples):
            R = np.asarray(recon_samples)
            for q in R:
                dd = line.distance(__import__("shapely.geometry", fromlist=["Point"]).Point(q[0], q[2]))
                if dd < 3:
                    sp = line.project(__import__("shapely.geometry", fromlist=["Point"]).Point(q[0], q[2]))
                    d.ellipse([X(sp) - 2, Y(q[1]) - 2, X(sp) + 2, Y(q[1]) + 2], fill=(20, 140, 70))
        for v in np.arange(np.ceil(lo), hi, 2.0):
            d.line([pad - 6, Y(v), pad, Y(v)], fill=(0, 0, 0))
            d.text((8, Y(v) - 8), f"{v:.0f}", fill=(40, 40, 40), font=f)
        for v in np.arange(0, line.length + 1, 20):
            d.text((X(v) - 8, base + 6), f"{v:.0f}", fill=(60, 60, 60), font=f)
        d.text((W - 220, base + 6), f"distance (m), {line.length:.0f} m", fill=(60, 60, 60), font=f)
    return img


def draw(scene, hf_before, detail_npz=PROCESSED_DIR / "terrain_detail.npz", recon_samples=None):
    from geospatial.terrain import Heightfield
    d = np.load(detail_npz)
    x0, z0, st = float(d["x0"]), float(d["z0"]), float(d["step"])
    yb, ya, prov = d["y_dem"].astype(float), d["y"].astype(float), d["provenance"]
    lo, hi = float(min(yb.min(), ya.min())), float(max(yb.max(), ya.max()))
    out = {}
    m = _map(yb, prov, x0, z0, st, scene, "BEFORE: game terrain around Anderson Hall, Güney Meydan and the Hamlin-Washburn passage", lo, hi, False)
    m.save(PROCESSED_DIR / "terrain_before.png", optimize=True)
    m = _map(ya, prov, x0, z0, st, scene, "AFTER: 1 m refined terrain (inferred shape; absolute heights still from the 30 m model)", lo, hi, True)
    m.save(PROCESSED_DIR / "terrain_after.png", optimize=True)
    det = Heightfield(x0, z0, st, d["y"], np.zeros(d["y"].shape, bool))
    from topo.refine import DetailedHeightfield
    after = DetailedHeightfield.wrap(hf_before, det)
    sec = _sections(yb, ya, hf_before.sample, after.sample, scene, recon_samples)
    sec.save(PROCESSED_DIR / "terrain_cross_sections.png", optimize=True)
    return {"before": PROCESSED_DIR / "terrain_before.png", "after": PROCESSED_DIR / "terrain_after.png",
            "sections": PROCESSED_DIR / "terrain_cross_sections.png"}
