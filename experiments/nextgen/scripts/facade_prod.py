"""Production facade asset for one building (Step 16A), conventional game layout:
  masonry (stone, trim, fascia): sharp tileable texture on the model's own UVs (stone: the building's photo-derived
  rubble-masonry tile, 220 px/m; trim/fascia: the model's authored textures) x per-vertex photographed colour
  (COLOR_0: de-lit, white-balanced to a limestone reference, lighting casts removed) x baked geometric AO
  (occlusionTexture on TEXCOORD_1, a non-overlapping xatlas layout). Geometry = the model's own surfaces,
  subdivided to <= 0.5 m only so that the vertex colour can carry the photographed variation.
  other parts (glass, frames, iron, recess, roof, clock): the model's own geometry and authored PBR textures,
  colour-factor tinted to the photographed colour where the footage saw them.
Writes work/prod/<B>/<B>_lod0.glb and _lod1.glb (+ meta.json, maps)."""
import io
import json
import sys
import time

import cv2
import moderngl
import numpy as np
import trimesh
from PIL import Image

from common_ng import NG, CAMPUS, asset, load_local
from glb_writer import GLB
import facade_bake as fb

Image.MAX_IMAGE_PIXELS = None
LUMW = fb.LUMW
TILE_MEAN = 0.55            # linear mean of the neutralised tile textures; vertex colour = albedo / TILE_MEAN
CHROMA_PULL = 0.9           # share of each texel's hue replaced by the part's median hue (removes sky/sun casts)
LUM_GAMMA = 0.75            # compress photographed luminance variation (residual shading, grime)
ROUGH = {"stone": 0.9, "trim": 0.82, "fascia": 0.85}


def enc(arr, fmt="jpg", q=90):
    b = io.BytesIO(); im = Image.fromarray(arr)
    if fmt == "jpg":
        im.save(b, "JPEG", quality=q, optimize=True); return b.getvalue(), "image/jpeg"
    im.save(b, "PNG", optimize=True); return b.getvalue(), "image/png"


def srgb8(lin):
    return (np.clip(lin, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)


def subdivide(pos, faces, attrs, maxlen):
    """Midpoint subdivision (shared edge midpoints) until every edge <= maxlen. attrs: per-vertex arrays."""
    pos = pos.copy(); attrs = [a.copy() for a in attrs]
    for _ in range(8):
        e = np.stack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]], 1)
        L = np.linalg.norm(pos[e[..., 0]] - pos[e[..., 1]], axis=2)
        split = (L > maxlen).any(1)
        if not split.any():
            break
        fs = faces[split]
        es = np.sort(np.stack([fs[:, [0, 1]], fs[:, [1, 2]], fs[:, [2, 0]]], 1).reshape(-1, 2), 1)
        ue, inv = np.unique(es, axis=0, return_inverse=True)
        mid = len(pos) + np.arange(len(ue))
        pos = np.vstack([pos, (pos[ue[:, 0]] + pos[ue[:, 1]]) / 2])
        attrs = [np.vstack([a, (a[ue[:, 0]] + a[ue[:, 1]]) / 2]) for a in attrs]
        m = mid[inv.ravel()].reshape(-1, 3)
        a, b, c = fs[:, 0], fs[:, 1], fs[:, 2]
        ab, bc, ca = m[:, 0], m[:, 1], m[:, 2]
        new = np.vstack([np.column_stack([a, ab, ca]), np.column_stack([ab, b, bc]), np.column_stack([ca, bc, c]), np.column_stack([ab, bc, ca])])
        faces = np.vstack([faces[~split], new])
    return pos, faces, attrs


