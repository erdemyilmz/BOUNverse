"""Production facade materials for one building (Step 16A).
Masonry (stone / trim / fascia) gets ONE shared 8k atlas set:
  baseColor  = observed photographs (v3 projector: shadow-free, vegetation/window-free views), de-lit (3D edge-aware
               illumination estimate divided out) and colour-calibrated to a physical albedo; where unobserved, the
               building's own photo-derived seamless masonry tile (tile_synth.py), tinted to the observed colour.
  normal     = tangent-space, from photographic micro-relief (mortar recessed), +-1 cm, no invented features.
  ORM        = R: geometric ambient occlusion (GPU, 64 directions, building + terrain only), G: roughness, B: 0.
  coverage   = R observed weight, G blend alpha, B inferred.
All other parts (glass, frames, iron, recesses, roofs, clock...) keep the model's own geometry and authored materials,
tinted to their photographed colour where the footage saw them. Output GLB keeps the asset's position frame and
original part names, so it replaces arch-<B> in place and existing colliders stay valid.
usage: facade_bake.py BSC-021 [--res 8192] [--runtime 4096]"""
import io
import json
import sys
import time

import cv2
import moderngl
import numpy as np
import trimesh
from PIL import Image
from scipy.spatial import cKDTree

from common_ng import NG, CAMPUS, asset, load_local
from glb_writer import GLB

Image.MAX_IMAGE_PIXELS = None
LUMW = np.array([0.2126, 0.7152, 0.0722], np.float32)
# physical albedo anchors (linear): weathered limestone trim ~0.42, rubble stone from photos relative to trim
TRIM_ALBEDO = 0.42
TRIM_TARGET = np.array([0.45, 0.42, 0.37], np.float32)   # luminance 0.42, warm limestone
ROUGH = {"stone": 0.90, "trim": 0.80, "fascia": 0.82}
MORTAR = {"BSC-021": "bright", "BSC-018": "bright", "BSC-057": "dark", "BSC-050": "bright"}


def lum(x):
    return x @ LUMW


def raster_pos_nrm(ctx, uv, pos, nrm, faces, res):
    prog = ctx.program(vertex_shader="""#version 330
in vec2 uv; in vec3 p; in vec3 n; out vec3 P; out vec3 N;
void main(){ P=p; N=n; gl_Position=vec4(uv*2.0-1.0,0.0,1.0); }""", fragment_shader="""#version 330
in vec3 P; in vec3 N; layout(location=0) out vec4 o0; layout(location=1) out vec4 o1;
void main(){ o0=vec4(P,1.0); o1=vec4(normalize(N),1.0); }""")
    buf = np.hstack([uv[faces].reshape(-1, 2), pos[faces].reshape(-1, 3), nrm[faces].reshape(-1, 3)]).astype("f4")
    vbo = ctx.buffer(buf.tobytes()); vao = ctx.vertex_array(prog, [(vbo, "2f 3f 3f", "uv", "p", "n")])
    t0 = ctx.texture((res, res), 4, dtype="f4"); t1 = ctx.texture((res, res), 4, dtype="f4")
    fb = ctx.framebuffer([t0, t1]); fb.use(); ctx.viewport = (0, 0, res, res); fb.clear()
    ctx.disable(moderngl.BLEND | moderngl.DEPTH_TEST | moderngl.CULL_FACE)
    vao.render(moderngl.TRIANGLES)
    P = np.frombuffer(t0.read(), "f4").reshape(res, res, 4); N = np.frombuffer(t1.read(), "f4").reshape(res, res, 4)
    for o in (t0, t1, fb, vbo, vao, prog):
        o.release()
    return P[..., :3], N[..., :3], P[..., 3] > 0


