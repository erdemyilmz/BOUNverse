"""Step 23A: minimal glTF 2.0 binary writer (no external deps beyond numpy/PIL).

Prim = dict(pos (N,3) f32, idx (M,) u32 or None, nrm (N,3)|None, uv (N,2)|None, col (N,3|4)|None, mode 4|1, mat=int)
Mat  = dict(name, color [r,g,b,a] linear, metal, rough, emissive [r,g,b], emissiveStrength, tex=PNG/JPG bytes|None,
            etex=bytes|None, doubleSided, alpha "OPAQUE"|"MASK"|"BLEND", unlit)
Nodes: write(path, meshes=[(name, [prims], extras)], mats, empties=[(name, [x,y,z], extras)], extras={})"""
from __future__ import annotations

import json
import struct

import numpy as np


def normals(pos, idx):
    n = np.zeros_like(pos, dtype=np.float64)
    t = idx.reshape(-1, 3)
    a, b, c = pos[t[:, 0]], pos[t[:, 1]], pos[t[:, 2]]
    f = np.cross(b - a, c - a)
    for k in range(3):
        np.add.at(n, t[:, k], f)
    L = np.linalg.norm(n, axis=1, keepdims=True); L[L == 0] = 1
    return (n / L).astype(np.float32)


def write(path, meshes, mats, empties=(), extras=None):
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

    images, textures, gm = [], [], []
    for m in mats:
        pbr = {"baseColorFactor": list(m.get("color", [1, 1, 1, 1])), "metallicFactor": m.get("metal", 0.0), "roughnessFactor": m.get("rough", 0.9)}
        o = {"name": m["name"], "pbrMetallicRoughness": pbr}
        for key, slot in (("tex", "baseColorTexture"), ("etex", "emissiveTexture")):
            if m.get(key) is not None:
                if isinstance(m[key], str):              # external image (relative uri, shared between GLBs)
                    images.append({"uri": m[key]})
                else:
                    mime = "image/png" if m[key][:4] == b"\x89PNG" else "image/jpeg"
                    images.append({"bufferView": view(m[key]), "mimeType": mime})
                textures.append({"source": len(images) - 1, "sampler": 0})
                (pbr if slot == "baseColorTexture" else o)[slot] = {"index": len(textures) - 1}
        if m.get("emissive"): o["emissiveFactor"] = list(m["emissive"])
        ext = {}
        if m.get("emissiveStrength"): ext["KHR_materials_emissive_strength"] = {"emissiveStrength": m["emissiveStrength"]}
        if m.get("unlit"): ext["KHR_materials_unlit"] = {}
        if ext: o["extensions"] = ext
        if m.get("doubleSided"): o["doubleSided"] = True
        if m.get("alpha"): o["alphaMode"] = m["alpha"]
        if m.get("extras"): o["extras"] = m["extras"]
        gm.append(o)
    gmeshes, nodes = [], []
    for name, prims, ex in meshes:
        P = []
        for p in prims:
            pos = np.asarray(p["pos"], np.float32)
            if len(pos) == 0: continue
            at = {"POSITION": acc(pos, "VEC3", 5126, 34962, minmax=True)}
            idx = p.get("idx"); mode = p.get("mode", 4)
            if mode == 4:
                nr = p.get("nrm")
                if nr is None: nr = normals(pos.astype(np.float64), np.asarray(idx))
                at["NORMAL"] = acc(np.asarray(nr, np.float32), "VEC3", 5126, 34962)
            if p.get("uv") is not None: at["TEXCOORD_0"] = acc(np.asarray(p["uv"], np.float32), "VEC2", 5126, 34962)
            if p.get("col") is not None:
                c = np.clip(np.asarray(p["col"], np.float64), 0, 1)
                at["COLOR_0"] = acc((c * 255 + .5).astype(np.uint8) if c.shape[1] == 4 else np.c_[(c * 255 + .5).astype(np.uint8), np.full(len(c), 255, np.uint8)], "VEC4", 5121, 34962, norm=True)
            pr = {"attributes": at, "mode": mode, "material": p.get("mat", 0)}
            if idx is not None:
                idx = np.asarray(idx, np.uint32)
                pr["indices"] = acc(idx, "SCALAR", 5125, 34963)
            P.append(pr)
        if not P: continue
        gmeshes.append({"name": name, "primitives": P})
        nodes.append({"name": name, "mesh": len(gmeshes) - 1, **({"extras": ex} if ex else {})})
    for name, t, ex in empties:
        nodes.append({"name": name, "translation": [float(v) for v in t], **({"extras": ex} if ex else {})})
    used = sorted({e for m in gm for e in m.get("extensions", {})})
    doc = {"asset": {"version": "2.0", "generator": "bounverse pipeline 23A"}, "scene": 0,
           "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": gmeshes, "materials": gm,
           "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": len(bin_)}]}
    if images: doc.update(images=images, textures=textures, samplers=[{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}])
    if used: doc["extensionsUsed"] = used
    if extras: doc["scenes"][0]["extras"] = extras
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    while len(bin_) % 4: bin_.append(0)
    out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bin_)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(bin_), 0x004E4942) + bytes(bin_)
    open(path, "wb").write(out)
    return len(out)


