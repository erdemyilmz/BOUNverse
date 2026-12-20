"""Step 23A: campus material audit (texel density / texture scale, glass, roof) of the production buildings.

For every material of every production building LOD0: world metres per texture repeat (sqrt(world area / UV area),
area-weighted over its triangles), texels per metre, and, where the texture is one of the v20 CC0 library scans (matched
by the pixel hash of the embedded image), the ratio to that scan's real-world tile size (tile_m).  Writes
experiments/nextgen/eval23/campus_audit23.json.
usage: python -m bosphorus23.campus_audit23"""
from __future__ import annotations

import hashlib
import io
import json
import struct

import numpy as np
from PIL import Image

from common import DATA_DIR

ROOT = DATA_DIR.parent
PROD = ROOT / "frontend/public/campus/production"
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def load(path):
    b = path.read_bytes(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n]); bin_ = b[28 + n:]
    def acc(i):
        a = j["accessors"][i]; v = j["bufferViews"][a["bufferView"]]; dt = np.dtype(CT[a["componentType"]]); k = NC[a["type"]]
        off = v.get("byteOffset", 0) + a.get("byteOffset", 0); st = v.get("byteStride", dt.itemsize * k)
        raw = np.frombuffer(bin_, np.uint8, count=st * (a["count"] - 1) + dt.itemsize * k, offset=off)
        arr = np.lib.stride_tricks.as_strided(raw, (a["count"], k * dt.itemsize), (st, 1)).copy().view(dt).reshape(a["count"], k).astype(np.float64)
        if a.get("normalized"):
            arr /= {np.int8: 127, np.uint8: 255, np.int16: 32767, np.uint16: 65535}[CT[a["componentType"]]]
        return arr
    def img(i):
        im = j["images"][i]; v = j["bufferViews"][im["bufferView"]]; o = v.get("byteOffset", 0)
        return bin_[o:o + v["byteLength"]]
    return j, acc, img