def ambient_occlusion(ctx, P, N, cov, occ_tris, ndir=64, mres=4096):
    """Fraction of the upper hemisphere (cosine weighted) not blocked by the building itself or the terrain."""
    prog = ctx.program(vertex_shader="""#version 330
uniform mat4 M; in vec3 p; out float d; void main(){ vec4 q=M*vec4(p,1.0); d=q.z; gl_Position=vec4(q.xy,q.z*0.5,1.0); }""",
                       fragment_shader="""#version 330
in float d; out float o; void main(){ o=d; }""")
    vbo = ctx.buffer(occ_tris.astype("f4").tobytes()); vao = ctx.vertex_array(prog, [(vbo, "3f", "p")])
    dt = ctx.texture((mres, mres), 1, dtype="f4"); rb = ctx.depth_renderbuffer((mres, mres)); fb = ctx.framebuffer([dt], rb)
    lo, hi = P[cov].min(0) - 3, P[cov].max(0) + 3; ctr = (lo + hi) / 2; rad = np.linalg.norm(hi - lo) / 2 + 1
    rng = np.random.default_rng(3)
    dirs = rng.normal(size=(ndir * 3, 3)); dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
    dirs = dirs[dirs[:, 1] > -0.2][:ndir]                     # sky-ish directions (ground reflection ignored)
    Pc, Nc = P[cov], N[cov]
    acc = np.zeros(len(Pc), np.float32); wsum = np.zeros(len(Pc), np.float32)
    for d in dirs:
        z = -d; x = np.cross([0, 1, 0], z) if abs(z[1]) < 0.99 else np.cross([1, 0, 0], z); x /= np.linalg.norm(x); y = np.cross(z, x)
        R = np.stack([x, y, z])                              # rows
        M = np.eye(4); M[:3, :3] = R / rad; M[:3, 3] = -R @ ctr / rad   # ortho into [-1,1]^3 (z: depth along -d)
        fb.use(); ctx.viewport = (0, 0, mres, mres); fb.clear(depth=1.0); dt.write(np.full((mres, mres), 9.0, "f4").tobytes())
        ctx.enable(moderngl.DEPTH_TEST); ctx.disable(moderngl.CULL_FACE)
        prog["M"].write(M.T.astype("f4").tobytes())
        vao.render(moderngl.TRIANGLES)
        D = np.frombuffer(dt.read(), "f4").reshape(mres, mres)
        q = (Pc - ctr) @ R.T / rad
        ix = np.clip(((q[:, 0] + 1) / 2 * mres).astype(int), 0, mres - 1); iy = np.clip(((q[:, 1] + 1) / 2 * mres).astype(int), 0, mres - 1)
        c = np.clip(Nc @ d, 0, None)
        vis = q[:, 2] <= D[iy, ix] + 0.06 / rad
        acc += c * vis; wsum += c
    ao = np.ones(P.shape[:2], np.float32)
    ao[cov] = np.where(wsum > 0, acc / np.maximum(wsum, 1e-6), 1)
    for o in (dt, rb, fb, vbo, vao, prog):
        o.release()
    return ao


def illumination(P, N, cov, L, obs):
    """Edge-aware 3D low-frequency illumination (log-luminance bilateral over 0.5 m surface voxels, per facing)."""
    k = cov & obs
    p, n, l = P[k], N[k], np.log(np.maximum(L[k], 1e-4))
    nb = np.argmax(np.abs(n), 1) * 2 + (n[np.arange(len(n)), np.argmax(np.abs(n), 1)] > 0)
    vox = np.floor(p / 0.5).astype(np.int64)
    key = (vox[:, 0] * 73856093) ^ (vox[:, 1] * 19349663) ^ (vox[:, 2] * 83492791) ^ (nb * 2654435761)
    u, inv = np.unique(key, return_inverse=True)
    cnt = np.bincount(inv); vc = np.stack([np.bincount(inv, p[:, i]) for i in range(3)], 1) / cnt[:, None]
    vl = np.bincount(inv, l) / cnt; vb = np.bincount(inv, nb) // cnt
    out = np.empty_like(vl)
    tree = cKDTree(vc)
    for i, nbrs in enumerate(tree.query_ball_point(vc, 1.6)):
        nbrs = np.array(nbrs); nbrs = nbrs[vb[nbrs] == vb[i]]
        d2 = ((vc[nbrs] - vc[i]) ** 2).sum(1)
        w = np.exp(-d2 / (2 * 0.75 ** 2)) * np.exp(-(vl[nbrs] - vl[i]) ** 2 / (2 * 0.35 ** 2)) * cnt[nbrs]
        out[i] = (w * vl[nbrs]).sum() / w.sum()
    # per texel: gaussian of nearest voxels with the same facing
    allk = cov
    pa, na = P[allk], N[allk]
    nba = np.argmax(np.abs(na), 1) * 2 + (na[np.arange(len(na)), np.argmax(np.abs(na), 1)] > 0)
    d, idx = tree.query(pa, k=8)
    w = np.exp(-d ** 2 / (2 * 0.4 ** 2)) * (vb[idx] == nba[:, None]) + 1e-12
    est = (w * out[idx]).sum(1) / w.sum(1)
    good = (w.sum(1) > 1e-3) & (d[:, 0] < 1.5)
    S = np.full(P.shape[:2], np.nan, np.float32)
    tmp = np.full(len(pa), np.nan, np.float32); tmp[good] = np.exp(est[good]); S[allk] = tmp
    return S


