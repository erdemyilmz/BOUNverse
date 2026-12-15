"""Clean plates for transient objects: render a model trained with people/vehicles masked out (so it holds only the
static scene) from every training camera. dataset.export(plate_dir=...) pastes these renders into the masked
person/vehicle regions, so a transparent-sky run (where Brush cannot also ignore pixels) does not learn ghosts.
usage: python -m local_reconstruction.plates SPLAT.spz DATASET_NAME [OUT_DIR]   (default data/local_reconstruction/plates)"""
import sys
from pathlib import Path

from common import DATA_DIR
from atlas_refined import geometry as g, render as R

if __name__ == "__main__":
    splat, ds = Path(sys.argv[1]), sys.argv[2]
    names = [p.stem + ".jpg" for p in (DATA_DIR / "local_reconstruction/datasets" / ds / "images").glob("*.png")]
    url = R.stage_splat(splat, "local_plate_source.spz")
    out = Path(sys.argv[3]) if len(sys.argv) > 3 else DATA_DIR / "local_reconstruction/plates"
    R.render({"background": 0x9fc3e6, "splats": [{"url": url, "transform": {"position": g.OFFSET.tolist()}}]},
             [R.cam_local(n) for n in names], out)
    print(len(names), "plates ->", out)
