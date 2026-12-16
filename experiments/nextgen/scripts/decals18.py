"""Step 18A ground-level detail: projected decal meshes that sit on the corrected (v18) ground, built from CC0 Poly Haven /
ambientCG textures. Nothing here is collidable; collision is untouched.

  python decals18.py textures   -> work/v18/decals/textures/{decal_atlas_*, strip_*}.png
  python decals18.py layout     -> work/v18/decals/layout.json + query.json (vertex XZ for the support query)
  node support_query.mjs ../work/v18/decals/query.json ../work/v18/decals/query_out.json
  python decals18.py build      -> work/v18/decals/guney_decals_lod{0,1}.glb + decals.json

Kinds: soil rings / tree pits at the registered tree positions, needle mats under umbrella pines, leaf litter under
planes and broadleaf trees, wall-foot dirt (all walls) and moss (north-facing walls), grass-paving transitions along
lawn edges, cracks and damp stains on concrete/asphalt paving. Exposed roots: none placed (no evidence)."""
import json
import sys

import cv2
import numpy as np
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
from shapely.ops import unary_union

from common_ng import NG, CAMPUS
from glb_writer import GLB
import ground18 as G18
import foliage18 as F

SRC = NG / "library/src"; OUT = NG / "work/v18/decals"; TEX = OUT / "textures"
ZONE = G18.ZONE
CELL = 512; NC = 4
ATLAS = ["soil_ring_a", "soil_ring_b", "tree_pit", "needle_mat", "litter_a", "litter_b", "crack_a", "crack_b",
         "stain_a", "stain_b", "moss_patch", "lichen", "worn_soil", "forest_floor", "litter_c", "needle_mat_b"]


def ph(name, ch="Diffuse.jpg", size=1024):
    im = cv2.imread(str(SRC / f"tex_{name}" / ch))
    return cv2.resize(im, (size, size), interpolation=cv2.INTER_AREA)


def fbm(n, rng, octaves=5):
    out = np.zeros((n, n), np.float32); amp = 1
    for o in range(octaves):
        k = 2 ** (o + 2); g = rng.random((k, k)).astype(np.float32)
        out += amp * cv2.resize(g, (n, n), interpolation=cv2.INTER_CUBIC); amp *= .5
    return (out - out.min()) / np.ptp(out)


def blob_alpha(n, rng, r0=.42, soft=.12, rough=.35, hole=0.0):
    y, x = np.mgrid[0:n, 0:n] / n - .5; r = np.hypot(x, y)
    nz = fbm(n, rng)
    edge = r0 * (1 - rough / 2 + rough * nz)
    a = np.clip((edge - r) / soft, 0, 1)
    if hole:
        a *= np.clip((r - hole) / .03, 0, 1)
    return a * (0.75 + .25 * fbm(n, rng, 3))


