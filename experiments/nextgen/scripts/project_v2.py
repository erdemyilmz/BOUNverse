"""Method B v2: occlusion-aware multi-view photographic texture projection onto the GIS-accurate architecture.

For one asset group (a building, or the ground of the zone):
 1. Geometry: the existing campus meshes, unchanged (positions are the verified GIS/terrain ones), unwrapped with xatlas.
 2. UV-space rasterisation (GPU, moderngl): every texel gets its 3D point (COLMAP frame) and face normal.
 3. For every calibrated frame (pilot spring walk + registered summer and winter frames, undistorted PINHOLE images):
      - visibility: z-buffer of ALL nearby campus geometry from that camera (self-occlusion, other buildings, terrain)
      - masks: sky and people/vehicles (work/mv_dense/masks) are never projected
      - weight = (pixels per metre on the surface)^2 x season weight x image-border feather
 4. Pass 1: weighted mean colour. Per-frame exposure/white-balance gain by least squares against that mean (2 rounds).
 5. Pass 2: photo-consistency: samples further than TAU from the pass-1 colour are rejected (trees, people, glare that
    occlude the wall in some frames but not in others); the rest are blended with sharpened weights.
 6. Texels no frame observed keep the original architectural material colour (tone-matched) and are flagged
    'inferred' in the coverage map. Nothing is invented: observed = photographic, unobserved = the existing model.
Outputs work/proj/<group>/: albedo_photo.png (lighting as filmed), coverage.png (R observed weight, G #views, B inferred),
mesh.npz (positions campus local, uv, faces, part labels) and stats.json.
usage: project.py GROUP [--res 8192] [--season tm,km,hw weights]"""
import json
import sys
import time
from pathlib import Path

import cv2
import moderngl
import numpy as np
import trimesh
import xatlas

from common_ng import NG, ROOT, CAMPUS, ZONE, asset, load_local, local_to_colmap, g

WS = NG / "work/mv_dense"
OUT = NG / "work/proj"
SEASON = {"TM": 1.0, "KM": 0.35, "HW": 0.12}       # spring pilot first; summer fills; winter (snow, low sun) last resort
TAU = 0.16                                          # photo-consistency threshold (linear RGB distance, 0..1)


# ---------------------------------------------------------------------------------------------- geometry
def group_meshes(group):
    parts = []
    if group in ("BSC-018", "BSC-021"):
        a = asset(f"arch-{group}")
        for n, m in load_local(a["url"], a["position"]):
            parts.append((n, m))
    elif group == "ground":
        c = json.loads((CAMPUS / "campus.json").read_text(encoding="utf-8"))
        for n, m in load_local(c["terrain"]["modelUrl"], [0, 0, 0]):
            parts.append(("terrain", crop(m)))
        for a in c["assets"]:
            p = np.array(a["position"])
            if a["type"] == "stairs" and ZONE["x"][0] <= p[0] <= ZONE["x"][1] and ZONE["z"][0] <= p[2] <= ZONE["z"][1]:
                for n, m in load_local(a["url"], a["position"]):
                    parts.append((a["id"], m))
        a = asset("guney-hardscape")
        for n, m in load_local(a["url"], a["position"]):
            m = crop(m)
            if m is not None:
                parts.append(("hardscape:" + n, m))
    elif group == "groundpg":            # Method C: photogrammetric ground surfaces (see hybrid_ground.py)
        m = trimesh.load(NG / "work/hybrid/groundpg_local.ply", process=False)
        parts.append(("photogrammetric_ground", m))
    return [(n, m) for n, m in parts if m is not None and len(m.faces)]


def crop(m):
    c = m.triangles_center
    k = (c[:, 0] > ZONE["x"][0]) & (c[:, 0] < ZONE["x"][1]) & (c[:, 2] > ZONE["z"][0]) & (c[:, 2] < ZONE["z"][1])
    if not k.any():
        return None
    out = m.submesh([np.where(k)[0]], append=True)
    return out


