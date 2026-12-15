"""Facade projector v3 (production): photographic masonry only.
Target = the stone / trim / fascia parts of one architecture asset (windows, frames, glass, iron, roofs, recesses
are NOT photo-projected: they keep their own modelled geometry and materials, so misregistered window imagery can
never be painted onto walls).
Per sample rejection (on top of v2's visibility, sky/person masks, grazing/distance limits):
  - vegetation: green-dominant samples (trees, hedges, ivy) -> the wall behind is taken from other views or falls back
  - window imagery / deep openings: samples darker than MINLUM x the building's masonry median
  - shadowed views: pass 1b keeps only samples >= 0.6 x the pass-1 mean luminance at that texel, so where one video
    saw the wall in sun and another in shade, the sunlit (shadow-free) views win; pass 2 = consistency vs pass 1b.
Outputs work/proj3/<B>/: photo_lin.npz (float16 linear RGB, weight, views), aux.npz (2048: position, normal, label),
mesh.npz (positions, faces, atlas uv, original uv, label, part names), stats.json.
usage: project3.py BSC-021 [--res 8192] [--align] [--tm-only] [--tag NAME]"""
import json
import sys
import time

import cv2
import moderngl
import numpy as np

import project as P2
from common_ng import NG, asset, load_local, local_to_colmap, g

OUT = NG / "work/proj3"
MASONRY = ("stone", "trim", "fascia", "masonry", "cornice")
MINLUM = 0.30

FS3 = """#version 330
uniform mat3 R; uniform vec3 T; uniform vec4 K; uniform vec2 WH; uniform vec3 gain; uniform float season;
uniform sampler2D img; uniform sampler2D dep; uniform sampler2D msk; uniform sampler2D ref; uniform int mode;
uniform float tau; uniform float pw; uniform float m2u; uniform float maxd; uniform float mincos; uniform float minlum;
in vec3 P; in vec3 N; layout(location=0) out vec4 o0; layout(location=1) out vec4 o1;
float lum(vec3 c){ return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
void main(){
  vec3 c = R*P + T;
  o0 = vec4(0.0); o1 = vec4(0.0);
  if (c.z < 0.5*m2u) return;
  vec2 px = vec2(K.x*c.x/c.z + K.z, K.y*c.y/c.z + K.w);
  if (px.x < 2.0 || px.y < 2.0 || px.x > WH.x-3.0 || px.y > WH.y-3.0) return;
  vec2 st = px / WH;
  float d = texture(dep, st).r;
  if (d <= 0.0 || abs(d - c.z) > 0.02*c.z + 0.15*m2u) return;
  if (texture(msk, st).r < 0.5) return;
  vec3 cam = -transpose(R)*T; vec3 v = normalize(cam - P);
  float cosang = dot(normalize(N), v);
  if (cosang < mincos || c.z/m2u > maxd) return;
  float ppm = K.x*cosang/(c.z/m2u);
  float edge = clamp(min(min(px.x, WH.x-px.x), min(px.y, WH.y-px.y)) / 60.0, 0.0, 1.0);
  float w = pow(ppm, pw) * season * edge;
  vec3 col = pow(texture(img, st).rgb, vec3(2.2)) * gain;
  bool green = (col.g > 1.02*col.r && col.g > 1.10*col.b && (col.g - min(col.r, col.b)) > 0.010) || (col.g > 1.08*col.r && col.g > 0.95*col.b);
  if (mode == 0) { if (green) return; o0 = vec4(col*w, w); o1 = vec4(0.0, 0.0, 0.0, 1.0); return; }
  vec4 r = texture(ref, gl_FragCoord.xy / vec2(textureSize(ref, 0)));
  vec3 m = r.a > 0.0 ? r.rgb / r.a : vec3(0.0);
  if (mode == 1) { if (r.a <= 0.0 || green) return; vec3 c0 = col/gain; o0 = vec4(c0*m*w, w); o1 = vec4(c0*c0*w, 1.0); return; }
  if (green || lum(col) < minlum) return;
  if (mode == 3) { if (r.a > 0.0 && lum(col) < 0.6*lum(m)) return; o0 = vec4(col*w, w); o1 = vec4(1.0, 0.0, 0.0, 0.0); return; }
  if (r.a > 0.0 && (length(col - m) > tau*max(1.0, lum(m)/0.25) || lum(col) < 0.7*lum(m))) return;
  float L = lum(col);
  o0 = vec4(col*w, w); o1 = vec4(1.0, w*L*L, w*L, w*ppm);
}"""


def masonry_parts(b):
    a = asset(f"arch-{b}")
    allp = load_local(a["url"], a["position"])
    tgt = [(n, m) for n, m in allp if n.split("_")[-1].lower() in MASONRY]
    return tgt, allp, np.array(a["position"], float)


