"""Step 24A: landscape materials for the distant terrain chunks and the campus heightfield (no geometry change).

Four reusable PBR layers (tileable CC0 scans, world-space XZ mapping):
  L0 grass   natural / semi-dry meadow grass     ambientCG Grass003                 tile 3.0 m
  L1 forest  forest floor, leaf and needle litter Poly Haven forest_leaves_02         tile 3.0 m
  L2 soil    exposed reddish-brown earth (cut slopes, verges, paths, eroded edges)  Poly Haven rock_face  tile 2.4 m
  L3 rock    rocky slope with grass in the joints Poly Haven aerial_rocks_02          tile 12 m
Control maps (RGBA = weights of L0..L3, sum <= 1).  1 - sum = keep the existing albedo (22A land-cover texture for the
distant chunks: roofs, streets, urban land; the campus terrain.glb 'landcover' texture / lawn inside the campus).
Rules (inputs from landscape24, 10 m; boundaries broken with 12-40 m noise and resampled to the control resolution):
  natural land = not OSM urban/industrial, not building, not road, not sea (urban land with 23A canopy counts as natural)
  forest floor = 23A canopy mask / OSM wood, softened and noise-perturbed (irregular woodland boundary)       observed class + inferred edge
  rock         = slope > 32 deg ramping to 1 at 47 deg, plus OSM natural=bare_rock                           derived from Copernicus / campus DEM
  soil         = steep open slopes 22-40 deg in patches, road verges outside built-up land (roadside), stand edges,
                 OSM beach (as pale soil)                                                                     inferred
  grass        = the remaining natural land                                                                   inferred
Outputs: WORK/terrain/{materials/<layer>/albedo.jpg, normal.jpg}, control/<chunk>.png (256 px per 1 km chunk),
control/campus_rect.png (1024 px over the campus heightfield rectangle), terrain24.json.
usage: python -m env24.terrain24"""
from __future__ import annotations

import json

import cv2
import numpy as np

from env24.common24 import WORK, LIBSRC, PROD, DATA, CAMPUS
from bosphorus23.canopy23 import fbm

OUT = WORK / "terrain"
LAYERS = [
    {"id": "grass", "albedo": LIBSRC / "acg_Grass003/Grass003_2K-JPG_Color.jpg", "normal": LIBSRC / "acg_Grass003/Grass003_2K-JPG_NormalGL.jpg",
     "tile_m": 3.0, "roughness": 0.95, "tint": (1.0, 1.0, 0.92), "source": "ambientCG Grass003 (CC0)"},
    {"id": "forest", "albedo": LIBSRC / "tex_forest_leaves_02/Diffuse.jpg", "normal": LIBSRC / "tex_forest_leaves_02/nor_gl.jpg",
     "tile_m": 3.0, "roughness": 0.92, "tint": (0.8, 0.8, 0.74), "sat": 0.72, "source": "Poly Haven forest_leaves_02 (CC0)"},
    {"id": "soil", "albedo": LIBSRC / "tex_rock_face/Diffuse.jpg", "normal": LIBSRC / "tex_rock_face/nor_gl.jpg",
     "tile_m": 2.4, "roughness": 0.9, "tint": (0.92, 0.9, 0.88), "sat": 0.55, "source": "Poly Haven rock_face (CC0)"},
    {"id": "rock", "albedo": LIBSRC / "tex_aerial_rocks_02/Diffuse.jpg", "normal": LIBSRC / "tex_aerial_rocks_02/nor_gl.jpg",
     "tile_m": 12.0, "roughness": 0.85, "tint": (0.95, 0.95, 0.92), "source": "Poly Haven aerial_rocks_02 (CC0)"},
]