def occluder_soup():
    """Every campus mesh near the zone (buildings, terrain, stairs, props) as a triangle soup in campus local, for
    visibility tests. The photographed scene also contains trees and people that are not modelled: those are handled
    by the masks and the photo-consistency test."""
    c = json.loads((CAMPUS / "campus.json").read_text(encoding="utf-8"))
    tris = []
    for n, m in load_local(c["terrain"]["modelUrl"], [0, 0, 0]):
        m = crop_pad(m, 60)
        if m is not None:
            tris.append(m.triangles)
    for a in c["assets"]:
        p = np.array(a["position"])
        if a["id"].startswith("recon-") or a["type"] in ("prop",) and "plants" in a["id"]:
            continue
        if ZONE["x"][0] - 80 <= p[0] <= ZONE["x"][1] + 80 and ZONE["z"][0] - 80 <= p[2] <= ZONE["z"][1] + 80:
            try:
                for n, m in load_local(a["url"], a["position"]):
                    if n.endswith("_glass"):
                        continue
                    tris.append(m.triangles)
            except Exception as e:      # noqa: BLE001
                print("skip", a["id"], e)
    return np.vstack(tris).reshape(-1, 3).astype(np.float64)


def crop_pad(m, pad):
    c = m.triangles_center
    k = (c[:, 0] > ZONE["x"][0] - pad) & (c[:, 0] < ZONE["x"][1] + pad) & (c[:, 2] > ZONE["z"][0] - pad) & (c[:, 2] < ZONE["z"][1] + pad)
    return m.submesh([np.where(k)[0]], append=True) if k.any() else None


def unwrap(parts, res):
    V, F, L, OUV = [], [], [], []
    off = 0
    for i, (n, m) in enumerate(parts):
        V.append(m.vertices); F.append(m.faces + off); L.append(np.full(len(m.faces), i)); off += len(m.vertices)
        uv = getattr(m.visual, "uv", None)
        OUV.append(uv if uv is not None and len(uv) == len(m.vertices) else np.zeros((len(m.vertices), 2)))
    V, F, L, OUV = np.vstack(V), np.vstack(F), np.concatenate(L), np.vstack(OUV)
    t = time.time()
    atlas = xatlas.Atlas()
    atlas.add_mesh(V.astype(np.float32), F.astype(np.uint32))
    co = xatlas.ChartOptions(); co.max_iterations = 2
    po = xatlas.PackOptions(); po.resolution = res; po.padding = 4; po.bilinear = True; po.blockAlign = True
    atlas.generate(co, po)
    vmap, idx, uv = atlas[0]
    print("xatlas", len(V), "->", len(vmap), "verts;", atlas.chart_count, "charts;", atlas.atlas_count, "atlas;",
          f"{atlas.utilization:.2f} utilisation;", f"{time.time() - t:.0f}s")
    return {"pos": V[vmap], "faces": idx.astype(np.int64), "uv": uv.astype(np.float32), "label": L,
            "orig_uv": OUV[vmap], "vmap": vmap, "texels_per_m": float(np.sqrt(res * res * atlas.utilization / sum(m.area for _, m in parts)))}


# ---------------------------------------------------------------------------------------------- cameras
def read_cams():
    cams = {}
    for l in (WS / "sparse_txt/cameras.txt").read_text().splitlines():
        if l and not l.startswith("#"):
            p = l.split(); cams[int(p[0])] = (int(p[2]), int(p[3]), np.array(list(map(float, p[4:8]))))
    out = []
    L = [l for l in (WS / "sparse_txt/images.txt").read_text().splitlines() if l and not l.startswith("#")]
    from scipy.spatial.transform import Rotation
    for l in L[0::2]:
        p = l.split()
        qw, qx, qy, qz = map(float, p[1:5])
        R = Rotation.from_quat([qx, qy, qz, qw]).as_matrix()
        t = np.array(list(map(float, p[5:8])))
        w, h, K = cams[int(p[8])]
        name = p[9]
        pre = "KM" if name.startswith("KM/") else "HW" if name.startswith("HW/") else "TM"
        out.append({"name": name, "R": R, "t": t, "w": w, "h": h, "K": K, "season": pre, "C": -R.T @ t})
    return out


