"""Step 21A: camera of the Commons photo 'Boğaziçi Üniversitesi gece' (CC BY-SA 4.0, VikiPicture), 1600 x 1200, taken from
the roundabout below the Anderson garden. Full pinhole fit (x, z, yaw, pitch, roll, f; eye 1.5 m above the support surface)
to 2-D image positions of facade features at known heights (20A model): wall corners at the cornice, bay axes and window axes
at the top-floor window centre (17.0 m), top-floor sills (15.9 m) of the bay-adjacent windows."""
import json, math, numpy as np
from scipy.optimize import least_squares
from common21 import sy, W21
from photocam import Cam
O = np.array([55.76, 27.82]); U = np.array([-7.19, 40.87]); U = U / np.linalg.norm(U)
BASE = -9.896
def P(u, h): p = O + u * U; return [p[0], BASE + h, p[1]]
# (u, height above base, px, py)
pts = [(0, 19.0, 1292, 352), (41.5, 19.0, 240, 337),
       (35.7, 17.0, 415, 397), (26.85, 17.0, 634, 400), (23.8, 17.0, 709, 401), (20.75, 17.0, 780, 402), (17.7, 17.0, 852.5, 402),
       (14.65, 17.0, 923.5, 402), (5.8, 17.0, 1130, 403), (2.0, 17.0, 1218.5, 404),
       (26.85, 15.9, 634, 422), (14.65, 15.9, 923.5, 425), (10.55, 21.6, 1022, 302), (30.95, 21.6, 528, 296)]
# ground points (world xyz, px, py): stair foot corners (Codex 20B floors) and the roundabout sign pole base
# Distance is pinned by the painted roundabout ring in the foreground (assumed concentric with the mapped island,
# centre 85.2, 50.5; its radius R is fitted): ground rays through points on the ring must lie R from the centre.
GP = []
RING = [(325, 1085), (450, 1010), (600, 975), (880, 960), (1150, 975), (1300, 1010), (1445, 1075)]
RC = np.array([85.2, 50.5])
STAIR_FEET = {"south (162852674)": ((72.97, -13.07, 63.09), 352, 907), "north (162852665)": ((80.82, -13.02, 41.69), 1307, 905)}
def cam(q):
    x, z, yaw, pitch, roll, f = q[:6]; return Cam(x, float(sy(x, z)) + 1.5, z, yaw, pitch, f, 1600, 1200, roll)
def res(q):
    c = cam(q); out = []
    for u, h, px, py in pts:
        p, _ = c.project(P(u, h)); out += [p[0] - px, p[1] - py]
    for (x, y, z), px, py in GP:
        p, _ = c.project([x, float(sy(x, z)) if y is None else y, z]); out += [p[0] - px, p[1] - py]
    for px, py in RING:
        h = c.ground_hit(px, py, tmax=60, step=.05)
        out.append(20 * ((np.hypot(h[0] - RC[0], h[2] - RC[1]) - q[6]) if h is not None else 10))
    return out
s = least_squares(res, [96, 52, -80, 10, 0, 1000, 6.5], diff_step=1e-3); q = s.x; r = np.array(res(q)); rms = float(np.sqrt(np.mean(r ** 2)))
c = cam(q)
out = {"photo": "data/references/commons20/Boğaziçi_Üniversitesi_gece.jpg", "license": "CC BY-SA 4.0 (VikiPicture)",
       "camera": {"x": q[0], "z": q[1], "y": float(c.c[1]), "ground": float(c.c[1] - 1.5), "yaw_deg": q[2], "pitch_deg": q[3], "roll_deg": q[4], "f_px": q[5], "img": [1600, 1200]}, "ring_radius_m": q[6],
       "rms_px": rms, "max_px": float(np.abs(r).max()), "points": len(pts) + len(GP)}
for k, (w, px, py) in STAIR_FEET.items():
    p, _ = c.project(w); out.setdefault("stair_foot_check_px", {})[k] = [float(p[0] - px), float(p[1] - py)]
print(json.dumps(out, indent=1, ensure_ascii=False)); json.dump(out, open(W21 / "gece_pose.json", "w"), indent=1, ensure_ascii=False)