def road_raster(Lr):
    """major-road surfaces (OSM trunk/primary/secondary/tertiary, 23A coastroads query) at the landscape 10 m cell.
    landscape24's own 'road' layer is empty because the 22A OSM pull has no road file; minor streets stay in the
    land-cover albedo (urban)."""
    import json as _j
    from bosphorus.osmgeo import line_geom
    from common import DATA_DIR
    W = {"trunk": 20, "primary": 14, "secondary": 11, "tertiary": 9}
    x0, z0, cell = float(Lr["x0"]), float(Lr["z0"]), float(Lr["cell"]); n = Lr["cls"].shape[0]
    r = np.zeros((n, n), np.float32)
    for el in _j.load(open(DATA_DIR / "raw/osm/bosphorus23/coastroads.json", encoding="utf-8"))["elements"]:
        ls = line_geom(el)
        if ls is None: continue
        P = np.round((np.asarray(ls.coords)[:, :2] - [x0, z0]) / cell * 4).astype(np.int32)
        cv2.polylines(r, [P], False, 1.0, max(1, int(round(W.get(el["tags"].get("highway"), 9) / cell))), cv2.LINE_AA, shift=2)
    return np.clip(r, 0, 1)


def materials():
    out = {}
    for L in LAYERS:
        d = OUT / "materials" / L["id"]; d.mkdir(parents=True, exist_ok=True)
        a = cv2.imread(str(L["albedo"]), cv2.IMREAD_COLOR).astype(np.float32)
        a = cv2.resize(a, (1024, 1024), interpolation=cv2.INTER_AREA) * np.array(L["tint"][::-1], np.float32)
        g = a.mean(-1, keepdims=True); a = g + (a - g) * L.get("sat", 1.0)          # desaturate over-warm scans toward local soils
        cv2.imwrite(str(d / "albedo.jpg"), np.clip(a, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 88])
        nm = cv2.resize(cv2.imread(str(L["normal"]), cv2.IMREAD_COLOR), (1024, 1024), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(d / "normal.jpg"), nm, [cv2.IMWRITE_JPEG_QUALITY, 90])
        mean = (a.reshape(-1, 3).mean(0)[::-1] / 255).round(4).tolist()
        out[L["id"]] = {"albedo": f"materials/{L['id']}/albedo.jpg", "normal": f"materials/{L['id']}/normal.jpg", "tile_m": L["tile_m"],
                        "roughness": L["roughness"], "mean_srgb": mean, "source": L["source"], "license": "CC0-1.0"}
    return out


def weights(Lr, X, Z, rng_noise, urban_off=False):
    """weights at world points X, Z (2-D arrays) from the 10 m landscape rasters"""
    x0, z0, cell = float(Lr["x0"]), float(Lr["z0"]), float(Lr["cell"])
    fj = ((X - x0) / cell - 0.5).astype(np.float32); fi = ((Z - z0) / cell - 0.5).astype(np.float32)
    S = lambda a, interp=cv2.INTER_LINEAR: cv2.remap(np.ascontiguousarray(a, np.float32), fj, fi, interp, borderMode=cv2.BORDER_REPLICATE)
    n1, n2, n3 = rng_noise
    cls = Lr["cls"]
    urban = 0 * X if urban_off else S(cv2.GaussianBlur(((cls == 3) | (cls == 9)).astype(np.float32) * (1 - Lr["canopy"].astype(np.float32)), (0, 0), 0.8))
    canopy = S(cv2.GaussianBlur(np.clip(Lr["canopy"].astype(np.float32) + (cls == 1), 0, 1), (0, 0), 1.6))
    natural = np.clip(1 - urban - S(Lr["bld"].astype(np.float32)) - S(np.clip(Lr["road"] * 1.4, 0, 1)) - S(Lr["sea"].astype(np.float32)), 0, 1)
    natural = np.clip((natural - 0.5 + 0.25 * n3) * 2.5 + 0.5, 0, 1)
    slope = S(Lr["slope"]); verge = S(cv2.GaussianBlur((Lr["road"].astype(np.float32) > 0.25).astype(np.float32), (0, 0), 0.8))
    forest = np.clip((canopy + 0.32 * n1 + 0.12 * n3 - 0.42) * 3.0, 0, 1)
    rock = np.clip((slope - 32) / 15, 0, 1) * np.clip(0.65 + 0.5 * n2, 0, 1) + S(Lr["rock"])
    edge = np.clip(1 - np.abs(canopy - 0.5) * 3.2, 0, 1)
    soil = np.maximum.reduce([np.clip((slope - 22) / 14, 0, 1) * np.clip(0.2 + 0.8 * n2, 0, 1) * (1 - forest) * 0.8,
                              np.clip(verge * (1 - urban) * 0.8 - 0.15, 0, 0.4) * np.clip(0.6 + 0.6 * n3, 0, 1),
                              edge * np.clip(n3 - 0.2, 0, 1) * 0.6, S(Lr["beach"]) * 0.9])
    rock = np.clip(rock, 0, 1); soil = np.clip(soil, 0, 1) * (1 - rock)
    forest = forest * (1 - rock) * (1 - soil * 0.6)
    grass = np.clip(1 - forest - rock - soil, 0, 1)
    W = np.stack([grass, forest, soil, rock], -1) * natural[..., None]
    return W