def run(b, res=8192, align=False, tm_only=False, tag=None, pw=4.0):
    out = OUT / (tag or b); out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    parts, allp, apos = masonry_parts(b)
    U = P2.unwrap(parts, res)
    P_loc = U["pos"]; F = U["faces"]
    Tinv = np.eye(4)
    if align:
        T = np.array(json.load(open(NG / f"work/align/{b}.json"))["T_photo_to_model"]); Tinv = np.linalg.inv(T)
    P_photo = P_loc @ Tinv[:3, :3].T + Tinv[:3, 3]
    Pc = local_to_colmap(P_photo)
    tri = Pc[F]
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12
    uvs = U["uv"][F].reshape(-1, 2); pos = tri.reshape(-1, 3); nrm = np.repeat(fn, 3, axis=0)
    cams = P2.read_cams()
    if tm_only:
        cams = [c for c in cams if c["season"] == "TM"]
    lo, hi = Pc.min(0), Pc.max(0); s = g.world()["scale"]
    cams = [c for c in cams if np.linalg.norm(np.maximum(0, np.maximum(lo - c["C"], c["C"] - hi))) * s < 80]
    gpu = P2.GPU(); gpu.near, gpu.far = 0.3 / s, 500.0 / s
    gpu.pa = gpu.ctx.program(vertex_shader=P2.VS_UV, fragment_shader=FS3)
    occ = P2.occluder_soup()
    occ = occ @ Tinv[:3, :3].T + Tinv[:3, 3]
    gpu.set_occluders(local_to_colmap(occ))
    gpu.set_target(uvs, pos, nrm)
    W = H = res
    acc0 = gpu.ctx.texture((W, H), 4, dtype="f4"); acc1 = gpu.ctx.texture((W, H), 4, dtype="f4")
    fbo = gpu.ctx.framebuffer([acc0, acc1])
    small = 1024
    s0 = gpu.ctx.texture((small, small), 4, dtype="f4"); s1 = gpu.ctx.texture((small, small), 4, dtype="f4")
    sfbo = gpu.ctx.framebuffer([s0, s1])
    minlum = [0.0]

    def load(c):
        im = cv2.imread(str(P2.WS / "images" / c["name"]))[:, :, ::-1].copy()
        mk = cv2.imread(str(P2.WS / "masks" / (c["name"] + ".png")), 0)
        it = gpu.ctx.texture((c["w"], c["h"]), 3, im.tobytes(), alignment=1); it.filter = (moderngl.LINEAR, moderngl.LINEAR)
        mt = gpu.ctx.texture((c["w"], c["h"]), 1, mk.tobytes(), alignment=1)
        return it, mt

    def accumulate(fb, wh, mode, gains, ref_tex=None):
        fb.use(); gpu.ctx.viewport = (0, 0, wh, wh); fb.clear(0, 0, 0, 0)
        sums = []
        for i, c in enumerate(cams):
            dt = gpu.depth(c)
            fb.use(); gpu.ctx.viewport = (0, 0, wh, wh)
            gpu.ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE); gpu.ctx.enable(moderngl.BLEND); gpu.ctx.blend_func = (moderngl.ONE, moderngl.ONE)
            it, mt = load(c); p = gpu.pa
            P2.GPU._uni(p, c)
            p["gain"].value = tuple(gains[i]); p["season"].value = P2.SEASON[c["season"]]
            p["mode"].value = mode; p["tau"].value = P2.TAU; p["pw"].value = pw; p["m2u"].value = 1.0 / s
            p["maxd"].value = 60.0; p["mincos"].value = 0.22; p["minlum"].value = minlum[0]
            it.use(0); dt.use(1); mt.use(2); p["img"].value = 0; p["dep"].value = 1; p["msk"].value = 2
            if ref_tex is not None:
                ref_tex.use(3); p["ref"].value = 3
            if mode == 1:
                fb.clear(0, 0, 0, 0); gpu.vao_t.render(moderngl.TRIANGLES)
                a = np.frombuffer(fb.color_attachments[0].read(), "f4").reshape(-1, 4).sum(0)
                bb = np.frombuffer(fb.color_attachments[1].read(), "f4").reshape(-1, 4).sum(0)
                sums.append((a, bb))
            else:
                gpu.vao_t.render(moderngl.TRIANGLES)
            it.release(); mt.release()
        return sums

    def tex_of(a, wh):
        t = gpu.ctx.texture((wh, wh), 4, a.read(), dtype="f4"); t.filter = (moderngl.NEAREST, moderngl.NEAREST); return t

    gains = np.ones((len(cams), 3))
    for rnd in range(2):
        accumulate(sfbo, small, 0, gains)
        ref = tex_of(s0, small)
        sums = accumulate(sfbo, small, 1, gains, ref)
        for i, (a, bb) in enumerate(sums):
            if a[3] > 1e-6 and bb[3] > 400:
                gains[i] = np.clip(a[:3] / np.maximum(bb[:3], 1e-9), 0.5, 2.0)
        tm = [i for i, c in enumerate(cams) if c["season"] == "TM"] or list(range(len(cams)))
        gains /= np.median(gains[tm], axis=0); ref.release()
    accumulate(fbo, W, 0, gains)                                              # pass 1
    A1 = np.frombuffer(acc0.read(), "f4").reshape(H, W, 4)
    w1 = A1[..., 3] > 0
    L1 = (A1[..., :3] / np.maximum(A1[..., 3:], 1e-12)) @ np.array([0.2126, 0.7152, 0.0722])
    med = float(np.median(L1[w1])); minlum[0] = MINLUM * med
    ref1 = tex_of(acc0, W)
    accumulate(fbo, W, 3, gains, ref1); ref1.release()                       # pass 1b: shadow-free views
    ref2 = tex_of(acc0, W)
    accumulate(fbo, W, 2, gains, ref2)                                        # pass 2: consistency
    A = np.frombuffer(acc0.read(), "f4").reshape(H, W, 4)
    B = np.frombuffer(acc1.read(), "f4").reshape(H, W, 4)
    R2 = np.frombuffer(ref2.read(), "f4").reshape(H, W, 4)
    wsum = A[..., 3]
    col = A[..., :3] / np.maximum(wsum[..., None], 1e-12)
    fb_ = (wsum <= 0) & (R2[..., 3] > 0)
    col[fb_] = R2[..., :3][fb_] / R2[..., 3][fb_, None]
    obs = (wsum > 0) | fb_
    varL = np.where(wsum > 0, B[..., 1] / np.maximum(wsum, 1e-12) - (B[..., 2] / np.maximum(wsum, 1e-12)) ** 2, 0)
    # aux rasters: label, original uv, normal, position (2048)
    attr = P2._raster_attr(gpu, U, res)
    cover = attr[..., 3] > 0
    lab = np.where(cover, attr[..., 2], -1).astype(np.int16)
    np.savez_compressed(out / "photo_lin.npz", rgb=np.where(obs[..., None], col, 0).astype(np.float16),
                        w=wsum.astype(np.float32), views=B[..., 0].astype(np.float16), ppm=(B[..., 3] / np.maximum(wsum, 1e-12)).astype(np.float16), obs=obs, cover=cover, label=lab,
                        ouv=attr[..., :2].astype(np.float32))
    np.savez_compressed(out / "mesh.npz", pos=P_loc.astype(np.float32), faces=F.astype(np.int32), uv=U["uv"],
                        orig_uv=U["orig_uv"].astype(np.float32), label=U["label"].astype(np.int16),
                        names=np.array([n for n, _ in parts]), position=apos)
    k = obs & cover
    st = {"building": b, "res": res, "align": align, "texels_per_m": round(U["texels_per_m"], 1), "cameras_used": len(cams),
          "cameras_by_video": {kk: sum(1 for c in cams if c["season"] == kk) for kk in P2.SEASON},
          "observed_texel_share": round(float(k.sum() / cover.sum()), 4),
          "photo_consistency_std_lum_median": round(float(np.sqrt(np.maximum(np.median(varL[wsum > 0]), 0))), 5),
          "masonry_median_lum_linear_pass1": round(med, 4),
          "parts": [{"name": n, "area_m2": round(float(m.area), 1),
                     "observed_share": round(float((obs & (lab == i)).sum() / max((lab == i).sum(), 1)), 4)} for i, (n, m) in enumerate(parts)],
          "wall_s": round(time.time() - t0)}
    (out / "stats.json").write_text(json.dumps(st, indent=1), encoding="utf-8")
    print(json.dumps({kk: v for kk, v in st.items() if kk != "parts"}))
    # quick-look png
    img = np.clip(np.where(obs[..., None], col, 0), 0, 1) ** (1 / 2.2)
    cv2.imwrite(str(out / "quicklook.jpg"), cv2.resize((np.flipud(img)[:, :, ::-1] * 255).astype(np.uint8), (2048, 2048), interpolation=cv2.INTER_AREA))
    return st


if __name__ == "__main__":
    a = sys.argv
    gv = lambda k, d: a[a.index(k) + 1] if k in a else d
    run(a[1], res=int(gv("--res", 8192)), align="--align" in a, tm_only="--tm-only" in a, tag=gv("--tag", None))
