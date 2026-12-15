"""Side-by-side comparison sheets from the evaluation renders: photo | labels... for held-out frames, and labels
for designed / sweep views.  usage: python -m local_reconstruction.sheets OUT.jpg heldout|designed|sweep LABEL...[:stem,stem]"""
import sys
import cv2
import numpy as np
from common import DATA_DIR, read_json
from atlas_refined.select import OUT as REFINED

EV = DATA_DIR / "local_reconstruction/eval"


def tile(im, text, w=480):
    t = cv2.resize(im, (w, w * 9 // 16)) if im is not None else np.zeros((w * 9 // 16, w, 3), np.uint8)
    cv2.rectangle(t, (0, 0), (w, 18), (0, 0, 0), -1)
    cv2.putText(t, text, (4, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
    return t


def sheet(out, kind, labels, stems):
    rows = []
    for s in stems:
        cols = [tile(cv2.imread(str(REFINED / "frames" / f"{s}.png")), f"photo (held out) {s[-9:]}")] if kind == "heldout" else []
        cols += [tile(cv2.imread(str(EV / l / kind / f"{s}.png")), f"{l}  {s[-24:]}") for l in labels]
        rows.append(np.hstack(cols))
    cv2.imwrite(str(out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 82])


if __name__ == "__main__":
    out, kind, *rest = sys.argv[1:]
    labels = [r for r in rest if not r.startswith(":")]
    st = next((r[1:].split(",") for r in rest if r.startswith(":")), None)
    if st is None:
        st = sorted(p.stem for p in (EV / labels[0] / kind).glob("*.png"))
    sheet(out, kind, labels, st)
