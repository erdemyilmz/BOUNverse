"""Step 20A architectural material library: CC0 scanned surfaces (Poly Haven, official API) re-toned to colours
measured on the campus photographs, written in the architecture pipeline's material format
(data/architecture/materials/<name>/ albedo.jpg, normal.jpg (GL), orm.jpg, material.json).
  python mat20.py fetch     download 2k JPG maps + provenance into experiments/nextgen/library/src/ph_<id>/
  python mat20.py build     write the a20_* materials"""
import hashlib, json, sys, time, urllib.request
from pathlib import Path
import cv2, numpy as np
NG = Path(__file__).resolve().parents[2]; W = NG.parents[1]
SRC = NG / "library/src"; MAT = W / "data/architecture/materials"
UA = {"User-Agent": "campus-asset-pipeline/1.0"}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=180) as r: return r.read()

# name: (poly haven id, target linear-ish sRGB mean colour, evidence for the colour, roughness range, use)
LIB = {
 "a20_rubble_grey":   ("old_stone_wall", (148, 136, 121), "Anderson wall panels between the window surrounds: warm grey-brown rock-faced rubble (2016 photo panels sampled 124-158 R, 111-145 G, 96-131 B), HWS0S5J4CrM 670 s and Commons 2016 (overcast)", "Anderson panels; reusable for rubble infill (Hamlin/Washburn re-toned)"),
 "a20_rubble_coursed": ("castle_wall_slates", (128, 120, 108), "Hamlin/Washburn coursed brown-grey rubble (Washburn Hall, February 2017 Commons, CC BY 3.0 MHIRM)", "coursed rubble walls"),
 "a20_ashlar_cream":  ("sandstone_blocks_08", (206, 199, 182), "Anderson bays, quoins and surrounds: smooth cream limestone, Commons 2016 / 2005 and the night photo's lit stone", "dressed ashlar: bays, quoin blocks, plinths"),
 "a20_limestone_trim": ("beige_wall_001", (214, 208, 192), "window surrounds, cornices, bands: tooled limestone, same evidence as ashlar_cream, slightly lighter", "carved trim: cornices, surrounds, balusters, bands"),
 "a20_roof_clay":     ("clay_roof_tiles_02", (140, 74, 58), "Anderson red clay tile roof, Commons 2005 (PD) and 2016", "clay tile roofs"),
 "a20_roof_slate":    ("roof_slates_02", (78, 80, 84), "Hamlin / Washburn / Albert Long dark slate (Commons 2017)", "slate roofs"),
 "a20_timber_paint":  ("wood_peeling_paint_weathered", (84, 54, 42), "painted timber window frames; Anderson frames read dark brown in the December 2016 photo (teal eaves in 2005)", "window frames, doors (re-toned per building)"),
 "a20_iron_paint":    ("rusty_painted_metal", (44, 48, 46), "dark painted historic ironwork (railings, balconies) at Washburn and Hamlin", "railings, grilles"),
}
def fetch():
    for name, (pid, *_ ) in LIB.items():
        d = SRC / f"ph_{pid}"; d.mkdir(parents=True, exist_ok=True)
        if (d / "provenance.json").exists(): continue
        files = json.loads(get(f"https://api.polyhaven.com/files/{pid}")); info = json.loads(get(f"https://api.polyhaven.com/info/{pid}"))
        rec = {"id": pid, "source_page": f"https://polyhaven.com/a/{pid}", "license": "CC0-1.0", "license_url": "https://polyhaven.com/license",
               "authors": info.get("authors"), "dimensions_mm": info.get("dimensions"), "files": {}}
        for k in ("Diffuse", "nor_gl", "arm"):
            f = files[k]["2k"]["jpg"]; b = get(f["url"]); out = d / Path(f["url"]).name; out.write_bytes(b)
            rec["files"][k] = {"url": f["url"], "sha256": hashlib.sha256(b).hexdigest()}; time.sleep(1)
        json.dump(rec, open(d / "provenance.json", "w"), indent=1); print("fetched", pid, info.get("dimensions"))
def build():
    for name, (pid, rgb, ev, use) in LIB.items():
        d = SRC / f"ph_{pid}"; rec = json.load(open(d / "provenance.json"))
        f = {k: d / Path(v["url"]).name for k, v in rec["files"].items()}
        alb = cv2.imread(str(f["Diffuse"])).astype(np.float32); arm = cv2.imread(str(f["arm"])); nrm = cv2.imread(str(f["nor_gl"]))
        # re-tone: keep the scan's relative variation (luminance and chroma deviations), move the mean to the measured colour
        lin = (alb / 255) ** 2.2; mean = lin.reshape(-1, 3).mean(0); tgt = (np.array(rgb[::-1], np.float32) / 255) ** 2.2
        lum = lin.mean(-1, keepdims=True); lm = lum.mean()
        rel = lum / lm; chroma = lin / np.maximum(lum, 1e-4) / (mean / mean.mean())
        out = np.clip(tgt * rel * (1 + .5 * (chroma - 1)), 0, 1) ** (1 / 2.2) * 255
        o = MAT / name; o.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(o / "albedo.jpg"), out.astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92])
        cv2.imwrite(str(o / "normal.jpg"), nrm, [cv2.IMWRITE_JPEG_QUALITY, 92])
        cv2.imwrite(str(o / "orm.jpg"), arm[..., :], [cv2.IMWRITE_JPEG_QUALITY, 92])   # Poly Haven ARM = R AO, G rough, B metal (same packing)
        dim = rec.get("dimensions_mm") or [2000, 2000]
        json.dump({"kind": "scan (CC0) re-toned to a campus-measured colour", "source": rec["source_page"], "source_id": pid, "licence": "CC0-1.0",
                   "authors": rec["authors"], "tile_m": dim[0] / 1000, "target_srgb": rgb, "colour_evidence": ev, "use": use, "step": "20A",
                   "texel_density_px_per_m": 2048 / (dim[0] / 1000)}, open(o / "material.json", "w"), indent=1)
        print(name, pid, "tile", dim[0] / 1000, "m")
{"fetch": fetch, "build": build}[sys.argv[1]]()
