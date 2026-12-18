"""Step 22A: distant terrain chunks (1 km squares, 4 LODs) of the Bosphorus environment.

Heights: grid.npz (Copernicus DSM / opened DSM), shifted by the measured datum offset so that the sea meets the
campus terrain's own sea level (campus heightfield sea = -102.618; DSM water 0.0 -> -101.118; offset -1.5 m).
Building corridor (instanced buildings stand there): the opened DSM ("dtm"); elsewhere the DSM itself (keeps the
wooded skyline).  The campus terrain rectangle is cut out; posts within 240 m outside it blend to the campus
heightfield edge so the seam closes.  Triangles entirely at sea are dropped (the water plane covers them); shore
posts at sea level are lowered 4 m so the shore dips under the water surface.
Each chunk: LOD0 20 m, LOD1 40 m, LOD2 80 m, LOD3 160 m posts, with 12 m skirts against LOD cracks;
UV0 = chunk-local 0..1 (land-cover albedo texture, see landcover.py).
Writes data/bosphorus/terrain/<cx>_<cz>_lod<k>.glb + chunks.json.   usage: python -m bosphorus.terrain"""
from __future__ import annotations

import json

import numpy as np
import trimesh

from common import DATA_DIR, PROCESSED_DIR

OUT = DATA_DIR / "bosphorus"
CH = 1000.0
LODS = [1, 2, 4, 8]                          # post stride per LOD (x 20 m)
CORRIDOR = (41.025, 29.005, 41.205, 29.125)  # instanced-building corridor (same as osm.py buildings)
DATUM = 0.0      # 22A fix: the app's visible sea (terrain.glb mesh 'sea') is at y -101.118 = 0 m; -102.618 is only its sea floor


def campus_hf():
    h = np.load(PROCESSED_DIR / "heightfield.npz")
    return float(h["x0"]), float(h["z0"]), float(h["step"]), h["y"], h["sea_mask"]


def heights(g):
    from geospatial.projection import LocalFrame
    o = json.load(open(DATA_DIR.parent / "frontend/public/campus/campus.json", encoding="utf-8"))["origin"]
    F = LocalFrame(o["lat"], o["lon"], o["elevation"])
    x0, z0, st = float(g["x0"]), float(g["z0"]), float(g["step"])
    ny, nx = g["dsm"].shape
    X, Z = np.meshgrid(x0 + st * np.arange(nx), z0 + st * np.arange(ny))
    lon, lat = F.xz_to_lonlat(X.ravel(), Z.ravel())
    lon = lon.reshape(X.shape); lat = lat.reshape(X.shape)
    s, w, n, e = CORRIDOR
    corr = (lat >= s) & (lat <= n) & (lon >= w) & (lon <= e)
    y = np.where(corr, g["dtm"], g["dsm"]) + DATUM
    sea = g["sea"]
    sea_y = float(g["sea_y"]) + DATUM
    y = np.where(sea, sea_y, np.maximum(y, sea_y + 0.3))
    # shore: land posts touching sea dip under the water surface
    from scipy.ndimage import binary_dilation
    shore = binary_dilation(sea, iterations=1) & ~sea
    y = np.where(shore, sea_y - 4.0, y)
    # campus seam
    hx0, hz0, hst, hy, hsea = campus_hf()
    hx1, hz1 = hx0 + hst * (hy.shape[1] - 1), hz0 + hst * (hy.shape[0] - 1)
    inside = (X > hx0 + 8) & (X < hx1 - 8) & (Z > hz0 + 8) & (Z < hz1 - 8)
    cx = np.clip(X, hx0, hx1); cz = np.clip(Z, hz0, hz1)
    hv = hy[np.clip(np.round((cz - hz0) / hst).astype(int), 0, hy.shape[0] - 1),
            np.clip(np.round((cx - hx0) / hst).astype(int), 0, hy.shape[1] - 1)]
    dout = np.hypot(np.maximum(0, np.maximum(hx0 - X, X - hx1)), np.maximum(0, np.maximum(hz0 - Z, Z - hz1)))
    t = np.clip(dout / 240.0, 0, 1)
    t = t * t * (3 - 2 * t)
    y = np.where(dout < 240, hv * (1 - t) + y * t, y)
    return X, Z, y.astype(np.float32), sea, inside, sea_y, corr


