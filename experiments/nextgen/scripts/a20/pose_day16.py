"""Step 20A: camera of the Commons 'Anderson Hall Boğaziçi University - December 2016' photo (CC BY-SA 2.0, MHIRM),
3516 x 2443. Horizontal image positions of 9 window axes, both bay axes and both wall corners give camera x, z, yaw, f;
pitch from the centre top-floor sill (15.9 m above base, night-photo value); camera height = terrain + 1.6 m."""
import json, sys, math, numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, "../../../../pipeline")
O = np.array([55.76, 27.82]); U = np.array([-7.19, 40.87]); L = np.linalg.norm(U); U = U / L; V = np.array([U[1], -U[0]])
if V[0] > 0: V = -V
W, H = 3516, 2443; BASE = -9.896
def P(u, v=0.0): return O + u * U + v * V
pts = [(0, 2750), (41.5, 748), (10.55, 2256), (30.95, 1265), (2.0, 2644), (5.8, 2466), (14.65, 2050), (17.7, 1907), (20.75, 1763), (23.8, 1622), (26.85, 1475), (35.7, 1049), (39.5, 866)]
def px(q, xz):
    cx, cz, yaw, f = q; d = xz - np.array([cx, cz]); fwd = np.array([np.sin(yaw), -np.cos(yaw)]); right = np.array([np.cos(yaw), np.sin(yaw)])
    return W / 2 + f * (d @ right) / (d @ fwd), d @ fwd
def r(q): return [px(q, P(u))[0] - x for u, x in pts]
# Facade bearings alone leave distance and focal coupled (rms 6.5 px for any f from 2500 to 5100 px). f = 4000 px puts the
# camera at (133.5, 67.4), 7 m from the solved night-photo camera on the same lawn path, at the same 84 m distance: adopted.
F = 4000.0
s = least_squares(lambda q: [px([q[0], q[1], q[2], F], P(u))[0] - x for u, x in pts], [130, 65, -1.4])
q = list(s.x) + [F]; rms = np.sqrt(np.mean(np.square(r(q))))
T = np.load("../../../../data/processed/terrain_detail.npz"); x0, z0, st, Y = float(T["x0"]), float(T["z0"]), float(T["step"]), T["y"]
ix, iz = int((q[0] - x0) / st), int((q[1] - z0) / st); gy = float(Y[iz, ix]); cy = gy + 1.6
zc = px(q, P(20.75))[1]
pitch = math.atan2(BASE + 15.9 - cy, zc) - math.atan((H / 2 - 905) / q[3])
def elev(u, row, v=0.0):
    zc = px(q, P(u, v))[1]; return cy + zc * math.tan(pitch + math.atan((H / 2 - row) / q[3])) - BASE
res = {"camera": {"x": q[0], "z": q[1], "y": cy, "ground": gy, "yaw_deg": math.degrees(q[2]), "pitch_deg": math.degrees(pitch), "f_px": q[3], "img": [W, H]},
       "rms_px": rms, "check": {"top head (18.07 night)": elev(20.75, 805), "cornice top (19.0 night)": elev(20.75, 745, -0.8), "ridge (23.25 night)": elev(20.75, 680, 8.3)}}
print(json.dumps(res, indent=1))
json.dump(res, open("../../work/v20/day16_pose.json", "w"), indent=1)
