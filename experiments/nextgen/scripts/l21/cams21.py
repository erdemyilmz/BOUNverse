"""Step 21A camera set: photo-matched (night, day16 from 20A; gece from pose_gece) + pedestrian views."""
import json, math, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
import render20 as R20
from common21 import W21, NG, sy

def ped(name, eye_xz, look_xz, look_h=None, fov=60.0, eye=1.65):
    x, z = eye_xz; y = float(sy(x, z)) + eye
    lx, lz = look_xz; ly = float(sy(lx, lz)) + (look_h if look_h is not None else eye)
    dx, dz, dy = lx - x, lz - z, ly - y; heading = math.atan2(-dx, -dz); pitch = math.atan2(dy, math.hypot(dx, dz))
    f = 360 / math.tan(math.radians(fov) / 2) * (640 / 360) / (16 / 9)
    return {"name": name, "position": [x, y, z], "quaternion": R20.quat(heading, pitch), "fx": f, "fy": f, "cx": 640, "cy": 360}

def free(name, pos, look, fov=60.0):
    x, y, z = pos; lx, ly, lz = look
    dx, dz, dy = lx - x, lz - z, ly - y; heading = math.atan2(-dx, -dz); pitch = math.atan2(dy, math.hypot(dx, dz))
    f = 360 / math.tan(math.radians(fov) / 2) * (640 / 360) / (16 / 9)
    return {"name": name, "position": [x, y, z], "quaternion": R20.quat(heading, pitch), "fx": f, "fy": f, "cx": 640, "cy": 360}

def photo_cam_roll(name, key, crop, size=(1280, 720)):
    """camera from photocam.Cam (with roll): quaternion of the basis [right, up, -fwd]."""
    from photocam import cams
    from scipy.spatial.transform import Rotation as Rot
    import numpy as np
    c = cams()[key]; M = np.stack([c.right, c.up, -c.fwd], 1); q = Rot.from_matrix(M).as_quat().tolist()
    s = size[0] / (crop[2] - crop[0])
    return {"name": name, "position": c.c.tolist(), "quaternion": q, "fx": c.f * s, "fy": c.f * s, "cx": (c.W / 2 - crop[0]) * s, "cy": (c.H / 2 - crop[1]) * s, "crop": list(crop)}

def build():
    C = json.load(open(NG / "work/v20/cams20.json"))
    out = {"night": C["night"], "day16": C["day16"], "gece": photo_cam_roll("gece", "gece", (0, 150, 1600, 1050))}
    # pedestrian-height gameplay views around the garden and the routes
    out["p_roundabout"] = ped("p_roundabout", (93, 52), (62, 50), look_h=6)
    out["p_stairN_foot"] = ped("p_stairN_foot", (86, 38), (60, 44), look_h=4)
    out["p_stairS_foot"] = ped("p_stairS_foot", (82, 70), (58, 56), look_h=4)
    out["p_terrace"] = ped("p_terrace", (62, 36), (64, 62), look_h=1)
    out["p_terrace_down"] = ped("p_terrace_down", (58, 50), (95, 52), look_h=-2)
    out["p_lawn_path"] = ped("p_lawn_path", (120, 62), (70, 50), look_h=6)
    out["p_court_washburn"] = ped("p_court_washburn", (229, 84), (214, 64), look_h=7, fov=70)
    out["p_meydan_hedges"] = ped("p_meydan_hedges", (118, 60), (135, 45), look_h=1.5)
    out["p_theodorus"] = ped("p_theodorus", (96, 34), (80, 10), look_h=9, fov=70)
    out["p_theodorus_far"] = ped("p_theodorus_far", (106, 27), (78, 8), look_h=9, fov=60)
    out["p_wash_passage"] = ped("p_wash_passage", (182.0, 85.0), (199.0, 72.0), look_h=9, fov=60)
    out["p_hamlin_lawn"] = ped("p_hamlin_lawn", (166.0, 140.0), (188.0, 104.0), look_h=9, fov=55)
    out["ref_hamlin_photo"] = ped("ref_hamlin_photo", (146.0, 90.0), (188.0, 96.0), look_h=12, fov=58)
    out["air_bosphorus_e"] = free("air_bosphorus_e", (200.0, 60.0, 80.0), (3000.0, -120.0, -400.0), fov=70)
    out["air_bosphorus_n"] = free("air_bosphorus_n", (200.0, 60.0, 80.0), (2500.0, -100.0, -6000.0), fov=70)
    out["air_bosphorus_s"] = free("air_bosphorus_s", (200.0, 60.0, 80.0), (-1500.0, -100.0, 6000.0), fov=70)
    out["lineup_trees"] = ped("lineup_trees", (136, 74), (136, 36), look_h=6, fov=72)
    out["lineup_shrubs"] = ped("lineup_shrubs", (136, 55), (136, 46), look_h=.3, fov=72)
    json.dump(out, open(W21 / "cams21.json", "w"), indent=1); return out

if __name__ == "__main__":
    print(list(build()))
