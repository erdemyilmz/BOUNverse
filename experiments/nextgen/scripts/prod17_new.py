"""Step 17A: production layout for the new Guney Meydan buildings (BSC-053, BSC-041 with Dodge Hall, BSC-048).
Source: the architecture pipeline's detailed model (campus/models/architecture/<B>.glb, built from spec17 specs).
Materials are renamed by part (<B>_stone, _trim, _glass ...), masonry gets a COLOR_0 channel (white, then weathered by
realism17), LOD1 drops window frames, glazing bars and other sub-metre parts. Writes work/prod/<B>/ (new folders only)."""
import copy
import json
import sys

import numpy as np

from common_ng import NG, CAMPUS
from glb_io import Doc, rewrite

W = NG.parent.parent


def run(b):
    src = CAMPUS / f"models/architecture/{b}.glb"
    out = NG / f"work/prod/{b}"; out.mkdir(parents=True, exist_ok=True)
    meta = json.load(open(W / f"data/architecture/{b}/metadata.json", encoding="utf-8"))
    for lod in (0, 1):
        doc = Doc(src); prims = doc.prims()
        mats = doc.j["materials"]; extra = []; keep = []
        for p in prims:
            key = p["node"].split("_")[-1]
            if lod == 1 and key in ("frame", "iron", "clock"):
                continue
            m = copy.deepcopy(mats[p["material"]]); m["name"] = f"{b}_{key}"
            extra.append(m); p["material"] = len(mats) + len(extra) - 1
            if key in ("stone", "trim", "fascia") and p["color"] is None:
                p["color"] = np.ones((len(p["pos"]), 4), np.float32)
            keep.append(p)
        size = rewrite(doc, keep, out / f"{b}_lod{lod}.glb", extra_materials=extra,
                       root_extras={"step": "17A", "source": f"campus/models/architecture/{b}.glb", "registryId": b})
        tri = sum(len(p["idx"]) for p in keep)
        print(f"{b}_lod{lod}: {tri} tris, {size/1e6:.1f} MB")
    json.dump({"id": b, "name": meta["name"], "position": meta["position"], "status": "inferred massing; facade style from photographs",
               "sources": meta.get("sources", []), "lods": {"0": f"{b}_lod0.glb", "1": f"{b}_lod1.glb"}}, open(out / "meta.json", "w"), indent=1)


if __name__ == "__main__":
    for b in sys.argv[1:] or ["BSC-053", "BSC-041", "BSC-048"]:
        run(b)
