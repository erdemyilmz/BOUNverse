"""Read glTF binaries (including KHR_mesh_quantization) back into numpy prims, and rewrite them with glb_writer,
keeping every material, texture and image of the source. Used by the Step 17A passes (lightmap UVs, realism)."""
import json
import struct

import numpy as np

from glb_writer import GLB

CT = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8, 5120: np.int8, 5122: np.int16}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
NORM = {5121: 255.0, 5123: 65535.0, 5120: 127.0, 5122: 32767.0}


class Doc:
    def __init__(self, path):
        d = open(path, "rb").read()
        n = struct.unpack("<I", d[12:16])[0]
        self.j = json.loads(d[20:20 + n])
        off = 20 + n
        bl = struct.unpack("<I", d[off:off + 4])[0]
        self.bin = d[off + 8:off + 8 + bl]

    def acc(self, i):
        a = self.j["accessors"][i]; v = self.j["bufferViews"][a["bufferView"]]
        dt = np.dtype(CT[a["componentType"]]); nc = NC[a["type"]]
        o = v.get("byteOffset", 0) + a.get("byteOffset", 0); st = v.get("byteStride", dt.itemsize * nc)
        raw = np.frombuffer(self.bin, np.uint8, count=st * (a["count"] - 1) + dt.itemsize * nc, offset=o)
        arr = np.lib.stride_tricks.as_strided(raw, (a["count"], dt.itemsize * nc), (st, 1)).copy().view(dt).reshape(a["count"], nc)
        if a.get("normalized"):
            arr = np.maximum(arr.astype(np.float32) / NORM[a["componentType"]], -1.0)
        return arr[:, 0] if nc == 1 else arr

    def image(self, i):
        im = self.j["images"][i]; v = self.j["bufferViews"][im["bufferView"]]
        return bytes(self.bin[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]), im.get("mimeType", "image/png"), im.get("name", f"img{i}")

    def prims(self):
        """One entry per primitive: node name, material index/name, float attributes (node translation applied to pos)."""
        out = []
        for node in self.j["nodes"]:
            if "mesh" not in node:
                continue
            t = np.array(node.get("translation", [0, 0, 0]), np.float32)
            for k, pr in enumerate(self.j["meshes"][node["mesh"]]["primitives"]):
                a = pr["attributes"]
                p = {"node": node["name"], "material": pr.get("material"), "pos": self.acc(a["POSITION"]).astype(np.float32) + t,
                     "idx": self.acc(pr["indices"]).astype(np.int64).reshape(-1, 3)}
                for key, nm in (("nrm", "NORMAL"), ("uv", "TEXCOORD_0"), ("uv1", "TEXCOORD_1"), ("uv2", "TEXCOORD_2"), ("color", "COLOR_0")):
                    p[key] = self.acc(a[nm]).astype(np.float32) if nm in a else None
                if p["nrm"] is not None:
                    p["nrm"] = p["nrm"][:, :3] / np.maximum(np.linalg.norm(p["nrm"][:, :3], axis=1, keepdims=True), 1e-6)
                p["matname"] = self.j["materials"][p["material"]]["name"] if p["material"] is not None else ""
                out.append(p)
        return out

    def root(self):
        for n in self.j["nodes"]:
            if "children" in n:
                return n
        return None


def rewrite(doc, prims, path, extra_materials=None, root_extras=None, image_override=None):
    """prims: as from Doc.prims() (may be modified / have uv2). Material indices refer to doc's materials,
    or to extra_materials (index >= len(doc materials)) given as glTF dicts whose texture refs are
    {"bytes":..., "mime":..., "key":...} objects. image_override: {image name: (bytes, mime)}."""
    g = GLB(); tmap = {}
    image_override = image_override or {}
    def tex(ti):
        if ti not in tmap:
            t = doc.j["textures"][ti]; data, mime, name = doc.image(t["source"])
            if name in image_override:
                data, mime = image_override[name]
            clamp = doc.j["samplers"][t.get("sampler", 0)].get("wrapS") == 33071 if doc.j.get("samplers") else False
            tmap[ti] = g.texture(name, data, mime, clamp)
        return tmap[ti]
    def remap(m):
        m = __import__("copy").deepcopy(m)
        def fix(slot):
            if isinstance(slot, dict) and "index" in slot:
                if isinstance(slot["index"], dict):
                    s = slot["index"]; slot["index"] = g.texture(s["key"], s["bytes"], s["mime"], s.get("clamp", False))
                else:
                    slot["index"] = tex(slot["index"])
        pbr = m.get("pbrMetallicRoughness", {})
        for k in ("baseColorTexture", "metallicRoughnessTexture"):
            fix(pbr.get(k))
        for k in ("normalTexture", "occlusionTexture", "emissiveTexture"):
            fix(m.get(k))
        return m
    mats = list(doc.j.get("materials", [])) + list(extra_materials or [])
    mi = {}
    def mat(i):
        if i not in mi:
            g.j["materials"].append(remap(mats[i])); mi[i] = len(g.j["materials"]) - 1
        return mi[i]
    r = doc.root()
    root = g.group(r["name"] if r else "root", extras={**(r.get("extras", {}) if r else {}), **(root_extras or {})})
    by_node = {}
    for p in prims:
        by_node.setdefault(p["node"], []).append(p)
    for name, ps in by_node.items():
        g.mesh(name, [{"pos": p["pos"], "nrm": p["nrm"], "uv": p["uv"], "uv1": p["uv1"], "uv2": p.get("uv2"), "color": p["color"],
                       "idx": p["idx"], "material": mat(p["material"])} for p in ps], parent=root,
               extras=ps[0].get("node_extras"))
    return g.save(path)
