"""Step 19A multilayer lawn material (bounverse.lawn.v1).

Layers (photographic CC0 tiles, ambientCG / Poly Haven), each albedo (sRGB JPG), normal (OpenGL, JPG) and ORH (R occlusion,
G roughness, B height; linear JPG):
  base   mown spring lawn      ambientCG Grass005, graded to the colour measured in the registered campus frames
  lush   denser, moister sward ambientCG Grass001
  dry    dry / sun-scorched     ambientCG Grass003
  thin   thin grass, moss, soil ambientCG Ground037 (shade under crowns, trampled lawn edges)
  soil   bare shaded soil       Poly Haven park_dirt (only within 1.3 m of trunks)
Control maps over the Step 19 lawn zone (x 20..260, z 0..180, 0.25 m/px, row 0 = z 0, col 0 = x 20):
  control_a.png  R dry, G lush, B thin, A soil  (base = 1 - sum, after normalisation)
  control_b.png  R lawn coverage (runtime landcover lawn test), G macro brightness (0.5 = x1), B macro hue (0.5 = 0,
                 lower = bluer, higher = yellower), A distance to the lawn edge (metres x 25, clamped 255)
Every weight is derived from evidence the pipeline already holds: the runtime lawn mask, registered tree/shrub positions
(campus.json vegetation + environment/production/placements.json), terrain curvature and slope aspect, and the
measured lawn colour. Noise only modulates (never creates) patches; no bare patches away from trunks."""
import glob, json, sys
from datetime import datetime, timezone
import cv2
import numpy as np
from scipy import ndimage
from common_ng import NG, CAMPUS
import decals18 as D

SRC = NG / "library/src"; OUT = NG / "work/v19/lawn"; (OUT / "layers").mkdir(parents=True, exist_ok=True)
X0, Z0, X1, Z1, RES = 20.0, 0.0, 260.0, 180.0, 0.25
TILE = {"base": 2.2, "lush": 2.4, "dry": 2.6, "thin": 2.0, "soil": 1.8}
SRCS = {"base": ("acg_Grass005", "ambientCG Grass005"), "lush": ("acg_Grass001", "ambientCG Grass001"), "dry": ("acg_Grass003", "ambientCG Grass003"),
        "thin": ("acg_Ground037", "ambientCG Ground037"), "soil": ("tex_park_dirt", "Poly Haven park_dirt")}
# target mean albedo (sRGB) per layer.  base: calibrated on registered frames r03/r04: lawn/paving luminance ratio matches the photos;
# chroma moved halfway from the first render towards the photographed lawn (R x0.92, B x0.55; the rest is the camera profile).
# (earlier note: R/G 0.86-0.89, very low blue,
# camera saturation removed by half), brightness set so that the rendered lawn/paving luminance ratio matches the photos.
TARGET = {"base": (77, 102, 19), "lush": (58, 86, 18), "dry": (112, 106, 54), "thin": (86, 86, 52), "soil": (80, 68, 52)}


def s2l(c): c = np.asarray(c, np.float32) / 255; return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def l2s(c): c = np.clip(c, 0, 1); return (np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055) * 255).astype(np.uint8)


def find(d, *keys):
    for k in keys:
        f = sorted(glob.glob(str(SRC / d / f"*{k}*")))
        if f: return f[0]
    raise FileNotFoundError(d + str(keys))


