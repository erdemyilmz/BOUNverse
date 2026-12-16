"""Make a tree GLB's bounding box symmetric about its trunk (the asset pivot, origin) in X and Z.
The app recentres library geometry on its bounding-box centre (production-library.ts: geometry.translate(-centre.x,
-min.y, -centre.z)); with an irregular crown that moved the trunk up to 2.9 m off the registered tree position.
Two vertices at (-X, 0, -Z) and (+X, 0, +Z) are appended to the wood primitive as one zero-area triangle (A, B, A):
nothing is drawn, the height (min.y = 0) is unchanged, and the box centre lands on the trunk. Root extras get
boundsSymmetricAboutPivot = true. usage: python pivot18.py file.glb [...]"""
import sys
import numpy as np
import windpack18 as W

DT = {5126: np.float32, 5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32}


def append_rows(j, b, ai, rows):
    a = j["accessors"][ai]; old = W.acc(j, b, ai); dt = DT[a["componentType"]]
    new = np.vstack([old, np.asarray(rows).reshape(len(rows), -1).astype(dt)]).astype(dt)
    while len(b) % 4:
        b += b"\0"
    ov = j["bufferViews"][a["bufferView"]]; bv = {"buffer": 0, "byteOffset": len(b)}
    if "target" in ov:
        bv["target"] = ov["target"]
    row = new.shape[1] * new.itemsize
    if ov.get("target") == 34962 and row % 4:          # vertex attributes: keep 4-byte aligned stride
        st = row + (4 - row % 4); raw = np.zeros((len(new), st), np.uint8); raw[:, :row] = new.view(np.uint8).reshape(len(new), row)
        data = raw.tobytes(); bv["byteStride"] = st
    else:
        data = new.tobytes()
    bv["byteLength"] = len(data); j["bufferViews"].append(bv); b += data
    a["bufferView"] = len(j["bufferViews"]) - 1; a.pop("byteOffset", None); a["count"] = len(new)
    if "min" in a:
        a["min"] = new.min(0).tolist(); a["max"] = new.max(0).tolist()
    return b


def fix(path):
    j, b = W.read(path)
    roots = [n for n in j["nodes"] if (n.get("extras") or {}).get("assetId")]
    if roots and roots[0]["extras"].get("boundsSymmetricAboutPivot"):
        return "already"
    mn = np.min([j["accessors"][p["attributes"]["POSITION"]]["min"] for m in j["meshes"] for p in m["primitives"]], 0)
    mx = np.max([j["accessors"][p["attributes"]["POSITION"]]["max"] for m in j["meshes"] for p in m["primitives"]], 0)
    X, Z = max(-mn[0], mx[0]), max(-mn[2], mx[2])
    wood = next(m for m in j["meshes"] if m.get("name", "").endswith("_wood"))
    p = wood["primitives"][0]; at = p["attributes"]
    n0 = j["accessors"][at["POSITION"]]["count"]
    for key, ai in list(at.items()):
        if key == "POSITION":
            rows = [[-X, 0, -Z], [X, 0, Z]]
        elif key == "NORMAL":
            a = j["accessors"][ai]; one = 127 if a["componentType"] == 5120 else (32767 if a["componentType"] == 5122 else 1.0)
            rows = [[0, one, 0] + ([0] * (len(W.acc(j, b, ai)[0]) - 3))] * 2
        elif key == "_BRANCH":
            rows = [[0, 0, 0, 1]] * 2
        else:                                   # uv, colour, wind: zeros (no sway, no flutter)
            rows = [[0] * W.acc(j, b, ai).shape[1]] * 2
        b = append_rows(j, b, ai, rows)
    b = append_rows(j, b, p["indices"], [[n0], [n0 + 1], [n0]])
    for r in roots:
        r["extras"]["boundsSymmetricAboutPivot"] = True
    W.write(path, j, b)
    return f"X {X:.2f} Z {Z:.2f}"


if __name__ == "__main__" and sys.argv[1] != "--compact":
    for f in sys.argv[1:]:
        print(f, fix(f))


def compact(path):
    """drop bufferViews no accessor/image references and repack the binary chunk"""
    j, b = W.read(path)
    used = sorted({a["bufferView"] for a in j["accessors"] if "bufferView" in a} | {i["bufferView"] for i in j.get("images", []) if "bufferView" in i})
    out = bytearray(); remap = {}
    for k in used:
        v = j["bufferViews"][k]
        while len(out) % 4:
            out += b"\0"
        o = v.get("byteOffset", 0); data = b[o:o + v["byteLength"]]; v["byteOffset"] = len(out); out += data; remap[k] = len(remap)
    j["bufferViews"] = [j["bufferViews"][k] for k in used]
    for a in j["accessors"]:
        if "bufferView" in a:
            a["bufferView"] = remap[a["bufferView"]]
    for i in j.get("images", []):
        if "bufferView" in i:
            i["bufferView"] = remap[i["bufferView"]]
    W.write(path, j, out)


if __name__ == "__main__" and sys.argv[1] == "--compact":
    for f in sys.argv[2:]:
        compact(f)
