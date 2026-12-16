"""Step 18A compression study and compressed runtime variants. Masters are never modified; everything goes to
work/v18/compressed/ (published later under production/compressed/v18/).
  python compress18.py textures   KTX2 for the shared ground-veg and decal atlases (+ PSNR after transcoding back)
  python compress18.py trees      wind-packed (windpack18) + gltfpack meshopt / KTX2 tree GLBs
  python compress18.py lightmaps  HDR lightmap options: RGBE, RGBE+gzip (HTTP), half-float KTX2+zstd, RGBM8 PNG (error vs master)
  python compress18.py report     writes compression18.json (+ table on stdout)
Tools: KTX-Software 4.4.2 (ktx.exe) and gltfpack 1.3, official GitHub releases, in experiments/nextgen/tools."""
import gzip
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"
import cv2
import numpy as np

NG = Path(__file__).resolve().parents[1]
KTX = NG / "tools/ktx/bin/ktx.exe"; GP = NG / "tools/gltfpack/gltfpack.exe"
LIB = NG / "work/v18/library"; OUT = NG / "work/v18/compressed"; OUT.mkdir(parents=True, exist_ok=True)
REP = OUT / "compression18.json"
sys.path.insert(0, str(NG / "scripts"))
import windpack18


def rep():
    return json.load(open(REP)) if REP.exists() else {}


def save(r):
    REP.write_text(json.dumps(r, indent=1))


def run(args):
    p = subprocess.run([str(a) for a in args], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(" ".join(map(str, args)) + "\n" + p.stdout + p.stderr)
    return p.stdout


def psnr(a, b):
    a = a.astype(np.float64); b = b.astype(np.float64)
    mse = ((a - b) ** 2).mean()
    return 99.0 if mse == 0 else round(float(10 * np.log10(255 ** 2 / mse)), 2)


def decode_ktx(path):
    d = Path(tempfile.mkdtemp())
    run([KTX, "extract", "--transcode", "rgba8", path, d / "o.png"])
    im = cv2.imread(str(next(d.glob("*.png"))), cv2.IMREAD_UNCHANGED); shutil.rmtree(d)
    if im.ndim == 2:
        im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGRA)
    elif im.shape[2] == 3:
        im = cv2.cvtColor(im, cv2.COLOR_BGR2BGRA)
    return im


def ktx_encode(src, dst, kind):
    """colour: sRGB, ETC1S (BasisLZ) q 192 for opaque, UASTC+RDO for alpha cutouts (ETC1S alpha edges flicker);
    normal: UASTC linear (no RDO), attrib (ORM/translucency): UASTC + RDO, linear. All with mipmaps, zstd where allowed."""
    base = [KTX, "create", "--generate-mipmap"]
    if kind == "color":
        a = base + ["--format", "R8G8B8A8_SRGB", "--assign-tf", "srgb", "--encode", "uastc", "--uastc-quality", "2", "--uastc-rdo", "--uastc-rdo-l", "1.0", "--zstd", "18"]
    elif kind == "color_etc1s":
        a = base + ["--format", "R8G8B8A8_SRGB", "--assign-tf", "srgb", "--encode", "basis-lz", "--qlevel", "192", "--clevel", "4"]
    elif kind == "normal":
        a = base + ["--format", "R8G8B8A8_UNORM", "--assign-tf", "linear", "--encode", "uastc", "--uastc-quality", "2", "--zstd", "18"]
    else:
        a = base + ["--format", "R8G8B8A8_UNORM", "--assign-tf", "linear", "--encode", "uastc", "--uastc-quality", "2", "--uastc-rdo", "--uastc-rdo-l", "1.5", "--zstd", "18"]
    tmp = None
    im = cv2.imread(str(src), cv2.IMREAD_UNCHANGED)
    if im.ndim == 2 or im.shape[2] != 4:            # ktx create wants the channel count of --format
        im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGRA if im.ndim == 2 else cv2.COLOR_BGR2BGRA)
        tmp = Path(tempfile.mkdtemp()) / "in.png"; cv2.imwrite(str(tmp), im); src = tmp
    run(a + [src, dst])
    if tmp:
        shutil.rmtree(tmp.parent)


def kind_of(name):
    n = name.lower()
    if "normal" in n or n.endswith("_n.png") or "_nor" in n:
        return "normal"
    if "orm" in n or "trans" in n or "rough" in n or "arm" in n:
        return "attrib"
    return "color"


