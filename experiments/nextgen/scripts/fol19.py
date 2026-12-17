"""Step 19A foliage material correction for the published Step 18A trees (geometry, wind attributes and pivots unchanged).

Problems seen against the registered frames (eval19/DISCREPANCIES19.md item 2): canopies read pale grey-blue with light
fringes and white sparkles.  Causes: (1) baseColorFactor near white on plane/broadleaf (0.92/0.95/0.86) on top of a light
atlas, (2) transparent atlas texels hold unrelated colour that mip-maps into the cut-out edge, (3) translucency map is
as strong at the leaf rim as in the blade, so back-lit rims flare.
Fix, per foliage material: push-pull dilation of leaf RGB into every transparent texel (edge colour = leaf colour at all
mip levels), colour grade toward the species colour measured in the frames, translucency multiplied by an eroded alpha,
species baseColorFactor.  Wood/bark untouched.
usage: python fol19.py [src_glb ...]   default: every published v18 tree plus the new v19 weeping/cedar files."""
import io
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

import windpack18 as W
from common_ng import NG

PUBLIB = NG.parent.parent / "frontend/public/campus/production/library"
OUT = NG / "work/v19/library"

# target mean sRGB of sunlit foliage (opaque atlas texels x factor), from the registered frames:
# stone pine crowns r04/r03 (62,74,40), cypress/cedar (44,58,38), summer plane/broadleaf KM frames (78,98,44)
TARGET = {"stonepine": (62, 78, 34), "cedar": (54, 70, 44), "cypress": (44, 60, 30), "plane": (76, 100, 34), "broadleaf": (74, 98, 32),
          "weeping": (70, 94, 30)}
FACTOR = {"stonepine": (.9, .92, .86), "cedar": (.86, .9, .9), "cypress": (.8, .86, .76), "plane": (.86, .9, .8), "broadleaf": (.86, .9, .8),
          "weeping": (.86, .9, .8)}


def species(name):
    for k in ("stonepine", "cedar", "cypress", "plane", "broadleaf", "weeping"):
        if k in name:
            return k
    return "broadleaf"


def pushpull(rgb, a):
    """fill transparent texels with the average colour of nearby opaque ones (multi-resolution)."""
    w = (a > 127).astype(np.float32)
    levels = [(rgb.astype(np.float32) * w[..., None], w)]
    while min(levels[-1][1].shape) > 4:
        c, ww = levels[-1]
        h2, w2 = c.shape[0] // 2, c.shape[1] // 2
        c2 = cv2.resize(c, (w2, h2), interpolation=cv2.INTER_AREA); ww2 = cv2.resize(ww, (w2, h2), interpolation=cv2.INTER_AREA)
        levels.append((c2, ww2))
    c, ww = levels[-1]; fill = c / np.maximum(ww[..., None], 1e-6)
    for c, ww in reversed(levels[:-1]):
        up = cv2.resize(fill, (c.shape[1], c.shape[0]), interpolation=cv2.INTER_LINEAR)
        mine = c / np.maximum(ww[..., None], 1e-6)
        k = np.clip(ww, 0, 1)[..., None]
        fill = mine * k + up * (1 - k)
    out = rgb.astype(np.float32).copy(); out[a <= 127] = fill[a <= 127]
    return np.clip(out, 0, 255).astype(np.uint8)


def grade(rgb, a, sp, factor):
    """scale opaque texels so mean(rgb x factor) hits the species target, keeping per-texel variation."""
    lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 0), 1 / 2.4) - .055)
    L = lin(rgb.astype(np.float32) / 255)
    m = L[a > 127].mean(0) * np.array(factor)
    t = lin(np.array(TARGET[sp], np.float32) / 255)
    L = L * (t / np.maximum(m, 1e-5))
    return (np.clip(srgb(np.clip(L, 0, 1)), 0, 1) * 255 + .5).astype(np.uint8)


def png(arr):
    b = io.BytesIO(); Image.fromarray(arr).save(b, "PNG", optimize=True); return b.getvalue()


def image_bytes(j, b, ii):
    bv = j["bufferViews"][j["images"][ii]["bufferView"]]; o = bv.get("byteOffset", 0)
    return bytes(b[o:o + bv["byteLength"]])


def set_image(j, b, ii, data):
    while len(b) % 4:
        b += b"\0"
    j["bufferViews"].append({"buffer": 0, "byteOffset": len(b), "byteLength": len(data)}); b += data
    j["images"][ii]["bufferView"] = len(j["bufferViews"]) - 1; j["images"][ii]["mimeType"] = "image/png"
    return b


