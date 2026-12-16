"""bounverse.wind.v1 'packed' encoding for compressed runtime files. gltfpack (meshoptimizer 1.3) drops custom
attributes (_WIND, _BRANCH), so compressed variants carry the same data in standard slots it preserves:
  COLOR_1    = _WIND  (u8 normalised: x trunk weight, y branch weight, z flutter, w phase)  - identical bytes
  TEXCOORD_1 = (branch pivot index, stiffness)  float32 (pack with gltfpack -vtf so it is not quantised)
  node.extras.windPivots = [[x, y, z], ...]  branch pivots in the mesh's local space (metres), on the node using the mesh
  (pack with gltfpack -kn -ke -kv -vtf)
usage: python windpack18.py in.glb out.glb"""
import json, struct, sys
import numpy as np

CT = {5126: np.float32, 5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def read(path):
    b = open(path, "rb").read(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n])
    o = 20 + n; m = struct.unpack("<I", b[o:o + 4])[0]; bin_ = bytearray(b[o + 8:o + 8 + m])
    return j, bin_


def acc(j, bin_, i):
    a = j["accessors"][i]; v = j["bufferViews"][a["bufferView"]]; nc = NC[a["type"]]; dt = CT[a["componentType"]]
    off = v.get("byteOffset", 0) + a.get("byteOffset", 0); st = v.get("byteStride", 0)
    if st and st != nc * np.dtype(dt).itemsize:
        raw = np.frombuffer(bytes(bin_), np.uint8, count=a["count"] * st, offset=off).reshape(a["count"], st)
        return raw[:, :nc * np.dtype(dt).itemsize].copy().view(dt).reshape(a["count"], nc)
    return np.frombuffer(bytes(bin_), dt, count=a["count"] * nc, offset=off).reshape(a["count"], nc)


def write(path, j, bin_):
    while len(bin_) % 4:
        bin_ += b"\0"
    j["buffers"] = [{"byteLength": len(bin_)}]
    js = json.dumps(j, separators=(",", ":")).encode(); js += b" " * ((4 - len(js) % 4) % 4)
    out = struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(bin_)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(bin_), 0x004E4942) + bytes(bin_)
    open(path, "wb").write(out)


def pack(src, dst):
    j, bin_ = read(src); n = 0
    for mesh in j["meshes"]:
        pivots = []; lut = {}
        for p in mesh["primitives"]:
            at = p["attributes"]
            if "_WIND" not in at or "_BRANCH" not in at:
                continue
            br = acc(j, bin_, at["_BRANCH"]).astype(np.float64)
            idx = np.empty(len(br), np.float32)
            for k, row in enumerate(np.round(br[:, :3], 4)):
                key = tuple(row); idx[k] = lut.setdefault(key, len(lut))
            data = np.c_[idx, br[:, 3]].astype(np.float32)
            while len(bin_) % 4:
                bin_ += b"\0"
            j["bufferViews"].append({"buffer": 0, "byteOffset": len(bin_), "byteLength": data.nbytes, "target": 34962}); bin_ += data.tobytes()
            j["accessors"].append({"bufferView": len(j["bufferViews"]) - 1, "componentType": 5126, "count": len(data), "type": "VEC2",
                                   "min": data.min(0).tolist(), "max": data.max(0).tolist()})
            at["COLOR_1"] = at.pop("_WIND"); at.pop("_BRANCH"); at["TEXCOORD_1"] = len(j["accessors"]) - 1; n += 1
        if lut:
            pivots = [list(k) for k, _ in sorted(lut.items(), key=lambda kv: kv[1])]
            mi = j["meshes"].index(mesh)
            for node in j["nodes"]:                      # node extras survive gltfpack -kn -ke; mesh extras do not
                if node.get("mesh") == mi:
                    node.setdefault("extras", {}).update({"wind": "bounverse.wind.v1-packed", "windPivots": pivots})
    write(dst, j, bin_)
    return n


if __name__ == "__main__":
    print(pack(sys.argv[1], sys.argv[2]), "primitives packed")