def textures():
    r = rep(); rows = []
    for tdir, tag in ((LIB / "ground_veg/textures", "ground_veg"), (NG / "work/v18/decals/textures", "decals")):
        for src in sorted(tdir.glob("*.png")):
            k = kind_of(src.name); dst = OUT / tag / "textures" / (src.stem + ".ktx2"); dst.parent.mkdir(parents=True, exist_ok=True)
            ktx_encode(src, dst, k)
            ref = cv2.imread(str(src), cv2.IMREAD_UNCHANGED)
            if ref.ndim == 2:
                ref = cv2.cvtColor(ref, cv2.COLOR_GRAY2BGRA)
            if ref.shape[2] == 3:
                ref = cv2.cvtColor(ref, cv2.COLOR_BGR2BGRA)
            dec = decode_ktx(dst)
            rows.append({"set": tag, "file": src.name, "kind": k, "codec": "UASTC+zstd" + ("+RDO" if k != "normal" else ""), "png_bytes": src.stat().st_size, "ktx2_bytes": dst.stat().st_size,
                         "psnr_rgb_db": psnr(ref[..., :3], dec[..., :3]), "psnr_alpha_db": psnr(ref[..., 3], dec[..., 3]),
                         "gpu_bytes_png": int(ref.shape[0] * ref.shape[1] * 4 * 4 / 3), "gpu_bytes_ktx2": int(ref.shape[0] * ref.shape[1] * 1 * 4 / 3)})
            print(rows[-1], flush=True)
    r["textures"] = rows; save(r)


def trees():
    r = rep(); rows = []
    tj = json.load(open(LIB / "trees.json"))
    for k, v in tj.items():
        for lk, lv in v["lods"].items():
            src = LIB / lv["file"]
            d = OUT / "trees" / v["category"]; d.mkdir(parents=True, exist_ok=True)
            packed = d / f"{k}_{lk}_windpacked.glb"; windpack18.pack(src, packed)
            mo = d / f"{k}_{lk}_meshopt.glb"; full = d / f"{k}_{lk}_meshopt_ktx2.glb"
            common = ["-cc", "-vtf", "-kn", "-km", "-ke", "-kv", "-vp", "16"]
            run([GP, "-i", packed, "-o", mo] + common)
            run([GP, "-i", packed, "-o", full] + common + ["-tc", "-tu", "normal,attrib", "-tq", "9"])
            # verify wind survived
            j, _ = windpack18.read(full)
            ok = all("COLOR_1" in p["attributes"] and "TEXCOORD_1" in p["attributes"] for m in j["meshes"] for p in m["primitives"]) and \
                any("windPivots" in (n.get("extras") or {}) for n in j["nodes"])
            rows.append({"asset": k, "lod": lk, "master_bytes": src.stat().st_size, "meshopt_bytes": mo.stat().st_size, "meshopt_ktx2_bytes": full.stat().st_size,
                         "wind_preserved": ok, "triangles": lv["triangles"]})
            packed.unlink()
            print(rows[-1], flush=True)
    r["trees"] = rows; save(r)


def rgbm_encode(E, rng=8.0):
    m = np.clip(E.max(2) / rng, 1e-6, 1); m = np.ceil(m * 255) / 255
    rgb = np.clip(E / (m[..., None] * rng), 0, 1)
    return np.concatenate([np.round(np.sqrt(rgb) * 255), np.round(m * 255)[..., None]], 2).astype(np.uint8)


def rgbm_decode(q, rng=8.0):
    q = q.astype(np.float64) / 255
    return (q[..., :3] ** 2) * q[..., 3:4] * rng


def err(E, D, mask):
    """relative luminance error on covered texels + max abs error, and dynamic range kept"""
    l0 = E[mask] @ [.2126, .7152, .0722]; l1 = D[mask] @ [.2126, .7152, .0722]
    rel = np.abs(l1 - l0) / np.maximum(l0, .02)
    return {"rel_lum_err_p50": round(float(np.percentile(rel, 50)), 5), "rel_lum_err_p99": round(float(np.percentile(rel, 99)), 5),
            "max_abs_err": round(float(np.abs(D[mask] - E[mask]).max()), 4), "E_max_master": round(float(E[mask].max()), 3), "E_max_decoded": round(float(D[mask].max()), 3)}


