"""Free-movement check: how a representation holds up as the camera leaves the recorded walk.

For 4 anchor frames (Güney Meydan, square, passage entry, court) the camera is moved sideways by 0, 3, 8 and 15 m
(the viewing-region tiers), and turned to reverse (180 deg) and side (90 deg) at the anchor. Renders of every
given representation go side by side into renders/sweep_<label>.jpg; the sharpness (Laplacian variance) of each
render is written to renders/sweep_metrics.json.
usage: qa_sweep.py LABEL=splat.spz|A|B ...
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import cv2
import numpy as np
from scipy.spatial.transform import Rotation
from common import DATA_DIR, read_json, write_json
from atlas_refined import render as R, compare as C, geometry as g
from atlas_refined.select import OUT

ANCHORS = ["TMsyf4WBJ9Q_t00411000.jpg", "TMsyf4WBJ9Q_t00439333.jpg", "TMsyf4WBJ9Q_t00466333.jpg", "TMsyf4WBJ9Q_t00483333.jpg"]


def cams():
    out = []
    for a in ANCHORS:
        c = R.cam_local(a)
        q = Rotation.from_quat(c["quaternion"])
        right = q.apply([1, 0, 0]); right[1] = 0; right /= np.linalg.norm(right)
        for off in (0, 3, 8, 15):
            p = np.array(c["position"]) + right * off
            out.append({**c, "name": f"{a[13:21]}_side{off:02d}m", "position": p.tolist()})
        for turn in (90, 180):
            qq = (Rotation.from_euler("y", turn, degrees=True) * q).as_quat().tolist()
            out.append({**c, "name": f"{a[13:21]}_turn{turn}", "quaternion": qq})
    return out


def setup(spec):
    if spec == "A":
        return {"background": 0x9fc3e6, "meshes": True, "skipAssets": C.skip_assets(), "meshCentre": [190, 0, 80], "meshRadius": 260}
    if spec == "B":
        url = R.stage_splat(DATA_DIR / "processed/atlas/downloads/asset_c4b7145d21669b1da3889d68e19f95ef.spz", "B_original.spz")
        return {"background": 0x9fc3e6, "splats": [{"url": url, "transform": C.old_splat_transform()}]}
    p = pathlib.Path(spec)
    url = R.stage_splat(p, p.name)
    return {"background": 0x9fc3e6, "splats": [{"url": url, "transform": {"position": g.OFFSET.tolist()}}]}


cl = cams()
labels = []
for arg in sys.argv[1:]:
    lab, spec = arg.split("=", 1)
    labels.append(lab)
    R.render(setup(spec), cl, OUT / f"renders/sweep_{lab}", settle=12)
mp = OUT / "renders/sweep_metrics.json"
met = read_json(mp) if mp.exists() else {}
for lab in labels:
    rows, m = [], {}
    for i in range(0, len(cl), 6):
        tiles = []
        for c in cl[i:i + 6]:
            im = cv2.imread(str(OUT / f"renders/sweep_{lab}/{c['name']}.png"))
            m[c["name"]] = round(float(cv2.Laplacian(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()), 1)
            t = cv2.resize(im, (384, 216))
            cv2.putText(t, c["name"], (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1, cv2.LINE_AA)
            tiles.append(t)
        rows.append(np.hstack(tiles))
    cv2.imwrite(str(OUT / f"renders/sweep_{lab}.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
    met[lab] = m
write_json(mp, met)
print("ok")
