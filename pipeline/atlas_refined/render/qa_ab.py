import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from common import read_json, DATA_DIR
from atlas_refined import render as R, compare as C
from atlas_refined.select import OUT
sel = read_json(OUT / "selection.json")
cams = C.designed() + [R.cam_local(n) for n in sel["validation"]]
which = sys.argv[1:] or ["A", "B"]
if "A" in which:
    R.render({"background": 0x9fc3e6, "meshes": True, "skipAssets": C.skip_assets(), "meshCentre": [190, 0, 80], "meshRadius": 260},
             cams, OUT / "renders/A_models", settle=4)
if "B" in which:
    url = R.stage_splat(DATA_DIR / "processed/atlas/downloads/asset_c4b7145d21669b1da3889d68e19f95ef.spz", "B_original.spz")
    R.render({"background": 0x9fc3e6, "splats": [{"url": url, "transform": C.old_splat_transform()}]}, cams, OUT / "renders/B_original")
print("ok")
