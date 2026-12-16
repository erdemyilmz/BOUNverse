"""Step 17A realism pass over the Step 16A production assets (geometry unchanged, so colliders stay valid).
  * windows: each window's glass gets its own cell of a simplified-interior atlas (rooms, curtains, blinds; inferred,
    never observed), per-window roughness with smudges, and faint pane waviness; zero normals repaired
  * masonry: per-facade stone tile offset (no aligned repeats across walls); weathering in the vertex colour:
    splash/rising-damp darkening at the wall foot, grime on upward faces, per-facade tone, low-frequency mottling
  * roofs: vertex colour with darker, dirtier eaves and lighter ridges, per-plane tone
  * ground: albedo calibrated to weathered paving (the 16A ground read as near-white under the app's sun), mottling
    and darker wall-foot strips
usage: realism17.py [BSC-021 BSC-018 ... ground]"""
import io
import json
import shutil
import sys

import cv2
import numpy as np

from common_ng import NG, asset
from glb_io import Doc, rewrite

V17 = NG / "work/v17"
INT = V17 / "interiors"
_T = np.load(NG.parent.parent / "data/processed/terrain_detail.npz")
GROUND_TARGET = {"concrete": .26, "cobblestone": .19, "court": .24, "stairs": .27}     # linear albedo, weathered paving


def terrain_y(x, z):
    fx, fz = (x - float(_T["x0"])) / float(_T["step"]), (z - float(_T["z0"])) / float(_T["step"])
    Y = _T["y"]; ix = np.clip(np.floor(fx).astype(int), 0, Y.shape[1] - 2); iz = np.clip(np.floor(fz).astype(int), 0, Y.shape[0] - 2)
    ax, az = np.clip(fx - ix, 0, 1), np.clip(fz - iz, 0, 1)
    return Y[iz, ix] * (1 - ax) * (1 - az) + Y[iz, ix + 1] * ax * (1 - az) + Y[iz + 1, ix] * (1 - ax) * az + Y[iz + 1, ix + 1] * ax * az


def mottle(P, seed, scales=(9.0, 4.0, 1.7), amps=(.05, .035, .02)):
    """Smooth 3D noise (sum of random plane waves) in [-sum(amps), sum(amps)]."""
    rng = np.random.default_rng(seed); out = np.zeros(len(P))
    for s, a in zip(scales, amps):
        for _ in range(4):
            d = rng.normal(size=3); d /= np.linalg.norm(d)
            out += a / 2 * np.sin(P @ d * 2 * np.pi / s + rng.uniform(0, 2 * np.pi))
    return out


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def plane_groups(P, idx, N=None):
    v = P[idx]; fn = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]); fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    d = (fn * v.mean(1)).sum(1)
    key = np.column_stack([np.round(fn * 12), np.round(d / 1.5)]).astype(np.int64)
    _, g = np.unique(key, axis=0, return_inverse=True)
    return g.ravel(), fn


def hashf(i, salt):
    return (np.sin(np.asarray(i, float) * 12.9898 + salt * 78.233) * 43758.5453) % 1.0


def masonry(p, position, seed):
    P = p["pos"]; W = P + position
    C = p["color"].copy()
    h = W[:, 1] - terrain_y(W[:, 0], W[:, 2])
    lum = 1 + mottle(W, seed)                                     # low-frequency mottling (+-10 %)
    lum *= .80 + .20 * smoothstep(0.0, 0.9, h)                    # splash and rising damp at the wall foot
    if p["nrm"] is not None:
        up = np.clip(p["nrm"][:, 1], 0, 1)
        lum *= 1 - .16 * smoothstep(.55, .95, up)                 # grime settles on upward faces (sills, cornice tops)
    g, _ = plane_groups(P, p["idx"])
    vt = np.zeros(len(P)); np.add.at(vt, p["idx"][:, 0], hashf(g, seed)); vt = vt  # per-facade tone (first-corner owner)
    tone = 1 + .05 * (hashf(np.arange(g.max() + 1), seed)[g] - .5)
    vt = np.ones(len(P)); vt[p["idx"].reshape(-1)] = np.repeat(tone, 3)
    warm = mottle(W, seed + 7, scales=(14.0,), amps=(.03,))
    C[:, 0] *= lum * vt * (1 + warm); C[:, 1] *= lum * vt; C[:, 2] *= lum * vt * (1 - warm)
    p["color"] = np.clip(C, 0, 1).astype(np.float32)


