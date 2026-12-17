"""Step 19A: granite-sett band on the concrete-slab footpath from the Guney Meydan lawn to Hamlin Hall.

Evidence (observed): registered TM spring frames t00400000..t00417666 (eval19/track_setts.jpg) show the footpath as
concrete slabs on the left half and grey granite setts on the right half (walking towards Hamlin), with a narrow
concrete edge strip. The band runs along the runtime path line nearest to the camera track; its width (45 % of the
path) and the side are read from those frames; exact start/end are within about 2 m of the first/last frame showing it.
Geometry: a ribbon decal draped on the published v18 ground (ray cast, +0.012 m), not collidable, render offset 3
like the 18A decals. Texture: the v18 ground cobblestone set (CC0 ambientCG/Poly Haven derived, see ground meta).
usage: python setts19.py -> work/v19/details/guney_setts_lod0.glb + setts.json"""
import io
import json

import numpy as np
import trimesh
from PIL import Image
from shapely.geometry import LineString, Point

from common_ng import NG, CAMPUS
from glb_writer import GLB
import windpack18 as W

OUT = NG / "work/v19/details"
GROUND = NG.parent.parent / "frontend/public/campus/production/ground/v18/guney_ground_lod0.glb"
T0, T1 = 400000, 417666


def track():
    cams = json.load(open(NG / "work/v19/refs/registered_cams.json"))
    pts = [(int(c["name"].split("_t")[1][:8]), c["pos"]) for c in cams if c["video"] == "TM"]
    pts = sorted(p for p in pts if T0 - 3000 <= p[0] <= T1 + 3000)
    return np.array([[q[0], q[2]] for _, q in pts])


def path_piece(tr):
    camp = json.load(open(CAMPUS / "campus.json", encoding="utf-8"))
    best = None
    T = LineString(tr)
    for p in camp["paths"]:
        if p.get("type") in ("road", "service") or len(p["points"]) < 2:
            continue
        L = LineString([(q[0], q[2]) for q in p["points"]])
        d = np.mean([L.distance(Point(*x)) for x in tr])
        if best is None or d < best[0]:
            best = (d, p, L)
    d, p, L = best
    a, b = L.project(Point(*tr[0])), L.project(Point(*tr[-1]))
    # the last frames still show the band continuing about 12 m ahead of the camera
    if b >= a: a, b = a, min(L.length, b + 12.0)
    else: a, b = max(0.0, b - 12.0), a
    s0, s1 = sorted([a, b])
    from shapely.ops import substring
    return p, substring(L, s0, s1), d


def textures():
    j, b = W.read(GROUND)
    m = next(m for m in j["materials"] if m["name"] == "ground_cobblestone")
    def img(ti):
        bv = j["bufferViews"][j["images"][j["textures"][ti]["source"]]["bufferView"]]; o = bv.get("byteOffset", 0)
        return Image.open(io.BytesIO(bytes(b[o:o + bv["byteLength"]]))).convert("RGB")
    pbr = m["pbrMetallicRoughness"]
    return img(pbr["baseColorTexture"]["index"]), img(m["normalTexture"]["index"]), pbr.get("baseColorFactor", [1, 1, 1, 1])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tr = track(); p, line, dmean = path_piece(tr)
    width = float(p.get("width", 2.5)); bw = .45 * width
    walk = tr[-1] - tr[0]; walk /= np.linalg.norm(walk)
    P = np.array(line.coords)
    if np.dot(P[-1] - P[0], walk) < 0:
        P = P[::-1]
    Ls = LineString(P); n = max(2, int(Ls.length / .5) + 1)
    S = np.array([Ls.interpolate(t).coords[0] for t in np.linspace(0, Ls.length, n)])
    Tg = np.gradient(S, axis=0); Tg /= np.linalg.norm(Tg, axis=1, keepdims=True)
    right = np.c_[-Tg[:, 1], Tg[:, 0]]            # x east, z south: right of walking direction (y up) = (-tz, tx)
    inner = S + right * (width / 2 - .12 - bw); outer = S + right * (width / 2 - .12)
    g = trimesh.load(GROUND, force="mesh")
    V2 = np.vstack([inner, outer])
    o = np.c_[V2[:, 0], np.full(len(V2), 100.0), V2[:, 1]]
    loc, ri, _ = g.ray.intersects_location(o, np.tile([0, -1.0, 0], (len(o), 1)), multiple_hits=False)
    y = np.full(len(V2), np.nan); y[ri] = loc[:, 1]
    ok = ~np.isnan(y)
    y[~ok] = np.interp(np.flatnonzero(~ok), np.flatnonzero(ok), y[ok]) if ok.any() else 0
    V = np.c_[V2[:, 0], y + .012, V2[:, 1]]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(S, axis=0), axis=1))]
    UV = np.r_[np.c_[np.zeros(n), s / 1.6], np.c_[np.full(n, bw / 1.6), s / 1.6]]
    F = []
    for i in range(n - 1):
        F += [[i, i + n, i + 1], [i + 1, i + n, i + n + 1]]
    F = np.array(F)
    # winding +Y up
    a, b_, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    if np.cross(b_ - a, c - a)[:, 1].mean() < 0:
        F = F[:, [0, 2, 1]]
    N = np.tile([0, 1.0, 0], (len(V), 1))
    base, nrm, fac = textures()
    G = GLB(); root = G.group("guney_setts", extras={"assetId": "guney-setts", "step": "19A", "status": "observed (band, side, approximate width); position along the runtime path line",
                                                     "collidable": False, "renderOffset": 3})
    enc = lambda im, q=88: (lambda bb: (Image.fromarray(np.asarray(im)).save(bb, "JPEG", quality=q), (bb.getvalue(), "image/jpeg"))[1])(io.BytesIO())
    mat = G.material("guney_setts", base=G.texture("setts_base", *enc(base)), normal=G.texture("setts_normal", *enc(nrm, 92)), roughness=.9,
                     color=tuple(fac), extras={"source": "v18 ground cobblestone texture set", "note": "granite setts half of the footpath"})
    G.mesh("guney_setts_band", [{"pos": V, "nrm": N, "uv": UV, "idx": F, "material": mat}], parent=root)
    fn = OUT / "guney_setts_lod0.glb"; G.save(fn)
    meta = {"assetId": "guney-setts", "file": fn.name, "path": p["id"], "path_width_m": width, "band_width_m": round(bw, 2), "side": "right, walking towards Hamlin Hall",
            "length_m": round(float(Ls.length), 1), "track_to_path_mean_m": round(float(dmean), 2), "frames": f"TMsyf4WBJ9Q t{T0:08d}..t{T1:08d}",
            "status": {"band": "observed", "side": "observed", "width": "estimated from frames", "ends": "start +-2 m; end = last frame + 12 m seen ahead"}, "collidable": False}
    json.dump(meta, open(OUT / "setts.json", "w"), indent=1); print(meta)


if __name__ == "__main__":
    main()
