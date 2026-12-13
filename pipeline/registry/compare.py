"""Before/after overhead maps for the registry integration (`python main.py registry-compare <snapshot dir>`).

before: the snapshot's scene.json (runtime buildings as they were)
after:  the current data/processed/scene.json
Colours: grey = unchanged, blue = renamed / registry id only, green = official footprint adopted
(red outline = old footprint), orange = added from the university GIS, purple outline = official footprint
rejected (kept OSM), black outline = Atlas reconstruction (protected)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Polygon

from common import PROCESSED_DIR, read_json
from registry.report import _font

PX = 3.2


def _base(scene, bounds):
    x0, z0, x1, z1 = bounds
    W, H = int((x1 - x0) * PX), int((z1 - z0) * PX)
    hf = np.load(PROCESSED_DIR / "heightfield.npz")
    y = hf["y"].astype(float)
    gz, gx = np.gradient(y, float(hf["step"]))
    shade = np.clip(0.75 + 0.6 * (-gx * 0.6 + gz * 0.4) / np.sqrt(1 + gx ** 2 + gz ** 2), 0.45, 1.0)
    rgb = np.stack([shade * 236, shade * 232, shade * 220], -1)
    rgb[hf["sea_mask"]] = (176, 205, 226)
    bg = Image.fromarray(rgb.astype(np.uint8))
    step = float(hf["step"])
    bg = bg.resize((int(bg.width * step * PX), int(bg.height * step * PX)), Image.BILINEAR)
    im = Image.new("RGB", (W, H + 120), (245, 244, 240))
    im.paste(bg, (int((float(hf["x0"]) - x0) * PX), int((float(hf["z0"]) - z0) * PX)))
    d = ImageDraw.Draw(im, "RGBA")
    T = lambda x, z: ((x - x0) * PX, (z - z0) * PX)  # noqa: E731
    for p in scene["paths"]:
        pts = [T(q[0], q[2]) for q in p["points"]]
        if len(pts) > 1:
            d.line(pts, fill=(150, 120, 90, 220) if p.get("highway") == "steps" else (255, 255, 255, 235), width=2)
    d.line([T(x, z) for x, z in scene["boundary"]["xz"]], fill=(80, 80, 80, 255), width=2)
    return im, d, T, H


def _legend(d, H, title, rows):
    f, fb = _font(17), _font(22)
    d.text((14, H + 8), title, fill=(20, 20, 20), font=fb)
    x = 14
    for i, (col, outline, label) in enumerate(rows):
        yy = H + 44 + (i % 2) * 32
        xx = x + (i // 2) * 420
        d.rectangle([xx, yy, xx + 26, yy + 20], fill=col, outline=outline, width=3)
        d.text((xx + 34, yy - 2), label, fill=(20, 20, 20), font=f)


def draw(snapshot_dir: Path):
    before = read_json(snapshot_dir / "processed" / "scene.json")
    after = read_json(PROCESSED_DIR / "scene.json")
    rep = read_json(PROCESSED_DIR / "registry_integration_report.json")
    recon = set(rep["protected"])
    b0 = {b["id"]: b for b in before["buildings"]}
    changed = {c["runtimeId"]: c for c in rep["changes"] if c["type"] == "footprint" and c.get("applied")}
    rejected = {c["runtimeId"]: c for c in rep["changes"] if c["type"] == "footprint" and c.get("applied") is False}
    added = {c["runtimeId"] for c in rep["changes"] if c["type"] == "add" and c.get("applied") and c.get("runtimeId", "").startswith("gis-")}
    bnd = Polygon(after["boundary"]["xz"]).buffer(40).bounds
    for b in after["buildings"]:
        if b.get("registryId"):
            x0, z0, x1, z1 = Polygon(b["footprint"]).bounds
            bnd = (min(bnd[0], x0 - 15), min(bnd[1], z0 - 15), max(bnd[2], x1 + 15), max(bnd[3], z1 + 15))
    f = _font(15)
    out = {}
    for which, scene in (("before", before), ("after", after)):
        im, d, T, H = _base(scene, bnd)
        for b in scene["buildings"]:
            ring = [T(x, z) for x, z in b["footprint"]]
            bid = b["id"]
            if which == "before":
                col = (52, 101, 164, 200) if bid in changed or bid in rejected else (150, 150, 150, 170)
                d.polygon(ring, fill=col, outline=(40, 40, 40, 255) if bid in recon else (90, 90, 90, 200))
                continue
            if bid in added:
                fill, ol = (230, 126, 34, 230), (150, 70, 10, 255)
            elif bid in changed:
                fill, ol = (46, 160, 90, 220), (20, 90, 50, 255)
            elif b.get("registryId"):
                fill, ol = (52, 101, 164, 190), (30, 60, 110, 255)
            else:
                fill, ol = (150, 150, 150, 170), (90, 90, 90, 200)
            if bid in recon:
                ol = (0, 0, 0, 255)
            d.polygon(ring, fill=fill, outline=ol)
            if bid in rejected:
                d.line(ring + [ring[0]], fill=(140, 60, 170, 255), width=3)
            if bid in changed and bid in b0:
                old = [T(x, z) for x, z in b0[bid]["footprint"]]
                d.line(old + [old[0]], fill=(210, 40, 40, 255), width=2)
        # labels
        for b in scene["buildings"]:
            name = b["name"]
            if which == "after" and b.get("registryId"):
                name = f"{b['registryId']} {name}"
            if not name or (which == "before" and not b["name"]):
                continue
            cx, cz = Polygon(b["footprint"]).representative_point().coords[0]
            if which == "after" and not b.get("registryId"):
                continue
            px, pz = T(cx, cz)
            tw = d.textlength(name, font=f)
            d.rectangle([px - tw / 2 - 2, pz - 9, px + tw / 2 + 2, pz + 9], fill=(255, 255, 255, 200))
            d.text((px - tw / 2, pz - 9), name, fill=(15, 15, 15), font=f)
        if which == "before":
            _legend(d, H, "BEFORE registry integration: runtime buildings (OSM names and footprints)",
                    [((52, 101, 164), (90, 90, 90), "footprint later corrected or reviewed"),
                     ((150, 150, 150), (90, 90, 90), "other runtime building"),
                     ((150, 150, 150), (0, 0, 0), "black outline: Atlas reconstruction (protected)")])
        else:
            _legend(d, H, "AFTER registry integration: official names, registry ids (BSC-###), university GIS footprints",
                    [((46, 160, 90), (210, 40, 40), "official footprint adopted (red = old OSM outline)"),
                     ((230, 126, 34), (150, 70, 10), "official building added from university GIS"),
                     ((52, 101, 164), (30, 60, 110), "linked to registry (renamed / id only)"),
                     ((150, 150, 150), (140, 60, 170), "purple: official footprint rejected (path)"),
                     ((150, 150, 150), (90, 90, 90), "non-university / unregistered, unchanged"),
                     ((150, 150, 150), (0, 0, 0), "black outline: Atlas reconstruction (protected)")])
        p = PROCESSED_DIR / f"registry_integration_{which}.png"
        im.save(p, optimize=True)
        out[which] = p
    return out
