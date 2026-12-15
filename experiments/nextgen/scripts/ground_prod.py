"""Production ground surfaces for Güney Meydan / Hamlin-Washburn (Step 16A). Replaces the noisy photogrammetric ground.
Geometry: the contract's mapped/estimated paved areas (campus.json `areas`) in the zone, minus building footprints,
cut into a regular 1 m grid (whole cells = 2 clean triangles, boundary cells = exact polygon pieces), draped on the
corrected terrain (terrain_detail) +3 cm. Stairs: the existing OSM stair solids of the zone, unchanged geometry,
box-projected UVs. Materials: CC0 scanned sets from Poly Haven, colour-matched to the photographed grey granite setts /
concrete (see provenance). UVs are world metres / material real size, so textures never stretch."""
import io
import json

import numpy as np
import trimesh
from PIL import Image
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from common_ng import NG, CAMPUS
from atlas_refined import compare as Cm
from glb_writer import GLB

ZONE = (20, 0, 260, 180)          # x0, z0, x1, z1 campus local
LIB = NG / "library/src"
MATS = {   # area material -> (texture id, real size m, target linear albedo rgb, note)
    "cobblestone": ("cobblestone_floor_08", 2.0, (0.24, 0.24, 0.235), "grey granite setts (photographed: Güney Meydan plaza, frames 410-447 s)"),
    "concrete": ("concrete_pavement", 1.8, (0.33, 0.32, 0.30), "concrete slab footways (photographed beside Hamlin/Washburn)"),
    "court": ("concrete_floor_02", 2.0, (0.30, 0.30, 0.29), "sports court concrete surface (estimated)"),
    "stairs": ("granite_tile_04", 2.0, (0.32, 0.31, 0.29), "grey stone stair treads (photographed at the Hamlin terrace stairs)"),
}


def enc(arr, q=90):
    b = io.BytesIO(); Image.fromarray(arr).save(b, "JPEG", quality=q, optimize=True); return b.getvalue(), "image/jpeg"