# ---------------------------------------------------------------------------------------------- GPU
VS_DEPTH = """#version 330
uniform mat3 R; uniform vec3 T; uniform vec4 K; uniform vec2 WH; uniform vec2 NF;
in vec3 p; out float z;
void main(){ vec3 c = R*p + T; z = c.z;
  float x = (K.x*c.x/c.z + K.z)/WH.x*2.0-1.0; float y = (K.y*c.y/c.z + K.w)/WH.y*2.0-1.0;   // row 0 = image top = texture v 0
  float n = NF.x, f = NF.y; gl_Position = vec4(x*c.z, y*c.z, (c.z*(f+n)-2.0*f*n)/(f-n), c.z); }"""
FS_DEPTH = """#version 330
in float z; out float o; void main(){ o = z; }"""

VS_UV = """#version 330
in vec2 uv; in vec3 p; in vec3 n; out vec3 P; out vec3 N;
void main(){ P = p; N = n; gl_Position = vec4(uv*2.0-1.0, 0.0, 1.0); }"""

FS_ACC = """#version 330
uniform mat3 R; uniform vec3 T; uniform vec4 K; uniform vec2 WH; uniform vec3 gain; uniform float season;
uniform sampler2D img; uniform sampler2D dep; uniform sampler2D msk; uniform sampler2D ref; uniform int mode;
uniform float tau; uniform float pw; uniform float m2u; uniform float maxd; uniform float mincos;
in vec3 P; in vec3 N; layout(location=0) out vec4 o0; layout(location=1) out vec4 o1;
void main(){
  vec3 c = R*P + T;
  o0 = vec4(0.0); o1 = vec4(0.0);
  if (c.z < 0.5*m2u) return;
  vec2 px = vec2(K.x*c.x/c.z + K.z, K.y*c.y/c.z + K.w);
  if (px.x < 2.0 || px.y < 2.0 || px.x > WH.x-3.0 || px.y > WH.y-3.0) return;
  vec2 st = px / WH;
  float d = texture(dep, st).r;
  if (d <= 0.0 || abs(d - c.z) > 0.02*c.z + 0.15*m2u) return;                 // hidden behind modelled geometry
  if (texture(msk, st).r < 0.5) return;                                     // sky / people / vehicles
  vec3 cam = -transpose(R)*T; vec3 v = normalize(cam - P);
  float cosang = dot(normalize(N), v);
  if (cosang < mincos || c.z/m2u > maxd) return;                          // grazing or too far: smeared
  float ppm = K.x*cosang/(c.z/m2u);                                               // image pixels per metre of surface
  float edge = clamp(min(min(px.x, WH.x-px.x), min(px.y, WH.y-px.y)) / 60.0, 0.0, 1.0);
  float w = pow(ppm, pw) * season * edge;
  vec3 col = texture(img, st).rgb;
  col = pow(col, vec3(2.2));                                                // linear light
  if (mode == 0) { o0 = vec4(col*gain*w, w); o1 = vec4(0.0, 0.0, 0.0, 1.0); return; }
  vec4 r = texture(ref, gl_FragCoord.xy / vec2(textureSize(ref, 0)));
  vec3 m = r.a > 0.0 ? r.rgb / r.a : vec3(0.0);
  if (mode == 1) { if (r.a <= 0.0) return; o0 = vec4(col*m*w, w); o1 = vec4(col*col*w, 1.0); return; }   // gain fit
  if (r.a > 0.0 && length(col*gain - m) > tau) return;                     // inconsistent: occluder, glare
  o0 = vec4(col*gain*w, w); o1 = vec4(1.0, 0.0, 0.0, 0.0);
}"""


