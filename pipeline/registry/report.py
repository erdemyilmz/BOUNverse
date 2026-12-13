"""Annotated overhead map and reconstruction-priority report for the building registry."""
from __future__ import annotations

from collections import Counter

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely.geometry import Polygon

from common import PROCESSED_DIR, now_iso

FOCUS = ["Anderson Hall", "Hamlin Hall", "Washburn Hall", "Albert Long Hall", "Gates Hall", "Perkins Hall", "Sloane Hall"]
COL = {"reconstructed_atlas_estimated": (34, 139, 84), "procedural_placeholder": (52, 101, 164),
       "not_in_playable_campus": (230, 126, 34), "in_campus_json_no_asset": (120, 120, 120)}


def _font(size):
    for f in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def draw_map(reg, scene, official, osm_poly, o2s, meydan, px_per_m: float = 3.0):
    boundary = Polygon(scene["boundary"]["xz"])
    polys = [Polygon(b["footprint"]) for b in scene["buildings"]]
    x0, z0, x1, z1 = boundary.buffer(70).bounds
    for o in official:
        bx0, bz0, bx1, bz1 = o["xz"].bounds
        x0, z0, x1, z1 = min(x0, bx0 - 20), min(z0, bz0 - 20), max(x1, bx1 + 20), max(z1, bz1 + 20)
    W, H = int((x1 - x0) * px_per_m), int((z1 - z0) * px_per_m) + 160
    T = lambda x, z: ((x - x0) * px_per_m, (z - z0) * px_per_m)  # noqa: E731
    # hillshade background from the heightfield
    hf = np.load(PROCESSED_DIR / "heightfield.npz")
    y = hf["y"].astype(float)
    gz, gx = np.gradient(y, float(hf["step"]))
    shade = np.clip(0.75 + 0.6 * (-gx * 0.6 + gz * 0.4) / np.sqrt(1 + gx ** 2 + gz ** 2), 0.45, 1.0)
    sea = hf["sea_mask"]
    rgb = np.stack([shade * 236, shade * 232, shade * 220], -1)
    rgb[sea] = (176, 205, 226)
    bg = Image.fromarray(rgb.astype(np.uint8))
    sx, sz = float(hf["x0"]), float(hf["z0"])
    step = float(hf["step"])
    bgw = bg.resize((int(bg.width * step * px_per_m), int(bg.height * step * px_per_m)), Image.BILINEAR)
    im = Image.new("RGB", (W, H), (240, 238, 230))
    im.paste(bgw, (int((sx - x0) * px_per_m), int((sz - z0) * px_per_m)))
    d = ImageDraw.Draw(im, "RGBA")
    for p in scene["paths"]:
        pts = [T(q[0], q[2]) for q in p["points"]]
        if len(pts) > 1:
            w = 2 if p.get("type") == "road" else 1
            d.line(pts, fill=(150, 120, 90, 200) if p.get("highway") == "steps" else (255, 255, 255, 230), width=w + 1)
    d.line([T(x, z) for x, z in boundary.exterior.coords], fill=(90, 90, 90, 255), width=2)
    # context OSM buildings (not in registry) in light grey
    reg_osm = {r["sources"]["osm"] for r in reg if r["sources"]["osm"]}
    for b, pg in zip(scene["buildings"], polys):
        if b["osm"] not in reg_osm:
            d.polygon([T(x, z) for x, z in pg.exterior.coords], fill=(205, 205, 205, 255), outline=(170, 170, 170, 255))
    by_gid = {o["objectid"]: o for o in official}
    osm_by = {b["osm"]: pg for b, pg in zip(scene["buildings"], polys)}
    for r in reg:
        gid, oid = r["sources"]["gis_objectid"], r["sources"]["osm"]
        pg = by_gid[gid]["xz"] if gid else osm_by[oid]
        c = COL.get(r["reconstruction_status"], (120, 120, 120))
        d.polygon([T(x, z) for x, z in pg.exterior.coords], fill=c + (150,), outline=c + (255,))
        if gid and oid:
            d.line([T(x, z) for x, z in osm_by[oid].exterior.coords], fill=(200, 30, 30, 230), width=1)
    if meydan is not None:
        cx, cy = T(meydan.x, meydan.y)
        r_ = 90 * px_per_m
        d.ellipse([cx - r_, cy - r_, cx + r_, cy + r_], outline=(170, 60, 160, 200), width=2)
        d.text((cx - 40, cy - r_ - 18), "Güney Meydan (90 m)", fill=(140, 40, 130), font=_font(14))
    f_lab, f_id = _font(13), _font(11)
    for r in reg:
        gid, oid = r["sources"]["gis_objectid"], r["sources"]["osm"]
        pg = by_gid[gid]["xz"] if gid else osm_by[oid]
        cx, cy = T(pg.centroid.x, pg.centroid.y)
        name = r["names"]["en"] or r["names"]["tr"]
        label = r["id"] + ((" " + name) if name and pg.area > 120 else "")
        f = f_lab if r["names"]["en"] in FOCUS or (r["names"]["en"] or "").startswith(tuple(FOCUS)) else f_id
        tw = d.textlength(label, font=f)
        d.text((cx - tw / 2, cy - 7), label, font=f, fill=(20, 20, 20), stroke_width=3, stroke_fill=(255, 255, 255))
    # legend
    ly = H - 150
    d.rectangle([0, ly, W, H], fill=(250, 250, 250, 255))
    fL = _font(15)
    d.text((12, ly + 8), "Boğaziçi University South Campus - building registry (" + now_iso()[:10] + ")", font=_font(18), fill=(0, 0, 0))
    items = [("Atlas reconstruction in game (estimated)", COL["reconstructed_atlas_estimated"]),
             ("Procedural placeholder in game", COL["procedural_placeholder"]),
             ("Official GIS building missing from game", COL["not_in_playable_campus"])]
    for i, (t, c) in enumerate(items):
        d.rectangle([12, ly + 40 + i * 24, 32, ly + 56 + i * 24], fill=c)
        d.text((40, ly + 38 + i * 24), t, font=fL, fill=(0, 0, 0))
    d.line([420, ly + 48, 450, ly + 48], fill=(200, 30, 30), width=2)
    d.text((458, ly + 38), "OSM footprint used by the game (where it differs)", font=fL, fill=(0, 0, 0))
    d.line([420, ly + 72, 450, ly + 72], fill=(90, 90, 90), width=2)
    d.text((458, ly + 62), "OSM campus boundary;  white = paths, brown = steps", font=fL, fill=(0, 0, 0))
    d.text((420, ly + 88), "Footprints: university GIS where available, else OSM. North is up. "
                           f"Scale: 100 m = {int(100 * px_per_m)} px", font=fL, fill=(0, 0, 0))
    d.text((12, ly + 118), "Sources: cbs.bogazici.edu.tr (official campus GIS), bogazici.edu.tr, © OpenStreetMap contributors (ODbL), "
                           "Overture Maps, GEDTM30 via OpenTopography", font=_font(13), fill=(60, 60, 60))
    d.line([W - 40, 40, W - 40, 90], fill=(0, 0, 0), width=3)
    d.polygon([(W - 48, 50), (W - 32, 50), (W - 40, 32)], fill=(0, 0, 0))
    d.text((W - 46, 92), "N", font=_font(18), fill=(0, 0, 0))
    out = PROCESSED_DIR / "building_registry_map.png"
    im.save(out)
    return out