class Builder:
    """accumulates triangles per material; boxes / beams / tubes / quads"""
    def __init__(self):
        self.p = {}

    def _b(self, mat):
        return self.p.setdefault(mat, {"pos": [], "idx": [], "nrm": [], "uv": [], "n": 0})

    def tris(self, mat, V, F, N=None, UV=None):
        b = self._b(mat); V = np.asarray(V, np.float64)
        if N is None:  # flat normals: unweld
            F0 = np.asarray(F).ravel(); V = V[F0]; F = np.arange(len(V)).reshape(-1, 3)
            if UV is not None: UV = np.asarray(UV)[F0]
            f = np.cross(V[1::3] - V[0::3], V[2::3] - V[0::3]); f /= np.maximum(np.linalg.norm(f, axis=1, keepdims=True), 1e-12)
            N = np.repeat(f, 3, 0)
        b["pos"].append(V); b["idx"].append(np.asarray(F).ravel() + b["n"]); b["nrm"].append(np.asarray(N))
        b["uv"].append(np.zeros((len(V), 2)) if UV is None else np.asarray(UV)); b["n"] += len(V)

    def beam(self, mat, a, c, w, d=None, up=(0, 1, 0)):
        """box beam from a to c, section w (across, horizontal-ish) x d"""
        a, c = np.asarray(a, float), np.asarray(c, float); d = d or w
        ax = c - a; L = np.linalg.norm(ax); ax /= L
        u = np.cross(ax, up)
        if np.linalg.norm(u) < 1e-6: u = np.cross(ax, (1, 0, 0))
        u /= np.linalg.norm(u); v = np.cross(u, ax)
        corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ring = lambda p: [p + u * sx * w / 2 + v * sy * d / 2 for sx, sy in corners]
        V = ring(a) + ring(c)
        F = []
        for k in range(4):
            k1 = (k + 1) % 4
            F += [k, 4 + k1, k1, k, 4 + k, 4 + k1]
        F += [0, 1, 2, 0, 2, 3, 4, 6, 5, 4, 7, 6]          # outward-facing (verified: all face normals point away from the axis)
        self.tris(mat, V, F)

    def taper(self, mat, base, top, wb, db, wt, dt, yaw_axis):
        """vertical tapered box (tower leg) from base point to top point; yaw_axis = unit xz vector for width"""
        base, top = np.asarray(base, float), np.asarray(top, float)
        ax = np.array([yaw_axis[0], 0, yaw_axis[1]]); ax /= np.linalg.norm(ax); ay = np.array([-ax[2], 0, ax[0]])
        rb = [base + ax * sx * wb / 2 + ay * sy * db / 2 for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        rt = [top + ax * sx * wt / 2 + ay * sy * dt / 2 for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        V = rb + rt; F = []
        for k in range(4):
            k1 = (k + 1) % 4; F += [k, 4 + k1, k1, k, 4 + k, 4 + k1]
        F += [4, 6, 5, 4, 7, 6]
        self.tris(mat, V, F)

    def prims(self, matindex):
        out = []
        for m, b in self.p.items():
            if not b["pos"]: continue
            out.append({"pos": np.concatenate(b["pos"]).astype(np.float32), "idx": np.concatenate(b["idx"]).astype(np.uint32),
                        "nrm": np.concatenate(b["nrm"]).astype(np.float32), "uv": np.concatenate(b["uv"]).astype(np.float32), "mat": matindex[m]})
        return out

    def tri_count(self):
        return sum(int(sum(len(i) for i in b["idx"]) // 3) for b in self.p.values())