class GPU:
    def __init__(self):
        self.ctx = moderngl.create_standalone_context()
        self.pd = self.ctx.program(vertex_shader=VS_DEPTH, fragment_shader=FS_DEPTH)
        self.pa = self.ctx.program(vertex_shader=VS_UV, fragment_shader=FS_ACC)

    def set_occluders(self, tri_colmap):
        self.vbo_occ = self.ctx.buffer(tri_colmap.astype("f4").tobytes())
        self.vao_occ = self.ctx.vertex_array(self.pd, [(self.vbo_occ, "3f", "p")])

    def set_target(self, uv, pos, nrm):
        self.vbo_t = self.ctx.buffer(np.hstack([uv, pos, nrm]).astype("f4").tobytes())
        self.vao_t = self.ctx.vertex_array(self.pa, [(self.vbo_t, "2f 3f 3f", "uv", "p", "n")])

    def depth(self, cam):
        w, h = cam["w"], cam["h"]
        if getattr(self, "_dwh", None) != (w, h):
            self.dtex = self.ctx.texture((w, h), 1, dtype="f4")
            self.drb = self.ctx.depth_renderbuffer((w, h))
            self.dfbo = self.ctx.framebuffer([self.dtex], self.drb)
            self._dwh = (w, h)
        self.dfbo.use(); self.ctx.viewport = (0, 0, w, h)
        self.dfbo.clear(0.0, 0.0, 0.0, 0.0, depth=1.0)
        self.ctx.enable(moderngl.DEPTH_TEST); self.ctx.disable(moderngl.CULL_FACE | moderngl.BLEND)
        self._uni(self.pd, cam); self.pd["NF"].value = (self.near, self.far)
        self.vao_occ.render(moderngl.TRIANGLES)
        self.dtex.filter = (moderngl.NEAREST, moderngl.NEAREST)
        return self.dtex

    @staticmethod
    def _uni(p, cam):
        p["R"].write(cam["R"].T.astype("f4").tobytes())       # GLSL mat3 is column-major
        p["T"].value = tuple(cam["t"].astype(float))
        p["K"].value = tuple(cam["K"].astype(float))
        p["WH"].value = (float(cam["w"]), float(cam["h"]))


# ---------------------------------------------------------------------------------------------- main
GROUP_CFG = {"ground": {"maxd": 25.0, "mincos": 0.13, "inferred": "median"},
             "groundpg": {"maxd": 25.0, "mincos": 0.13, "inferred": "median"},
             "default": {"maxd": 80.0, "mincos": 0.12, "inferred": "material"}}