def main():
    OUT.mkdir(parents=True, exist_ok=True); (OUT / "control").mkdir(exist_ok=True)
    mats = materials()
    Lr = dict(np.load(WORK / "landscape24.npz"))
    Lr["road"] = road_raster(Lr)
    env = json.load(open(PROD / "distant/v22/environment22.json"))
    rng = np.random.default_rng(2405)
    x0, z0, cell = float(Lr["x0"]), float(Lr["z0"]), float(Lr["cell"]); n = Lr["cls"].shape[0]
    ext = [x0, z0, x0 + n * cell, z0 + n * cell]
    # world-anchored noise fields (so chunk borders match): sampled from global rasters at 4 m
    G = 4.0; gn = int(n * cell / G)
    N1 = fbm((gn, gn), rng, [4, 10], [0.6, 0.4]); N2 = fbm((gn, gn), rng, [3, 7], [0.5, 0.5]); N3 = fbm((gn, gn), rng, [1.5, 4], [0.5, 0.5])

    def noise_at(X, Z):
        fj = ((X - x0) / G).astype(np.float32); fi = ((Z - z0) / G).astype(np.float32)
        return [cv2.remap(N, fj, fi, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT) for N in (N1, N2, N3)]
    chunks = {}
    for c in env["terrain"]["chunks"]:
        b = c["bounds_xz"]
        if b[2] <= ext[0] or b[3] <= ext[1] or b[0] >= ext[2] or b[1] >= ext[3]: continue
        if c.get("land_share", 1) <= 0.001: continue
        RES = 256; px = (b[2] - b[0]) / RES
        xs = b[0] + (np.arange(RES) + 0.5) * px; zs = b[1] + (np.arange(RES) + 0.5) * px
        X, Z = np.meshgrid(xs, zs)
        W = weights(Lr, X, Z, noise_at(X, Z))
        if W.sum() < 1: continue
        im = (np.clip(W, 0, 1) * 255 + 0.5).astype(np.uint8)
        name = f"{c['id']}.png"
        cv2.imwrite(str(OUT / "control" / name), cv2.cvtColor(im, cv2.COLOR_RGBA2BGRA))
        chunks[c["id"]] = {"file": name, "bounds_xz": b, "px": RES, "mean_weights": W.reshape(-1, 4).mean(0).round(3).tolist()}
    # campus heightfield rectangle, 1024 px; the playable area, paths and buildings keep the existing material (weights 0)
    hf = np.load(DATA / "processed/heightfield.npz"); cx0, cz0, st = float(hf["x0"]), float(hf["z0"]), float(hf["step"])
    cx1 = cx0 + st * (hf["y"].shape[1] - 1); cz1 = cz0 + st * (hf["y"].shape[0] - 1)
    RES = 1024; xs = cx0 + (np.arange(RES) + 0.5) * (cx1 - cx0) / RES; zs = cz0 + (np.arange(RES) + 0.5) * (cz1 - cz0) / RES
    X, Z = np.meshgrid(xs, zs)
    # campus DEM slope at full 8 m resolution (the 10 m landscape slope is coarser)
    gzz, gxx = np.gradient(hf["y"].astype(np.float32), st)
    sl = np.degrees(np.arctan(np.hypot(gxx, gzz))).astype(np.float32)
    Lc = dict(Lr)
    W = weights(Lc, X, Z, noise_at(X, Z), urban_off=True)   # inside the campus rectangle the OSM 'urban' (university) class is not built land
    slope_c = cv2.resize(sl, (RES, RES), interpolation=cv2.INTER_CUBIC)
    rock_c = np.clip((slope_c - 34) / 14, 0, 1) * 0.8
    W[..., 3] = np.maximum(W[..., 3], rock_c * W.sum(-1))
    cam = json.load(open(CAMPUS / "campus.json", encoding="utf-8"))
    keepm = np.zeros((RES, RES), np.uint8)
    tf = lambda P: np.round(((np.asarray(P)[:, [0, -1]] if np.asarray(P).shape[1] == 3 else np.asarray(P)) - [cx0, cz0]) / [(cx1 - cx0) / RES, (cz1 - cz0) / RES] * 4).astype(np.int32)
    cv2.fillPoly(keepm, [tf(cam["playableBoundary"]["polygon"])], 1, shift=2)
    for p in cam["paths"]:
        pts = np.asarray(p["points"], float)
        if len(pts) > 1: cv2.polylines(keepm, [tf(pts)], False, 1, max(1, int(round((p.get("width", 3) + 1.5) / ((cx1 - cx0) / RES) * 4))), shift=2)
    for bb in cam["buildings"]:
        try: cv2.fillPoly(keepm, [tf(np.asarray(bb["footprint"], float))], 1, shift=2)
        except Exception: pass
    # forest floor under the campus's own trees (campus.json vegetation), radius ~4 m
    under = np.zeros((RES, RES), np.float32)
    for v in cam["vegetation"]:
        x, _, z = v["position"]; cx_, cz_ = (x - cx0) / (cx1 - cx0) * RES, (z - cz0) / (cz1 - cz0) * RES
        if 0 <= cx_ < RES and 0 <= cz_ < RES: cv2.circle(under, (int(cx_), int(cz_)), int(4.5 / ((cx1 - cx0) / RES)), 1.0, -1)
    under = cv2.GaussianBlur(under, (0, 0), 3)
    tot = W.sum(-1, keepdims=True)
    W[..., 1] = np.maximum(W[..., 1], under * 0.85 * tot[..., 0]); W[..., 0] = np.clip(tot[..., 0] - W[..., 1:].sum(-1), 0, 1)
    W = cv2.GaussianBlur(W, (0, 0), 2.0)
    soft = cv2.GaussianBlur(keepm.astype(np.float32), (0, 0), 2.0)
    W *= (1 - np.clip(soft * 1.6, 0, 1))[..., None]
    im = (np.clip(W, 0, 1) * 255 + 0.5).astype(np.uint8)
    cv2.imwrite(str(OUT / "control/campus_rect.png"), cv2.cvtColor(im, cv2.COLOR_RGBA2BGRA))
    meta = {"schema": "bounverse.terrain-materials.v24", "layers": mats, "layer_order": [L["id"] for L in LAYERS],
            "control": {"encoding": "PNG RGBA 8 bit, linear (no colour space): R grass, G forest floor, B soil, A rock; 1 - sum keeps the existing albedo",
                        "uv": "u = (x - x_min) / (x_max - x_min), v = (z - z_min) / (z_max - z_min); image row 0 = z_min (north)",
                        "chunks": chunks,
                        "campus_rect": {"file": "campus_rect.png", "bounds_xz": [cx0, cz0, cx1, cz1], "px": RES,
                                        "note": "applies to campus terrain.glb mesh 'terrain' (not 'sea'); playable area, paths and building footprints are zero (unchanged)"}},
            "evidence": {"classes": "OSM land cover (observed class)", "slope": "Copernicus GLO-30 / campus DEM (derived)",
                         "boundaries": "noise-perturbed (inferred)", "materials": "CC0 scans, not photographs of the site"}}
    json.dump(meta, open(OUT / "terrain24.json", "w"), indent=1)
    print("control chunks", len(chunks))


if __name__ == "__main__":
    main()
