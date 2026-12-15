"""Browser-ready CC0 environment library (Step 16A) from the Poly Haven sources in library/src/.
Per asset: LOD0 + LOD1 GLB (JPEG textures, PNG only where alpha is needed), metres, Y up, origin at ground contact,
licence + provenance in node extras and in library/library.json.
Foliage (alpha cards) is reduced by keeping whole cards (connected components) and enlarging the kept ones so the
crown keeps its silhouette density; solid parts are reduced by quadric decimation. Trees whose needles are modelled
as millions of solid triangles (pine_tree_01, fir_tree_01) cannot be made browser-weight this way and are excluded:
the app's existing ez-tree umbrella pine / conifer stay in use for those species.
Also builds two procedural species from CC0 foliage textures: a Mediterranean cypress and a clipped box hedge."""
import io
import json
import sys

import numpy as np
import trimesh
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from common_ng import NG
from glb_writer import GLB

SRC = NG / "library/src"
OUT = NG / "work/library"
CAT = {   # id -> (category, foliage tri budget LOD0, solid tri budget LOD0, description)
    "island_tree_02": ("tree_broadleaf", 140000, 60000, "mature broadleaf tree"),
    "tree_small_02": ("tree_broadleaf_small", 110000, 40000, "small broadleaf tree"),
    "shrub_01": ("shrub", 40000, 0, "dense shrub"), "shrub_02": ("shrub", 27254, 0, "shrub"),
    "shrub_03": ("shrub", 8287, 0, "low shrub"), "shrub_04": ("shrub", 27327, 0, "shrub"),
    "grass_medium_01": ("grass", 24730, 0, "grass clump"), "grass_medium_02": ("grass", 7842, 0, "grass clump"),
    "painted_wooden_bench": ("bench", 0, 99999, "painted wooden bench"), "modular_street_seating": ("bench", 0, 25156, "street seating"),
    "outdoor_table_chair_set_01": ("cafe", 0, 99999, "café table and chairs"), "gallinera_chair": ("cafe", 0, 99999, "café chair"),
    "gallinera_table": ("cafe", 0, 99999, "café table"), "bar_chair_round_01": ("cafe", 0, 99999, "bar chair"),
    "round_wooden_table_01": ("cafe", 0, 99999, "round wooden table"), "metal_trash_can": ("street", 0, 99999, "metal bin"),
    "street_lamp_01": ("street", 0, 99999, "street lamp"), "street_lamp_02": ("street", 0, 99999, "street lamp"),
    "planter_box_01": ("planter", 0, 99999, "planter box"), "potted_plant_02": ("planter", 40000, 99999, "potted plant"),
    "rock_moss_set_01": ("rock", 0, 40000, "mossy rocks"),
    # mature variants: same CC0 trees uniformly scaled to the 8-10 m crowns seen around Güney Meydan
    "island_tree_02_mature": ("tree_broadleaf", 140000, 60000, "mature broadleaf tree, 9 m (island_tree_02 x2.6)"),
    "tree_small_02_mature": ("tree_broadleaf", 110000, 40000, "mature broadleaf tree, 9 m (tree_small_02 x2.0)"),
}
VARIANT = {"island_tree_02_mature": ("island_tree_02", 2.6), "tree_small_02_mature": ("tree_small_02", 2.0)}


def enc_img(im, alpha):
    b = io.BytesIO()
    if alpha and im.mode in ("RGBA", "LA") and np.asarray(im.getchannel("A")).min() < 250:
        im.convert("RGBA").save(b, "PNG", optimize=True); return b.getvalue(), "image/png"
    im.convert("RGB").save(b, "JPEG", quality=88, optimize=True); return b.getvalue(), "image/jpeg"


def shrink(im, size):
    if im is None or size is None or max(im.size) <= size:
        return im
    return im.resize((size, size), Image.LANCZOS)


