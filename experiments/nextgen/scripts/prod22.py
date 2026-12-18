"""Step 22A: production layout + realism pass for buildings changed in 21A (Hamlin roof), same steps as prod20,
written to work/v22/r/work/prod/<B>/ and work/v22/bldg/<B>/ (new folders only).  usage: prod21.py BSC-021"""
import sys
import prod20, realism17
from common_ng import NG
prod20.R = NG / "work/v22/r"; prod20.OUT = NG / "work/v22/bldg"
realism17.NG = prod20.R; realism17.V17 = prod20.OUT
for b in sys.argv[1:]:
    prod20.layout(b, prod20.W / f"data/architecture/{b}/v22/{b}_v22_arch.glb")
    realism17.run(b)