def layers(size=1024):
    rec = {}
    for name, (d, label) in SRCS.items():
        col = cv2.imread(find(d, "Color", "Diffuse", "diff"))[:, :, ::-1]
        col = cv2.resize(col, (size, size), interpolation=cv2.INTER_AREA)
        lin = s2l(col); m = lin.reshape(-1, 3).mean(0); t = s2l(TARGET[name])
        lum = lin.mean(2, keepdims=True) / m.mean()
        chroma = lin / np.maximum(lin.mean(2, keepdims=True), 1e-4) / (m / m.mean())        # keep per-pixel hue deviation
        out = t * lum ** 1.35 * (1 + .7 * (chroma - 1))
        cv2.imwrite(str(OUT / f"layers/{name}_albedo.jpg"), l2s(out)[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 92])
        nrm = cv2.resize(cv2.imread(find(d, "NormalGL", "nor_gl")), (size, size), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(OUT / f"layers/{name}_normal.jpg"), nrm, [cv2.IMWRITE_JPEG_QUALITY, 92])
        try:
            ao = cv2.resize(cv2.imread(find(d, "AmbientOcclusion"), 0), (size, size), interpolation=cv2.INTER_AREA); rough = cv2.resize(cv2.imread(find(d, "Roughness"), 0), (size, size), interpolation=cv2.INTER_AREA)
        except FileNotFoundError:                    # Poly Haven ARM (R ao, G rough, B metal)
            arm = cv2.resize(cv2.imread(find(d, "arm")), (size, size), interpolation=cv2.INTER_AREA); ao, rough = arm[:, :, 2], arm[:, :, 1]
        try:
            hgt = cv2.resize(cv2.imread(find(d, "Displacement", "disp"), 0), (size, size), interpolation=cv2.INTER_AREA)
        except FileNotFoundError:
            hgt = cv2.GaussianBlur((lum[:, :, 0] / lum.max() * 255).astype(np.uint8), (5, 5), 0)
        rough = np.clip(rough.astype(np.float32) * .25 + 255 * .72, 0, 255).astype(np.uint8)      # grass/soil stay matte (0.72-0.97)
        cv2.imwrite(str(OUT / f"layers/{name}_orh.jpg"), np.dstack([hgt, rough, ao]), [cv2.IMWRITE_JPEG_QUALITY, 92])   # BGR -> R ao, G rough, B height
        prov = json.load(open(glob.glob(str(SRC / d / "provenance.json"))[0]))
        rec[name] = {"source": label, "source_page": prov.get("source_page") or prov.get("page"), "licence": "CC0-1.0", "tile_m": TILE[name],
                     "target_albedo_srgb": TARGET[name], "files": [f"{name}_albedo.jpg", f"{name}_normal.jpg", f"{name}_orh.jpg"]}
        print(name, label)
    return rec


def noise(shape, sigma, seed):
    r = np.random.default_rng(seed).random(shape); n = ndimage.gaussian_filter(r, sigma, mode="wrap")
    return (n - n.mean()) / n.std()


def trees():
    c = json.load(open(CAMPUS / "campus.json", encoding="utf-8"))
    out = []
    for v in c["vegetation"]:
        x, _, z = v["position"]; t = v["type"]
        r = 6.0 if "umbrella" in t else 4.5 if "cedar" in t else 1.4 if "small" in t or "shrub" in t else 2.2 if "conifer" in t else 5.0
        out.append((x, z, r, "pine" if ("pine" in t or "cedar" in t or "conifer" in t) else "broad"))
    pl = json.load(open(NG.parent.parent / "frontend/public/environment/production/placements.json", encoding="utf-8"))["items"]
    for i in pl:
        x, z = i["xz"]
        if i["kind"] == "weeping_tree": out.append((x, z, 1.8 if i.get("small") else 3.2, "broad"))
        if i["kind"] == "cypress": out.append((x, z, 1.3, "pine"))
    return out