def tex_set(tid, target, size):
    d = LIB / f"tex_{tid}"
    base = np.asarray(Image.open(d / "Diffuse.jpg").convert("RGB").resize((size, size), Image.LANCZOS), np.float32) / 255
    lin = base ** 2.2; mean = lin.reshape(-1, 3).mean(0)
    l = lin @ np.array([0.2126, 0.7152, 0.0722]); lm = l.mean()
    # neutralise the scan's hue toward the photographed colour, keep its luminance structure
    lin = (l / lm)[..., None] * np.array(target)[None, None] * 0.75 + lin / mean * np.array(target) * 0.25
    base = (np.clip(lin, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)
    nrm = np.asarray(Image.open(d / "nor_gl.jpg").convert("RGB").resize((size, size), Image.LANCZOS))
    arm = np.asarray(Image.open(d / "arm.jpg").convert("RGB").resize((size, size), Image.LANCZOS))
    return base, nrm, arm


def grid_mesh(poly, cell=1.0):
    x0, z0, x1, z1 = poly.bounds
    V, F = [], []
    for gx in np.arange(np.floor(x0), x1, cell):
        for gz in np.arange(np.floor(z0), z1, cell):
            c = box(gx, gz, gx + cell, gz + cell)
            if not poly.intersects(c):
                continue
            piece = poly.intersection(c)
            geoms = getattr(piece, "geoms", [piece])
            for g in geoms:
                if g.geom_type != "Polygon" or g.area < 1e-4:
                    continue
                v, f = trimesh.creation.triangulate_polygon(g, engine="earcut")
                F.append(f + sum(len(x) for x in V)); V.append(v)
    V = np.vstack(V); F = np.vstack(F)
    # merge duplicate vertices (shared cell corners) -> watertight-in-plane surface
    key = np.round(V * 1000).astype(np.int64)
    u, inv = np.unique(key, axis=0, return_inverse=True)
    Vu = np.zeros((len(u), 2)); Vu[inv.ravel()] = V
    F = inv.ravel()[F]
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    return Vu, F


def run():
    camp = json.loads((CAMPUS / "campus.json").read_text(encoding="utf-8"))
    zone = box(*ZONE)
    fps = unary_union([Polygon(b["footprint"]) for b in camp["buildings"] if Polygon(b["footprint"]).intersects(zone)])
    groups = {}
    for a in camp["areas"]:
        p = Polygon(a["polygon"], a.get("holes") or [])
        if not p.is_valid:
            p = p.buffer(0)
        if not p.intersects(zone):
            continue
        m = a.get("material") or ("court" if a["kind"] == "court" else "concrete")
        m = "court" if a["kind"] == "court" else m
        groups.setdefault(m, []).append((a["id"], p))
    from shapely.geometry import LineString
    for pth in camp["paths"]:
        if pth["type"] not in ("footway", "path", "service", "pedestrian"):
            continue
        ls = LineString([(q[0], q[2]) for q in pth["points"]])
        if ls.intersects(zone):
            groups.setdefault("concrete", []).append((pth["id"], ls.buffer(pth["width"] / 2, cap_style=2, join_style=2)))
    # Hamlin-Washburn passage and café terrace: paved in every frame of the footage but not mapped in OSM.
    # Estimated extent: between the two buildings (convex hull) and within 8 m of their walls.
    hw = unary_union([Polygon(b["footprint"]) for b in camp["buildings"] if b.get("registryId") in ("BSC-018", "BSC-021")])
    passage = hw.convex_hull.intersection(hw.buffer(8.0)).difference(hw)
    groups.setdefault("concrete", []).append(("estimated-hamlin-washburn-passage", passage))
    out = NG / "work/prod/ground"; out.mkdir(parents=True, exist_ok=True)
    meta = {"zone_xz": ZONE, "frame": "campus local metres (absolute; node translation 0)", "surfaces": {}, "stairs": [], "lods": {}}
    for lod, (cell, tsize) in enumerate([(1.0, 1024), (2.5, 512)]):
        G = GLB(); root = G.group("guney-ground", extras={"lod": lod})
        taken = None
        order = ["court", "cobblestone", "concrete"]            # plaza over footways where they overlap
        for m in sorted(groups, key=lambda k: order.index(k) if k in order else 9):
            tid, size, tgt, note = MATS.get(m, MATS["concrete"])
            poly = unary_union([p for _, p in groups[m]]).intersection(zone).difference(fps.buffer(0.05))
            if taken is not None:
                poly = poly.difference(taken)
            taken = poly if taken is None else taken.union(poly)
            if poly.is_empty:
                continue
            V2, F = grid_mesh(poly, cell)
            y = Cm.terrain_y(V2[:, 0], V2[:, 1]) + 0.03
            P = np.column_stack([V2[:, 0], y, V2[:, 1]])
            Fw = F[:, ::-1]                                        # upward winding (x right, z south)
            nrm = trimesh.Trimesh(P, Fw, process=False).vertex_normals
            if nrm[:, 1].mean() < 0:
                Fw = F; nrm = -nrm
            b_, n_, a_ = tex_set(tid, tgt, tsize)
            mat = G.material(f"ground_{m}", base=G.texture(f"{tid}_base_{tsize}", *enc(b_)),
                             normal=G.texture(f"{tid}_normal_{tsize}", *enc(n_, 94)),
                             mr=G.texture(f"{tid}_arm_{tsize}", *enc(a_)), occlusion=G.texture(f"{tid}_arm_{tsize}", *enc(a_)),
                             roughness=1.0, metallic=1.0, extras={"surface": m, "texture": tid, "note": note})
            G.mesh(f"ground_{m}", [{"pos": P, "nrm": nrm, "uv": V2 / size, "idx": Fw, "material": mat}], parent=root,
                   extras={"areas": [i for i, _ in groups[m]]})
            if lod == 0:
                meta["surfaces"][m] = {"area_m2": round(poly.area, 1), "triangles": int(len(Fw)), "texture": tid, "texture_real_size_m": size,
                                       "areas": [i for i, _ in groups[m]], "note": note}
        # stairs in the zone (geometry unchanged), box-projected UVs
        tid, size, tgt, note = MATS["stairs"]
        b_, n_, a_ = tex_set(tid, tgt, tsize)
        smat = G.material("ground_stairs_stone", base=G.texture(f"{tid}_base_{tsize}", *enc(b_)), normal=G.texture(f"{tid}_normal_{tsize}", *enc(n_, 94)),
                          mr=G.texture(f"{tid}_arm_{tsize}", *enc(a_)), occlusion=G.texture(f"{tid}_arm_{tsize}", *enc(a_)),
                          roughness=1.0, metallic=1.0, extras={"surface": "stairs", "texture": tid, "note": note})
        for a in camp["assets"]:
            if not a["id"].startswith("stairs-"):
                continue
            x, _, z = a["position"]
            if not (ZONE[0] < x < ZONE[2] and ZONE[1] < z < ZONE[3]):
                continue
            s = trimesh.load(CAMPUS / a["url"], force="mesh")
            mesh = s.copy(); mesh.apply_translation(a["position"])
            # flat-shaded faces split per vertex for clean box projection
            tri = mesh.triangles.reshape(-1, 3); fn = np.repeat(mesh.face_normals, 3, 0)
            ax = np.argmax(np.abs(fn), 1)
            uv = np.where(ax[:, None] == 0, tri[:, [2, 1]], np.where(ax[:, None] == 1, tri[:, [0, 2]], tri[:, [0, 1]])) / size
            G.mesh(a["id"], [{"pos": tri, "nrm": fn, "uv": uv, "idx": np.arange(len(tri)).reshape(-1, 3), "material": smat}], parent=root,
                   extras={"replaces_asset": a["id"]})
            if lod == 0:
                meta["stairs"].append(a["id"])
        fn_ = out / f"guney_ground_lod{lod}.glb"
        sz = G.save(fn_, scene_extras={"assetId": "guney-ground", "lod": lod})
        meta["lods"][f"lod{lod}"] = {"file": fn_.name, "bytes": sz, "cell_m": cell, "texture_px": tsize}
        print(fn_.name, round(sz / 1e6, 1), "MB")
    json.dump(meta, open(out / "meta.json", "w"), indent=1)
    print(json.dumps(meta["surfaces"], indent=0)[:800])


if __name__ == "__main__":
    run()