def smooth_colours(P, F, C, iters=6):
    """Vertex colours: weld coincident vertices (xatlas seams), then Laplacian-average over the surface graph.
    Removes chart-border and photo noise (rainbow chroma) while keeping the >1 m variation."""
    from scipy.sparse import coo_matrix, diags
    key = np.round(P * 200).astype(np.int64)
    _, w = np.unique(key, axis=0, return_inverse=True); w = w.ravel(); n = w.max() + 1
    Cw = np.zeros((n, 3)); np.add.at(Cw, w, C); Cw /= np.bincount(w, minlength=n)[:, None]
    Fw = w[F]
    i = np.concatenate([Fw[:, 0], Fw[:, 1], Fw[:, 2], Fw[:, 1], Fw[:, 2], Fw[:, 0]])
    j = np.concatenate([Fw[:, 1], Fw[:, 2], Fw[:, 0], Fw[:, 0], Fw[:, 1], Fw[:, 2]])
    A = coo_matrix((np.ones(len(i)), (i, j)), shape=(n, n)).tocsr(); A.data[:] = 1
    A = A + diags(np.ones(n)); Dinv = diags(1 / np.asarray(A.sum(1)).ravel()); M = Dinv @ A
    for _ in range(iters):
        Cw = M @ Cw
    return Cw[w]


def bilinear(img, uv):
    """img row 0 = v 0 (raster convention of proj3)."""
    H, W = img.shape[:2]
    x = np.clip(uv[:, 0] * W - 0.5, 0, W - 1.001); y = np.clip(uv[:, 1] * H - 0.5, 0, H - 1.001)
    x0 = x.astype(int); y0 = y.astype(int); fx = (x - x0)[:, None]; fy = (y - y0)[:, None]
    g = lambda yy, xx: img[yy, xx].reshape(len(uv), -1)
    return (g(y0, x0) * (1 - fx) * (1 - fy) + g(y0, x0 + 1) * fx * (1 - fy) + g(y0 + 1, x0) * (1 - fx) * fy + g(y0 + 1, x0 + 1) * fx * fy)