def run(group, res=8192, pw=2.0, tm_only=False):
    global CFG
    CFG = GROUP_CFG.get(group.split("_")[0], GROUP_CFG["default"])
    out = OUT / group
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    parts = group_meshes(group)
    U = unwrap(parts, res)
    P_loc = U["pos"]; F = U["faces"]
    Pc = local_to_colmap(P_loc)
    tri = Pc[F]
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12
    uvs = U["uv"][F].reshape(-1, 2); pos = tri.reshape(-1, 3); nrm = np.repeat(fn, 3, axis=0)
    cams = read_cams()
    if tm_only:
        cams = [c for c in cams if c["season"] == "TM"]
    # cameras that can see the group at all: within 70 m of its bounding box
    lo, hi = Pc.min(0), Pc.max(0)
    s = g.world()["scale"]
    cams = [c for c in cams if np.linalg.norm(np.maximum(0, np.maximum(lo - c["C"], c["C"] - hi))) * s < 70]
    gpu = GPU(); gpu.near, gpu.far = 0.3 / s, 500.0 / s
    occ = local_to_colmap(occluder_soup())
    gpu.set_occluders(occ)
    gpu.set_target(uvs, pos, nrm)
    # NB: depth test in COLMAP units; tolerance in the shader is relative + 0.06 units (~0.06/scale m)
    W = H = res
    acc0 = gpu.ctx.texture((W, H), 4, dtype="f4"); acc1 = gpu.ctx.texture((W, H), 4, dtype="f4")
    fbo = gpu.ctx.framebuffer([acc0, acc1])
    small = 1024
    s0 = gpu.ctx.texture((small, small), 4, dtype="f4"); s1 = gpu.ctx.texture((small, small), 4, dtype="f4")
    sfbo = gpu.ctx.framebuffer([s0, s1])
    imgs = {}

    def load(c):
        im = cv2.imread(str(WS / "images" / c["name"]))[:, :, ::-1].copy()
        mk = cv2.imread(str(WS / "masks" / (c["name"] + ".png")), 0)
        it = gpu.ctx.texture((c["w"], c["h"]), 3, im.tobytes(), alignment=1)
        it.filter = (moderngl.LINEAR, moderngl.LINEAR)
        mt = gpu.ctx.texture((c["w"], c["h"]), 1, mk.tobytes(), alignment=1)
        return it, mt

    def accumulate(target_fbo, wh, mode, gains, ref_tex=None):
        target_fbo.use(); gpu.ctx.viewport = (0, 0, wh, wh)
        target_fbo.clear(0, 0, 0, 0)
        gpu.ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
        gpu.ctx.enable(moderngl.BLEND); gpu.ctx.blend_func = (moderngl.ONE, moderngl.ONE)
        sums = []
        for i, c in enumerate(cams):
            dt = gpu.depth(c)
            target_fbo.use(); gpu.ctx.viewport = (0, 0, wh, wh)
            gpu.ctx.disable(moderngl.DEPTH_TEST); gpu.ctx.enable(moderngl.BLEND); gpu.ctx.blend_func = (moderngl.ONE, moderngl.ONE)
            it, mt = load(c)
            p = gpu.pa
            GPU._uni(p, c)
            p["gain"].value = tuple(gains[i]); p["season"].value = SEASON[c["season"]]
            p["mode"].value = mode; p["tau"].value = TAU; p["pw"].value = pw; p["m2u"].value = 1.0 / s; p["maxd"].value = CFG["maxd"]; p["mincos"].value = CFG["mincos"]
            it.use(0); dt.use(1); mt.use(2)
            p["img"].value = 0; p["dep"].value = 1; p["msk"].value = 2
            if ref_tex is not None:
                ref_tex.use(3); p["ref"].value = 3
            if mode == 1:                       # per-frame least-squares gain: needs the frame's own sums
                target_fbo.clear(0, 0, 0, 0)
                gpu.vao_t.render(moderngl.TRIANGLES)
                a = np.frombuffer(target_fbo.color_attachments[0].read(), "f4").reshape(-1, 4).sum(0)
                b = np.frombuffer(target_fbo.color_attachments[1].read(), "f4").reshape(-1, 4).sum(0)
                sums.append((a, b))
            else:
                gpu.vao_t.render(moderngl.TRIANGLES)
            it.release(); mt.release()
        return sums

    gains = np.ones((len(cams), 3))
    # pass 1 (small atlas) -> gains, 2 rounds
    for rnd in range(2):
        accumulate(sfbo, small, 0, gains)
        ref = gpu.ctx.texture((small, small), 4, s0.read(), dtype="f4"); ref.filter = (moderngl.NEAREST, moderngl.NEAREST)
        sums = accumulate(sfbo, small, 1, gains, ref)
        for i, (a, b) in enumerate(sums):
            if a[3] > 1e-6 and b[3] > 400:
                gains[i] = np.clip(a[:3] / np.maximum(b[:3], 1e-9), 0.5, 2.0)
        gains /= np.median(gains[[i for i, c in enumerate(cams) if c["season"] == "TM"] or list(range(len(cams)))], axis=0)
        ref.release()
        print(f"gain round {rnd}: median {np.median(gains, 0).round(3)}, p5-95 {np.percentile(gains, [5, 95], axis=0).round(2).tolist()}")
    # pass 1 full res, then pass 2 with consistency test
    accumulate(fbo, W, 0, gains)
    ref = gpu.ctx.texture((W, H), 4, acc0.read(), dtype="f4"); ref.filter = (moderngl.NEAREST, moderngl.NEAREST)
    accumulate(fbo, W, 2, gains, ref)
    A = np.frombuffer(acc0.read(), "f4").reshape(H, W, 4)
    Nv = np.frombuffer(acc1.read(), "f4").reshape(H, W, 4)[..., 0]
    R1 = np.frombuffer(ref.read(), "f4").reshape(H, W, 4)
    wsum = A[..., 3]
    col = np.where(wsum[..., None] > 0, A[..., :3] / np.maximum(wsum[..., None], 1e-12), 0)
    fallback = (wsum <= 0) & (R1[..., 3] > 0)                     # every sample rejected: keep the pass-1 mean
    col[fallback] = R1[..., :3][fallback] / R1[..., 3][fallback, None]
    observed = (wsum > 0) | fallback
    col = np.clip(col, 0, 1) ** (1 / 2.2)
    # geometry footprint in the atlas (texels covered by any face) + original material colour for unobserved texels
    cover, base = raster_original(gpu, U, parts, res)
    inferred = cover & ~observed
    if observed.any():
        # tone-match the original material to the photographic mean of observed texels of the same part
        lab = U["label_tex"] = cover_labels(gpu, U, res)
        for i in range(len(parts)):
            k_o = observed & (lab == i); k_i = inferred & (lab == i)
            if k_i.any() and CFG["inferred"] == "median":
                base[k_i] = np.median(col[k_o], 0) if k_o.sum() >= 500 else np.median(col[observed], 0)
            elif k_i.any():
                ref_m = np.median(col[observed], 0) if k_o.sum() < 500 else np.median(col[k_o], 0)
                bm = np.median(base[k_i], 0) + 1e-6
                base[k_i] = np.clip(base[k_i] * (ref_m / bm), 0, 1)
    img = np.where(observed[..., None], col, base)
    img = pad(img, cover)
    cv2.imwrite(str(out / "albedo_photo.png"), (np.flipud(img)[:, :, ::-1] * 255 + 0.5).astype(np.uint8))
    cov = np.zeros((H, W, 3), np.uint8)
    cov[..., 2] = np.clip(np.sqrt(wsum / (np.percentile(wsum[wsum > 0], 95) + 1e-12)) * 255, 0, 255).astype(np.uint8) if (wsum > 0).any() else 0
    cov[..., 1] = np.clip(Nv * 16, 0, 255).astype(np.uint8)
    cov[..., 0] = inferred * 255
    cv2.imwrite(str(out / "coverage.png"), np.flipud(cov))
    np.savez_compressed(out / "mesh.npz", pos=P_loc.astype(np.float32), faces=F.astype(np.int32), uv=U["uv"],
                        label=U["label"].astype(np.int16), names=np.array([n for n, _ in parts]))
    area_obs = float(observed[cover].mean()) if cover.any() else 0.0
    st = {"group": group, "res": res, "texels_per_m": round(U["texels_per_m"], 1), "cameras_used": len(cams),
          "cameras_by_video": {k: sum(1 for c in cams if c["season"] == k) for k in SEASON},
          "observed_texel_share": round(area_obs, 4), "inferred_texel_share": round(1 - area_obs, 4),
          "pass2_rejected_all_share": round(float(fallback[cover].mean()), 4) if cover.any() else 0,
          "gain_median_rgb": np.median(gains, 0).round(3).tolist(), "season_weights": SEASON, "tau": TAU, "weight_power": pw,
          "parts": [{"name": n, "faces": int(len(m.faces)), "area_m2": round(float(m.area), 1),
                     "observed_share": round(float(observed[(lab == i) & cover].mean()), 4) if ((lab == i) & cover).any() else 0}
                    for i, (n, m) in enumerate(parts)],
          "wall_s": round(time.time() - t0)}
    (out / "stats.json").write_text(json.dumps(st, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in st.items() if k != "parts"}))
    return st