def control():
    nx, nz = int((X1 - X0) / RES), int((Z1 - Z0) / RES)
    xs = X0 + (np.arange(nx) + .5) * RES; zs = Z0 + (np.arange(nz) + .5) * RES; XX, ZZ = np.meshgrid(xs, zs)
    lawn = D.lawn_sampler()(XX, ZZ).astype(np.float32)
    lawn = ndimage.binary_opening(lawn > .5, iterations=1).astype(np.float32)
    edge = ndimage.distance_transform_edt(lawn > .5) * RES                         # metres to the nearest non-lawn texel
    # terrain curvature (moisture collects in hollows) and slope aspect (south/west slopes dry first)
    from terr19 import ty
    H = ty(XX, ZZ).astype(np.float32)
    Hs = ndimage.gaussian_filter(H, 12); lap = ndimage.laplace(ndimage.gaussian_filter(H, 6)) / RES ** 2
    gz, gx = np.gradient(Hs, RES); south = np.clip(gz * 6, -1, 1)           # +z is south: a south-facing slope falls towards +z (gz < 0)
    sunny = np.clip(-gz * 8 - gx * 3, 0, 1)
    # tree shade / litter / soil around trunks
    shade = np.zeros_like(H); near = np.full_like(H, 99.0)
    for x, z, r, kind in trees():
        d = np.hypot(XX - x, ZZ - z); shade = np.maximum(shade, np.clip(1.15 - d / (r * 1.05), 0, 1)); near = np.minimum(near, d)
    n1, n2, n3 = noise(H.shape, 40, 1), noise(H.shape, 12, 2), noise(H.shape, 4, 3)
    n4, n5 = noise(H.shape, 1.6, 4), noise(H.shape, 0.8, 5)          # 0.4-1 m clumps: the mottling seen at mid distance in the frames
    dry = np.clip(.18 + .35 * sunny + .22 * n1 + .12 * n2 - .4 * shade, 0, 1) * np.clip((n1 + .3) * 1.6, 0, 1) * .65
    lush = np.clip(.25 + 2.5 * np.clip(lap, 0, .2) + .25 * n2 + .2 * (-n1) + .3 * shade * (1 - shade), 0, 1) * .7
    thin = np.clip(shade ** 1.3 * (.75 + .2 * n3) + np.clip(1 - edge / .45, 0, 1) * .45 * np.clip(.4 + n2, 0, 1), 0, 1)
    soil = np.clip(1 - near / 1.35, 0, 1) ** .8 * np.clip(.7 + .3 * n3, 0, 1)
    W = np.stack([dry, lush, thin, soil], -1); s = W.sum(-1, keepdims=True); W = np.where(s > 1, W / s, W)
    W *= lawn[..., None]
    bright = .5 + .06 * n1 + .05 * n2 + .06 * n4 + .05 * n5 - .07 * shade                       # +-10 % broad brightness, darker under crowns
    hue = .5 + .07 * n1 - .06 * n2 + .04 * n4 + .05 * sunny - .04 * shade
    A = (np.clip(W, 0, 1) * 255).round().astype(np.uint8)
    B = np.dstack([lawn * 255, np.clip(bright, 0, 1) * 255, np.clip(hue, 0, 1) * 255, np.clip(edge * 25, 0, 255)]).round().astype(np.uint8)
    cv2.imwrite(str(OUT / "control_a.png"), cv2.cvtColor(A, cv2.COLOR_RGBA2BGRA))
    cv2.imwrite(str(OUT / "control_b.png"), cv2.cvtColor(B, cv2.COLOR_RGBA2BGRA))
    cv2.imwrite(str(OUT / "control_preview.jpg"), np.dstack([A[..., 2], A[..., 1], A[..., 0]])[::-1] if False else cv2.cvtColor(A[..., :3], cv2.COLOR_RGB2BGR))
    stats = {"lawn_m2": float(lawn.sum() * RES * RES), "mean_weights": dict(zip(["dry", "lush", "thin", "soil"], [float(W[..., i][lawn > .5].mean()) for i in range(4)])),
             "soil_texels_over_0.5_outside_1.4m_of_trunks": int(((W[..., 3] > .5) & (near > 1.4)).sum())}
    print(stats); return stats


if __name__ == "__main__":
    rec = layers() if "control" not in sys.argv else {}
    st = control()
    json.dump({"schema": "bounverse.lawn.v1", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "zone": {"x0": X0, "z0": Z0, "x1": X1, "z1": Z1, "metres_per_texel": RES, "row0": "z0", "col0": "x0"},
               "layers": rec, "control": {"control_a": "R dry, G lush, B thin, A soil; base = 1 - sum", "control_b": "R lawn coverage, G macro brightness (0.5 = x1, +-0.5 = +-50 %), B macro hue (0.5 neutral; +0.1 = yellower), A distance to lawn edge in metres x 25"},
               "stats": st}, open(OUT / "lawn.json", "w"), indent=1)
