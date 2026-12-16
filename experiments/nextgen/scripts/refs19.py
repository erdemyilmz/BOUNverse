"""Step 19A photographic targets: registered frames -> refs19.json (QA-renderer camera + app camera)."""
import json
import numpy as np
from scipy.spatial.transform import Rotation
from common_ng import NG

PICK = [  # (id, frame suffix, category)
    ("r01_lawn_pedestrian", "t00399000", "Lawn at pedestrian height, Güney Meydan, Hamlin/Washburn behind"),
    ("r02_roundabout_weeping", "t00385000", "Wider campus view: roundabout, weeping tree, lawn, path"),
    ("r03_path_grass_edge", "t00391666", "Path and grass boundary with hedges"),
    ("r04_path_hedges_hamlin", "t00410666", "Path, lawn edge, clipped shrubs, building approach"),
    ("r05_cobble_trees", "t00430333", "Cobbled path, mature trees, Hamlin approach"),
    ("r06_cedars_square", "t00447000", "Mature cedars and the cobbled square west of Hamlin"),
    ("r07_hamlin_approach", "t00457000", "Building approach, stair and railing"),
    ("r08_passage", "t00467000", "Passage between Hamlin and Washburn"),
    ("r09_cafe_terrace", "t00487000", "Café terrace and basketball court fence"),
    ("r10_cafe_summer", "KM_0295", "Café terrace and court, summer"),
]
W, H = 1280, 720

def main():
    C = {c["name"]: c for c in json.load(open(NG / "work/v19/refs/registered_cams.json"))}
    out = []
    for rid, suf, cat in PICK:
        c = next(v for k, v in C.items() if suf in k)
        f, u = np.array(c["fwd"]), np.array(c["up"]); r = np.cross(f, u); r /= np.linalg.norm(r)
        q = Rotation.from_matrix(np.column_stack([r, u, -f])).as_quat().tolist()
        sx, sy = W / c["w"], H / c["h"]
        yaw = float(np.arctan2(-f[0], -f[2])); pitch = float(np.arcsin(f[1]))
        roll = float(np.degrees(np.arctan2(np.dot(r, [0, 1, 0]), np.dot(u, [0, 1, 0]))))
        out.append({"id": rid, "category": cat, "frame": c["name"], "video": c["video"], "registered": True,
                    "qa": {"name": rid, "position": c["pos"], "quaternion": q, "fx": c["fx"] * sx, "fy": c["fy"] * sy, "cx": c["cx"] * sx, "cy": c["cy"] * sy},
                    "app": {"name": rid, "position": c["pos"], "rotation": [pitch, yaw, 0], "fov": c["vfov_deg"]}, "roll_deg": round(roll, 2)})
    json.dump(out, open(NG / "work/v19/refs/refs19.json", "w"), indent=1)
    for o in out: print(o["id"], o["frame"], np.round(o["qa"]["position"], 1), "roll", o["roll_deg"], "fov", round(o["app"]["fov"], 1))

if __name__ == "__main__":
    main()