def pad(img, cover, iters=None):
    from scipy import ndimage
    if cover.all():
        return img
    idx = ndimage.distance_transform_edt(~cover, return_distances=False, return_indices=True)
    return img[idx[0], idx[1]]


VS_ORIG = """#version 330
in vec2 uv; in vec2 ouv; in float lab; out vec2 O; flat out float L;
void main(){ O = ouv; L = lab; gl_Position = vec4(uv*2.0-1.0, 0.0, 1.0); }"""
FS_ORIG = """#version 330
in vec2 O; flat in float L; layout(location=0) out vec4 o; void main(){ o = vec4(O, L, 1.0); }"""


def _raster_attr(gpu, U, res):
    F = U["faces"]
    prog = gpu.ctx.program(vertex_shader=VS_ORIG, fragment_shader=FS_ORIG)
    lab_v = np.repeat(U["label"].astype("f4"), 3)
    buf = np.hstack([U["uv"][F].reshape(-1, 2), U["orig_uv"][F].reshape(-1, 2), lab_v[:, None]]).astype("f4")
    vbo = gpu.ctx.buffer(buf.tobytes())
    vao = gpu.ctx.vertex_array(prog, [(vbo, "2f 2f 1f", "uv", "ouv", "lab")])
    tex = gpu.ctx.texture((res, res), 4, dtype="f4"); fbo = gpu.ctx.framebuffer([tex])
    fbo.use(); gpu.ctx.viewport = (0, 0, res, res); fbo.clear(0, 0, -1, 0)
    gpu.ctx.disable(moderngl.BLEND | moderngl.DEPTH_TEST)
    vao.render(moderngl.TRIANGLES)
    a = np.frombuffer(tex.read(), "f4").reshape(res, res, 4)
    tex.release(); fbo.release(); vbo.release()
    return a