def process(src, dst):
    j, b = W.read(src); b = bytearray(b)
    sp = species(Path(src).name)
    done = {}
    for m in j["materials"]:
        if "foliage" not in m.get("name", ""):
            continue
        pbr = m["pbrMetallicRoughness"]; ti = pbr["baseColorTexture"]["index"]; ii = j["textures"][ti]["source"]
        if ii not in done:
            im = np.array(Image.open(io.BytesIO(image_bytes(j, b, ii))).convert("RGBA"))
            rgb, a = im[..., :3], im[..., 3]
            rgb = pushpull(grade(rgb, a, sp, FACTOR[sp]), a)
            b = set_image(j, b, ii, png(np.dstack([rgb, a]))); done[ii] = a
        pbr["baseColorFactor"] = [*FACTOR[sp], 1.0]
        ext = m.get("extensions", {}).get("KHR_materials_diffuse_transmission")
        if ext and "diffuseTransmissionTexture" in ext:
            tj = j["textures"][ext["diffuseTransmissionTexture"]["index"]]["source"]
            if tj not in done:
                t = np.array(Image.open(io.BytesIO(image_bytes(j, b, tj))).convert("RGBA"))
                a = done[ii] if done[ii].shape == t.shape[:2] else cv2.resize(done[ii], t.shape[1::-1])
                er = cv2.GaussianBlur(cv2.erode((a > 127).astype(np.uint8) * 255, np.ones((5, 5), np.uint8)), (0, 0), 1.5).astype(np.float32) / 255
                t = (t.astype(np.float32) * er[..., None]).astype(np.uint8)
                b = set_image(j, b, tj, png(t)); done[tj] = None
            ext["diffuseTransmissionFactor"] = min(ext.get("diffuseTransmissionFactor", .35), .28)
        # canopy-scale leaves: weak, rough specular (the blue sky sheen on near-white specular made crowns read grey-blue)
        m.setdefault("extensions", {})["KHR_materials_specular"] = {"specularFactor": .3}
        if "KHR_materials_specular" not in j.setdefault("extensionsUsed", []): j["extensionsUsed"].append("KHR_materials_specular")
        m.setdefault("extras", {})["foliageCorrection"] = {"step": "19A", "dilated": True, "graded_to_srgb": TARGET[sp], "rimTranslucencyEroded": True, "specularFactor": .3}
    # drop now-unreferenced image bytes by repacking
    used = sorted({bv for bv in range(len(j["bufferViews"]))})
    W.write(dst, j, bytes(b))
    return sp


def repack(path):
    """rewrite the buffer keeping only referenced bufferViews (old images become unreferenced after set_image)."""
    j, b = W.read(path)
    ref = set()
    for a in j["accessors"]:
        if "bufferView" in a: ref.add(a["bufferView"])
    for im in j.get("images", []):
        if "bufferView" in im: ref.add(im["bufferView"])
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "bufferView" and isinstance(v, int): ref.add(v)
                else: walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    walk(j.get("extensions", {})); walk(j.get("meshes", []))
    order = sorted(ref); remap = {}; nb = bytearray(); nbv = []
    for i in order:
        bv = dict(j["bufferViews"][i]); o = bv.get("byteOffset", 0)
        while len(nb) % 4: nb += b"\0"
        data = b[o:o + bv["byteLength"]]; bv["byteOffset"] = len(nb); nb += data
        remap[i] = len(nbv); nbv.append(bv)
    j["bufferViews"] = nbv
    for a in j["accessors"]:
        if "bufferView" in a: a["bufferView"] = remap[a["bufferView"]]
    for im in j.get("images", []):
        if "bufferView" in im: im["bufferView"] = remap[im["bufferView"]]
    def fix(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "bufferView" and isinstance(v, int): o[k] = remap[v]
                else: fix(v)
        elif isinstance(o, list):
            for v in o: fix(v)
    fix(j.get("extensions", {})); fix(j.get("meshes", []))
    W.write(path, j, bytes(nb))


def main(files):
    rep = {}
    for src in files:
        src = Path(src).resolve(); cat = src.parent.parent.name if src.parent.name == "v18" else src.parent.name
        dst = OUT / cat / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_suffix(".tmp.glb")
        sp = process(src, tmp); repack(tmp); tmp.replace(dst)
        rep[f"{cat}/{src.name}"] = {"source": str(src.relative_to(NG.parent.parent)).replace("\\", "/"), "species": sp, "bytes": dst.stat().st_size}
        print(cat, src.name, sp, round(dst.stat().st_size / 1e6, 2), "MB", flush=True)
    old = json.load(open(OUT / "foliage19.json")) if (OUT / "foliage19.json").exists() else {}
    old.update(rep); json.dump(old, open(OUT / "foliage19.json", "w"), indent=1)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        main(sys.argv[1:])
    else:
        fs = sorted(PUBLIB.glob("tree_*/v18/*_lod[01].glb"))
        main(fs)
