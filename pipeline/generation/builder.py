"""`generate` stage: scene.json + heightfield -> GLB models and textures in frontend/public/campus.

Outputs (relative to /campus/):
  models/terrain/terrain.glb   shared local coords, textured with textures/landcover.png,
                               plus a "sea" node at 0 m EGM2008 over DEM sea cells
  models/stairs/<pathId>.glb   stepped geometry for OSM highway=steps (collidable)
  models/buildings/<id>.glb    one per building, local model coords (origin = footprint
                               centroid at baseY), placed via campus.json assets
"""
from __future__ import annotations

import math
import shutil

import numpy as np
import trimesh
from PIL import Image, ImageDraw
from shapely.geometry import Polygon

from common import CAMPUS_DIR, PROCESSED_DIR, log, write_json
from generation import meshes as M
from geospatial.scene import load_scene

LANDCOVER_COLORS = {
    "default": (118, 128, 92), "built": (150, 146, 132), "grass": (104, 142, 76),
    "forest": (58, 92, 52), "scrub": (96, 112, 70), "pitch": (88, 150, 84),
    "paved": (178, 172, 160), "beach": (210, 196, 160), "water": (70, 110, 140),
    "sea": (46, 86, 120),
}
PATH_STYLE = {  # type -> (texture rgb, mesh rgba, draw order)
    "road": ((70, 70, 72), (64, 64, 66, 255), 3),
    "service": ((110, 108, 104), (96, 94, 90, 255), 2),
    "track": ((140, 120, 90), (130, 112, 84, 255), 1),
    "cycleway": ((150, 90, 80), (150, 90, 80, 255), 1),
    "pedestrian": ((196, 188, 170), (190, 182, 164, 255), 2),
    "footway": ((206, 194, 168), (200, 188, 160, 255), 2),
    "path": ((170, 150, 116), (164, 144, 110, 255), 1),
    "steps": ((190, 186, 178), (184, 180, 172, 255), 4),
}
WALL = (214, 206, 190, 255)
WALL_CONTEXT = (196, 192, 186, 255)
ROOF_FLAT = (128, 126, 122, 255)
ROOF_PITCHED = (150, 84, 62, 255)


def _clean_dir(d):
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True, exist_ok=True)