def cover_labels(gpu, U, res):
    a = U.get("_attr")
    if a is None:
        a = U["_attr"] = _raster_attr(gpu, U, res)
    return np.where(a[..., 3] > 0, a[..., 2], -1).astype(np.int32)


def raster_original(gpu, U, parts, res):
    """Original material colour per texel (sampled from each part's own base-colour texture at its original UV)."""
    a = U["_attr"] = _raster_attr(gpu, U, res)
    cover = a[..., 3] > 0
    base = np.full((res, res, 3), 0.5, np.float32)
    lab = np.where(cover, a[..., 2], -1).astype(np.int32)
    for i, (n, m) in enumerate(parts):
        k = lab == i
        if not k.any():
            continue
        mat = getattr(m.visual, "material", None)
        img = None
        if mat is not None:
            img = getattr(mat, "baseColorTexture", None) or getattr(mat, "image", None)
        if img is None:
            c = np.array(getattr(mat, "baseColorFactor", [128, 128, 128, 255])[:3], float)
            base[k] = (c / 255.0 if c.max() > 1 else c)
            continue
        A = np.asarray(img.convert("RGB"), np.float32) / 255.0
        h, w = A.shape[:2]
        u = a[..., 0][k] % 1.0; v = a[..., 1][k] % 1.0
        base[k] = A[np.clip(((1 - v) * h).astype(int), 0, h - 1), np.clip((u * w).astype(int), 0, w - 1)]
        f = getattr(mat, "baseColorFactor", None)
        if f is not None:
            f = np.array(f[:3], float); base[k] *= (f / 255.0 if f.max() > 1 else f)
    return cover, base


if __name__ == "__main__":
    a = sys.argv
    res = int(a[a.index("--res") + 1]) if "--res" in a else 8192
    pw = float(a[a.index("--pw") + 1]) if "--pw" in a else 2.0
    run(a[1], res=res, pw=pw, tm_only="--tm-only" in a)