def cards(F, keep, rng):
    n = F.max() + 1
    A = coo_matrix((np.ones(F.size), (np.repeat(np.arange(len(F)), 3), F.ravel())), shape=(len(F), n)).tocsr()
    adj = A @ A.T                                     # faces sharing a vertex
    _, lab = connected_components(adj, directed=False)
    ids = np.unique(lab); pick = rng.random(len(ids)) < keep
    if not pick.any():
        pick[rng.integers(len(ids), size=max(1, int(len(ids) * keep) + 1))] = True
    return pick[lab], lab


def reduce(geom, budget, foliage, rng):
    V, F = geom.vertices.copy(), geom.faces.copy()
    uv = geom.visual.uv if hasattr(geom.visual, "uv") and geom.visual.uv is not None else None
    if budget <= 0 or len(F) <= budget:
        return V, F, uv
    if foliage:
        keep = budget / len(F)
        m, lab = cards(F, keep, rng)
        s = min(1.0 / np.sqrt(keep), 2.2)                    # enlarge kept cards about their centroid
        Fk = F[m]; used = np.unique(Fk)
        cl = lab[m]
        cen = np.zeros((lab.max() + 1, 3)); cnt = np.bincount(cl, minlength=lab.max() + 1)
        for k in range(3):
            np.add.at(cen[:, k], cl, V[Fk].mean(1)[:, k])
        cen /= np.maximum(cnt, 1)[:, None]
        vc = np.zeros(len(V), int); vc[Fk.ravel()] = np.repeat(cl, 3)
        V2 = V.copy(); V2[used] = cen[vc[used]] + (V[used] - cen[vc[used]]) * s
        remap = np.full(len(V), -1); remap[used] = np.arange(len(used))
        return V2[used], remap[Fk], None if uv is None else uv[used]
    import fast_simplification
    if uv is None:
        V2, F2 = fast_simplification.simplify(V.astype(np.float32), F.astype(np.int32), 1 - budget / len(F))
        return V2, F2, None
    # keep UVs: simplify then re-sample UVs from the closest source vertex
    V2, F2 = fast_simplification.simplify(V.astype(np.float32), F.astype(np.int32), 1 - budget / len(F))
    from scipy.spatial import cKDTree
    _, idx = cKDTree(V).query(V2)
    return V2, F2, uv[idx]


def material(G, mt, key, tex_size, cache):
    alpha = getattr(mt, "alphaMode", None) or "OPAQUE"
    def tx(attr, color_alpha=False):
        im = getattr(mt, attr, None)
        if im is None:
            return None
        im = shrink(im, tex_size)
        k = f"{key}_{attr}_{im.size[0]}"
        return G.texture(k, *enc_img(im, color_alpha and alpha != "OPAQUE"))
    bc = getattr(mt, "baseColorFactor", None)
    col = np.ones(4) if bc is None else np.asarray(bc, float) / (255.0 if np.max(bc) > 1 else 1.0)
    return G.material(getattr(mt, "name", key) or key, base=tx("baseColorTexture", True), color=col, mr=tx("metallicRoughnessTexture"),
                      normal=tx("normalTexture"), occlusion=tx("occlusionTexture"),
                      metallic=float(getattr(mt, "metallicFactor", 0) or 0) if getattr(mt, "metallicRoughnessTexture", None) is None else 1.0,
                      roughness=float(getattr(mt, "roughnessFactor", 1) if getattr(mt, "roughnessFactor", None) is not None else 1.0),
                      alpha=None if alpha == "OPAQUE" else ("MASK" if alpha in ("MASK", "BLEND") else None),
                      cutoff=float(getattr(mt, "alphaCutoff", None) or 0.5), double=bool(getattr(mt, "doubleSided", False)) or alpha != "OPAQUE")


