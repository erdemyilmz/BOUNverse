"""Step 19A reference cameras: registered video frames (COLMAP, work/mv_dense) -> campus-local camera poses."""
import json, sys
import numpy as np
from common_ng import NG, colmap_to_local, g
sys.path.insert(0, str(NG / "scripts"))
from project import read_cams

def local_pose(c):
    C = colmap_to_local(c["C"])[0]
    # camera axes in colmap: x right, y down, z forward  (rows of R)
    f = colmap_to_local(c["C"] + c["R"][2])[0] - C; d = colmap_to_local(c["C"] + c["R"][1])[0] - C
    s = np.linalg.norm(f); f /= s; d /= np.linalg.norm(d)
    return C, f, -d, s

if __name__ == "__main__":
    out = []
    for c in read_cams():
        C, f, up, s = local_pose(c)
        w, h, K = c["w"], c["h"], c["K"]
        out.append({"name": c["name"], "video": c["season"], "pos": C.round(3).tolist(), "fwd": f.round(4).tolist(), "up": up.round(4).tolist(),
                    "w": w, "h": h, "fx": K[0], "fy": K[1], "cx": K[2], "cy": K[3], "vfov_deg": float(np.degrees(2 * np.arctan(h / 2 / K[1])))})
    json.dump(out, open(NG / "work/v19/refs/registered_cams.json", "w"), indent=0)
    print(len(out), "scale", s)
    for v in ("TM", "KM", "HW"):
        P = np.array([o["pos"] for o in out if o["video"] == v]); print(v, len(P), P.min(0).round(1), P.max(0).round(1))
