"""Step 17A lightmap layout: one non-overlapping UV set (TEXCOORD_2) per asset LOD, single page.
Large surfaces (stone, fascia, roof, recess, trim pieces >= 1 m2, ground) get their own charts; small parts (window
frames, iron railings, modillions, small trim blocks) would need tens of thousands of tiny padded charts, so they
borrow the lightmap of the nearest large surface that faces the same way (they sit on or in it). Glass gets none.
Writes the GLB with TEXCOORD_2 and the arrays the Blender bake needs (targets, plus the borrowed parts and glass as
non-baked occluders)."""
import sys
import time

import cv2
import numpy as np
import xatlas
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from common_ng import NG
from glb_io import Doc, rewrite

OUT = NG / __import__("os").environ.get("BAKE_OUT", "work/bake17")
SMALL = ("frame", "iron", "clock")
GLASS = ("glass",)
TRIM_MIN_AREA = 0.05
_T = np.load(NG.parent.parent / "data/processed/terrain_detail.npz")


def terrain_y(x, z):
    fx, fz = (x - float(_T["x0"])) / float(_T["step"]), (z - float(_T["z0"])) / float(_T["step"])
    Y = _T["y"]; ix = np.clip(np.floor(fx).astype(int), 0, Y.shape[1] - 2); iz = np.clip(np.floor(fz).astype(int), 0, Y.shape[0] - 2)
    ax, az = np.clip(fx - ix, 0, 1), np.clip(fz - iz, 0, 1)
    return Y[iz, ix] * (1 - ax) * (1 - az) + Y[iz, ix + 1] * ax * (1 - az) + Y[iz + 1, ix] * (1 - ax) * az + Y[iz + 1, ix + 1] * ax * az


def kind(matname):
    for k in ("glass", "frame", "iron", "recess", "clock", "roof", "slate", "stone", "trim", "fascia", "ground"):
        if k in matname:
            return k
    return "other"


def srgb2lin(c):
    c = np.asarray(c, np.float64)
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def mean_albedo(doc, mat):
    m = doc.j["materials"][mat]; pbr = m.get("pbrMetallicRoughness", {})
    f = np.array(pbr.get("baseColorFactor", [1, 1, 1, 1])[:3])
    if "baseColorTexture" in pbr:
        data, _, _ = doc.image(doc.j["textures"][pbr["baseColorTexture"]["index"]]["source"])
        im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)[:, :, ::-1]
        f = f * srgb2lin(cv2.resize(im, (64, 64), interpolation=cv2.INTER_AREA) / 255.0).reshape(-1, 3).mean(0)
    return f


def weld(pos, idx):
    q = np.round(pos / 1e-3).astype(np.int64)
    _, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel(); tri = inv[idx]
    keep = (tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2])
    return first, inv, tri, keep


def tri_area(v):
    return .5 * np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1)


def closest_on_tris(p, a, b, c):
    """Vectorised closest point on triangles (Ericson). p, a, b, c: (N,3). Returns barycentrics (N,3)."""
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = (ab * ap).sum(1), (ac * ap).sum(1)
    bp = p - b; d3, d4 = (ab * bp).sum(1), (ac * bp).sum(1)
    cp = p - c; d5, d6 = (ab * cp).sum(1), (ac * cp).sum(1)
    va = d3 * d6 - d5 * d4; vb = d5 * d2 - d1 * d6; vc = d1 * d4 - d3 * d2
    den = np.where(np.abs(va + vb + vc) < 1e-18, 1e-18, va + vb + vc)
    v = vb / den; w = vc / den
    bc = np.stack([1 - v - w, v, w], 1)
    # regions
    r = (d1 <= 0) & (d2 <= 0); bc[r] = [1, 0, 0]
    r = (d3 >= 0) & (d4 <= d3); bc[r] = [0, 1, 0]
    r = (d6 >= 0) & (d5 <= d6); bc[r] = [0, 0, 1]
    r = (vc <= 0) & (d1 >= 0) & (d3 <= 0); t = d1 / np.where(d1 - d3 == 0, 1e-18, d1 - d3); bc[r] = np.stack([1 - t, t, 0 * t], 1)[r]
    r = (vb <= 0) & (d2 >= 0) & (d6 <= 0); t = d2 / np.where(d2 - d6 == 0, 1e-18, d2 - d6); bc[r] = np.stack([1 - t, 0 * t, t], 1)[r]
    r = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0); t = (d4 - d3) / np.where((d4 - d3) + (d5 - d6) == 0, 1e-18, (d4 - d3) + (d5 - d6))
    bc[r] = np.stack([0 * t, 1 - t, t], 1)[r]
    return np.clip(bc, 0, 1)


