"""Step 24A: glTF 2.0 binary writer (extends the 23A writer): normal / ORM textures, alpha cutoff, external or embedded
images, custom vertex attributes (e.g. _WIND u8 normalised, _BRANCH float), TEXCOORD_1, per-node extras and
optional node translation (for LOD / instancing libraries the node is identity).

Prim = dict(pos, idx, nrm, uv, uv1, col (N,3|4 linear 0-1), attrs={name: (array, "u8n"|"f32")}, mat)
Mat  = dict(name, color, metal, rough, tex, ntex, otex (ORM: R occlusion G rough B metal), etex, emissive, alpha,
            alphaCutoff, doubleSided, extras, nscale)   tex/ntex/otex = bytes (embedded) or str (relative uri)"""
from __future__ import annotations

import json
import struct

import numpy as np


def normals(pos, idx):
    n = np.zeros_like(pos, dtype=np.float64)
    t = np.asarray(idx).reshape(-1, 3)
    a, b, c = pos[t[:, 0]], pos[t[:, 1]], pos[t[:, 2]]
    f = np.cross(b - a, c - a)
    for k in range(3):
        np.add.at(n, t[:, k], f)
    L = np.linalg.norm(n, axis=1, keepdims=True); L[L == 0] = 1
    return (n / L).astype(np.float32)


def write(path, meshes, mats, extras=None, generator="bounverse pipeline 24A"):
    """meshes = [(name, [prims], extras, translation|None)]"""
    bin_ = bytearray(); views = []; accs = []

    def view(data, target=None):
        while len(bin_) % 4: bin_.append(0)
        views.append({"buffer": 0, "byteOffset": len(bin_), "byteLength": len(data), **({"target": target} if target else {})})
        bin_.extend(data); return len(views) - 1

    def acc(a, typ, ctype, target, norm=False, minmax=False):
        a = np.ascontiguousarray(a)
        v = view(a.tobytes(), target)
        d = {"bufferView": v, "componentType": ctype, "count": int(a.shape[0]), "type": typ}
        if norm: d["normalized"] = True
        if minmax: d["min"] = [float(x) for x in a.min(0)]; d["max"] = [float(x) for x in a.max(0)]
        accs.append(d); return len(accs) - 1

    images, textures, gm, imgkey = [], [], [], {}

    def tex(src):
        key = src if isinstance(src, str) else id(src)
        if key not in imgkey:
            if isinstance(src, str):
                images.append({"uri": src})
            else:
                mime = "image/png" if src[:4] == b"\x89PNG" else "image/jpeg"
                images.append({"bufferView": view(src), "mimeType": mime})
            textures.append({"source": len(images) - 1, "sampler": 0})
            imgkey[key] = len(textures) - 1
        return {"index": imgkey[key]}

    for m in mats:
        pbr = {"baseColorFactor": list(m.get("color", [1, 1, 1, 1])), "metallicFactor": m.get("metal", 0.0), "roughnessFactor": m.get("rough", 0.9)}
        o = {"name": m["name"], "pbrMetallicRoughness": pbr}
        if m.get("tex") is not None: pbr["baseColorTexture"] = tex(m["tex"])
        if m.get("otex") is not None:
            t = tex(m["otex"]); pbr["metallicRoughnessTexture"] = t; o["occlusionTexture"] = dict(t)
        if m.get("ntex") is not None: o["normalTexture"] = dict(tex(m["ntex"]), **({"scale": m["nscale"]} if m.get("nscale") else {}))
        if m.get("etex") is not None: o["emissiveTexture"] = tex(m["etex"])
        if m.get("emissive"): o["emissiveFactor"] = list(m["emissive"])
        if m.get("doubleSided"): o["doubleSided"] = True
        if m.get("alpha"): o["alphaMode"] = m["alpha"]
        if m.get("alphaCutoff") is not None: o["alphaCutoff"] = m["alphaCutoff"]
        if m.get("extras"): o["extras"] = m["extras"]
        gm.append(o)
    gmeshes, nodes = [], []
    for item in meshes:
        name, prims, ex = item[:3]; tr = item[3] if len(item) > 3 else None
        P = []
        for p in prims:
            pos = np.asarray(p["pos"], np.float32)
            if len(pos) == 0: continue
            at = {"POSITION": acc(pos, "VEC3", 5126, 34962, minmax=True)}
            idx = p.get("idx")
            nr = p.get("nrm")
            if nr is None: nr = normals(pos.astype(np.float64), np.asarray(idx))
            at["NORMAL"] = acc(np.asarray(nr, np.float32), "VEC3", 5126, 34962)
            if p.get("uv") is not None: at["TEXCOORD_0"] = acc(np.asarray(p["uv"], np.float32), "VEC2", 5126, 34962)
            if p.get("uv1") is not None: at["TEXCOORD_1"] = acc(np.asarray(p["uv1"], np.float32), "VEC2", 5126, 34962)
            if p.get("col") is not None:
                c = np.clip(np.asarray(p["col"], np.float64), 0, 1)
                if c.shape[1] == 3: c = np.c_[c, np.ones(len(c))]
                at["COLOR_0"] = acc((c * 255 + .5).astype(np.uint8), "VEC4", 5121, 34962, norm=True)
            if p.get("col1") is not None:
                at["COLOR_1"] = acc((np.clip(np.nan_to_num(np.asarray(p["col1"], np.float64)), 0, 1) * 255 + .5).astype(np.uint8), "VEC4", 5121, 34962, norm=True)
            for an, (arr, kind) in (p.get("attrs") or {}).items():
                arr = np.asarray(arr)
                typ = {1: "SCALAR", 2: "VEC2", 3: "VEC3", 4: "VEC4"}[arr.shape[1] if arr.ndim > 1 else 1]
                if kind == "u8n":
                    at[an] = acc((np.clip(arr, 0, 1) * 255 + .5).astype(np.uint8), typ, 5121, 34962, norm=True)
                else:
                    at[an] = acc(arr.astype(np.float32), typ, 5126, 34962)
            pr = {"attributes": at, "mode": 4, "material": p.get("mat", 0)}
            if idx is not None:
                idx = np.asarray(idx, np.uint32)
                pr["indices"] = acc(idx, "SCALAR", 5125, 34963)
            P.append(pr)
        if not P: continue
        gmeshes.append({"name": name, "primitives": P})
        nd = {"name": name, "mesh": len(gmeshes) - 1}
        if ex: nd["extras"] = ex
        if tr is not None: nd["translation"] = [float(v) for v in tr]
        nodes.append(nd)
    doc = {"asset": {"version": "2.0", "generator": generator}, "scene": 0,
           "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": gmeshes, "materials": gm,
           "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": len(bin_)}]}
    if images: doc.update(images=images, textures=textures, samplers=[{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}])
    if extras: doc["scenes"][0]["extras"] = extras
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    while len(bin_) % 4: bin_.append(0)
    out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bin_)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(bin_), 0x004E4942) + bytes(bin_)
    open(path, "wb").write(out)
    return len(out)
