"""Alignment check: sharp edges of the GIS architecture drawn into calibrated pilot photographs."""
import sys
import cv2
import numpy as np
from common_ng import NG, ROOT, asset, load_local, g

import json, os
USE_T = os.environ.get("ALIGN") == "1"
names = sys.argv[1:] or ["TMsyf4WBJ9Q_t00456000.jpg", "TMsyf4WBJ9Q_t00472000.jpg", "TMsyf4WBJ9Q_t00490000.jpg", "TMsyf4WBJ9Q_t00440000.jpg"]
segs = []
for b in ("BSC-018", "BSC-021"):
    a = asset(f"arch-{b}")
    for n, m in load_local(a["url"], a["position"]):
        if n.endswith(("_stone", "_roof")):
            from trimesh.grouping import group_rows
            es = m.edges_sorted
            e = es[group_rows(es, require_count=1)]          # open edges: corners, eaves, openings
            sharp = m.face_adjacency_edges[m.face_adjacency_angles > np.radians(30)]
            v = m.vertices
            if USE_T:      # model -> photo frame: inverse of T_photo_to_model
                T = np.array(json.load(open(NG / f"work/align/{b}.json"))["T_photo_to_model"]); Ti = np.linalg.inv(T)
                v = v @ Ti[:3, :3].T + Ti[:3, 3]
            segs.append(v[np.vstack([e, sharp])])
S = np.vstack(segs) - g.OFFSET            # W frame
imgs = []
IMG = ROOT / "data/reconstructions/seg_TMsyf4WBJ9Q_385-500s/dense/images"
for nm in names:
    im = cv2.imread(str(IMG / nm))
    R, C = g.cam_matrices(nm)
    P = (S.reshape(-1, 3) - C) @ R.T
    z = P[:, 2]
    uv = np.column_stack([g.FX * P[:, 0] / z + g.CX, g.FY * P[:, 1] / z + g.CY]).reshape(-1, 2, 2)
    ok = (z.reshape(-1, 2) > 0.5).all(1)
    for (a, b) in uv[ok]:
        if np.abs(a).max() < 5000 and np.abs(b).max() < 5000:
            cv2.line(im, tuple(np.int32(a)), tuple(np.int32(b)), (0, 0, 255), 1, cv2.LINE_AA)
    imgs.append(im if os.environ.get("FULL") else cv2.resize(im, (640, 360)))
cv2.imwrite(str(NG / ("work/overlay_check_T.jpg" if USE_T else "work/overlay_check.jpg")), np.vstack([np.hstack(imgs[:2]), np.hstack(imgs[2:4])]))
