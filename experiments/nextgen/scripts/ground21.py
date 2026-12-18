"""Step 21A: the 18A ground exporter re-run against Codex's final Step 20B support (live app support functions, same
read-only query), output to work/v21. One change from 18A: where the engine's answer at a vertex belongs to the same
support region as the paving piece, the vertex takes that answer directly (18A re-derived it from area levelY / path
profiles, which no longer equals the 20B support everywhere). Usage: python ground21.py pieces | build"""
import sys, json, types
import ground18 as G
from common_ng import NG
G.G16.MATS["court"] = ("concrete_floor_02", 2.0, (0.061, 0.127, 0.242), "acrylic sports surface, blue: Commons 'South Campus Washburn Hall' 2019 (taken over the court) and r10_cafe_summer frame; court lines not modelled")
G.S = NG / "work/v21/support"; G.OUT = NG / "work/v21/ground"
G.PAVE = json.load(open(G.OUT / "stair_pave.json")) if (G.OUT / "stair_pave.json").exists() else {}
src = open(G.__file__, encoding="utf-8").read()
old = "y = np.array([hfun(rid, v[0], v[1], i) for v, i in zip(V2, idx)]) + LIFT"
new = "y = np.array([(sup[i] if (sup[i] is not None and cov[i] == (None if rid == 'terrain' else rid)) else hfun(rid, v[0], v[1], i)) for v, i in zip(V2, idx)]) + LIFT"
assert src.count(old) == 1
ns = dict(G.__dict__); exec(compile(src.split("def build():")[1].join(["def build():", ""]) if False else "def build():" + src.split("def build():")[1].split("\nif __name__")[0].replace(old, new), G.__file__, "exec"), ns)
build = ns["build"]
if __name__ == "__main__":
    {"pieces": G.pieces, "build": build}[sys.argv[1]]()
