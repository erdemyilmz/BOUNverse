"""Photo vs render sheets.  python sheet19.py out.jpg col1,col2,... [ids]   (col 'photo' = the reference frame)"""
import json, sys
import cv2, numpy as np
from common_ng import NG
EV = NG / "eval19"

def photo(r):
    im = cv2.imread(str(NG / "work/mv_dense/images" / r["frame"])) if r.get("registered") else cv2.imread(str(NG / r["image"]))
    return im

def main(out, cols, ids=None, w=640):
    refs = json.load(open(NG / "work/v19/refs/refs19.json"))
    if ids: refs = [r for r in refs if r["id"] in ids] or [{"id": i} for i in ids]   # non-reference views (no photo)
    rows = []
    for r in refs:
        row = []
        for c in cols:
            im = photo(r) if c == "photo" else cv2.imread(str(EV / c / f"{r['id']}.png"))
            im = np.full((360, w, 3), 40, np.uint8) if im is None else im
            im = cv2.resize(im, (w, int(w * 9 / 16)), interpolation=cv2.INTER_AREA)
            cv2.rectangle(im, (0, 0), (w, 20), (0, 0, 0), -1)
            cv2.putText(im, f"{c}  {r['id']}", (5, 14), cv2.FONT_HERSHEY_SIMPLEX, .42, (255, 255, 255), 1, cv2.LINE_AA)
            row.append(im)
        rows.append(np.hstack(row))
    cv2.imwrite(str(EV / out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 84])

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2].split(","), sys.argv[3].split(",") if len(sys.argv) > 3 else None)
