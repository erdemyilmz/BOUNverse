"""Matched-camera comparison for Step 15A. Renders every representation from identical cameras into
experiments/nextgen/eval/<label>/<camera>.png and builds labelled sheets.
A current architectural models (campus.json as shipped, lit)      B Atlas hybrid splat (atlas_pilot/hybrid.spz)
C local Brush (local_pilot)    D multi-view Brush (local_multiview)    E* new meshes (experiments/nextgen, unlit = photo appearance)
usage: compare_ng.py render LABEL [LABEL...] | sheet OUT.jpg LABEL,LABEL,...  [--cams=set]"""
import json
import sys

import cv2
import numpy as np

from common_ng import NG, ROOT, g
from atlas_refined import compare as Cm, render as R

EVAL = NG / "eval"
LR = ROOT / "data/local_reconstruction"
OFF = g.OFFSET.tolist()


def cameras():
    cams = Cm.designed()
    L = Cm.look
    cams += [
        L("v11_court_end_ground_west", (213.5, 93.0), (196.0, 76.0), tgt_h=1.2),          # passage, far end, looking back
        L("v12_lawn_end_ground_east", (186.0, 68.5), (200.0, 81.0), tgt_h=1.4),           # passage, lawn end
        L("v13_stairs_closeup", (196.5, 74.0), (194.0, 75.5), eye=1.6, tgt_h=0.2),        # entrance stairs at Washburn
        L("v14_hamlin_facade_offpath_8m", (176.0, 76.0), (190.0, 90.0), tgt_h=5.0),       # 8 m off the walk
        L("v15_washburn_corner_oblique", (186.0, 60.0), (204.0, 70.0), tgt_h=6.0),
        L("v16_terrace_from_court", (218.0, 84.0), (205.0, 80.0), tgt_h=1.0),
    ]
    for n in ("TMsyf4WBJ9Q_t00456000.jpg", "TMsyf4WBJ9Q_t00472000.jpg", "TMsyf4WBJ9Q_t00490000.jpg"):
        cams.append(R.cam_local(n))
    return cams


SETUPS = {
    "A_architecture": {"meshes": True, "skipAssets": Cm.skip_assets()},
    "B_atlas": {"splats": [{"url": "/campus/atlas_pilot/hybrid.spz", "transform": {"position": OFF}}]},
    "C_local_brush": {"splats": [{"url": "/data/local_reconstruction/candidate/local_pilot.spz", "transform": {"position": OFF}}]},
    "D_multiview_brush": {"splats": [{"url": "/data/local_reconstruction/candidate_mv/local_multiview.spz", "transform": {"position": OFF}}]},
}


def setup_for(label):
    if label in SETUPS:
        return {"background": 0x9fc3e6, **SETUPS[label]}
    spec = json.loads((EVAL / "specs.json").read_text())[label]       # E variants: {"meshes": bool, "skipAssets": [...], "extraMeshes": [...]}
    if spec.get("meshes"):
        spec["skipAssets"] = sorted(set(spec.get("skipAssets", [])) | set(Cm.skip_assets()))
    return {"background": 0x9fc3e6, **spec}


def render(labels):
    cams = cameras()
    for lb in labels:
        R.render(setup_for(lb), cams, EVAL / lb, settle=20)
        print("rendered", lb, len(cams))


def lab(im, t):
    im = im.copy(); cv2.rectangle(im, (0, 0), (im.shape[1], 22), (0, 0, 0), -1)
    cv2.putText(im, t, (5, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA); return im


def sheet(out, labels, names=None, w=400):
    h = w * 9 // 16
    cams = [c["name"] for c in cameras()] if not names else names
    rows = []
    for n in cams:
        r = []
        for lb in labels:
            p = EVAL / lb / f"{n}.png"
            im = cv2.imread(str(p)) if p.exists() else np.full((720, 1280, 3), 40, np.uint8)
            r.append(lab(cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA), f"{lb}  {n[:28]}"))
        rows.append(np.hstack(r))
    cv2.imwrite(str(out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])


if __name__ == "__main__":
    if sys.argv[1] == "render":
        render(sys.argv[2:])
    else:
        names = [a.split("=", 1)[1] for a in sys.argv if a.startswith("--cams=")]
        sheet(sys.argv[2], sys.argv[3].split(","), names[0].split(",") if names else None)
