"""Step 23A: campus material corrections found by the texture-scale audit (campus_audit23 + campus_texture_scale.jpg).

Only buildings built from CC0 / procedural material (no photo- or video-derived pixels) are changed; Hamlin, Washburn
and Albert Long (22D rights hold) are not touched.  Geometry, UVs, vertex colours (weathering) and lightmap UVs are
unchanged; only images and KHR_texture_transform are edited, so colliders and lightmaps stay valid.

  Theodorus Hall (BSC-014, v21)  stone: the rubble scan read as 0.08-0.10 m courses at the authored 4 m repeat, but the
                                 POI photograph shows light buff coursed ASHLAR (blocks roughly 0.35-0.45 m high, read
                                 from the photograph against the 2.1 m door; estimated).  -> the v20 CC0 ashlar scan
                                 (a20_ashlar_cream, 0.6 m courses at 3 m) at 2.0 m per repeat = 0.40 m courses.
  Anderson Hall (BSC-050, v20)   roof: clay tile rows measured 0.12-0.13 m at the authored 2.6 m repeat; Marseille /
                                 Turkish clay tiles expose ~0.30-0.35 m per row (typical; inferred) -> scale x0.38.
Output: frontend/public/campus/production/buildings/v23/BSC-0xx_lod{0,1}.glb + campus23.json (candidate; production
manifest.json is not switched).
usage: python -m bosphorus23.campus23"""
from __future__ import annotations

import hashlib
import io
import json
import struct

from PIL import Image

from common import DATA_DIR

ROOT = DATA_DIR.parent
PROD = ROOT / "frontend/public/campus/production"
OUT = PROD / "buildings/v23"
LIB = PROD / "materials/v20/a20_ashlar_cream"

FIXES = {
    "BSC-014": {"src": "buildings/v21", "materials": ["BSC-014_stone", "BSC-014_stone_rt"], "replace_with": LIB, "uv_scale": 2.0,
                "why": "rubble scan at 0.08-0.10 m courses -> CC0 ashlar, 0.40 m courses (photograph: coursed ashlar)"},
    "BSC-050": {"src": "buildings/v20", "materials": ["BSC-050_roof"], "replace_with": None, "uv_scale": 0.38,
                "why": "clay tile rows 0.12-0.13 m -> ~0.33 m"},
}


def rw(path):
    b = path.read_bytes(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n]); bl = struct.unpack("<I", b[20 + n:24 + n])[0]
    return j, bytearray(b[28 + n:28 + n + bl])


def save(path, j, bin_):
    while len(bin_) % 4: bin_.append(0)
    j["buffers"][0]["byteLength"] = len(bin_)
    js = json.dumps(j, separators=(",", ":")).encode(); js += b" " * (-len(js) % 4)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bin_)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(bin_), 0x004E4942) + bytes(bin_))


def add_image(j, bin_, data, name):
    while len(bin_) % 4: bin_.append(0)
    j["bufferViews"].append({"buffer": 0, "byteOffset": len(bin_), "byteLength": len(data)}); bin_ += data
    j["images"].append({"bufferView": len(j["bufferViews"]) - 1, "mimeType": "image/jpeg", "name": name})
    return len(j["images"]) - 1


def jpeg(path, size):
    im = Image.open(path).convert("RGB")
    if im.size[0] > size: im = im.resize((size, size), Image.LANCZOS)
    bio = io.BytesIO(); im.save(bio, "JPEG", quality=90); return bio.getvalue()


def main():
    report = {"schema": "bounverse.campus-materials.v1", "step": "23A", "buildings": {}}
    for bid, fx in FIXES.items():
        for lod in ("lod0", "lod1"):
            src = PROD / fx["src"] / f"{bid}_{lod}.glb"; j, bin_ = rw(src)
            mats = [m for m in j["materials"] if m.get("name") in fx["materials"]]
            slots = ("baseColorTexture", "metallicRoughnessTexture")
            if fx["replace_with"] is not None:
                ref = mats[0]; size = 2048 if lod == "lod0" else 1024
                new = {"albedo": add_image(j, bin_, jpeg(fx["replace_with"] / "albedo.jpg", size), "a20_ashlar_cream_albedo"),
                       "orm": add_image(j, bin_, jpeg(fx["replace_with"] / "orm.jpg", size), "a20_ashlar_cream_orm"),
                       "normal": add_image(j, bin_, jpeg(fx["replace_with"] / "normal.jpg", size), "a20_ashlar_cream_normal")}
                samp = j["textures"][ref["pbrMetallicRoughness"]["baseColorTexture"]["index"]].get("sampler")
                def tex(img):
                    t = {"source": img}
                    if samp is not None: t["sampler"] = samp
                    j["textures"].append(t); return len(j["textures"]) - 1
                ta, to, tn = tex(new["albedo"]), tex(new["orm"]), tex(new["normal"])
                for m in mats:
                    pb = m["pbrMetallicRoughness"]; pb["baseColorTexture"] = {"index": ta}; pb["metallicRoughnessTexture"] = {"index": to}
                    pb["metallicFactor"] = 0.0; pb["roughnessFactor"] = 1.0
                    pb["baseColorFactor"] = [0.937, 0.871, 0.688, 1.0]   # keep the 21A buff mean (linear ratio old / new albedo mean)
                    m["normalTexture"] = {"index": tn}; m["occlusionTexture"] = {"index": to}
            for m in mats:
                infos = [m["pbrMetallicRoughness"].get(s) for s in slots] + [m.get("normalTexture"), m.get("occlusionTexture")]
                for ti in infos:
                    if ti is None: continue
                    ti.setdefault("extensions", {})["KHR_texture_transform"] = {"scale": [fx["uv_scale"], fx["uv_scale"]]}
                m.setdefault("extras", {})["step23"] = fx["why"]
            used = j.setdefault("extensionsUsed", [])
            if "KHR_texture_transform" not in used: used.append("KHR_texture_transform")
            dst = OUT / f"{bid}_{lod}.glb"; save(dst, j, bin_)
            report["buildings"].setdefault(bid, {"why": fx["why"], "materials": fx["materials"], "previous": fx["src"]})[lod] = {
                "url": f"production/buildings/v23/{bid}_{lod}.glb", "bytes": dst.stat().st_size, "sha256": hashlib.sha256(dst.read_bytes()).hexdigest()}
    report["rights"] = "CC0 scans (Poly Haven, see materials/v20/*/material.json) and the buildings' existing CC0 / procedural textures; no photo- or video-derived pixels"
    report["not_changed"] = "Hamlin, Washburn, Albert Long (22D rights hold); all geometry, UV0/UV2, COLOR_0, colliders and lightmaps"
    json.dump(report, open(OUT / "campus23.json", "w"), indent=1)
    print(json.dumps(report, indent=1)[:1200])


if __name__ == "__main__":
    main()
