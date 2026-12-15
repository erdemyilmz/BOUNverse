"""Render refined candidates from the A/B cameras and build comparison sheets + metrics.

usage: qa_abc.py LABEL=path/to/splat.spz [LABEL=...]    (splats in the W frame)
Renders go to data/atlas_refined/renders/<LABEL>/; metrics for every rendered set (A, B and the labels) on the
13 held-out frames go to renders/metrics.json; sheets renders/ABC_designed.jpg and renders/ABC_validation.jpg.
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import cv2
import numpy as np
from common import read_json, write_json
from atlas_refined import render as R, compare as C, geometry as g
from atlas_refined.select import OUT

sel = read_json(OUT / "selection.json")
cams = C.designed() + [R.cam_local(n) for n in sel["validation"]]
labels = []
for arg in sys.argv[1:]:
    lab, path = arg.split("=", 1)
    labels.append(lab)
    if pathlib.Path(path).exists():
        url = R.stage_splat(pathlib.Path(path), f"{lab}.spz")
        R.render({"background": 0x9fc3e6, "splats": [{"url": url, "transform": {"position": g.OFFSET.tolist()}}]},
                 cams, OUT / f"renders/{lab}")

sets = ["A_models", "B_original"] + labels
mpath = OUT / "renders/metrics.json"
metrics = read_json(mpath) if mpath.exists() else {}
for s in sets:
    rows = {}
    for n in sel["validation"]:
        stem = n.replace(".jpg", "")
        a = cv2.imread(str(OUT / f"renders/{s}/{stem}.png"))
        b = cv2.imread(str(OUT / "frames" / f"{stem}.png"))
        if a is None:
            continue
        m = cv2.imread(str(OUT / "masks" / f"{stem}.png"), cv2.IMREAD_GRAYSCALE)
        rows[stem] = {k: round(float(v), 4) for k, v in R.metrics(a, b, None if m is None else m > 0).items()}
    if rows:
        keys = next(iter(rows.values())).keys()
        metrics[s] = {"per_frame": rows, "mean": {k: round(float(np.mean([r[k] for r in rows.values()])), 4) for k in keys}}
write_json(mpath, metrics)


def tile(img, label):
    t = cv2.resize(img, (426, 240)) if img is not None else np.zeros((240, 426, 3), np.uint8)
    cv2.rectangle(t, (0, 0), (426, 20), (0, 0, 0), -1)
    cv2.putText(t, label, (4, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
    return t


def sheet(names, with_photo, out):
    rows = []
    for nm in names:
        cols = []
        if with_photo:
            cols.append(tile(cv2.imread(str(OUT / "frames" / f"{nm}.png")), f"photo (held out) {nm[-9:]}"))
        for s in sets:
            cols.append(tile(cv2.imread(str(OUT / f"renders/{s}/{nm}.png")), f"{s} {nm[:28]}"))
        rows.append(np.hstack(cols))
    cv2.imwrite(str(out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])


sheet([c["name"] for c in C.designed()], False, OUT / "renders/ABC_designed.jpg")
sheet([n.replace(".jpg", "") for n in sel["validation"]], True, OUT / "renders/ABC_validation.jpg")
for s in sets:
    if s in metrics:
        print(s, metrics[s]["mean"])