def stone_offsets(p, seed):
    """Split the stone primitive per facade plane and give each plane its own tile offset (breaks aligned repeats)."""
    g, _ = plane_groups(p["pos"], p["idx"])
    off = np.stack([hashf(np.arange(g.max() + 1), seed + 1), hashf(np.arange(g.max() + 1), seed + 2)], 1)
    corners = p["idx"].reshape(-1); cg = np.repeat(g, 3)
    key = corners.astype(np.int64) * (g.max() + 1) + cg
    _, first, inv = np.unique(key, return_index=True, return_inverse=True)
    o = corners[first]
    for k in ("pos", "nrm", "uv", "uv1", "color"):
        if p[k] is not None:
            p[k] = p[k][o]
    p["uv"] = (p["uv"] + off[cg[first]]).astype(np.float32)
    p["idx"] = inv.reshape(-1, 3)


def roof(p, position, seed):
    P = p["pos"]; W = P + position
    g, fn = plane_groups(P, p["idx"])
    y = W[:, 1]
    # per-plane eave (min y) and ridge (max y)
    vg = np.zeros(len(P), int); vg[p["idx"].reshape(-1)] = np.repeat(g, 3)
    lo = np.full(g.max() + 1, np.inf); hi = np.full(g.max() + 1, -np.inf)
    np.minimum.at(lo, vg, y); np.maximum.at(hi, vg, y)
    t = (y - lo[vg]) / np.maximum(hi[vg] - lo[vg], .3)
    lum = (.82 + .22 * smoothstep(0, 1, t)) * (1 + .06 * (hashf(vg, seed) - .5)) * (1 + mottle(W, seed + 3, scales=(6.0, 2.5), amps=(.05, .03)))
    lich = np.clip(mottle(W, seed + 5, scales=(3.0,), amps=(.2,)) - .05, 0, 1) * (1 - t)  # faint lichen toward the eaves
    C = np.stack([lum * (1 + .25 * lich), lum * (1 + .35 * lich), lum * (1 - .1 * lich), np.ones_like(lum)], 1)
    p["color"] = np.clip(C, 0, 1.2).astype(np.float32) / 1.2