def lightmaps():
    r = rep(); rows = []
    B = NG / "work/bake18"
    for src in sorted(B.glob("*_lightmap.hdr")):
        E = cv2.imread(str(src), cv2.IMREAD_UNCHANGED)[..., ::-1].astype(np.float64)
        mask = E.max(2) > 0
        row = {"lightmap": src.stem.replace("_lightmap", ""), "res": E.shape[0], "rgbe_hdr_bytes": src.stat().st_size,
               "rgbe_hdr_gzip_bytes": len(gzip.compress(src.read_bytes(), 9))}
        d = OUT / "lightmaps"; d.mkdir(parents=True, exist_ok=True)
        # half float KTX2 + zstd (lossless w.r.t. half precision; three.js KTX2Loader: R16G16B16A16_SFLOAT)
        raw = Path(tempfile.mkdtemp()) / "lm.raw"
        rgba = np.concatenate([E, np.ones_like(E[..., :1])], 2).astype(np.float16)
        raw.write_bytes(rgba.tobytes())               # row 0 = top, as the master
        hk = d / (src.stem + "_rgba16f.ktx2")
        run([KTX, "create", "--raw", "--width", E.shape[1], "--height", E.shape[0], "--format", "R16G16B16A16_SFLOAT", "--assign-tf", "linear", "--zstd", "19", raw, hk])
        shutil.rmtree(raw.parent)
        H = E.astype(np.float16).astype(np.float64)
        row.update({"ktx2_rgba16f_zstd_bytes": hk.stat().st_size, "ktx2_rgba16f_err": err(E, H, mask)})
        # RGBM 8-bit PNG (range 8, sqrt) - the "ordinary 8-bit texture" route, measured only
        q = rgbm_encode(E); pm = d / (src.stem + "_rgbm8.png"); cv2.imwrite(str(pm), q[..., [2, 1, 0, 3]], [cv2.IMWRITE_PNG_COMPRESSION, 9])
        row.update({"rgbm8_png_bytes": pm.stat().st_size, "rgbm8_err": err(E, rgbm_decode(q), mask), "rgbm8_clipped_texels": int(((E.max(2) > 8.0) & mask).sum())})
        # RGBE itself vs a float32 reference is exact by construction (the master *is* RGBE); report its quantisation step
        rows.append(row); print(row, flush=True)
    r["lightmaps"] = rows; save(r)


def report():
    r = rep()
    t = r.get("trees", []); x = r.get("textures", []); l = r.get("lightmaps", [])
    s = lambda rows, k: sum(row[k] for row in rows)
    summ = {}
    if t:
        summ["trees"] = {"master_MB": round(s(t, "master_bytes") / 1e6, 1), "meshopt_MB": round(s(t, "meshopt_bytes") / 1e6, 1), "meshopt_ktx2_MB": round(s(t, "meshopt_ktx2_bytes") / 1e6, 1),
                         "wind_preserved_all": all(row["wind_preserved"] for row in t)}
    if x:
        summ["shared_textures"] = {"png_MB": round(s(x, "png_bytes") / 1e6, 2), "ktx2_MB": round(s(x, "ktx2_bytes") / 1e6, 2), "gpu_png_MB": round(s(x, "gpu_bytes_png") / 1e6, 1),
                                   "gpu_ktx2_MB": round(s(x, "gpu_bytes_ktx2") / 1e6, 1), "psnr_rgb_min_db": min(row["psnr_rgb_db"] for row in x)}
    if l:
        summ["lightmaps"] = {"rgbe_MB": round(s(l, "rgbe_hdr_bytes") / 1e6, 1), "rgbe_gzip_MB": round(s(l, "rgbe_hdr_gzip_bytes") / 1e6, 1),
                             "ktx2_rgba16f_zstd_MB": round(s(l, "ktx2_rgba16f_zstd_bytes") / 1e6, 1), "rgbm8_png_MB": round(s(l, "rgbm8_png_bytes") / 1e6, 1),
                             "rgbm8_rel_err_p99_max": max(row["rgbm8_err"]["rel_lum_err_p99"] for row in l),
                             "rgba16f_rel_err_p99_max": max(row["ktx2_rgba16f_err"]["rel_lum_err_p99"] for row in l)}
    r["summary"] = summ; save(r); print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    {"textures": textures, "trees": trees, "lightmaps": lightmaps, "report": report}[sys.argv[1]]()