def node_mats(j):
    out = {}
    def walk(i, M):
        nd = j["nodes"][i]
        if "matrix" in nd: L = np.array(nd["matrix"]).reshape(4, 4).T
        else:
            T = np.eye(4); T[:3, 3] = nd.get("translation", [0, 0, 0])
            x, y, z, w = nd.get("rotation", [0, 0, 0, 1])
            R = np.eye(4); R[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
            S = np.diag(list(nd.get("scale", [1, 1, 1])) + [1]); L = T @ R @ S
        W = M @ L
        if "mesh" in nd: out.setdefault(nd["mesh"], []).append(W)
        for c in nd.get("children", []): walk(c, W)
    for r in j["scenes"][j.get("scene", 0)]["nodes"]: walk(r, np.eye(4))
    return out


def phash(data):
    im = Image.open(io.BytesIO(data)).convert("L").resize((16, 16)); a = np.asarray(im, np.float32)
    return (a > a.mean()).tobytes()


def main():
    lib = {}
    for mj in (PROD / "materials/v20").glob("*/material.json"):
        M = json.load(open(mj)); a = (mj.parent / "albedo.jpg").read_bytes(); lib[phash(a)] = (mj.parent.name, M["tile_m"])
    man = json.load(open(PROD / "manifest.json", encoding="utf-8"))
    rep = []
    for b in man["buildings"]:
        url = b["lods"]["lod0"]["url"]; p = PROD.parent / url
        j, acc, img = load(p); NM = node_mats(j)
        mats = {}
        for mi, mesh in enumerate(j["meshes"]):
            for W in NM.get(mi, [np.eye(4)]):
                for pr in mesh["primitives"]:
                    if "TEXCOORD_0" not in pr["attributes"] or "indices" not in pr: continue
                    P = acc(pr["attributes"]["POSITION"]); P = (np.c_[P, np.ones(len(P))] @ W.T)[:, :3]
                    U = acc(pr["attributes"]["TEXCOORD_0"]); I = acc(pr["indices"]).astype(int).reshape(-1, 3)
                    tt = j["materials"][pr.get("material", 0)].get("pbrMetallicRoughness", {}).get("baseColorTexture", {}).get("extensions", {}).get("KHR_texture_transform")
                    if tt and "scale" in tt: U = U * np.array(tt["scale"])
                    aw = 0.5 * np.linalg.norm(np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]), axis=1)
                    du1, du2 = U[I[:, 1]] - U[I[:, 0]], U[I[:, 2]] - U[I[:, 0]]
                    au = 0.5 * np.abs(du1[:, 0] * du2[:, 1] - du1[:, 1] * du2[:, 0])
                    ok = (aw > 1e-4) & (au > 1e-12)
                    r = mats.setdefault(pr.get("material", 0), [0.0, 0.0, []]); r[0] += aw[ok].sum(); r[1] += au[ok].sum(); r[2].append(np.sqrt(aw[ok] / au[ok]))
        for mi, (aw, au, ms) in mats.items():
            m = j["materials"][mi]; name = m.get("name", str(mi)); pb = m.get("pbrMetallicRoughness", {})
            e = {"building": b["name"], "asset": b["assetId"], "url": url, "material": name, "area_m2": round(aw, 1)}
            if au > 0:
                mpr = float(np.sqrt(aw / au)); e["metres_per_repeat"] = round(mpr, 3)
                allm = np.concatenate(ms); e["metres_per_repeat_p10_p90"] = [round(float(np.percentile(allm, 10)), 3), round(float(np.percentile(allm, 90)), 3)]
                ti = pb.get("baseColorTexture", {}).get("index")
                if ti is not None:
                    src = j["textures"][ti]["source"]; data = img(src); w = Image.open(io.BytesIO(data)).size[0]
                    e["texture_px"] = w; e["texels_per_m"] = round(w / mpr, 1)
                    hit = lib.get(phash(data))
                    if hit: e["library"] = hit[0]; e["library_tile_m"] = hit[1]; e["scale_ratio"] = round(mpr / hit[1], 3)
            e["roughness"] = pb.get("roughnessFactor"); e["metallic"] = pb.get("metallicFactor")
            rep.append(e)
    out = ROOT / "experiments/nextgen/eval23/campus_audit23.json"
    json.dump(rep, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    for e in rep:
        print(f'{e["building"][:22]:22} {e["material"][:22]:22} {e.get("metres_per_repeat", "-")!s:>7} {e.get("texels_per_m", "-")!s:>7} {e.get("library", "")} {e.get("scale_ratio", "")}')


if __name__ == "__main__":
    main()


def courses():
    """Course height in metres from the vertical periodicity of each stone / trim texture (autocorrelation of the
    row-mean of horizontal edges) x metres per texel."""
    rep = json.load(open(ROOT / "experiments/nextgen/eval23/campus_audit23.json", encoding="utf-8"))
    man = json.load(open(PROD / "manifest.json", encoding="utf-8"))
    seen = {}
    for e in rep:
        if not any(k in e["material"] for k in ("stone", "trim")) or "metres_per_repeat" not in e or e.get("texture_px", 0) < 256: continue
        key = (e["url"], e["material"])
        if key in seen: continue
        j, acc, img = load(PROD.parent / e["url"])
        m = next(x for x in j["materials"] if x.get("name") == e["material"])
        ti = m["pbrMetallicRoughness"]["baseColorTexture"]["index"]; data = img(j["textures"][ti]["source"])
        a = np.asarray(Image.open(io.BytesIO(data)).convert("L"), np.float32)
        gy = np.abs(np.diff(a, axis=0)).mean(1); gy -= gy.mean()
        ac = np.correlate(gy, gy, "full")[len(gy) - 1:]; ac /= ac[0]
        lo = max(4, int(0.12 / (e["metres_per_repeat"] / a.shape[0])))     # ignore periods under 12 cm
        hi = min(len(ac) // 2, int(1.2 / (e["metres_per_repeat"] / a.shape[0])))
        if hi <= lo + 2: continue
        k = lo + int(np.argmax(ac[lo:hi])); per_m = k * e["metres_per_repeat"] / a.shape[0]
        e["course_height_m"] = round(per_m, 3); e["course_peak"] = round(float(ac[k]), 3)
        seen[key] = e
        print(f'{e["building"][:22]:22} {e["material"][:22]:22} course {per_m:.2f} m (peak {ac[k]:.2f})')
    json.dump(rep, open(ROOT / "experiments/nextgen/eval23/campus_audit23.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