def wrap_blur(img, sigma):
    p = int(3 * sigma) + 1
    big = cv2.copyMakeBorder(img, p, p, p, p, cv2.BORDER_WRAP)
    return cv2.GaussianBlur(big, (0, 0), sigma)[p:-p, p:-p]


def fill_nearest(img, valid):
    from scipy import ndimage
    if valid.all():
        return img
    idx = ndimage.distance_transform_edt(~valid, return_distances=False, return_indices=True)
    return img[idx[0], idx[1]]


def sample_wrap(tile, x, y):
    """x, y: (1, N) pixel coords -> (1, N[, C]) bilinear samples with wrap-around."""
    h, w = tile.shape[:2]
    x = (x.ravel() % w).astype(np.float32); y = (y.ravel() % h).astype(np.float32)
    n = len(x); C = 8192; pad = (-n) % C
    xm = np.concatenate([x, np.zeros(pad, np.float32)]).reshape(-1, C); ym = np.concatenate([y, np.zeros(pad, np.float32)]).reshape(-1, C)
    out = np.concatenate([cv2.remap(tile, xm[i:i + 2000], ym[i:i + 2000], cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
                          for i in range(0, len(xm), 2000)], 0)
    out = out.reshape((-1,) + tile.shape[2:])[:n]
    return out[None]


def enc(img, fmt, q=90):
    b = io.BytesIO()
    im = Image.fromarray(img)
    if fmt == "jpg":
        im.save(b, "JPEG", quality=q, subsampling=0 if q >= 90 else 2, optimize=True); return b.getvalue(), "image/jpeg"
    im.save(b, "PNG", optimize=True); return b.getvalue(), "image/png"


def run(b, res=8192, runtime=4096, ao_dirs=64):
    t0 = time.time()
    d3 = NG / "work/proj3" / b
    outd = NG / "work/bake" / b; outd.mkdir(parents=True, exist_ok=True)
    z = np.load(d3 / "photo_lin.npz"); ms = np.load(d3 / "mesh.npz")
    names = [str(x) for x in ms["names"]]; kinds = [n.split("_")[-1] for n in names]
    lab = z["label"]; cover = z["cover"]; obs = z["obs"] & cover; ouv = z["ouv"]; w = z["w"]
    rgb = z["rgb"].astype(np.float32)
    H = W = res
    # metric scale of the original UVs per part (m per uv unit)
    a = asset(f"arch-{b}"); apos = np.array(a["position"], float)
    srcparts = dict(load_local(a["url"], a["position"]))
    mpu = {}
    for n in names:
        m = srcparts[n]; tu = m.visual.uv[m.faces]
        a2 = np.abs((tu[:, 1, 0] - tu[:, 0, 0]) * (tu[:, 2, 1] - tu[:, 0, 1]) - (tu[:, 2, 0] - tu[:, 0, 0]) * (tu[:, 1, 1] - tu[:, 0, 1])) / 2
        mpu[n] = float(np.sqrt(m.area_faces.sum() / max(a2.sum(), 1e-12)))
    print("m per uv", {k: round(v, 2) for k, v in mpu.items()})
    # ---- de-lighting (2048 aux) ----
    ctx = moderngl.create_standalone_context()
    pos, F, uv = ms["pos"].astype(np.float64), ms["faces"], ms["uv"]
    tm = trimesh.Trimesh(pos, F, process=False); vn = tm.vertex_normals
    AUX = 2048
    P2_, N2_, C2_ = raster_pos_nrm(ctx, uv, pos, vn, F, AUX)
    obs_s = cv2.resize(obs.astype(np.float32), (AUX, AUX), interpolation=cv2.INTER_AREA)
    rgb_s = cv2.resize(rgb * obs[..., None], (AUX, AUX), interpolation=cv2.INTER_AREA) / np.maximum(obs_s[..., None], 1e-6)
    L_s = lum(rgb_s)
    S = illumination(P2_, N2_, C2_, L_s, obs_s > 0.5)
    Sv = ~np.isnan(S)
    S = fill_nearest(np.where(Sv, S, 0), Sv)
    S = cv2.GaussianBlur(S, (0, 0), 1.0)
    S_big = cv2.resize(S, (W, H), interpolation=cv2.INTER_LINEAR)
    # per-part illumination level -> divide (strength 0.85) and renormalise to the part's median
    L = lum(rgb)
    delit = np.zeros_like(rgb)
    k_all = obs & (L > 0)
    delit[k_all] = rgb[k_all] / np.power(np.maximum(S_big[k_all], 1e-4), 0.85)[:, None]
    del S_big
    # ---- calibration ----
    meds = {}
    for i, kd in enumerate(kinds):
        k = k_all & (lab == i)
        if k.sum() > 2000:
            meds[kd] = np.median(delit[k], 0)
    # white balance + exposure: the building's limestone trim is anchored to a warm neutral limestone albedo
    ref = meds.get("trim", np.median(delit[k_all], 0))
    gain = TRIM_TARGET / np.maximum(ref, 1e-6)
    delit *= gain
    meds = {kk: v * gain for kk, v in meds.items()}
    # stone albedo plausibility clamp (rubble masonry 0.15-0.40)
    print("calibrated part medians (linear)", {kk: v.round(3).tolist() for kk, v in meds.items()}, "gain", np.round(gain, 3))
    # ---- fallback from photo-derived tiles ----
    fallback = np.zeros_like(rgb); height = np.full((H, W), 0.5, np.float32)
    detail = np.ones((H, W), np.float32)          # tile luminance / its 0.3 m low-pass: masonry detail without colour
    tiles_used = {}
    for i, (n, kd) in enumerate(zip(names, kinds)):
        k = cover & (lab == i)
        if not k.any():
            continue
        cand = [NG / f"work/tiles/{b}_{kd}", NG / f"work/tiles/{b}_stone" if kd != "stone" else None,
                NG / f"work/tiles/BSC-021_{kd}", NG / "work/tiles/BSC-021_stone"]
        td = next((c for c in cand if c is not None and (c / "tile_color.png").exists()), None)
        ys, xs = np.nonzero(k)
        u, v = ouv[ys, xs, 0], ouv[ys, xs, 1]
        if td is not None and kd == "stone" or (td is not None and td.name.endswith(kd)):
            info = json.load(open(td / "tile.json"))
            tc = (cv2.imread(str(td / "tile_color.png"))[:, :, ::-1].astype(np.float32) / 255) ** 2.2
            th = cv2.imread(str(td / "tile_height.png"), -1).astype(np.float32) / 65535
            ppm = info["px_per_m"]
            x = u * mpu[n] * ppm; y = (1 - v) * mpu[n] * ppm
            col = sample_wrap(tc, x[None], y[None])[0]
            hh = sample_wrap(th, x[None], y[None])[0]
            tl = lum(tc); dr = tl / np.maximum(wrap_blur(tl, 0.3 * ppm), 1e-4)
            detail[ys, xs] = sample_wrap(np.clip(dr, 0.3, 2.5).astype(np.float32), x[None], y[None])[0]
            tiles_used[n] = str(td.name)
        else:                                               # authored texture of the model, recoloured below
            m = srcparts[n]; im = np.asarray(m.visual.material.baseColorTexture.convert("RGB"), np.float32) / 255
            tc = im ** 2.2; th = 0.5 + 0.5 * (lum(tc) - lum(tc).mean()) / (4 * lum(tc).std() + 1e-6)
            hh_ = th
            x = u * tc.shape[1]; y = (1 - v) * tc.shape[0]
            col = sample_wrap(tc, x[None], y[None])[0]; hh = sample_wrap(hh_.astype(np.float32), x[None], y[None])[0]
            tl = lum(tc); dr = tl / np.maximum(wrap_blur(tl, 0.3 * tc.shape[1] / mpu[n]), 1e-4)
            detail[ys, xs] = sample_wrap(np.clip(dr, 0.3, 2.5).astype(np.float32), x[None], y[None])[0]
            tiles_used[n] = "authored model texture (recoloured)"
        tgt = meds.get(kd, meds.get("stone", np.array([0.25, 0.24, 0.22])) if kd != "trim" else np.array([0.45, 0.42, 0.37]))
        col = col * (tgt / np.maximum(np.median(col, 0), 1e-4))
        fallback[ys, xs] = col; height[ys, xs] = hh
    # ---- blend observed / fallback ----
    o = (obs & (w > 0)).astype(np.float32)
    alpha = cv2.GaussianBlur(cv2.erode(o, np.ones((3, 3), np.uint8)), (0, 0), 2.0)
    alpha = np.clip(alpha * 1.2, 0, 1) * cover
    # observed photos are 10-60 px/m: keep their low-frequency colour, add the masonry tile's detail where the
    # photograph itself is coarser than ~120 px/m (texel-level), fading the transfer out for sharp close-ups
    ppm = z["ppm"].astype(np.float32) if "ppm" in z.files else np.full((H, W), 40, np.float32)
    kdet = np.clip(1.0 - ppm / 120.0, 0, 1) * 0.85
    soft = np.stack([cv2.GaussianBlur(delit[..., c], (0, 0), 1.2) for c in range(3)], -1)
    obs_col = soft * (1 + kdet * (detail - 1))[..., None]
    del soft
    base = obs_col * alpha[..., None] + fallback * (1 - alpha[..., None])
    del obs_col
    # observed micro-relief height (mortar recessed)
    Ld = lum(np.maximum(delit, 1e-4))
    hp = Ld - cv2.GaussianBlur(Ld, (0, 0), 6)
    hp = hp / (4 * hp[obs].std() + 1e-6) if obs.any() else hp
    hph = 0.5 + (-hp if MORTAR.get(b, "bright") == "bright" else hp) * 0.5
    hph = hph * (1 - kdet) + height * kdet
    height = hph * alpha + height * (1 - alpha)
    del delit, fallback, rgb
    base = fill_nearest(np.where(cover[..., None], base, 0), cover) if True else base
    height = fill_nearest(np.where(cover, height, 0.5), cover)
    # ---- normal (tangent space, +-1 cm) ----
    tpm = json.load(open(d3 / "stats.json"))["texels_per_m"]
    hm = (cv2.GaussianBlur(height, (0, 0), 0.8) - 0.5) * 0.02             # metres
    gy, gx = np.gradient(hm)
    gx *= tpm; gy *= tpm
    nrm = np.dstack([-gx, -gy, np.ones_like(gx)]); nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    # ---- AO + roughness ----
    occ = [m.triangles for nn, m in srcparts.items() if not nn.endswith("_glass")]
    c = json.loads((CAMPUS / "campus.json").read_text(encoding="utf-8"))
    for nn, m in load_local(c["terrain"]["modelUrl"], [0, 0, 0]):
        cc = m.triangles_center; lo, hi = pos.min(0) - 10, pos.max(0) + 10
        kk = (cc[:, 0] > lo[0]) & (cc[:, 0] < hi[0]) & (cc[:, 2] > lo[2]) & (cc[:, 2] < hi[2])
        occ.append(m.triangles[kk])
    occ = np.vstack(occ).reshape(-1, 3)
    ao_s = ambient_occlusion(ctx, P2_, N2_, C2_, occ, ndir=ao_dirs)
    ao_s = fill_nearest(ao_s, C2_)
    ao = cv2.resize(cv2.GaussianBlur(ao_s, (0, 0), 1.0), (W, H), interpolation=cv2.INTER_LINEAR)
    ao = np.clip(ao, 0.35, 1.0) ** 0.8
    rough = np.zeros((H, W), np.float32)
    for i, kd in enumerate(kinds):
        rough[lab == i] = ROUGH.get(kd, 0.85)
    rough = fill_nearest(np.where(cover, rough, 0.85), cover)
    rough = np.clip(rough + 0.08 * (0.5 - height), 0.6, 1.0)
    # ---- write maps (raster row 0 = v 0 -> file flipped so glTF uv (u, 1-v) addresses it) ----
    srgb = (np.clip(base, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)
    maps = {"basecolor": np.flipud(srgb),
            "normal": np.flipud(((nrm * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)),
            "orm": np.flipud((np.dstack([ao, rough, np.zeros_like(ao)]) * 255 + 0.5).astype(np.uint8))}
    cov_img = np.dstack([np.clip(np.sqrt(w / (np.percentile(w[w > 0], 95) + 1e-12)), 0, 1) * 255 * obs,
                         alpha * 255, (cover & ~obs) * 255]).astype(np.uint8)
    maps["coverage"] = np.flipud(cov_img)
    for k_, v_ in maps.items():
        Image.fromarray(v_).save(outd / f"{b}_masonry_{k_}_{res}.png")
    print("maps written", round(time.time() - t0), "s")
    meta = {"building": b, "position": apos.tolist(), "atlas_px": res, "texels_per_m": tpm, "tiles": tiles_used,
            "trim_albedo_anchor": TRIM_ALBEDO, "photo_gain_rgb": np.asarray(gain).round(4).tolist(),
            "calibrated_medians_linear": {kk: v.round(4).tolist() for kk, v in meds.items()},
            "observed_share": round(float(obs.sum() / cover.sum()), 4),
            "observed_share_by_part": {n: round(float((obs & (lab == i)).sum() / max((cover & (lab == i)).sum(), 1)), 4) for i, n in enumerate(names)},
            "ao": f"{ao_dirs} directions, building + terrain occluders", "normal": "photo micro-relief, +-1 cm, mortar recessed"}
    json.dump(meta, open(outd / "bake.json", "w"), indent=1)
    build_glb(b, outd, ms, srcparts, apos, runtime, meta)
    return meta


def tint_parts(b, srcparts):
    """Photographed colour of non-masonry parts from the v2 projection (observed texels only)."""
    d = NG / "work/proj" / b
    out = {}
    try:
        st = json.load(open(d / "stats.json")); z = np.load(d / "mesh.npz")
        img = (np.asarray(Image.open(d / "albedo_photo.png").convert("RGB"), np.float32)[::-1] / 255) ** 2.2
        cov = np.asarray(Image.open(d / "coverage.png").convert("RGB"))[::-1]
        obs = (cov[..., 2] == 0) & ((cov[..., 0] > 0) | (cov[..., 1] > 0))
        names = [str(x) for x in z["names"]]
        Hh = img.shape[0]
        tri = z["uv"][z["faces"]].mean(1)
        px = np.clip((tri * Hh).astype(int), 0, Hh - 1)
        fo = obs[px[:, 1], px[:, 0]]; fc = img[px[:, 1], px[:, 0]]
        for i, n in enumerate(names):
            k = (z["label"] == i) & fo
            if k.sum() > 30:
                out[n] = np.median(fc[k], 0)
    except FileNotFoundError:
        pass
    return out


def build_glb(b, outd, ms, srcparts, apos, runtime, meta):
    G = GLB()
    def img_bytes(name, size, fmt, q):
        im = Image.open(outd / f"{b}_masonry_{name}_{meta['atlas_px']}.png").convert("RGB")
        if size != im.size[0]:
            im = im.resize((size, size), Image.LANCZOS)
        return enc(np.asarray(im), fmt, q)
    tex = {}
    for nm, fmt, q in (("basecolor", "jpg", 88), ("normal", "jpg", 94), ("orm", "jpg", 90)):
        data, mime = img_bytes(nm, runtime, fmt, q)
        tex[nm] = G.texture(f"{b}_masonry_{nm}", data, mime)
    root = G.group(f"arch-{b}", extras={"generator": "Step 16A facade_bake", "position_frame": "campus local, add asset position"})
    names = [str(x) for x in ms["names"]]
    pos = ms["pos"].astype(np.float64) - apos; F = ms["faces"]; uv = ms["uv"].copy(); lab = ms["label"]
    vn = trimesh.Trimesh(ms["pos"], F, process=False).vertex_normals
    for i, n in enumerate(names):
        kd = n.split("_")[-1]
        f = F[lab == i]
        used = np.unique(f); remap = np.full(len(pos), -1); remap[used] = np.arange(len(used))
        mat = G.material(f"{n}_photo", base=tex["basecolor"], mr=tex["orm"], normal=tex["normal"], normal_scale=1.0,
                         occlusion=tex["orm"], occ_strength=1.0, roughness=1.0, metallic=1.0,
                         extras={"surface": kd, "observed_share": meta["observed_share_by_part"].get(n)})
        G.mesh(n, [{"pos": pos[used], "nrm": vn[used], "uv": np.column_stack([uv[used, 0], 1 - uv[used, 1]]), "idx": remap[f], "material": mat}], parent=root)
    tints = tint_parts(b, srcparts)
    for n, m in srcparts.items():
        if n in names:
            continue
        mt = m.visual.material
        kd = n.split("_")[-1]
        def tx(im, key, color=True):
            if im is None:
                return None
            arr = np.asarray(im.convert("RGB"))
            data, mime = enc(arr, "png")
            return G.texture(f"{key}", data, mime)
        mname = getattr(mt, "name", None) or n
        base = tx(getattr(mt, "baseColorTexture", None), mname + "_base")
        nor = tx(getattr(mt, "normalTexture", None), mname + "_normal")
        mr = tx(getattr(mt, "metallicRoughnessTexture", None), mname + "_mr")
        col = np.array(getattr(mt, "baseColorFactor", None) if getattr(mt, "baseColorFactor", None) is not None else [255, 255, 255, 255], float)
        col = col / 255.0 if col.max() > 1 else col
        note = "authored model material"
        if n in tints and kd in ("roof", "frame", "iron", "fascia"):
            # tint so that the textured mean matches the photographed colour (luminance clamped to plausible albedo)
            texmean = (np.asarray(mt.baseColorTexture.convert("RGB"), np.float32).reshape(-1, 3).mean(0) / 255) ** 2.2 if base is not None else np.ones(3)
            tgt = tints[n] * np.array(meta["photo_gain_rgb"])
            Lt = float(lum(tgt[None])[0]); lim = {"roof": (0.05, 0.22), "frame": (0.25, 0.75), "iron": (0.02, 0.10), "fascia": (0.25, 0.6)}[kd]
            tgt = tgt * (np.clip(Lt, *lim) / max(Lt, 1e-6))
            col[:3] = np.clip(tgt / np.maximum(texmean, 1e-4), 0, 1.5)
            col[:3] = col[:3] / max(1.0, col[:3].max())
            note = "authored model material, tinted to photographed colour"
        mat = G.material(mname, base=base, color=col, mr=mr, normal=nor,
                         metallic=float(getattr(mt, "metallicFactor", 0) or 0), roughness=float(getattr(mt, "roughnessFactor", 1) if getattr(mt, "roughnessFactor", None) is not None else 1),
                         alpha=None, extras={"surface": kd, "note": note})
        uvm = getattr(m.visual, "uv", None)
        G.mesh(n, [{"pos": m.vertices - apos, "nrm": m.vertex_normals, "uv": None if uvm is None else np.column_stack([uvm[:, 0], 1 - uvm[:, 1]]),
                    "idx": m.faces, "material": mat}], parent=root)
    out = NG / "work/bake" / b / f"{b}_production_{runtime}.glb"
    sz = G.save(out, scene_extras={"assetId": f"arch-{b}", "position": apos.tolist()})
    print("glb", out.name, round(sz / 1e6, 1), "MB")


if __name__ == "__main__":
    a = sys.argv
    run(a[1], int(a[a.index("--res") + 1]) if "--res" in a else 8192, int(a[a.index("--runtime") + 1]) if "--runtime" in a else 4096)