def _photos(r):
    c = Counter()
    for p in r["photos"]:
        src = p["source"].split(" ")[0]
        c[src + (" (title)" if p.get("match") == "title" else "")] += 1
    return c


def priority_report(reg, meta, mism, video_obs):
    rows = []
    for r in reg:
        ph = _photos(r)
        named_commons = ph.get("Wikimedia (title)", 0)
        geo_commons = ph.get("Wikimedia", 0)
        official = ph.get("official", 0)
        mapi = ph.get("Mapillary", 0)
        vids = r["videos"]
        ext_video = [v for v in vids if v["view"].startswith("exterior")]
        score = 3 * len(ext_video) + min(named_commons, 10) * 1.0 + min(geo_commons, 10) * 0.3 + official * 0.5 + mapi * 0.3
        name = r["names"]["en"] or r["names"]["tr"] or r["id"]
        focus = any(name.startswith(f) for f in FOCUS)
        if r["reconstruction_status"] == "reconstructed_atlas_estimated":
            tier = "Done (passage side only)"
        elif ext_video:
            tier = "A - ready (identified exterior video)"
        elif named_commons >= 5:
            tier = "B - photos likely sufficient; confirm video sightings"
        elif named_commons + geo_commons + official >= 3:
            tier = "C - partial; needs targeted photos"
        else:
            tier = "D - needs new references"
        rows.append((focus, r["location"]["near_guney_meydan"], score, tier, name, r, named_commons, geo_commons, official, mapi, vids))
    rows.sort(key=lambda t: (not t[0], not t[1], -t[2]))
    L = [f"# South Campus reconstruction priority ({now_iso()[:10]})", "",
         "Generated by `python main.py registry` from data/processed/building_registry.json. Photo counts are what the "
         "registry could link automatically: official campus-guide POI photos, Wikimedia Commons files whose title names the "
         "building (\"named\") or whose geotag lies within 20 m (\"near\"), Mapillary images within 80 m facing the building, "
         "and identified video sightings. Counts say where references exist, not that they are usable for photogrammetry.", "",
         "## Coverage by building (focus buildings and Güney Meydan first)", "",
         "| ID | Building | Focus | Near Meydan | Exterior video | Commons named | Commons near | Official photos | Mapillary | Tier |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for focus, near, score, tier, name, r, nc, gc, of, mp, vids in rows:
        if not (focus or near or nc or gc or of or mp or vids):
            continue
        ev = ", ".join(f"{v['video']} {v['t_start_s']}-{v['t_end_s']} s" for v in vids if v["view"].startswith("exterior")) or "-"
        L.append(f"| {r['id']} | {name} | {'yes' if focus else ''} | {'yes' if near else ''} | {ev} | {nc} | {gc} | {of} | {mp} | {tier} |")
    rest = [t for t in rows if not (t[0] or t[1] or t[6] or t[7] or t[8] or t[9] or t[10])]
    L += ["", f"{len(rest)} further registry buildings have no linked reference at all (tier D): "
          + ", ".join(f"{t[5]['id']} {t[4]}" for t in rest[:60]) + ("" if len(rest) <= 60 else ", ..."), ""]
    L += ["## Unlabelled video sequences worth identifying", "",
          "These exterior sequences show buildings that could raise coverage once someone names them (as was done for "
          "Washburn and Hamlin). Building names are deliberately not guessed here.", ""]
    for u in video_obs.get("unidentified", []):
        L.append(f"- {u['video']} {u['t_start_s']}-{u['t_end_s']} s: {u['note']}")
    L += ["", "## Gaps that need new references", "",
          "- Roofs: no source shows roofs (the walks are at street level, OSM has no roof:shape here). Aerial or drone imagery "
          "with permission is needed for roof type and height.",
          "- Heights: no official heights exist; Perkins Hall is the only building with an official floor count (4). The "
          "university GIS floor count is 2 for nearly every record and is treated as a placeholder.",
          f"- Official 3D tours (Matterport) exist for {sum(1 for r in reg if r['sources']['matterport_tour_available'])} buildings "
          "according to the university GIS; they are interior tours and their reuse terms must be checked before any use.",
          "- The official PDF map (etkinlik.bogazici.edu.tr) and map.boun.edu.tr were unreachable from this machine; the "
          "university GIS behind harita.bogazici.edu.tr was used instead.", ""]
    L += ["## Mismatches between the playable campus and verified data (not fixed)", ""]
    by = Counter(m["type"] for m in mism)
    L.append(", ".join(f"{k}: {v}" for k, v in by.items()))
    L.append("")
    for m in mism:
        if m["type"] in ("footprint_differs", "name_conflict", "missing_from_playable", "height_default_vs_documented_floors"):
            L.append(f"- **{m['id']} {m['name'] or ''}** ({m['type']}): {m['detail']}")
    L.append("")
    L.append(f"Full list: data/processed/building_registry_mismatches.json ({len(mism)} entries, including "
             f"{by.get('height_is_default', 0)} buildings whose game height is a default value).")
    (PROCESSED_DIR / "reconstruction_priority.md").write_text("\n".join(L), encoding="utf-8")
