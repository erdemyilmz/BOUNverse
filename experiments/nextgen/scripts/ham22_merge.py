"""Step 22A: Hamlin (BSC-021) production model = the published 17A model (walls with their photo-projected
vertex colours, unchanged below the eave) + the corrected 22A roof zone from the rebuilt model
(work/v22/bldg/BSC-021/*_rebuild.glb: taller mansard, bonnet dormers, corner pavilions, chimneys).

Everything whose triangle centre lies above CUT (local m, just over the 15.4 m eave) is taken from the rebuild,
everything below from 17A; the roof primitive is taken whole from the rebuild.  New stone/trim pieces use the 17A
photo materials with the 17A median colour (chimneys: brick colour, observed red brick in the owner photo).
The slate is re-toned lighter and greyer (the photo shows a mid grey slate/zinc mansard, not navy).
usage: ham22_merge.py"""
import json
import shutil

import cv2
import numpy as np

from common_ng import NG, CAMPUS
from glb_io import Doc, rewrite

B = "BSC-021"
OUT = NG / "work/v22/bldg" / B
CUT = 15.5
BRICK = np.array([0.62, 0.36, 0.30, 1.0], np.float32)


def key(node):
    k = node.split("_", 1)[1]
    return k.replace("_detail", "")


def slate_image(doc, tex_index):
    t = doc.j["textures"][tex_index]
    data, mime, name = doc.image(t["source"])
    a = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR).astype(np.float32)
    g = a.mean(2, keepdims=True)
    a = 0.55 * a + 0.45 * g                     # desaturate the navy
    a = a * (128.0 / max(1.0, float(g.mean())))  # mid-grey mean (sRGB ~128) like the photographed mansard
    a[..., 0] *= 1.04                            # slight blue-grey cast (BGR)
    ok, buf = cv2.imencode(".jpg", np.clip(a, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92])
    return name, buf.tobytes()


def merge(lod):
    old = Doc(CAMPUS / f"production/buildings/v17/{B}_lod{lod}.glb")
    reb_path = OUT / f"{B}_lod{lod}_rebuild.glb"
    if not reb_path.exists() or "22A" not in json.dumps((Doc(OUT / f"{B}_lod{lod}.glb").root() or {}).get("extras", {})):
        shutil.copy2(OUT / f"{B}_lod{lod}.glb", reb_path)
    new = Doc(reb_path)
    omats = old.j["materials"]
    mat_by_key, med = {}, {}
    out = []
    for p in old.prims():
        k = key(p["node"])
        mat_by_key.setdefault(k, p["material"])
        if p["color"] is not None and k not in med:
            med[k] = np.median(p["color"], axis=0)
        if k == "roof":
            continue
        y = p["pos"][p["idx"]][:, :, 1].mean(1)
        keep = y <= CUT
        if not keep.any():
            continue
        if not keep.all():
            p = dict(p, idx=p["idx"][keep])
        out.append(p)
    slate = None
    for p in new.prims():
        k = key(p["node"])
        y = p["pos"][p["idx"]][:, :, 1].mean(1)
        sel = np.ones(len(y), bool) if k == "roof" else y > CUT
        if not sel.any():
            continue
        q = dict(p, idx=p["idx"][sel], uv1=None, node=f"{B}_{k}")
        if k in mat_by_key:
            q["material"] = mat_by_key[k]
        else:
            q["material"] = p["material"] + len(omats)            # rebuild material, appended below
        n = len(q["pos"])
        if k in ("stone", "trim", "fascia"):
            c = np.tile(med.get(k, np.array([0.8, 0.76, 0.68, 1.0], np.float32)), (n, 1)).astype(np.float32)
            if k == "stone":                                       # stone above the eave = chimneys
                c[:] = BRICK
            q["color"] = c
        if k == "roof":
            slate = omats[mat_by_key["roof"]]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
            q["color"] = None if p["color"] is None else np.clip(p["color"] * 0 + 1.0, 0, 1).astype(np.float32)
        out.append(q)
    extra = []
    for m in new.j["materials"]:                                   # rebuild materials referenced by index + len(omats)
        mm = {kk: vv for kk, vv in m.items()}
        def emb(slot):
            if isinstance(slot, dict) and "index" in slot and not isinstance(slot["index"], dict):
                t = new.j["textures"][slot["index"]]; data, mime, name = new.image(t["source"])
                slot = dict(slot, index={"bytes": data, "mime": mime, "key": "reb_" + name})
            return slot
        mm["pbrMetallicRoughness"] = {kk: emb(vv) for kk, vv in m.get("pbrMetallicRoughness", {}).items()}
        for s in ("normalTexture", "occlusionTexture", "emissiveTexture"):
            if s in m:
                mm[s] = emb(m[s])
        extra.append(mm)
    ov = {}
    if slate is not None:
        name, data = slate_image(old, slate)
        ov[name] = (data, "image/jpeg")
        rm = old.j["materials"][mat_by_key["roof"]]
        rm["pbrMetallicRoughness"]["baseColorFactor"] = [0.9, 0.92, 0.96, 1.0]   # photo: mid grey slate, not navy
    dst = OUT / f"{B}_lod{lod}.glb"
    size = rewrite(old, out, dst, extra_materials=extra, image_override=ov,
                   root_extras={"step": "22A", "registryId": B,
                                "source": "17A production walls (photo-projected colours) + 22A roof zone above 15.5 m "
                                          "(pipeline/architecture/hamlin22.py)"})
    print(f"{dst.name}: {sum(len(p['idx']) for p in out)} tris, {size / 1e6:.1f} MB")


if __name__ == "__main__":
    for lod in (0, 1):
        merge(lod)
