"""Step 21A sheets. python sheet21.py out.jpg cam1,cam2 col1,col2,...   column 'photo' = reference photo (cropped as the
camera), 'blend:<tag>' = 50 % photo / render overlay; other columns = eval21/<tag>/<cam>.png. No photo: dark tile."""
import json, sys
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common21 import W21, ROOT
from photocam import PHOTOS
EV = ROOT / "experiments/nextgen/eval21"; CAMS = json.load(open(W21 / "cams21.json"))

REFS = {r["id"]: r for r in json.load(open(ROOT / "experiments/nextgen/work/v19/refs/refs19.json"))}
def photo(cam, w, h):
    if cam in REFS:
        r = REFS[cam]; NGp = ROOT / "experiments/nextgen"
        im = cv2.imread(str(NGp / "work/mv_dense/images" / r["frame"])) if r.get("registered") and r.get("frame") else cv2.imread(str(NGp / r["image"]))
        return None if im is None else cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)
    if cam not in PHOTOS: return None
    im = cv2.imdecode(np.fromfile(str(PHOTOS[cam]), np.uint8), cv2.IMREAD_COLOR); c = CAMS[cam].get("crop")
    if c: im = im[c[1]:c[3], c[0]:c[2]]
    return cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)

def tile(cam, col, w=640):
    h = int(w * 9 / 16); P = photo(cam, w, h)
    if col == "photo": im = P
    elif col.startswith("blend:"):
        R = cv2.imread(str(EV / col[6:] / f"{cam}.png")); im = None if (R is None or P is None) else cv2.addWeighted(P, .5, cv2.resize(R, (w, h)), .5, 0)
    else:
        R = cv2.imread(str(EV / col / f"{cam}.png")); im = None if R is None else cv2.resize(R, (w, h), interpolation=cv2.INTER_AREA)
    im = np.full((h, w, 3), 40, np.uint8) if im is None else im
    cv2.rectangle(im, (0, 0), (w, 20), (0, 0, 0), -1)
    cv2.putText(im, f"{col}  {cam}", (5, 14), cv2.FONT_HERSHEY_SIMPLEX, .42, (255, 255, 255), 1, cv2.LINE_AA)
    return im

if __name__ == "__main__":
    out, cams, cols = sys.argv[1], sys.argv[2].split(","), sys.argv[3].split(",")
    w = int(sys.argv[4]) if len(sys.argv) > 4 else 640
    img = np.vstack([np.hstack([tile(c, k, w) for k in cols]) for c in cams])
    (EV / out).parent.mkdir(parents=True, exist_ok=True); cv2.imwrite(str(EV / out), img, [cv2.IMWRITE_JPEG_QUALITY, 84]); print(EV / out)