def windows(p, seed):
    """Group glass triangles into windows (coplanar panes within 0.25 m) and map each window to an interior cell."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    P, I = p["pos"], p["idx"]
    q = np.round(P / 1e-3).astype(np.int64); _, w = np.unique(q, axis=0, return_inverse=True); w = w.ravel()
    T = w[I]; n = w.max() + 1
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]]])
    nc, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), directed=False)
    tl = lab[T[:, 0]]
    v = P[I]; fn = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]); fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    cn = np.zeros((nc, 3)); np.add.at(cn, tl, fn); cn /= np.maximum(np.linalg.norm(cn, axis=1, keepdims=True), 1e-9)
    up = np.array([0, 1, 0.])
    U = np.cross(up, cn); bad = np.linalg.norm(U, axis=1) < .3; U[bad] = [1, 0, 0]; U /= np.linalg.norm(U, axis=1, keepdims=True)
    Vd = np.cross(cn, U)
    # component boxes in their plane
    cu = [[] for _ in range(nc)]
    pu = (P * U[lab[w]]).sum(1); pv = (P * Vd[lab[w]]).sum(1); pd = (P * cn[lab[w]]).sum(1)
    box = np.zeros((nc, 5)); box[:, 0] = np.inf; box[:, 1] = -np.inf; box[:, 2] = np.inf; box[:, 3] = -np.inf
    np.minimum.at(box[:, 0], lab[w], pu); np.maximum.at(box[:, 1], lab[w], pu); np.minimum.at(box[:, 2], lab[w], pv); np.maximum.at(box[:, 3], lab[w], pv)
    dd = np.zeros(nc); np.add.at(dd, lab[w], pd); dd /= np.maximum(np.bincount(lab[w], minlength=nc), 1)
    # union panes into windows
    parent = np.arange(nc)
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    key = np.column_stack([np.round(cn * 20), np.round(dd * 10)]).astype(np.int64)
    _, bucket = np.unique(key, axis=0, return_inverse=True); bucket = bucket.ravel()
    for b in np.unique(bucket):
        ids = np.nonzero(bucket == b)[0]
        if len(ids) < 2:
            continue
        bx = box[ids]
        gu = np.maximum(bx[:, None, 0], bx[None, :, 0]) - np.minimum(bx[:, None, 1], bx[None, :, 1])
        gv = np.maximum(bx[:, None, 2], bx[None, :, 2]) - np.minimum(bx[:, None, 3], bx[None, :, 3])
        a_, b_ = np.nonzero(np.triu((gu < .25) & (gv < .25), 1))
        for x, y in zip(ids[a_], ids[b_]):
            rx, ry = find(x), find(y)
            if rx != ry:
                parent[ry] = rx
    root = np.array([find(i) for i in range(nc)])
    wb = np.zeros((nc, 4)); wb[:, 0] = np.inf; wb[:, 1] = -np.inf; wb[:, 2] = np.inf; wb[:, 3] = -np.inf
    np.minimum.at(wb[:, 0], root, box[:, 0]); np.maximum.at(wb[:, 1], root, box[:, 1]); np.minimum.at(wb[:, 2], root, box[:, 2]); np.maximum.at(wb[:, 3], root, box[:, 3])
    cell = (hashf(root, seed) * 16).astype(int) % 16
    r = root[lab[w]]; c = cell[lab[w]]
    tu = (pu - wb[r, 0]) / np.maximum(wb[r, 1] - wb[r, 0], .05); tv = (wb[r, 3] - pv) / np.maximum(wb[r, 3] - wb[r, 2], .05)
    cx, cy = c % 8, c // 8
    p["uv"] = np.stack([(cx + .03 + .94 * np.clip(tu, 0, 1)) / 8, (cy + .03 + .94 * np.clip(tv, 0, 1)) / 2], 1).astype(np.float32)
    # repair normals (16A glass had zero normals on some vertices)
    vn = np.zeros_like(P); np.add.at(vn, I.reshape(-1), np.repeat(fn, 3, 0)); vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
    p["nrm"] = vn.astype(np.float32)
    return len(np.unique(root))


def glass_material(doc, mi):
    m = json.loads(json.dumps(doc.j["materials"][mi]))
    rd = lambda f: {"bytes": (INT / f).read_bytes(), "mime": "image/jpeg", "key": f"v17_{f}"}
    m["pbrMetallicRoughness"] = {"baseColorTexture": {"index": rd("glass_interior_basecolor.jpg")}, "baseColorFactor": [.8, .8, .8, 1],
                                 "metallicRoughnessTexture": {"index": rd("glass_orm.jpg")}, "metallicFactor": 0.0, "roughnessFactor": 1.0}
    m["normalTexture"] = {"index": rd("glass_normal.jpg"), "scale": .35}
    m.pop("occlusionTexture", None)
    m["extras"] = {**m.get("extras", {}), "interior": "simplified interior backing (inferred stand-in, not observed); roughness in G"}
    return m


def ground_pass(p, doc, seed):
    mname = p["matname"]
    W = p["pos"]
    lum = 1 + mottle(W, seed, scales=(11.0, 5.0, 2.0), amps=(.06, .04, .03))
    # darker strip at wall feet (water, dirt): distance to building footprints
    from shapely.geometry import Polygon, Point
    from shapely import STRtree, distance
    camp = json.load(open(NG.parent.parent / "frontend/public/campus/campus.json", encoding="utf-8"))
    polys = [Polygon(b["footprint"]) for b in camp["buildings"] if len(b["footprint"]) >= 3]
    tree = STRtree(polys)
    import shapely
    pts = shapely.points(W[:, 0], W[:, 2])
    near = tree.nearest(pts)
    dist = distance(pts, np.array(polys, dtype=object)[near])
    lum *= .78 + .22 * smoothstep(.0, .9, dist)
    p["color"] = np.clip(np.stack([lum, lum, lum, np.ones_like(lum)], 1) / 1.15, 0, 1).astype(np.float32)


def bpos(b):
    try:
        return asset(f"arch-{b}")["position"]
    except Exception:            # Step 17A new buildings: not in campus.json yet
        return json.load(open(NG / f"work/prod/{b}/meta.json"))["position"]


def run(b):
    seed = sum(map(ord, b))
    for lod in (0, 1):
        src = NG / (f"work/prod/ground/guney_ground_lod{lod}.glb" if b == "ground" else f"work/prod/{b}/{b}_lod{lod}.glb")
        dst = V17 / ("ground" if b == "ground" else b) / src.name; dst.parent.mkdir(parents=True, exist_ok=True)
        doc = Doc(src); prims = doc.prims()
        position = np.zeros(3) if b == "ground" else np.array(bpos(b), np.float32)
        extra = []; nwin = 0; mats = doc.j["materials"]
        for p in prims:
            mn = p["matname"]
            if b == "ground":
                ground_pass(p, doc, seed)
                continue
            if "glass" in mn:
                nwin = windows(p, seed)
                gm = glass_material(doc, p["material"]); extra.append(gm); p["material"] = len(mats) + len(extra) - 1
            elif "stone" in mn:
                stone_offsets(p, seed); masonry(p, position, seed)
            elif ("trim" in mn or "fascia" in mn) and p["color"] is not None:
                masonry(p, position, seed + 11)
            elif "slate" in mn or "roof" in mn:
                roof(p, position, seed)
        override = {}
        if b == "ground":                                     # calibrate paving albedo
            for m in doc.j["materials"]:
                kind = next((k for k in GROUND_TARGET if k in m["name"]), None)
                pbr = m["pbrMetallicRoughness"]
                if kind and "baseColorTexture" in pbr:
                    data, _, _ = doc.image(doc.j["textures"][pbr["baseColorTexture"]["index"]]["source"])
                    im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)[:, :, ::-1] / 255.0
                    lin = np.where(im <= .04045, im / 12.92, ((im + .055) / 1.055) ** 2.4).mean()
                    f = min(1.0, GROUND_TARGET[kind] / lin * 1.15)            # x1.15: vertex colour carries /1.15
                    pbr["baseColorFactor"] = [f, f, f, 1.0]
                    print(f"  {m['name']}: texture mean {lin:.3f} -> factor {f:.2f}")
        size = rewrite(doc, prims, dst, extra_materials=extra, root_extras={"step": "17A realism pass"})
        print(f"{dst.name}: {size/1e6:.1f} MB" + (f", {nwin} windows with interiors" if nwin else ""), flush=True)
    if b != "ground":
        meta = json.load(open(NG / f"work/prod/{b}/meta.json")); meta["position"] = bpos(b)
        json.dump(meta, open(V17 / b / "meta.json", "w"), indent=1)
    else:
        shutil.copy2(NG / "work/prod/ground/meta.json", V17 / "ground/meta.json")


if __name__ == "__main__":
    for b in sys.argv[1:] or ["BSC-021", "BSC-018", "BSC-057", "BSC-050", "ground"]:
        run(b)
