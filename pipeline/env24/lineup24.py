"""Step 24A: species / LOD lineup renders of the v24 tree library (production daylight reproduction).
usage: python -m env24.lineup24 <tag> <variant,variant,...> [lods=lod0,lod1,lod2] [dist=40]"""
from __future__ import annotations

import sys

from env24.common24 import NG, WORK
from env24 import qa24


def main(tag, vids, lods=("lod0", "lod1", "lod2"), dist=40.0, spacing=None, extra=None, h=8.0):
    ex = [{"url": "/experiments/nextgen/work/library/_floor.glb", "position": [0, 0, 0]}] if (NG / "work/library/_floor.glb").exists() else []
    xs = []
    k = 0
    for v in vids:
        for L in lods:
            sp = spacing or 14.0
            x = k * sp; xs.append(x); k += 1
            ex.append({"url": qa24.url(WORK / "trees" / f"{v}_{L}.glb"), "position": [x, 0, 0]})
    ex += extra or []
    mid = (xs[0] + xs[-1]) / 2
    setup = {"lighting": "production", "hemisphere": 0, "extraMeshes": ex, "background": 0x9fc3e6}
    cams = [qa24.look("front", [mid, 1.7, dist], [mid, h, 0], 55), qa24.look("side", [mid - dist * 0.7, 3, dist * 0.7], [mid, h, 0], 55)]
    return qa24.render(tag, setup, cams)


if __name__ == "__main__":
    a = sys.argv[1:]
    opts = dict(x.split("=") for x in a[2:])
    main(a[0], a[1].split(","), opts.get("lods", "lod0,lod1,lod2").split(","), float(opts.get("dist", 40)), float(opts["spacing"]) if "spacing" in opts else None)