def build(aid):
    cat, fol_b, sol_b, desc = CAT[aid]
    src_id, scale = VARIANT.get(aid, (aid, 1.0))
    d = SRC / src_id; prov = json.load(open(d / "provenance.json"))
    sc = trimesh.load(next(d.glob("*.gltf")), force="scene")
    # first LOD variant only (Poly Haven ships _a/_b/_c variants of some trees as separate nodes: keep variant a)
    items = []
    for node in sc.graph.nodes_geometry:
        T, gname = sc.graph[node]
        if any(s in node for s in ("_b_", "_c_", "_LOD1", "_LOD2")):
            continue
        g = sc.geometry[gname].copy(); g.apply_transform(T); items.append((node, g))
    allV = np.vstack([g.vertices for _, g in items]); ymin = allV[:, 1].min()
    cx, cz = np.median(allV[:, 0]), np.median(allV[:, 2])
    res = {"id": aid, "category": cat, "description": desc, "license": prov["license"], "license_url": prov["license_url"],
           "authors": prov["authors"], "source_page": prov["source_page"], "files_sha256": {f["url"].split("/")[-1]: f["sha256"] for f in prov["files"]},
           "lods": {}, "height_m": round(float(allV[:, 1].max() - ymin) * scale, 2), "scale_from_source": scale}
    rng = np.random.default_rng(7)
    for lod, (fmul, smul, tsize) in enumerate([(1.0, 1.0, 1024), (0.3, 0.35, 512)]):
        G = GLB(); root = G.group(aid, extras={"license": prov["license"], "source": prov["source_page"], "authors": prov["authors"], "lod": lod})
        nf = sum(len(g.faces) for _, g in items); cache = {}; tris = 0
        for node, g in items:
            mt = g.visual.material
            fol = (getattr(mt, "alphaMode", "OPAQUE") or "OPAQUE") != "OPAQUE" or "leaf" in (mt.name or "") or "twig" in (mt.name or "")
            b = (fol_b if fol else sol_b) * (fmul if fol else smul)
            share = len(g.faces) / max(1, sum(len(x.faces) for _, x in items if (((getattr(x.visual.material, "alphaMode", "OPAQUE") or "OPAQUE") != "OPAQUE") == fol)))
            budget = int(b * share) if b else 0
            if not fol and sol_b >= 99999 and lod == 0:
                budget = 0
            V, F, uv = reduce(g, budget if budget else (len(g.faces) if lod == 0 else int(len(g.faces) * smul)), fol, rng)
            V = (V - [cx, ymin, cz]) * scale
            mat = material(G, mt, f"{aid}_{mt.name}", tsize, cache)
            n = trimesh.Trimesh(V, F, process=False).vertex_normals
            G.mesh(node, [{"pos": V, "nrm": n, "uv": None if uv is None else np.column_stack([uv[:, 0], 1 - uv[:, 1]]), "idx": F, "material": mat}], parent=root)
            tris += len(F)
        fn = OUT / cat / f"{aid}_lod{lod}.glb"; fn.parent.mkdir(parents=True, exist_ok=True)
        sz = G.save(fn, scene_extras={"license": prov["license"], "source": prov["source_page"]})
        res["lods"][f"lod{lod}"] = {"file": f"{cat}/{fn.name}", "bytes": sz, "triangles": tris, "texture_px": tsize}
        print(aid, lod, tris, round(sz / 1e6, 2), "MB")
    return res


def foliage_parts(aid, keep, seed):
    """Foliage + material of a CC0 shrub, reduced to `keep` of its cards, centred, unit radius, base at 0."""
    sc = trimesh.load(next((SRC / aid).glob("*.gltf")), force="scene")
    g = trimesh.util.concatenate([sc.geometry[n].copy().apply_transform(sc.graph[k][0]) for k in sc.graph.nodes_geometry for n in [sc.graph[k][1]]])
    V, F, uv = reduce(g, int(len(g.faces) * keep), True, np.random.default_rng(seed))
    c = V.mean(0); V = V - [c[0], V[:, 1].min(), c[2]]
    r = np.percentile(np.linalg.norm(V[:, [0, 2]], axis=1), 95); h = V[:, 1].max()
    return V, F, uv, r, h, sc.geometry[list(sc.geometry)[0]].visual.material


