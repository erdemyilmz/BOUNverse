"""Step 20A: production layout + realism pass for the rebuilt historic buildings.
  python prod20.py BSC-050[:<source glb relative to the project root>] ...
Default source: data/architecture/<B>/v20/<B>_v20_arch.glb (built by pipeline/architecture/<name>20.py).
Same steps as prod17_new (material per part, COLOR_0 on masonry, LOD1 without frames / iron / clock) and realism17
(weathering, glass interiors), written to work/v20/r/work/prod/<B>/ and work/v20/bldg/<B>/ (new folders only)."""
import copy, json, sys
from pathlib import Path
import numpy as np
from common_ng import NG
from glb_io import Doc, rewrite
import realism17

W = NG.parent.parent
R = NG / "work/v20/r"; OUT = NG / "work/v20/bldg"


def layout(b, src):
    out = R / f"work/prod/{b}"; out.mkdir(parents=True, exist_ok=True)
    meta = json.load(open(W / f"data/architecture/{b}/metadata.json", encoding="utf-8"))
    for lod in (0, 1):
        doc = Doc(src); prims = doc.prims(); mats = doc.j["materials"]; extra = []; keep = []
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
                       root_extras={"step": "20A", "source": str(src.relative_to(W)).replace("\\", "/"), "registryId": b})
        print(f"{b}_lod{lod}: {sum(len(p['idx']) for p in keep)} tris, {size/1e6:.1f} MB")
    json.dump({"id": b, "name": meta["name"], "position": meta["position"], "status": "step 20A reconstruction; see spec20.json for observed / estimated / inferred",
               "sources": meta.get("sources", []), "lods": {"0": f"{b}_lod0.glb", "1": f"{b}_lod1.glb"}}, open(out / "meta.json", "w"), indent=1)


if __name__ == "__main__":
    realism17.NG = R; realism17.V17 = OUT
    for a in sys.argv[1:]:
        b, _, s = a.partition(":")
        src = W / (s or f"data/architecture/{b}/v20/{b}_v20_arch.glb")
        layout(b, src)
        realism17.run(b)