def chunk_mesh(X, Z, Y, sea, inside, i0, j0, n, k):
    """posts [i0, i0+n] x [j0, j0+n] at stride k; returns trimesh or None"""
    ii = np.arange(i0, i0 + n + 1, k); jj = np.arange(j0, j0 + n + 1, k)
    ii = ii[ii < Y.shape[0]]; jj = jj[jj < Y.shape[1]]
    if len(ii) < 2 or len(jj) < 2:
        return None
    I, J = np.meshgrid(ii, jj, indexing="ij")
    P = np.stack([X[I, J], Y[I, J], Z[I, J]], -1).reshape(-1, 3)
    S = sea[I, J].ravel(); C = inside[I, J].ravel()
    m, nn = len(ii), len(jj)
    idx = np.arange(m * nn).reshape(m, nn)
    a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel()
    F = np.concatenate([np.stack([a, c, b], 1), np.stack([b, c, d], 1)])
    keep = ~(S[F].all(1)) & ~(C[F].any(1))
    F = F[keep]
    if len(F) == 0:
        return None
    uv = np.stack([(J - j0) / n, (I - i0) / n], -1).reshape(-1, 2).astype(np.float32)
    # skirts along the four chunk edges
    edges = [idx[0, :], idx[-1, ::-1], idx[::-1, 0], idx[:, -1]]
    V = [P]; U = [uv]; FF = [F]; base = len(P)
    for e in edges:
        sk = P[e] - np.array([0, 12.0, 0])
        V.append(sk); U.append(uv[e])
        q = np.arange(len(e))
        top0, top1 = e[:-1], e[1:]
        bot0, bot1 = base + q[:-1], base + q[1:]
        ok = ~(S[top0] & S[top1]) & ~(C[top0] | C[top1])
        FF.append(np.stack([top0, bot0, top1], 1)[ok]); FF.append(np.stack([top1, bot0, bot1], 1)[ok])
        base += len(e)
    V = np.concatenate(V); U = np.concatenate(U); F = np.concatenate(FF)
    mesh = trimesh.Trimesh(V, F, process=False)
    used = np.unique(F)
    remap = -np.ones(len(V), int); remap[used] = np.arange(len(used))
    mesh = trimesh.Trimesh(V[used], remap[F], process=False)
    mesh.visual = trimesh.visual.TextureVisuals(uv=U[used])
    return mesh


def main():
    g = np.load(OUT / "grid.npz")
    X, Z, Y, sea, inside, sea_y, corr = heights(g)
    np.savez_compressed(OUT / "terrain_heights.npz", y=Y, sea_y=sea_y)
    vis = g["vis"]
    st = float(g["step"]); n = int(CH / st)
    (OUT / "terrain").mkdir(parents=True, exist_ok=True)
    chunks = []
    for i0 in range(0, Y.shape[0] - 1, n):
        for j0 in range(0, Y.shape[1] - 1, n):
            blkvis = vis[i0:i0 + n + 1, j0:j0 + n + 1]
            blksea = sea[i0:i0 + n + 1, j0:j0 + n + 1]
            # keep chunks that are seen, plus their land neighbours one chunk out (continuity of the skyline)
            nb = vis[max(0, i0 - n):i0 + 2 * n + 1, max(0, j0 - n):j0 + 2 * n + 1]
            if not nb.any() or blksea.all():
                continue
            cid = f"{int(X[0, j0])}_{int(Z[i0, 0])}"
            lods = {}
            for li, k in enumerate(LODS):
                m = chunk_mesh(X, Z, Y, sea, inside, i0, j0, n, k)
                if m is None:
                    break
                f = OUT / "terrain" / f"{cid}_lod{li}.glb"
                m.export(f)
                lods[f"lod{li}"] = {"file": f.name, "triangles": int(len(m.faces))}
            if not lods:
                continue
            x0, z0 = float(X[i0, j0]), float(Z[i0, j0])
            yy = Y[i0:i0 + n + 1, j0:j0 + n + 1]
            chunks.append({"id": cid, "bounds_xz": [x0, z0, x0 + CH, z0 + CH], "y_range": [round(float(yy.min()), 1), round(float(yy.max()), 1)],
                           "visible_share": round(float(blkvis.mean()), 3), "land_share": round(float(1 - blksea.mean()), 3),
                           "corridor": bool(corr[i0:i0 + n + 1, j0:j0 + n + 1].any()),
                           "distance_m": round(float(np.hypot(x0 + CH / 2 - 20, z0 + CH / 2 - 90))), "lods": lods})
    info = {"chunk_m": CH, "lod_post_spacing_m": [st * k for k in LODS], "skirt_m": 12.0, "sea_y": sea_y,
            "datum_offset_m": DATUM, "chunks": chunks,
            "triangles_by_lod": {f"lod{i}": sum(c["lods"].get(f"lod{i}", {}).get("triangles", 0) for c in chunks) for i in range(4)}}
    json.dump(info, open(OUT / "terrain/chunks.json", "w"), indent=1)
    print(len(chunks), "chunks", info["triangles_by_lod"])


if __name__ == "__main__":
    main()