def textures():
    rng = np.random.default_rng(1818); TEX.mkdir(parents=True, exist_ok=True)
    S = CELL * NC
    C = np.zeros((S, S, 3), np.float32); A = np.zeros((S, S), np.float32); N = np.zeros((S, S, 3), np.float32); N[...] = (1, .5, .5); R = np.full((S, S), .9, np.float32)
    def place(i, col, a, nrm=None, rough=None):
        y, x = divmod(i, NC); ys, xs = slice(y * CELL, (y + 1) * CELL), slice(x * CELL, (x + 1) * CELL)
        C[ys, xs] = cv2.resize(col, (CELL, CELL)).astype(np.float32) / 255
        A[ys, xs] = cv2.resize(a.astype(np.float32), (CELL, CELL))
        if nrm is not None:
            N[ys, xs] = cv2.resize(nrm, (CELL, CELL)).astype(np.float32) / 255
        if rough is not None:
            R[ys, xs] = cv2.resize(rough, (CELL, CELL)).astype(np.float32) / 255
    crop = lambda im, s=512: im[:s, :s]
    tex = {k: (ph(k), ph(k, "nor_gl.jpg"), ph(k, "arm.jpg")[..., 1]) for k in ("park_dirt", "mud_forest", "dry_decay_leaves", "forest_leaves_02", "cracked_concrete", "forest_floor")}
    n = 1024
    place(0, tex["park_dirt"][0], blob_alpha(n, rng, .40, .14, .4, hole=.05), tex["park_dirt"][1], tex["park_dirt"][2])
    place(1, tex["mud_forest"][0], blob_alpha(n, rng, .42, .16, .45, hole=.05), tex["mud_forest"][1], tex["mud_forest"][2])
    pit = blob_alpha(n, rng, .44, .04, .08, hole=.06)
    place(2, (tex["park_dirt"][0] * .8).astype(np.uint8), pit, tex["park_dirt"][1], tex["park_dirt"][2])
    # needle mats: fallen dry needle bundles composed on transparent, patchy
    needles = F.sprites_acg("PineNeedles001", min_area=800)
    for cell, seed in ((3, 1), (15, 2)):
        cv = F.Canvas(1024); r2 = np.random.default_rng(seed)
        mask = blob_alpha(1024, r2, .45, .2, .5)
        for _ in range(900):
            x, y = r2.uniform(60, 964, 2)
            if mask[int(y), int(x)] < r2.random():
                continue
            cv.put(F.recolor(needles[int(r2.integers(len(needles)))], r2.uniform(24, 34), r2.uniform(.35, .55), r2.uniform(.7, .95), r2), x, y, r2.uniform(90, 170), r2.uniform(0, 360), trans=.2)
        soil = tex["forest_floor"][0].astype(np.float32) / 255
        col = cv.c * cv.a[..., None] + soil * .55 * (1 - cv.a[..., None])
        a = np.clip(cv.a * .8 + mask * .25, 0, .85) * mask ** .3
        hsv = cv2.cvtColor((np.clip(col, 0, 1) * 255).astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.float32); hsv[..., 1] *= .6
        col = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32) / 255
        place(cell, (col * 255).astype(np.uint8), a)
    place(4, tex["dry_decay_leaves"][0], blob_alpha(n, rng, .44, .1, .55), tex["dry_decay_leaves"][1], tex["dry_decay_leaves"][2])
    place(5, tex["forest_leaves_02"][0], blob_alpha(n, rng, .44, .1, .55), tex["forest_leaves_02"][1], tex["forest_leaves_02"][2])
    # cracks from the photographed concrete: dark thin lines -> alpha
    cc = tex["cracked_concrete"][0]; g = cv2.cvtColor(cc, cv2.COLOR_BGR2GRAY).astype(np.float32)
    bg = cv2.GaussianBlur(g, (0, 0), 9); crack = np.clip((bg - g - 10) / 35, 0, 1)
    crack = cv2.morphologyEx(crack, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    for cell, (y0, x0) in ((6, (0, 0)), (7, (512, 512))):
        cr = crack[y0:y0 + 512, x0:x0 + 512] * blob_alpha(512, rng, .46, .12, .4)
        place(cell, (cc[y0:y0 + 512, x0:x0 + 512] * .55).astype(np.uint8), cr, tex["cracked_concrete"][1][y0:y0 + 512, x0:x0 + 512])
    mud = tex["mud_forest"][0]
    for cell in (8, 9):
        a = blob_alpha(n, rng, .4, .25, .6) * .55
        place(cell, (mud * .45).astype(np.uint8), a)
    moss = cv2.resize(cv2.imread(str(SRC / "acg_Moss002/Moss002_2K-JPG_Color.jpg")), (1024, 1024)); mn = cv2.resize(cv2.imread(str(SRC / "acg_Moss002/Moss002_2K-JPG_NormalGL.jpg")), (1024, 1024))
    mr = cv2.resize(cv2.imread(str(SRC / "acg_Moss002/Moss002_2K-JPG_Roughness.jpg"), 0), (1024, 1024))
    place(10, moss, blob_alpha(n, rng, .4, .08, .7) * (fbm(n, rng) > .35), mn, mr)
    lich = cv2.cvtColor(cv2.cvtColor(moss, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR); lich = (lich * [.85, .95, 1.0] * .9 + 25).clip(0, 255).astype(np.uint8)
    place(11, lich, blob_alpha(n, rng, .4, .1, .5) * (fbm(n, rng) > .55) * .7)
    place(12, tex["park_dirt"][0], blob_alpha(n, rng, .44, .22, .65) * .85, tex["park_dirt"][1], tex["park_dirt"][2])
    place(13, tex["forest_floor"][0], blob_alpha(n, rng, .44, .15, .5), tex["forest_floor"][1], tex["forest_floor"][2])
    leaf = F.sprites_acg("LeafSet027")[:3]; cv = F.Canvas(1024); mask = blob_alpha(1024, rng, .45, .2, .5)
    for _ in range(260):
        x, y = rng.uniform(80, 944, 2)
        if mask[int(y), int(x)] < rng.random():
            continue
        sp = F.recolor(leaf[int(rng.integers(3))], rng.uniform(24, 38), .5, rng.uniform(.6, .85), rng)
        cv.put(sp, x, y, rng.uniform(90, 140), rng.uniform(0, 360), trans=.2)
    place(14, (cv.c * 255).astype(np.uint8), cv.a)
    # bleed + write
    from scipy import ndimage
    idx = ndimage.distance_transform_edt(A < .02, return_distances=False, return_indices=True)
    Cb = C[idx[0], idx[1]]
    cv2.imwrite(str(TEX / "decal_atlas_color.png"), (np.dstack([np.clip(Cb, 0, 1), np.clip(A, 0, 1)]) * 255 + .5).astype(np.uint8))
    cv2.imwrite(str(TEX / "decal_atlas_normal.png"), (np.clip(N, 0, 1) * 255 + .5).astype(np.uint8))
    cv2.imwrite(str(TEX / "decal_atlas_orm.png"), np.dstack([np.zeros_like(R), R, np.ones_like(R)]).__mul__(255).astype(np.uint8))
    # ---- tiling strips (u repeats every 2 m; v = 0 at the wall / paving edge, 1 at the far side)
    W, H = 1024, 256
    def strip(col, alpha, nrm, name):
        cv2.imwrite(str(TEX / f"strip_{name}_color.png"), np.dstack([col, (np.clip(alpha, 0, 1) * 255).astype(np.uint8)]))
        cv2.imwrite(str(TEX / f"strip_{name}_normal.png"), nrm)
    def tile_noise(w, h, seed, k=8):
        r = np.random.default_rng(seed); g = r.random((h // 32 + 1, k)).astype(np.float32); g = np.concatenate([g, g[:, :1]], 1)
        return cv2.resize(g, (w + w // k, h), interpolation=cv2.INTER_CUBIC)[:, :w]
    v = (np.arange(H) / H)[:, None]
    dirt = cv2.resize(tex["mud_forest"][0], (W, H)); dn = cv2.resize(tex["mud_forest"][1], (W, H))
    nzn = tile_noise(W, H, 3)
    strip((dirt * .55).astype(np.uint8), np.clip((1 - v) ** 1.3 * (.75 + .45 * nzn), 0, .92), dn, "wall_dirt")
    mossS = cv2.resize(moss, (W, H)); mossN = cv2.resize(mn, (W, H)); nz2 = tile_noise(W, H, 4, 12)
    strip(mossS, np.clip(((1 - v) ** 1.8) * np.clip((nz2 - .35) / .2, 0, 1) * 1.1, 0, .9), mossN, "wall_moss")
    grass = cv2.resize(ph("leafy_grass"), (W, H)); soil = cv2.resize(tex["park_dirt"][0], (W, H)); gn = cv2.resize(ph("leafy_grass", "nor_gl.jpg"), (W, H))
    nz3 = tile_noise(W, H, 5, 16)
    t = np.clip((v - .25 - .25 * nz3) / .2, 0, 1)                       # paving side (v=0) = soil wear, lawn side = grass
    col = (soil * (1 - t[..., None]) + grass * t[..., None]).astype(np.uint8)
    a = np.clip(np.minimum(v / .12 * (.6 + .6 * nz3), (1 - v) / .35), 0, 1)
    strip(col, a, gn, "grass_edge")
    print("textures written")


# ------------------------------------------------------------------ layout
TREE_R = {"tree_broadleaf_plane": 1.5, "tree_umbrella_pine": 1.3, "tree_conifer_cedar": 1.1, "tree_conifer_pine": 1.1, "tree": 1.0}


def geometry():
    camp = json.loads((CAMPUS / "campus.json").read_text(encoding="utf-8"))
    groups, fps = G18.mat_groups()
    zone = box(*ZONE)
    paving = unary_union([p for m in groups for _, p in groups[m]]).intersection(zone).difference(fps)
    hard = unary_union([p for m in groups if m in ("concrete", "asphalt", "court") for _, p in groups[m]]).intersection(zone).difference(fps)
    trees = [v for v in camp["vegetation"] if v["type"].startswith("tree") and ZONE[0] < v["position"][0] < ZONE[2] and ZONE[1] < v["position"][2] < ZONE[3]]
    return camp, groups, fps, zone, paving, hard, trees


def lawn_sampler():
    """the runtime's lawn test (nextgen-vegetation.ts green()): landcover.png sampled through the terrain mesh UVs,
    green = g - r > 8 and g - b > 7. Affine (x, z) -> (u, v) fitted on the terrain mesh's glTF UVs."""
    import trimesh
    sc = trimesh.load(CAMPUS / "models/terrain/terrain.glb"); m = list(sc.geometry.values())[0]
    xf = sc.graph.get(sc.graph.nodes_geometry[0])[0]; P = trimesh.transform_points(m.vertices, xf)
    uv = m.visual.uv.copy(); uv[:, 1] = 1 - uv[:, 1]                     # trimesh flips V; undo -> glTF convention
    A = np.c_[P[:, 0], P[:, 2], np.ones(len(P))]; cu = np.linalg.lstsq(A, uv[:, 0], rcond=None)[0]; cv_ = np.linalg.lstsq(A, uv[:, 1], rcond=None)[0]
    img = cv2.imread(str(CAMPUS / "textures/landcover.png"))[:, :, ::-1].astype(int); h, w, _ = img.shape
    def green(x, z):
        x, z = np.asarray(x, float), np.asarray(z, float); u = cu[0] * x + cu[1] * z + cu[2]; v = cv_[0] * x + cv_[1] * z + cv_[2]
        ok = (u >= 0) & (v >= 0) & (u <= 1) & (v <= 1)
        r_ = np.clip((v * h).astype(int), 0, h - 1); c_ = np.clip((u * w).astype(int), 0, w - 1); p = img[r_, c_]
        return ok & (p[..., 1] - p[..., 0] > 8) & (p[..., 1] - p[..., 2] > 7)
    return green


def prod_outlines():
    """wall-foot outlines of the published production buildings (their own geometry, not OSM footprints):
    union of horizontal sections through the lowest 5 m of each LOD1 model, outer ring(s)."""
    import trimesh
    from shapely.geometry import MultiPolygon
    man = json.load(open(CAMPUS / "production/manifest.json", encoding="utf-8")); out = {}
    for b in man["buildings"]:
        m = trimesh.load(CAMPUS / b["lods"]["lod1"]["url"], force="mesh"); m.apply_translation(b["position"])
        y0 = m.bounds[0][1]; polys = []
        for y in np.arange(y0 + .3, y0 + 5.5, .5):
            sec = m.section(plane_origin=[0, y, 0], plane_normal=[0, 1, 0])
            if sec is None:
                continue
            for e in sec.discrete:
                if len(e) >= 4:
                    pg = Polygon(e[:, [0, 2]])
                    if pg.is_valid and pg.area > 4:
                        polys.append(pg)
        if polys:
            u = unary_union(polys).buffer(.15).buffer(-.15).simplify(.08)
            geoms = list(u.geoms) if isinstance(u, MultiPolygon) else [u]
            out[b["assetId"]] = [g for g in geoms if g.area > 20]
            print(b["assetId"], round(sum(g.area for g in out[b["assetId"]])), "m2", flush=True)
    return out


def disc(cx, cz, r, rings=4, segs=18, rot=0.0):
    V = [(cx, cz)]; UV = [(.5, .5)]
    for i in range(1, rings + 1):
        rr = r * i / rings
        for k in range(segs):
            a = 2 * np.pi * k / segs + rot; V.append((cx + rr * np.cos(a), cz + rr * np.sin(a))); UV.append((.5 + .5 * i / rings * np.cos(a - rot), .5 + .5 * i / rings * np.sin(a - rot)))
    Fc = []
    for k in range(segs):
        Fc.append([0, 1 + (k + 1) % segs, 1 + k])
    for i in range(1, rings):
        b0, b1 = 1 + (i - 1) * segs, 1 + i * segs
        for k in range(segs):
            a, b, c, d = b0 + k, b0 + (k + 1) % segs, b1 + k, b1 + (k + 1) % segs
            Fc += [[a, b, d], [a, d, c]]
    return np.array(V), np.array(UV), np.array(Fc)


def ribbon(line, w0, w1, step=.5):
    """line: shapely LineString; offsets w0 (left, negative = right) .. w1 across; u = length / 2 m."""
    L = line.length; n = max(2, int(np.ceil(L / step)) + 1)
    pts = np.array([line.interpolate(t).coords[0] for t in np.linspace(0, L, n)])
    d = np.gradient(pts, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9; nrm = np.c_[-d[:, 1], d[:, 0]]
    V = np.vstack([pts + nrm * w0, pts + nrm * (w0 + w1) / 2, pts + nrm * w1]); s = np.linspace(0, L, n) / 2.0
    UV = np.vstack([np.c_[s, np.zeros(n)], np.c_[s, np.full(n, .5)], np.c_[s, np.ones(n)]])
    Fc = []
    for i in range(n - 1):
        for r in range(2):
            a, b = r * n + i, (r + 1) * n + i
            Fc += [[a, a + 1, b + 1], [a, b + 1, b]]
    return V, UV, np.array(Fc), nrm


def layout():
    rng = np.random.default_rng(1819)
    camp, groups, fps, zone, paving, hard, trees = geometry()
    items = []
    def cell_uv(name, UV):
        i = ATLAS.index(name); y, x = divmod(i, NC); s = 1 / NC
        return np.c_[(x + UV[:, 0]) * s, (y + UV[:, 1]) * s]
    def add(kind, mat, V, UV, Fc, extra=None):
        items.append({"kind": kind, "material": mat, "V2": np.round(V, 4).tolist(), "UV": np.round(UV, 5).tolist(), "F": np.asarray(Fc).tolist(), **(extra or {})})
    for t in trees:
        x, _, z = t["position"]; typ = t["type"]
        on_paving = paving.contains(Point(x, z))
        r = TREE_R.get(typ, 1.0) * rng.uniform(.85, 1.15)
        if on_paving:
            V, UV, Fc = disc(x, z, .9, 2, 16, rng.uniform(0, 6.28)); add("tree_pit", "atlas", V, cell_uv("tree_pit", UV), Fc, {"tree": t["id"]})
        else:
            V, UV, Fc = disc(x, z, r, 3, 18, rng.uniform(0, 6.28)); add("soil_ring", "atlas", V, cell_uv("soil_ring_a" if rng.random() < .6 else "soil_ring_b", UV), Fc, {"tree": t["id"]})
        if typ in ("tree_umbrella_pine", "tree_conifer_pine"):
            for _ in range(3):
                a, d = rng.uniform(0, 6.28), rng.uniform(0, 2.5)
                V, UV, Fc = disc(x + d * np.cos(a), z + d * np.sin(a), rng.uniform(2.2, 3.4), 4, 20, rng.uniform(0, 6.28))
                add("needle_mat", "atlas", V, cell_uv("needle_mat" if rng.random() < .5 else "needle_mat_b", UV), Fc, {"tree": t["id"]})
        elif typ in ("tree_broadleaf_plane", "tree", "tree_broadleaf_small", "tree_broadleaf_birch"):
            for _ in range(2 if typ != "tree_broadleaf_plane" else 4):
                a, d = rng.uniform(0, 6.28), rng.uniform(.5, 3.5)
                kind = "litter_c" if typ == "tree_broadleaf_plane" and rng.random() < .6 else ("litter_a" if rng.random() < .5 else "litter_b")
                V, UV, Fc = disc(x + d * np.cos(a), z + d * np.sin(a), rng.uniform(1.0, 2.0), 3, 16, rng.uniform(0, 6.28))
                add("leaf_litter", "atlas", V, cell_uv(kind, UV), Fc, {"tree": t["id"]})
    # wall-foot dirt (all) and moss (north-facing: outward normal toward -Z) on buildings in the zone
    prod = prod_outlines(); prod_cover = unary_union([g for v in prod.values() for g in v])
    walls = [(k, g) for k, v in prod.items() for g in v]
    for b in camp["buildings"]:
        p = Polygon(b["footprint"])
        if p.is_valid and p.intersects(zone.buffer(-2)) and not p.intersects(prod_cover.buffer(1.0)):
            walls.append((b["id"], p))
    for bid, p in walls:
        b = {"id": bid}
        ring = p.exterior; cs = np.array(ring.coords)
        ccw = p.exterior.is_ccw
        for a, c in zip(cs[:-1], cs[1:]):
            seg = LineString([a, c])
            if seg.length < .8:
                continue
            d = (c - a) / seg.length; outward = np.array([d[1], -d[0]]) if ccw else np.array([-d[1], d[0]])
            # ribbon's 'left' normal = (-dy, dx); choose offsets so it extends outward from the wall
            left = np.array([-d[1], d[0]]); sgn = 1 if left @ outward > 0 else -1
            V, UV, Fc, _ = ribbon(seg, -.05 * sgn, rng.uniform(.55, .8) * sgn, step=.6)
            mid = seg.interpolate(.5, normalized=True)
            if not paving.buffer(.6).contains(mid) and not zone.contains(mid):
                continue
            add("wall_dirt", "wall_dirt", V, UV, Fc, {"building": b["id"]})
            if outward[1] < -.55 and rng.random() < .8:
                V, UV, Fc, _ = ribbon(seg, -.05 * sgn, rng.uniform(.3, .5) * sgn, step=.6)
                add("wall_moss", "wall_moss", V, UV, Fc, {"building": b["id"]})
    # grass-paving transitions: paving boundary lines that face lawn (not walls)
    covered = unary_union([r["poly"] for r in G18.regions()]); green = lawn_sampler()
    edge = paving.boundary.difference(fps.buffer(.3)).intersection(zone.buffer(-.5))
    lines = list(edge.geoms) if hasattr(edge, "geoms") else [edge]
    for ln in lines:
        if ln.length < 1.0:
            continue
        # skip edges between two paving pieces (no lawn on either side)
        q = ln.interpolate(.5, normalized=True); c = np.array(ln.coords); d = c[-1] - c[0]
        if np.linalg.norm(d) < 1e-6:
            continue
        for seg in [LineString(c[i:i + 2]) for i in range(len(c) - 1)]:
            if seg.length < .4:
                continue
            m = seg.interpolate(.5, normalized=True); a, b = np.array(seg.coords)
            dd = (b - a) / seg.length; left = np.array([-dd[1], dd[0]])
            pl = Point(m.x + left[0] * .3, m.y + left[1] * .3); pr = Point(m.x - left[0] * .3, m.y - left[1] * .3)
            inl, inr = paving.contains(pl), paving.contains(pr)
            if inl == inr or fps.contains(pl) or fps.contains(pr):
                continue
            o = pr if inl else pl
            if covered.contains(o) or not green(o.x, o.y):          # the other side must be runtime lawn
                continue
            s = -1 if inl else 1                                     # +s points to the lawn
            V, UV, Fc, _ = ribbon(seg, -.12 * s, .55 * s, step=.5)
            add("grass_edge", "grass_edge", V, UV, Fc)
    # cracks / stains on hard paving, sparse and irregular
    minx, minz, maxx, maxz = hard.bounds; area = hard.area; n = int(area / 55)
    k = 0
    while k < n:
        x, z = rng.uniform(minx, maxx), rng.uniform(minz, maxz)
        if not hard.buffer(-1.0).contains(Point(x, z)):
            continue
        name = ["crack_a", "crack_b", "stain_a", "stain_b", "lichen"][int(rng.choice(5, p=[.3, .3, .15, .15, .1]))]
        V, UV, Fc = disc(x, z, rng.uniform(.8, 1.8), 2, 14, rng.uniform(0, 6.28)); add("paving_wear", "atlas", V, cell_uv(name, UV), Fc); k += 1
    # worn soil where desire lines cut lawn corners: lawn points within 0.8 m of two paving edges (corners)
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(items, open(OUT / "layout.json", "w"))
    allv = np.unique(np.round(np.vstack([np.array(i["V2"]) for i in items]), 4), axis=0)
    json.dump({"points": allv.ravel().tolist()}, open(OUT / "query.json", "w"))
    import collections
    print(collections.Counter(i["kind"] for i in items), len(allv), "query points")


def ground_heights(Q, lod=0):
    """top surface of the v18 ground GLB (horizontal-ish faces) at XZ points; NaN outside it."""
    import trimesh
    from scipy.spatial import cKDTree
    sc = trimesh.load(NG / f"work/v18/ground/guney_ground_lod{lod}.glb")
    tris = []
    for n, m in sc.geometry.items():
        if "curb" in n or "stair" in n:
            continue
        T = m.triangles; nz = np.abs(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]))[:, 1]
        tris.append(T[nz > 1e-9])
    T = np.vstack(tris); cen = T.mean(1)[:, [0, 2]]; kd = cKDTree(cen)
    out = np.full(len(Q), np.nan)
    _, J = kd.query(Q, k=16)
    for k in range(16):
        t = T[J[:, k]]; a, b, c = t[:, 0][:, [0, 2]], t[:, 1][:, [0, 2]], t[:, 2][:, [0, 2]]
        v0, v1, v2 = c - a, b - a, Q - a
        d00 = (v0 * v0).sum(1); d01 = (v0 * v1).sum(1); d11 = (v1 * v1).sum(1); d20 = (v2 * v0).sum(1); d21 = (v2 * v1).sum(1)
        den = d00 * d11 - d01 * d01; den[den == 0] = 1e-12
        u = (d11 * d20 - d01 * d21) / den; v = (d00 * d21 - d01 * d20) / den
        inside = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        y = t[:, 0, 1] + u * (t[:, 2, 1] - t[:, 0, 1]) + v * (t[:, 1, 1] - t[:, 0, 1])
        out = np.where(inside & ~(y < out), np.where(np.isnan(out), y, np.maximum(out, y)), out)
    print("ground hits", int(np.isfinite(out).sum()), "/", len(Q))
    return out


def build():
    items = json.load(open(OUT / "layout.json")); Q = np.array(json.load(open(OUT / "query.json"))["points"]).reshape(-1, 2)
    H = json.load(open(OUT / "query_out.json")); sup = H["heights"]; ter = H["terrain"]; cov = H["coverage"]
    key = lambda x, z: (int(round(x * 1e4)), int(round(z * 1e4))); look = {key(*p): i for i, p in enumerate(Q)}
    LIFT = G18.LIFT; DEC = .008
    gy = ground_heights(Q)                                   # exact height of the v18 visual ground mesh (paving)
    def h(x, z):
        i = look[key(x, z)]
        if np.isfinite(gy[i]):
            return gy[i] + .006
        s = sup[i] if sup[i] is not None else ter[i]
        return (s if s is not None else 0) + LIFT + .03            # lawn: runtime terrain mesh, blades hide the small lift
    meta = {"schema": "bounverse.decals.v1", "liftAboveSupport_m": LIFT + DEC, "collidable": False, "counts": {}}
    for lod in (0, 1):
        G = GLB(); root = G.group("guney-decals", extras={"lod": lod, "decal": {"polygonOffsetFactor": -2, "polygonOffsetUnits": -8, "depthWrite": False, "castShadow": False,
                                                                                   "receiveShadow": True, "note": "draw after the ground; heights follow the v18 visual ground"}})
        def tex(name):
            G.j["images"].append({"uri": f"textures/{name}", "mimeType": "image/png", "name": name}); G.j["textures"].append({"source": len(G.j["images"]) - 1, "sampler": 0})
            return len(G.j["textures"]) - 1
        mats = {"atlas": G.material("decal_atlas", base=tex("decal_atlas_color.png"), normal=tex("decal_atlas_normal.png"), mr=tex("decal_atlas_orm.png"), roughness=1.0, alpha="BLEND")}
        for s in ("wall_dirt", "wall_moss", "grass_edge"):
            mats[s] = G.material(f"decal_{s}", base=tex(f"strip_{s}_color.png"), normal=tex(f"strip_{s}_normal.png"), roughness=.95, alpha="BLEND",
                                 extras={"wrap": "u repeats (2 m per tile), v clamped"})
        by = {}
        for it in items:
            if lod == 1 and it["kind"] in ("paving_wear", "wall_moss"):
                continue
            V2 = np.array(it["V2"]); y = np.array([h(*v) for v in V2])
            if it["kind"] in ("wall_dirt", "wall_moss"):
                # the walking surface at a wall foot can be another floor's visual: take the highest surface across
                # the ribbon's width per column, so the strip never hides under the paving next to the wall
                n = len(V2) // 3; Y = y.reshape(3, n); y = np.tile(Y.max(0), 3)
            P = np.c_[V2[:, 0], y, V2[:, 1]]
            Fc = np.array(it["F"]); n = np.cross(P[Fc[:, 1]] - P[Fc[:, 0]], P[Fc[:, 2]] - P[Fc[:, 0]])
            Fc = np.where((n[:, 1] < 0)[:, None], Fc[:, [0, 2, 1]], Fc)
            b = by.setdefault(it["material"], {"pos": [], "uv": [], "idx": [], "n": 0})
            b["pos"].append(P); b["uv"].append(np.array(it["UV"])); b["idx"].append(Fc + b["n"]); b["n"] += len(P)
            meta["counts"][it["kind"]] = meta["counts"].get(it["kind"], 0) + (lod == 0)
        tris = 0
        for m, b in by.items():
            pos = np.vstack(b["pos"]); idx = np.vstack(b["idx"]); tris += len(idx)
            G.mesh(f"decals_{m}", [{"pos": pos, "nrm": np.tile([0, 1.0, 0], (len(pos), 1)), "uv": np.vstack(b["uv"]), "idx": idx, "material": mats[m]}], parent=root)
        sz = G.save(OUT / f"guney_decals_lod{lod}.glb"); meta[f"lod{lod}"] = {"bytes": sz, "triangles": int(tris)}
        print("lod", lod, tris, "tris", round(sz / 1e6, 2), "MB")
    json.dump(meta, open(OUT / "decals.json", "w"), indent=1)


if __name__ == "__main__":
    {"textures": textures, "layout": layout, "build": build}[sys.argv[1]]()
