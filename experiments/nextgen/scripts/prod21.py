"""Step 21A: production layout + realism pass for buildings changed in 21A (Theodorus gables), same steps as prod20,
written to work/v21/r/work/prod/<B>/ and work/v21/bldg/<B>/ (new folders only).  usage: prod21.py BSC-014"""
import sys
import prod20, realism17
from common_ng import NG
prod20.R = NG / "work/v21/r"; prod20.OUT = NG / "work/v21/bldg"
realism17.NG = prod20.R; realism17.V17 = prod20.OUT
for b in sys.argv[1:]:
    prod20.layout(b, prod20.W / f"data/architecture/{b}/v21/{b}_v21_arch.glb")
    realism17.run(b)