def landcover_texture(scene, hf, max_px=2048):
    x0, z0, x1, z1 = hf.extent
    W, H = x1 - x0, z1 - z0
    s = max_px / max(W, H)
    w, h = int(round(W * s)), int(round(H * s))
    img = Image.new("RGB", (w, h), LANDCOVER_COLORS["default"])
    dr = ImageDraw.Draw(img)

    def px(pts):
        return [((x - x0) * s, (z - z0) * s) for x, z in pts]

    order = ["built", "grass", "beach", "forest", "scrub", "pitch", "paved", "water"]
    for cls in order:
        for a in scene["areas"]:
            if a["class"] != cls:
                continue
            dr.polygon(px(a["exterior"]), fill=LANDCOVER_COLORS[cls])
            for hole in a["holes"]:
                dr.polygon(px(hole), fill=LANDCOVER_COLORS["default"])
    # sea from DEM mask (nearest-neighbour upsample)
    sea = Image.fromarray((hf.sea_mask * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR)
    sea_arr = np.array(sea) > 127
    arr = np.array(img)
    arr[sea_arr] = LANDCOVER_COLORS["sea"]
    img = Image.fromarray(arr)
    dr = ImageDraw.Draw(img)
    for p in sorted(scene["paths"], key=lambda p: PATH_STYLE[p["type"]][2]):
        if p["tunnel"]:
            continue
        pts = px([(q[0], q[2]) for q in p["points"]])
        dr.line(pts, fill=PATH_STYLE[p["type"]][0], width=max(1, int(round(p["width"] * s))),
                joint="curve")
    from topo.refine import REPORT_PATH
    if REPORT_PATH.exists() and getattr(hf, "detail", None) is not None:
        from common import read_json
        for w in read_json(REPORT_PATH).get("level_changes", []):
            dr.polygon(px(w["band_xz"]), fill=(150, 146, 138))   # stone-grey steep face
    for b in scene["buildings"]:
        dr.polygon(px(b["footprint"]), fill=(92, 88, 84))
    return img, s


def build_terrain(scene, hf, out_dir):
    tex_dir = CAMPUS_DIR / "textures"
    tex_dir.mkdir(parents=True, exist_ok=True)
    img, s = landcover_texture(scene, hf)
    tex_path = tex_dir / "landcover.png"
    img.save(tex_path, optimize=True)
    xs = hf.x0 + np.arange(hf.nx) * hf.step
    zs = hf.z0 + np.arange(hf.nz) * hf.step
    m = M.grid_mesh(xs, zs, hf.y, uv_extent=hf.extent)
    det = getattr(hf, "detail", None)
    detail_info = None
    if det is not None:
        # replace the 8 m cells covered by the 1 m patch; the patch boundary lies on base grid lines and
        # carries the base heights there, so the seam is watertight (T-junctions on straight edges only)
        px0, pz0, px1, pz1 = det.extent
        cx = (m.vertices[m.faces][:, :, 0]).mean(1)
        cz = (m.vertices[m.faces][:, :, 2]).mean(1)
        keep = ~((cx > px0) & (cx < px1) & (cz > pz0) & (cz < pz1))
        uv_all = m._uv
        m = trimesh.Trimesh(m.vertices, m.faces[keep], process=False)
        dxs = det.x0 + np.arange(det.nx) * det.step
        dzs = det.z0 + np.arange(det.nz) * det.step
        pm = M.grid_mesh(dxs, dzs, det.y, uv_extent=hf.extent)
        nb = len(m.vertices)
        m = trimesh.Trimesh(np.vstack([m.vertices, pm.vertices]), np.vstack([m.faces, pm.faces + nb]), process=False)
        m._uv = np.vstack([uv_all, pm._uv])
        detail_info = {"extent_xz": [round(v, 2) for v in det.extent], "step_m": det.step, "vertices": int(len(pm.vertices))}
    uv = m._uv
    mat = trimesh.visual.material.PBRMaterial(name="landcover", baseColorTexture=img,
                                              roughnessFactor=1.0, metallicFactor=0.0)
    m.visual = trimesh.visual.TextureVisuals(uv=uv, material=mat)
    m.fix_normals() if False else None
    sc = trimesh.Scene()
    sc.add_geometry(m, node_name="terrain", geom_name="terrain")
    # Sea surface at 0 m EGM2008, only over DEM sea cells (dilated by one cell so the
    # shoreline is covered). Kept in the persistent terrain GLB so it never streams out.
    from scipy.ndimage import binary_dilation
    sea_y = -float(scene["frame"]["elevation"])
    mask = binary_dilation(hf.sea_mask, iterations=2)
    cells = mask[:-1, :-1] | mask[1:, :-1] | mask[:-1, 1:] | mask[1:, 1:]
    rr, cc = np.nonzero(cells)
    water_cells = int(len(rr))
    if water_cells:
        x0c = hf.x0 + cc * hf.step
        z0c = hf.z0 + rr * hf.step
        v = np.stack([np.column_stack([x0c, np.full_like(x0c, sea_y), z0c]),
                      np.column_stack([x0c + hf.step, np.full_like(x0c, sea_y), z0c]),
                      np.column_stack([x0c, np.full_like(x0c, sea_y), z0c + hf.step]),
                      np.column_stack([x0c + hf.step, np.full_like(x0c, sea_y), z0c + hf.step])], axis=1)
        verts = v.reshape(-1, 3)
        base = np.arange(water_cells) * 4
        faces = np.concatenate([np.column_stack([base, base + 2, base + 1]),
                                np.column_stack([base + 1, base + 2, base + 3])])
        water = trimesh.Trimesh(verts, faces, process=False)
        water.merge_vertices()
        M.with_material(water, M.pbr("sea", (46, 86, 120, 255), roughness=0.15))
        sc.add_geometry(water, node_name="sea", geom_name="sea")
    sc.export(out_dir / "terrain.glb")
    return {"terrain": "models/terrain/terrain.glb", "texture": "textures/landcover.png",
            "texture_px_per_m": round(s, 3), "vertices": int(len(m.vertices)),
            "sea_y": round(sea_y, 3), "sea_cells": water_cells, "detail_patch": detail_info}


def build_stairs(scene, out_dir):
    """Stair geometry for highway=steps, one GLB per staircase (local coords around the
    stair's midpoint) so the engine can stream it and use it for collision. Plain path
    ribbons are drawn by the engine from campus.json paths."""
    out = {}
    for p in scene["paths"]:
        if p["type"] != "steps" or p["tunnel"]:
            continue
        pts = np.array(p["points"], float)
        pts[:, 1] -= scene_height_offset(scene)
        c = pts.mean(axis=0)
        mesh, info = M.stairs(pts - [c[0], 0, c[2]], p["width"], p.get("stepCount"))
        if mesh is None:
            continue
        M.with_material(mesh, M.pbr("stairs_stone", PATH_STYLE["steps"][1]))
        fn = f"models/stairs/{p['id']}.glb"
        trimesh.Scene(mesh).export(CAMPUS_DIR / fn)
        out[p["id"]] = {"url": fn, "position": [round(float(c[0]), 3), 0.0, round(float(c[2]), 3)],
                        **info}
    return out


def scene_height_offset(scene) -> float:
    return float(scene.get("paths_height_offset_m", 0.06))


def build_building(b, cfg):
    bc = cfg["buildings"]
    cx, cz = b["centroid"]
    ext = [(x - cx, z - cz) for x, z in b["footprint"]]
    holes = [[(x - cx, z - cz) for x, z in h] for h in b["holes"]]
    H = float(b["height"])
    found = bc["foundation_depth_m"] + float(b.get("groundRangeM", 0)) * 0.0
    shape = b.get("roofShape", "flat")
    roof_info = {"shape": "flat", "status": b.get("roofShapeStatus", "estimated")}
    parts = []
    eave = H
    roof_mesh = None
    if shape not in ("flat", None) and not holes and \
            M.rectangularity(ext) >= bc["rectangularity_for_pitched_roof"]:
        rh_tag = None
        try:
            rh_tag = float(str(b.get("tags", {}).get("roof:height", "")).split()[0])
        except (ValueError, IndexError):
            pass
        roof_mesh, rh = M.pitched_roof(ext, 0.0, shape if shape in ("hipped", "pyramidal") else "gabled",
                                       bc["default_roof_pitch_deg"], rh_tag)
        rh = min(rh, H * 0.5)
        eave = max(H - rh, 2.5)
        roof_mesh, rh = M.pitched_roof(ext, eave, shape if shape in ("hipped", "pyramidal") else "gabled",
                                       bc["default_roof_pitch_deg"], rh)
        roof_info = {"shape": shape, "status": b.get("roofShapeStatus"), "ridgeHeight": round(rh, 2),
                     "geometry": "approximated on minimum rotated rectangle"}
    elif shape not in ("flat", None):
        roof_info = {"shape": "flat", "status": "estimated",
                     "note": f"roof:shape={shape} not reproduced (footprint not rectangular enough)"}
    body = M.extrude_footprint(ext, holes, -found, eave)
    wall = WALL if b["insideCampus"] else WALL_CONTEXT
    M.with_material(body, M.pbr("walls", wall))
    parts.append(("walls", body))
    if roof_mesh is None:
        # thin flat roof cap so roofs read differently from walls
        cap = M.extrude_footprint(ext, holes, eave, eave + 0.25)
        M.with_material(cap, M.pbr("roof", ROOF_FLAT))
        parts.append(("roof", cap))
    else:
        M.with_material(roof_mesh, M.pbr("roof", ROOF_PITCHED, double_sided=True))
        parts.append(("roof", roof_mesh))
    sc = trimesh.Scene()
    for name, m in parts:
        sc.add_geometry(m, node_name=f"{b['id']}_{name}", geom_name=f"{b['id']}_{name}")
    return sc, roof_info


def generate(cfg: dict) -> dict:
    scene, hf = load_scene()
    models = CAMPUS_DIR / "models"
    for sub in ("terrain", "stairs", "buildings"):
        _clean_dir(models / sub)
    report = {"terrain": build_terrain(scene, hf, models / "terrain")}
    log.info("Terrain: %s", report["terrain"])
    shutil.rmtree(models / "paths", ignore_errors=True)  # removed output of older versions
    report["stairs"] = build_stairs(scene, models / "stairs")
    log.info("Stairs: %d staircase GLBs", len(report["stairs"]))
    bl = {}
    if cfg["output"]["building_mode"] == "assets":
        for b in scene["buildings"]:
            sc, roof = build_building(b, cfg)
            fn = f"models/buildings/{b['id']}.glb"
            sc.export(CAMPUS_DIR / fn)
            bl[b["id"]] = {"url": fn, "roof": roof}
    report["buildings"] = bl
    write_json(PROCESSED_DIR / "generation_report.json", report)
    log.info("Wrote %d building GLBs", len(bl))
    return report
