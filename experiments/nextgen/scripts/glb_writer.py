"""Minimal glTF 2.0 binary writer: meshes with POSITION/NORMAL/TEXCOORD_0(/COLOR_0), uint32 indices, PBR materials
whose textures may be SHARED between materials (one image stored once), named nodes with translation.
UV convention: callers pass glTF UVs (origin top-left of the image)."""
import json
import struct

import numpy as np


class GLB:
    def __init__(self):
        self.bin = bytearray(); self.j = {"asset": {"version": "2.0", "generator": "campus nextgen pipeline"},
                                         "scene": 0, "scenes": [{"nodes": []}], "nodes": [], "meshes": [], "materials": [],
                                         "accessors": [], "bufferViews": [], "images": [], "textures": [], "samplers": [
                                             {"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497},
                                             {"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}]}
        self._img = {}

    def _view(self, data, target=None):
        while len(self.bin) % 4:
            self.bin += b"\0"
        v = {"buffer": 0, "byteOffset": len(self.bin), "byteLength": len(data)}
        if target:
            v["target"] = target
        self.bin += data; self.j["bufferViews"].append(v)
        return len(self.j["bufferViews"]) - 1

    def _acc(self, arr, typ, target, minmax=False, normalized=False):
        arr = np.ascontiguousarray(arr)
        ct = {np.dtype("float32"): 5126, np.dtype("uint32"): 5125, np.dtype("uint16"): 5123, np.dtype("uint8"): 5121,
              np.dtype("int8"): 5120, np.dtype("int16"): 5122}[arr.dtype]
        a = {"bufferView": self._view(arr.tobytes(), target), "componentType": ct, "count": int(arr.shape[0]), "type": typ}
        if normalized:
            a["normalized"] = True
        if minmax:
            a["min"] = arr.min(0).tolist(); a["max"] = arr.max(0).tolist()
        self.j["accessors"].append(a)
        return len(self.j["accessors"]) - 1

    def _acc_strided(self, arr4, ncomp, ct):
        """VEC3 of 1-byte components stored with a 4-byte stride (glTF vertex attribute alignment)."""
        arr4 = np.ascontiguousarray(arr4)
        v = self._view(arr4.tobytes(), 34962); self.j["bufferViews"][v]["byteStride"] = 4
        self.j["accessors"].append({"bufferView": v, "componentType": ct, "normalized": True, "count": int(len(arr4)), "type": "VEC3"})
        return len(self.j["accessors"]) - 1

    def texture(self, key, data, mime, clamp=False):
        """data: encoded image bytes. Same key -> same texture index (shared)."""
        k = (key, clamp)
        if k in self._img:
            return self._img[k]
        if key not in {kk for kk, _ in self._img}:
            self.j["images"].append({"bufferView": self._view(data), "mimeType": mime, "name": key})
            self._imgidx = getattr(self, "_imgidx", {}); self._imgidx[key] = len(self.j["images"]) - 1
        self.j["textures"].append({"source": self._imgidx[key], "sampler": 1 if clamp else 0})
        self._img[k] = len(self.j["textures"]) - 1
        return self._img[k]

    def material(self, name, base=None, color=(1, 1, 1, 1), mr=None, metallic=0.0, roughness=1.0, normal=None,
                 normal_scale=1.0, occlusion=None, occ_strength=1.0, occ_texcoord=0, alpha=None, cutoff=0.5, double=False, extras=None):
        m = {"name": name, "pbrMetallicRoughness": {"baseColorFactor": list(map(float, color)), "metallicFactor": float(metallic),
                                                     "roughnessFactor": float(roughness)}, "doubleSided": bool(double)}
        if base is not None:
            m["pbrMetallicRoughness"]["baseColorTexture"] = {"index": base}
        if mr is not None:
            m["pbrMetallicRoughness"]["metallicRoughnessTexture"] = {"index": mr}
        if normal is not None:
            m["normalTexture"] = {"index": normal, "scale": float(normal_scale)}
        if occlusion is not None:
            m["occlusionTexture"] = {"index": occlusion, "strength": float(occ_strength)}
            if occ_texcoord:
                m["occlusionTexture"]["texCoord"] = int(occ_texcoord)
        if alpha:
            m["alphaMode"] = alpha
            if alpha == "MASK":
                m["alphaCutoff"] = cutoff
        if extras:
            m["extras"] = extras
        self.j["materials"].append(m)
        return len(self.j["materials"]) - 1

    def mesh(self, name, prims, translation=None, extras=None, parent=None):
        """prims: list of dict(pos, nrm, uv, idx, material, color=None)."""
        P = []
        for p in prims:
            at = {"POSITION": self._acc(p["pos"].astype(np.float32), "VEC3", 34962, minmax=True)}
            if p.get("nrm") is not None:          # KHR_mesh_quantization: int8 normals, padded to 4 bytes
                n8 = np.zeros((len(p["nrm"]), 4), np.int8)
                n8[:, :3] = np.round(np.clip(np.nan_to_num(p["nrm"]), -1, 1) * 127).astype(np.int8)
                at["NORMAL"] = self._acc_strided(n8, 3, 5120)
                self.quantized = True
            if p.get("uv") is not None:
                at["TEXCOORD_0"] = self._acc(p["uv"].astype(np.float32), "VEC2", 34962)
            if p.get("uv1") is not None:
                u16 = np.round(np.clip(p["uv1"], 0, 1) * 65535).astype(np.uint16)
                at["TEXCOORD_1"] = self._acc(u16, "VEC2", 34962, normalized=True); self.quantized = True
            if p.get("uv2") is not None:                                            # lightmap layout (Step 17A)
                u16 = np.round(np.clip(p["uv2"], 0, 1) * 65535).astype(np.uint16)
                at["TEXCOORD_2"] = self._acc(u16, "VEC2", 34962, normalized=True); self.quantized = True
            if p.get("color") is not None:
                c8 = (np.clip(p["color"], 0, 1) * 255 + 0.5).astype(np.uint8)        # 4 bytes / vertex, normalized
                at["COLOR_0"] = self._acc(c8, "VEC4", 34962, normalized=True)
            if p.get("wind") is not None:                                          # custom attribute (Step 17A trees)
                w8 = (np.clip(p["wind"], 0, 1) * 255 + 0.5).astype(np.uint8)
                at["_WIND"] = self._acc(np.ascontiguousarray(np.c_[w8, np.zeros((len(w8), 4 - w8.shape[1]), np.uint8)]), "VEC4", 34962, normalized=True)
            if p.get("branch") is not None:                                        # bounverse.wind.v1 branch pivot + stiffness
                at["_BRANCH"] = self._acc(np.ascontiguousarray(p["branch"], np.float32), "VEC4", 34962)
            idx = p["idx"].ravel()
            idx = idx.astype(np.uint16) if idx.max() < 65535 else idx.astype(np.uint32)
            P.append({"attributes": at, "indices": self._acc(idx, "SCALAR", 34963),
                      "material": p["material"], "mode": 4})
        self.j["meshes"].append({"name": name, "primitives": P})
        node = {"name": name, "mesh": len(self.j["meshes"]) - 1}
        if translation is not None:
            node["translation"] = list(map(float, translation))
        if extras:
            node["extras"] = extras
        self.j["nodes"].append(node)
        ni = len(self.j["nodes"]) - 1
        if parent is None:
            self.j["scenes"][0]["nodes"].append(ni)
        else:
            self.j["nodes"][parent].setdefault("children", []).append(ni)
        return ni

    def group(self, name, translation=None, extras=None):
        node = {"name": name}
        if translation is not None:
            node["translation"] = list(map(float, translation))
        if extras:
            node["extras"] = extras
        self.j["nodes"].append(node); ni = len(self.j["nodes"]) - 1
        self.j["scenes"][0]["nodes"].append(ni)
        return ni

    def save(self, path, scene_extras=None):
        if scene_extras:
            self.j["scenes"][0]["extras"] = scene_extras
        if getattr(self, "quantized", False):
            self.j["extensionsUsed"] = sorted(set(self.j.get("extensionsUsed", [])) | {"KHR_mesh_quantization"})
            self.j["extensionsRequired"] = sorted(set(self.j.get("extensionsRequired", [])) | {"KHR_mesh_quantization"})
        for k in ("images", "textures", "materials", "accessors", "bufferViews", "meshes"):
            if not self.j[k]:
                del self.j[k]
        while len(self.bin) % 4:
            self.bin += b"\0"
        self.j["buffers"] = [{"byteLength": len(self.bin)}]
        js = json.dumps(self.j, separators=(",", ":")).encode()
        js += b" " * ((4 - len(js) % 4) % 4)
        out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(self.bin))
        out += struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(self.bin), 0x004E4942) + bytes(self.bin)
        open(path, "wb").write(out)
        return len(out)
