"""Final bounverse.wind.v1 _WIND layout, a superset of the layout the app already reads (17A: x = sway weight,
y = phase in cycles), so the 18A assets animate correctly in today's runtime and expose more to an updated shader:
  x = sway weight 0 (anchored root) .. 1: what the current runtime multiplies its gust by
      trees: clip(trunk + branch * (1 - stiffness) * 0.6), trunk = (h/H)^1.5;  grass: blade bend weight (h/H)^2
  y = phase in cycles 0..1 (per primary branch for trees, per blade for grass)
  z = flutter weight (leaf/needle card edges)
  w = branch weight, 0 at the primary branch base .. 1 at its tip (0 on the trunk); grass: bend weight
Trunk weight is not stored: the shader computes (position.y / wind.heightM)^1.5.
remap_build(): applied by the generators to their internal layout (x trunk, y branch, z flutter, w phase).
usage: python wind_v1.py file.glb [...]   rewrites _WIND of generator outputs once (root extras windLayout marks it)."""
import sys
import numpy as np


def remap_build(wind, branch=None, grass=False):
    w = np.asarray(wind, np.float64); out = np.zeros_like(w)
    if grass:
        out[:, 0] = w[:, 1]
    else:
        st = np.asarray(branch, np.float64)[:, 3] if branch is not None else np.full(len(w), .5)
        out[:, 0] = np.clip(w[:, 0] + w[:, 1] * (1 - st) * .6, 0, 1)
    out[:, 1] = w[:, 3]; out[:, 2] = w[:, 2]; out[:, 3] = w[:, 1]
    return out


def remap_file(path):
    import windpack18 as W
    j, b = W.read(path)
    roots = [n for n in j["nodes"] if (n.get("extras") or {}).get("assetId")]
    if roots and roots[0]["extras"].get("windLayout") == "v1-final":
        return "already"
    for m in j["meshes"]:
        for p in m["primitives"]:
            at = p["attributes"]
            if "_WIND" not in at:
                continue
            a = j["accessors"][at["_WIND"]]; v = j["bufferViews"][a["bufferView"]]
            off = v.get("byteOffset", 0) + a.get("byteOffset", 0); n = a["count"]
            assert a["componentType"] == 5121 and not v.get("byteStride")
            raw = np.frombuffer(bytes(b[off:off + n * 4]), np.uint8).reshape(n, 4).astype(np.float64) / 255
            br = W.acc(j, b, at["_BRANCH"]) if "_BRANCH" in at else None
            grass = br is None or np.allclose(raw[:, 0], 0)
            new = remap_build(raw, br, grass=grass and not (br is not None and raw[:, 0].max() > 0))
            b[off:off + n * 4] = (np.clip(new, 0, 1) * 255 + .5).astype(np.uint8).tobytes()
    for r in roots:
        r["extras"]["windLayout"] = "v1-final"
    W.write(path, j, b)
    return "remapped"


if __name__ == "__main__":
    for f in sys.argv[1:]:
        print(f, remap_file(f))