def _cards(centres, normals, sizes, rng):
    """Alpha cards: one quad per centre, facing ~normal with a random spin; vertex normals = the given normal."""
    V, F, UV, N = [], [], [], []
    for i, (c, n, sz) in enumerate(zip(centres, normals, sizes)):
        n = n / np.linalg.norm(n)
        t = np.cross(n, [0, 1, 0]) if abs(n[1]) < 0.95 else np.cross(n, [1, 0, 0]); t /= np.linalg.norm(t); bt = np.cross(n, t)
        a = rng.uniform(0, 2 * np.pi); u = np.cos(a) * t + np.sin(a) * bt; v = np.cross(n, u)
        h = sz / 2
        V += [c - u * h - v * h, c + u * h - v * h, c + u * h + v * h, c - u * h + v * h]
        UV += [[0, 1], [1, 1], [1, 0], [0, 0]]; N += [n] * 4
        F += [[4 * i, 4 * i + 1, 4 * i + 2], [4 * i, 4 * i + 2, 4 * i + 3]]
    return np.array(V), np.array(F), np.array(UV, float), np.array(N)


def procedural(kind):
    """Card-based plants (standard real-time technique) with foliage cards rendered from CC0 geometry (foliage_cards.py).
    cypress: Mediterranean cypress (Cupressus sempervirens), 12 m spindle, crown radius <= 1.0 m.
    hedge: clipped hedge module 4.0 x 0.9 x 1.1 m."""
    rng = np.random.default_rng(11)
    cards_dir = OUT / "_cards"; cmeta = json.load(open(cards_dir / "cards.json"))
    card = Image.open(cards_dir / ("conifer_card.png" if kind == "cypress" else "leafy_card.png"))
    out = {}
    for lod, (n, tsize) in enumerate([(1500, 512, ), (520, 256)] if kind == "cypress" else [(1100, 512), (320, 256)]):
        if kind == "cypress":
            H, R = 12.0, 1.0
            y = 0.7 + (H - 0.9) * rng.random(n) ** 0.9
            t = y / H
            rad = np.where(t < 0.3, R * (0.55 + 0.45 * t / 0.3), R * ((1 - t) / 0.7) ** 0.75) + 0.08
            ang = rng.uniform(0, 2 * np.pi, n); rr = rad * np.sqrt(rng.uniform(0.35, 1.0, n))
            C = np.column_stack([np.cos(ang) * rr, y, np.sin(ang) * rr])
            Nn = np.column_stack([np.cos(ang), rng.normal(0.15, 0.25, n), np.sin(ang)])
            S = rng.uniform(0.9, 1.3, n) * np.clip(rad / R, 0.45, 1.0) * (1.0 if lod == 0 else 1.45)
        else:
            L, W, Hh = 4.0, 0.9, 1.1
            face = rng.choice(4, n, p=[0.36, 0.36, 0.22, 0.06])           # +z, -z sides, top, ends
            C = np.column_stack([rng.uniform(-L / 2 + 0.15, L / 2 - 0.15, n), rng.uniform(0.1, Hh - 0.1, n), rng.uniform(-W / 2 + 0.1, W / 2 - 0.1, n)])
            Nn = np.zeros((n, 3))
            for k, (ax, sgn, val) in enumerate([(2, 1, W / 2), (2, -1, -W / 2), (1, 1, Hh), (0, 1, L / 2)]):
                m = face == k
                C[m, ax] = val - sgn * rng.uniform(0.0, 0.18, m.sum()); Nn[m, ax] = sgn
            m = face == 3; ends = rng.random(m.sum()) < 0.5; C[np.where(m)[0][ends], 0] *= -1; Nn[np.where(m)[0][ends], 0] = -1
            Nn += rng.normal(0, 0.3, (n, 3))
            S = rng.uniform(0.32, 0.5, n) * (1.0 if lod == 0 else 1.75)
        V, F, UV, N = _cards(C, Nn, S, rng)
        G = GLB(); root = G.group(f"{kind}_procedural", extras={"license": "CC0-1.0", "method": "alpha cards, foliage rendered from CC0 geometry", "lod": lod})
        im = card.resize((tsize, tsize), Image.LANCZOS)
        bt = G.texture(f"{kind}_card_{tsize}", *enc_img(im, True))
        mat = G.material(f"{kind}_foliage", base=bt, roughness=0.9, alpha="MASK", cutoff=0.45, double=True)
        G.mesh(f"{kind}_foliage", [{"pos": V, "nrm": N / np.linalg.norm(N, axis=1, keepdims=True), "uv": UV, "idx": F, "material": mat}], parent=root)
        tris = len(F)
        if kind == "cypress":
            trunk = trimesh.creation.cylinder(radius=0.12, height=2.4, sections=10)
            trunk.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0])); trunk.apply_translation([0, 1.2, 0])
            bark = Image.open(SRC / "fir_tree_01/textures/fir_tree_01_bark_diff_1k.jpg").resize((256, 256))
            bm = G.material("cypress_bark", base=G.texture("cypress_bark", *enc_img(bark, False)), roughness=0.95)
            ang = np.arctan2(trunk.vertices[:, 2], trunk.vertices[:, 0])
            G.mesh("cypress_trunk", [{"pos": trunk.vertices, "nrm": trunk.vertex_normals, "uv": np.column_stack([ang / np.pi, trunk.vertices[:, 1] / 1.5]), "idx": trunk.faces, "material": bm}], parent=root)
            tris += len(trunk.faces)
        cat = "tree_cypress" if kind == "cypress" else "hedge"
        fn = OUT / cat / f"{kind}_procedural_lod{lod}.glb"; fn.parent.mkdir(parents=True, exist_ok=True)
        sz = G.save(fn)
        out[f"lod{lod}"] = {"file": f"{cat}/{fn.name}", "bytes": sz, "triangles": tris, "texture_px": tsize}
        print(kind, lod, tris, round(sz / 1e6, 2), "MB")
    src = "fir_tree_01" if kind == "cypress" else "tree_small_02"
    prov = json.load(open(SRC / src / "provenance.json"))
    return {"id": f"{kind}_procedural", "category": "tree_cypress" if kind == "cypress" else "hedge",
            "description": "Mediterranean cypress, 12 m, card-based (procedural)" if kind == "cypress" else "clipped hedge module 4.0 x 0.9 x 1.1 m, card-based (procedural)",
            "license": "CC0-1.0", "license_url": prov["license_url"], "authors": prov["authors"], "source_page": prov["source_page"],
            "derived_from": [src + " foliage geometry (rendered to an alpha card)"] + (["fir_tree_01 bark texture"] if kind == "cypress" else []),
            "height_m": 12.0 if kind == "cypress" else 1.1, "lods": out}


if __name__ == "__main__":
    if sys.argv[1:2] == ["--procedural"]:
        lib = OUT / "library.json"; data = json.load(open(lib))
        for k in ("cypress", "hedge"):
            data[f"{k}_procedural"] = procedural(k)
        json.dump(data, open(lib, "w"), indent=1); sys.exit()
    ids = sys.argv[1:] or list(CAT)
    lib = OUT / "library.json"
    data = json.load(open(lib)) if lib.exists() else {}
    for a in ids:
        try:
            data[a] = build(a)
        except Exception as e:     # noqa: BLE001
            import traceback; traceback.print_exc(); print("FAILED", a, e)
    json.dump(data, open(lib, "w"), indent=1)
