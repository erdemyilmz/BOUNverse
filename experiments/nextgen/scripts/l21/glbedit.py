"""Minimal GLB JSON-chunk editing (drop nodes by mesh name)."""
import json, struct

def read(path):
    b = open(path, "rb").read(); L = struct.unpack_from("<I", b, 12)[0]; j = json.loads(b[20:20 + L]); rest = b[20 + L:]
    return j, rest

def write(path, j, rest):
    s = json.dumps(j, separators=(",", ":")).encode(); s += b" " * ((4 - len(s) % 4) % 4)
    body = struct.pack("<II", len(s), 0x4E4F534A) + s + rest
    open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body)

def drop_meshes(src, dst, names):
    j, rest = read(src)
    for n in j["nodes"]:
        if "mesh" in n and j["meshes"][n["mesh"]].get("name") in names:
            del n["mesh"]
    write(dst, j, rest)
