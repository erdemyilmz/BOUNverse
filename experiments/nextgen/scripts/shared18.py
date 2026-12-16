"""Shared KTX2 textures for the compressed tree GLBs: every variant of a species embeds the same bark and foliage
atlas, so the images are moved out of the GLB into <cat>/textures/<name>_<sha8>.ktx2 (deduplicated by content) and
referenced by relative URI. Buffer 0 is compacted; meshopt bufferView extensions are re-offset; the fallback buffer
(EXT_meshopt_compression fallback, no data) is kept.  usage: python shared18.py <compressed trees dir>"""
import hashlib, json, struct, sys
from pathlib import Path


def read(p):
    b = Path(p).read_bytes(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n])
    o = 20 + n; m = struct.unpack("<I", b[o:o + 4])[0]
    return j, b[o + 8:o + 8 + m]


def write(p, j, bin_):
    bin_ = bytes(bin_) + b"\0" * ((4 - len(bin_) % 4) % 4); j["buffers"][0]["byteLength"] = len(bin_)
    js = json.dumps(j, separators=(",", ":")).encode(); js += b" " * ((4 - len(js) % 4) % 4)
    Path(p).write_bytes(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(bin_)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(bin_), 0x004E4942) + bin_)


def share(src, dst, texdir, rel):
    j, b = read(src)
    drop = {}
    for im in j["images"]:
        bv = j["bufferViews"][im.pop("bufferView")]
        data = b[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]]
        h = hashlib.sha256(data).hexdigest()[:8]; name = f"{im.get('name', 'img')}_{h}.ktx2"
        (texdir / name).write_bytes(data); im["uri"] = f"{rel}/{name}"
        drop[id(bv)] = True
    # compact buffer 0: keep every range used by a remaining view (direct, or via the meshopt extension)
    keep = []
    for v in j["bufferViews"]:
        if id(v) in drop:
            continue
        ext = (v.get("extensions") or {}).get("EXT_meshopt_compression")
        tgt = ext if ext and ext["buffer"] == 0 else (v if v["buffer"] == 0 else None)
        if tgt is not None:
            keep.append(tgt)
    out = bytearray(); seen = {}
    for t in sorted(keep, key=lambda t: t.get("byteOffset", 0)):
        k = (t.get("byteOffset", 0), t["byteLength"])
        if k not in seen:
            while len(out) % 4:
                out += b"\0"
            seen[k] = len(out); out += b[k[0]:k[0] + k[1]]
        t["byteOffset"] = seen[k]
    # remove the image views and re-index
    old = j["bufferViews"]; new = [v for v in old if id(v) not in drop]; idx = {id(v): i for i, v in enumerate(new)}
    remap = {i: idx[id(v)] for i, v in enumerate(old) if id(v) in idx}
    for a in j.get("accessors", []):
        if "bufferView" in a:
            a["bufferView"] = remap[a["bufferView"]]
    j["bufferViews"] = new
    write(dst, j, out)


if __name__ == "__main__":
    root = Path(sys.argv[1]); tot = 0
    for cat in sorted(p for p in root.iterdir() if p.is_dir()):
        td = cat / "textures"; td.mkdir(exist_ok=True)
        for g in sorted(cat.glob("*_meshopt_ktx2.glb")):
            share(g, g.with_name(g.name.replace("_meshopt_ktx2", "_shared")), td, "textures")
        s = sum(f.stat().st_size for f in cat.glob("*_shared.glb")) + sum(f.stat().st_size for f in td.iterdir())
        tot += s; print(cat.name, len(list(td.iterdir())), "textures,", round(s / 1e6, 1), "MB with shared textures")
    print("total", round(tot / 1e6, 1), "MB")