def tile_textures(b, kd, srcmat, out, size):
    """Neutralised, tileable masonry texture set. Returns (base sRGB, normal, rough) uint8 arrays, metres per repeat."""
    cands = [NG / f"work/tiles/{b}_{kd}", NG / f"work/tiles/BSC-021_{kd}"] if kd == "stone" else []
    td = next((c for c in cands if (c / "tile_color.png").exists()), None)
    if td is not None:
        info = json.load(open(td / "tile.json"))
        tc = (cv2.imread(str(td / "tile_color.png"))[:, :, ::-1].astype(np.float32) / 255) ** 2.2
        th = cv2.imread(str(td / "tile_height.png"), -1).astype(np.float32) / 65535
        m_rep = tc.shape[1] / info["px_per_m"]
        tc = cv2.resize(tc, (size, size), interpolation=cv2.INTER_AREA); th = cv2.resize(th, (size, size), interpolation=cv2.INTER_AREA)
        mean = tc.reshape(-1, 3).mean(0)
        l = tc @ LUMW; lm = l.mean()
        tc = tc / mean * TILE_MEAN
        tc = tc * ((lm + (l - lm) * 1.35) / np.maximum(l, 1e-4))[..., None]          # restore masonry contrast
        hp = th - fb.wrap_blur(th, size / m_rep * 0.25)
        hp = hp / (3 * hp.std() + 1e-6)
        hm = np.clip(hp, -1, 1) * 0.008                                               # +-8 mm relief
        gy, gx = np.gradient(fb.wrap_blur(hm, 0.7)); px = size / m_rep
        n = np.dstack([-gx * px, -gy * px, np.ones_like(gx)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
        rough = np.clip(ROUGH[kd] + 0.08 * (-hp), 0.6, 1.0)
        src = f"photo-derived tile {td.name} ({info.get('patches', 'patches')})"
    else:
        im = np.asarray(srcmat.baseColorTexture.convert("RGB"), np.float32) / 255
        tc = cv2.resize(im ** 2.2, (size, size), interpolation=cv2.INTER_AREA)
        tc = tc / tc.reshape(-1, 3).mean(0) * TILE_MEAN
        nt = getattr(srcmat, "normalTexture", None)
        n = cv2.resize(np.asarray(nt.convert("RGB"), np.float32) / 127.5 - 1, (size, size)) if nt is not None else np.dstack([np.zeros((size, size)), np.zeros((size, size)), np.ones((size, size))])
        n[..., :2] *= 0.6; n /= np.linalg.norm(n, axis=2, keepdims=True)                # authored relief toned down
        rough = np.full((size, size), ROUGH.get(kd, 0.85), np.float32)
        m_rep = None
        src = f"authored model texture {getattr(srcmat, 'name', '')} (neutralised)"
    base = srgb8(tc); nrm = ((n * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)
    orm = np.dstack([np.full_like(rough, 1.0), rough, np.zeros_like(rough)])
    Image.fromarray(base).save(out / f"{b}_{kd}_basecolor.jpg", quality=92)
    Image.fromarray(nrm).save(out / f"{b}_{kd}_normal.jpg", quality=94)
    return base, nrm, (orm * 255 + 0.5).astype(np.uint8), m_rep, src


def run(b):
    t0 = time.time()
    d3 = NG / "work/proj3" / b
    out = NG / "work/prod" / b; out.mkdir(parents=True, exist_ok=True)
    z = np.load(d3 / "photo_lin.npz"); ms = np.load(d3 / "mesh.npz")
    names = [str(x) for x in ms["names"]]; kinds = [n.split("_")[-1] for n in names]
    a = asset(f"arch-{b}"); apos = np.array(a["position"], float)
    srcparts = dict(load_local(a["url"], a["position"]))
    AUX = 2048
    lab8 = z["label"]; obs8 = z["obs"] & z["cover"]
    rgb8 = z["rgb"].astype(np.float32)
    o_s = cv2.resize(obs8.astype(np.float32), (AUX, AUX), interpolation=cv2.INTER_AREA)
    rgb = cv2.resize(rgb8 * obs8[..., None], (AUX, AUX), interpolation=cv2.INTER_AREA) / np.maximum(o_s[..., None], 1e-6)
    del rgb8
    lab = cv2.resize(lab8, (AUX, AUX), interpolation=cv2.INTER_NEAREST)
    cover = cv2.resize(z["cover"].astype(np.uint8), (AUX, AUX), interpolation=cv2.INTER_NEAREST) > 0
    obs = (o_s > 0.6) & cover
    ctx = moderngl.create_standalone_context()
    pos, F, uv = ms["pos"].astype(np.float64), ms["faces"], ms["uv"]
    vn = trimesh.Trimesh(pos, F, process=False).vertex_normals
    P, N, C = fb.raster_pos_nrm(ctx, uv, pos, vn, F, AUX)
    # de-light (luminance, edge-aware 3D) and white balance on the trim
    if obs.sum() > 2000:
        S = fb.illumination(P, N, C, rgb @ LUMW, obs)
        S = fb.fill_nearest(np.where(np.isnan(S), 0, S), ~np.isnan(S))
        delit = rgb / np.power(np.maximum(S, 1e-4), 0.85)[..., None]
    else:                                   # no usable footage: everything inferred
        obs[:] = False; delit = np.zeros_like(rgb)
    meds = {kinds[i]: np.median(delit[obs & (lab == i)], 0) for i in range(len(names)) if (obs & (lab == i)).sum() > 500}
    if "trim" in meds:
        ref = meds["trim"]
    elif obs.any():
        ref = np.median(delit[obs], 0) * (fb.TRIM_TARGET @ LUMW) / (np.median(delit[obs], 0) @ LUMW)
    else:
        ref = fb.TRIM_TARGET
    gain = fb.TRIM_TARGET / np.maximum(ref, 1e-6)
    delit *= gain; meds = {k: v * gain for k, v in meds.items()}
    default = {"stone": np.array([0.33, 0.31, 0.28]), "trim": fb.TRIM_TARGET, "fascia": np.array([0.40, 0.38, 0.34])}
    # colour map: hue pulled to the part median, luminance variation compressed, unobserved -> part median
    colmap = np.zeros_like(delit)
    alpha = cv2.GaussianBlur(cv2.erode(obs.astype(np.float32), np.ones((3, 3), np.uint8)), (0, 0), 1.5)
    for i, kd in enumerate(kinds):
        k = cover & (lab == i)
        med = meds.get(kd, default.get(kd, np.array([0.35, 0.33, 0.3])))
        Lm = float(med @ LUMW)
        c = delit[k]; L = np.maximum(c @ LUMW, 1e-4)
        hue = c / L[:, None]; hue = (1 - CHROMA_PULL) * hue + CHROMA_PULL * (med / Lm)
        L2 = Lm * (L / Lm) ** LUM_GAMMA
        ob = np.clip(L2[:, None] * hue, 0, 1)
        al = alpha[k][:, None]
        colmap[k] = ob * al + med * (1 - al)
    colmap = fb.fill_nearest(np.where(cover[..., None], colmap, 0), cover)
    # geometric AO on the xatlas layout
    occ = [m.triangles for nn, m in srcparts.items() if not nn.endswith("_glass")]
    c = json.loads((CAMPUS / "campus.json").read_text(encoding="utf-8"))
    lo, hi = pos.min(0) - 12, pos.max(0) + 12
    for nn, m in load_local(c["terrain"]["modelUrl"], [0, 0, 0]):
        cc = m.triangles_center
        occ.append(m.triangles[(cc[:, 0] > lo[0]) & (cc[:, 0] < hi[0]) & (cc[:, 2] > lo[2]) & (cc[:, 2] < hi[2])])
    ao = fb.ambient_occlusion(ctx, P, N, C, np.vstack(occ).reshape(-1, 3), ndir=96)
    ao = fb.fill_nearest(ao, C)
    ao = np.clip(cv2.GaussianBlur(ao, (0, 0), 0.8), 0.3, 1.0) ** 0.85
    ao_img = np.flipud((np.clip(ao, 0, 1) * 255 + 0.5).astype(np.uint8))
    Image.fromarray(np.dstack([ao_img] * 3)).save(out / f"{b}_masonry_ao.jpg", quality=92)
    Image.fromarray(np.flipud(srgb8(colmap))).save(out / f"{b}_masonry_colour_lowfreq.jpg", quality=92)
    print("maps", round(time.time() - t0), "s")
    meta = {"building": b, "position": apos.tolist(), "white_balance_gain_rgb": np.round(gain, 4).tolist(),
            "calibrated_albedo_medians_linear": {k: np.round(v, 4).tolist() for k, v in meds.items()},
            "observed_share_by_part": {n: round(float((obs & (lab == i)).sum() / max((cover & (lab == i)).sum(), 1)), 4) for i, n in enumerate(names)},
            "inferred": "unobserved masonry takes the part's photographed median colour; parts with no observation take a default limestone/rubble colour",
            "lods": {}, "observation": "observed" if obs.any() else "inferred (no footage reaches this building)"}
    for lod, (maxlen, tsize, aosz) in enumerate([(1.2, 1024, 2048), (3.0, 512, 1024)]):
        G = GLB()
        root = G.group(f"arch-{b}", extras={"assetId": f"arch-{b}", "lod": lod, "frame": "campus local metres; add asset position"})
        aod, aom = enc(np.asarray(Image.fromarray(ao_img).resize((aosz, aosz), Image.LANCZOS).convert("RGB")))
        ao_t = G.texture(f"{b}_masonry_ao_{aosz}", aod, aom, clamp=True)
        tris = 0
        for i, (n, kd) in enumerate(zip(names, kinds)):
            f = F[ms["label"] == i]
            used = np.unique(f); remap = np.full(len(pos), -1); remap[used] = np.arange(len(used))
            p2, f2, (uv2, ouv2) = subdivide(pos[used], remap[f], [uv[used], ms["orig_uv"][used]], maxlen * {"stone": 1.0, "fascia": 1.5}.get(kd, 2.5))
            n2 = trimesh.Trimesh(p2, f2, process=False).vertex_normals
            col = smooth_colours(p2, f2, bilinear(colmap, uv2), iters=8 if kd == "stone" else 4) / TILE_MEAN
            col = np.clip(col, 0, 1)
            base, nrm, orm, m_rep, src = tile_textures(b, kd, srcparts[n].visual.material, out, tsize)
            if m_rep is not None:
                mpu = float(np.sqrt(srcparts[n].area / max(1e-9, trimesh.Trimesh(np.column_stack([ms["orig_uv"][used], np.zeros(len(used))]), remap[f], process=False).area)))
                t_uv = ouv2 * (mpu / m_rep)
            else:
                t_uv = ouv2
            bt = G.texture(f"{b}_{kd}_basecolor_{tsize}", *enc(base, "jpg", 90))
            nt = G.texture(f"{b}_{kd}_normal_{tsize}", *enc(nrm, "jpg", 94))
            mt = G.texture(f"{b}_{kd}_orm_{tsize}", *enc(orm, "jpg", 92))
            src_name = getattr(srcparts[n].visual.material, "name", n)
            mat = G.material(f"{src_name}_photo", base=bt, mr=mt, normal=nt, occlusion=ao_t, occ_texcoord=1, roughness=1.0, metallic=0.0,
                             extras={"surface": kd, "texture_source": src, "vertex_colour": "photographed albedo / 0.55 (linear)",
                                     "observed_share": meta["observed_share_by_part"][n]})
            G.mesh(n, [{"pos": p2 - apos, "nrm": n2, "uv": np.column_stack([t_uv[:, 0], 1 - t_uv[:, 1]]),
                        "uv1": np.column_stack([uv2[:, 0], 1 - uv2[:, 1]]), "color": np.column_stack([col, np.ones(len(col))]),
                        "idx": f2, "material": mat}], parent=root)
            tris += len(f2)
        tints = fb.tint_parts(b, srcparts)
        for n, m in srcparts.items():
            if n in names:
                continue
            kd = n.split("_")[-1]; mt_ = m.visual.material; mname = getattr(mt_, "name", None) or n
            def tx(im, key, q=90):
                if im is None:
                    return None
                arr = np.asarray(im.convert("RGB"))
                if lod and arr.shape[0] > 512:
                    arr = np.asarray(Image.fromarray(arr).resize((arr.shape[1] // 2, arr.shape[0] // 2), Image.LANCZOS))
                return G.texture(f"{mname}_{key}_{arr.shape[0]}", *enc(arr, "jpg", q))
            base = tx(getattr(mt_, "baseColorTexture", None), "base")
            nor = tx(getattr(mt_, "normalTexture", None), "normal", 94)
            mr = tx(getattr(mt_, "metallicRoughnessTexture", None), "mr")
            oc = tx(getattr(mt_, "occlusionTexture", None), "ao")
            col = np.ones(4); note = "authored model material"
            if n in tints and kd in ("roof", "frame", "iron"):
                texmean = (np.asarray(mt_.baseColorTexture.convert("RGB"), np.float32).reshape(-1, 3).mean(0) / 255) ** 2.2
                tgt = tints[n] * gain
                Lt = float(tgt @ LUMW); lim = {"roof": (0.05, 0.22), "frame": (0.25, 0.75), "iron": (0.02, 0.10)}[kd]
                tgt = tgt * (np.clip(Lt, *lim) / max(Lt, 1e-6))
                col[:3] = np.clip(tgt / np.maximum(texmean, 1e-4), 0, 1.5); col[:3] /= max(1.0, col[:3].max())
                note = "authored model material, colour factor matched to the photographed colour"
            mat = G.material(mname, base=base, color=col, mr=mr, normal=nor, occlusion=oc,
                             metallic=float(getattr(mt_, "metallicFactor", 0) or 0),
                             roughness=float(mt_.roughnessFactor if getattr(mt_, "roughnessFactor", None) is not None else 1),
                             extras={"surface": kd, "note": note})
            uvm = getattr(m.visual, "uv", None)
            G.mesh(n, [{"pos": m.vertices - apos, "nrm": m.vertex_normals, "uv": None if uvm is None else np.column_stack([uvm[:, 0], 1 - uvm[:, 1]]),
                        "idx": m.faces, "material": mat}], parent=root)
            tris += len(m.faces)
        fn = out / f"{b}_lod{lod}.glb"
        sz = G.save(fn, scene_extras={"assetId": f"arch-{b}", "position": apos.tolist(), "lod": lod})
        meta["lods"][f"lod{lod}"] = {"file": fn.name, "bytes": sz, "triangles": tris, "masonry_max_edge_m": maxlen, "tile_px": tsize, "ao_px": aosz}
        print(fn.name, round(sz / 1e6, 1), "MB", tris, "tris")
    json.dump(meta, open(out / "meta.json", "w"), indent=1)
    return meta


if __name__ == "__main__":
    for b in sys.argv[1:]:
        run(b)