def borrow_uv(qpos, qnrm, TP, TN, TUV, k=24):
    """uv2 for small-part vertices: nearest atlased triangle that faces the same way (cost = distance + 0.6 m * misfacing)."""
    cen = TP.mean(1); tree = cKDTree(cen)
    _, cand = tree.query(qpos, k=min(k, len(cen)))
    best_cost = np.full(len(qpos), np.inf); best_uv = np.zeros((len(qpos), 2), np.float32)
    for j in range(cand.shape[1]):
        t = cand[:, j]
        bc = closest_on_tris(qpos, TP[t, 0], TP[t, 1], TP[t, 2])
        cp = (bc[:, :, None] * TP[t]).sum(1)
        cost = np.linalg.norm(cp - qpos, axis=1) + .6 * (1 - np.clip((qnrm * TN[t]).sum(1), -1, 1))
        better = cost < best_cost
        best_cost[better] = cost[better]; best_uv[better] = (bc[better, :, None] * TUV[t[better]]).sum(1)
    return best_uv


def layout(src, dst, npz, res, position, padding=2):
    t0 = time.time()
    doc = Doc(src); prims = doc.prims()
    meshes, area, plan = [], 0.0, []
    for i, p in enumerate(prims):
        k = kind(p["matname"]); p["kind"] = k
        if k in GLASS:
            continue
        first, inv, tri, keep = weld(p["pos"], p["idx"])
        atl = keep.copy()
        if k in SMALL:
            atl[:] = False
        elif k == "trim":
            n = len(first)
            e = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]]])
            nc, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), directed=False)
            ca = np.bincount(lab[tri[:, 0]], tri_area(p["pos"][first][tri]), nc)
            atl &= ca[lab[tri[:, 0]]] >= (TRIM_MIN_AREA if res >= 2048 else 1.0)
        v = p["pos"][first][tri] + position                  # never visible: entirely > 10 cm below the terrain
        atl &= ~(v[:, :, 1] < terrain_y(v[:, :, 0], v[:, :, 2]) - .1).all(1)
        p["atl"] = atl; p["first"] = first; p["tri"] = tri
        if atl.any():
            wpos = p["pos"][first]
            area += tri_area(wpos[tri[atl]]).sum()
            meshes.append((np.ascontiguousarray(wpos, np.float32), np.ascontiguousarray(tri[atl], np.uint32))); plan.append(i)
    fill = .62
    while True:
        atlas = xatlas.Atlas()
        for m in meshes:
            atlas.add_mesh(*m)
        po = xatlas.PackOptions(); po.resolution = res; po.padding = padding; po.bilinear = True; po.blockAlign = False
        po.texels_per_unit = float(np.sqrt(res * res * fill / area))
        co = xatlas.ChartOptions(); co.max_cost = 16.0; co.normal_deviation_weight = .5; co.max_iterations = 2
        atlas.generate(co, po)
        if atlas.atlas_count == 1 and atlas.width <= res and atlas.height <= res:
            break
        print(f"  {atlas.atlas_count} pages at fill {fill:.2f}, retrying", flush=True)
        fill *= .85
    print(f"  {area:.0f} m2 in charts, {po.texels_per_unit:.1f} texels/m ({100/po.texels_per_unit:.0f} cm), {atlas.chart_count} charts", flush=True)
    out = []
    A = {"P": [], "I": [], "UV": [], "ALB": [], "N": []}; S = {"P": [], "I": [], "ALB": []}
    voff = soff = 0
    TP, TN, TUV = [], [], []
    for j, i in enumerate(plan):
        p = prims[i]; vm, idx, uv = atlas[j]
        orig = p["idx"][p["atl"]].reshape(-1); at = idx.reshape(-1)
        key = orig.astype(np.int64) * (len(vm) + 1) + at
        _, first, inv = np.unique(key, return_index=True, return_inverse=True)
        o, a = orig[first], at[first]
        q = {kk: (p[kk][o] if p[kk] is not None and kk in ("pos", "nrm", "uv", "uv1", "color") else p[kk]) for kk in p}
        q["uv2"] = uv[a].astype(np.float32); q["idx"] = inv.reshape(-1, 3)
        p["_atl_out"] = q
        alb = mean_albedo(doc, p["material"]); valb = np.tile(alb, (len(o), 1))
        if q["color"] is not None:
            valb = valb * q["color"][:, :3]
        A["P"].append(q["pos"] + position); A["I"].append(q["idx"] + voff); A["UV"].append(q["uv2"]); A["ALB"].append(np.clip(valb, 0, 1))
        A["N"].append(q["nrm"] if q["nrm"] is not None else np.zeros_like(q["pos"]))
        voff += len(o)
        tp = q["pos"][q["idx"]]; fn = np.cross(tp[:, 1] - tp[:, 0], tp[:, 2] - tp[:, 0]); fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
        TP.append(tp); TN.append(fn); TUV.append(q["uv2"][q["idx"]])
    TP, TN, TUV = np.concatenate(TP), np.concatenate(TN), np.concatenate(TUV)
    for i, p in enumerate(prims):
        if p["kind"] in GLASS:
            out.append(p); continue
        rest = ~p["atl"]
        if "_atl_out" in p:
            out.append(p["_atl_out"])
        if rest.any():          # small parts (frames, iron, modillions...): no lightmap, lit at runtime; separate node
            used = np.unique(p["idx"][rest]); remap = np.full(len(p["pos"]), -1); remap[used] = np.arange(len(used))
            q = {kk: (p[kk][used] if p[kk] is not None and kk in ("pos", "nrm", "uv", "uv1", "color") else p[kk]) for kk in p}
            q["idx"] = remap[p["idx"][rest]]; q["uv2"] = None
            if "_atl_out" in p:
                q["node"] = p["node"] + "_detail"
            out.append(q)
            alb = mean_albedo(doc, p["material"]); salb = np.tile(alb, (len(used), 1))
            if q["color"] is not None:
                salb = salb * q["color"][:, :3]
            S["P"].append(q["pos"] + position); S["I"].append(q["idx"] + soff); S["ALB"].append(np.clip(salb, 0, 1)); soff += len(used)
    size = rewrite(doc, out, dst, root_extras={"lightmap": {"texCoord": 2, "resolution": [res, res], "texelsPerMetre": round(po.texels_per_unit, 2)}})
    g = [p for p in prims if p["kind"] in GLASS]
    cat = lambda L, d=3: np.concatenate(L) if L else np.zeros((0, d), np.float32)
    np.savez_compressed(npz, P=cat(A["P"]).astype(np.float32), I=cat(A["I"]).astype(np.int32), UV=cat(A["UV"], 2).astype(np.float32),
                        ALB=cat(A["ALB"]).astype(np.float32), N=cat(A["N"]).astype(np.float32),
                        SP=cat(S["P"]).astype(np.float32), SI=cat(S["I"]).astype(np.int32), SALB=cat(S["ALB"]).astype(np.float32),
                        GP=(np.concatenate([p["pos"] for p in g]) + position).astype(np.float32) if g else np.zeros((0, 3), np.float32),
                        GI=np.concatenate([p["idx"] + sum(len(x["pos"]) for x in g[:k]) for k, p in enumerate(g)]).astype(np.int32) if g else np.zeros((0, 3), np.int32))
    print(f"{dst.name}: {sum(len(p['idx']) for p in out)} tris, {size/1e6:.1f} MB, {time.time()-t0:.0f} s", flush=True)
    return po.texels_per_unit


def src_for(b, lod, base="prod"):
    if b == "ground":
        return NG / f"work/{base}/ground/guney_ground_lod{lod}.glb"
    return NG / f"work/{base}/{b}/{b}_lod{lod}.glb"


if __name__ == "__main__":
    from common_ng import asset
    import json
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    base = next((a[7:] for a in sys.argv[1:] if a.startswith("--base=")), "prod")
    jobs = args or ["BSC-021:1", "BSC-021:0", "BSC-018:1", "BSC-018:0", "ground:1", "ground:0"]
    for job in jobs:
        b, lod = job.split(":"); lod = int(lod)
        src = src_for(b, lod, base)
        if b == "ground":
            pos = np.zeros(3)
        else:
            try:
                pos = np.array(__import__("realism17").bpos(b), np.float32)
            except Exception:
                pos = np.array(json.load(open(src.with_name("meta.json")))["position"], np.float32)
        layout(src, OUT / f"{src.stem}_lm.glb", OUT / f"{src.stem}_lm.npz", 2048 if lod == 0 else 1024, pos)
