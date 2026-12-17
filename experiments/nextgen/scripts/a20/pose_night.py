"""Step 20A: camera of the owner's night photo of Anderson Hall (data/references/anderson20/owner_night_lower_approach.jpg).
Horizontal bearings of facade features (official GIS footprint frame of BSC-050) plus the north stair's centreline give
camera x, z, yaw and focal; pitch and roll from the stair ends' known elevations, then elevations of cornice, ridge and
parapets follow from image rows. Pixel measurements are in the original 3024 x 4025 image."""
import json, numpy as np
from scipy.optimize import least_squares
O = np.array([55.76, 27.82]); U = np.array([-7.19, 40.87]); L = np.linalg.norm(U); U = U / L; V = np.array([U[1], -U[0]])  # v into building (west)
if V[0] > 0: V = -V
W, H = 3024, 4025
def P(u, v=0.0): return O + u * U + v * V
# (label, xz, image x) ; facade axes measured on the photo; u from NE corner
feat = [("NE wall corner", P(0), 2820), ("north bay axis", P(10.55), 2150), ("south bay axis", P(30.95), 834)]
win = {"w1": (1.85, 2677), "w2": (5.75, 2436), "w3": (14.55, 1878), "w4": (17.7, 1687), "w5": (20.75, 1493), "w6": (23.8, 1307), "w7": (26.95, 1109), "w8": (35.75, 546)}
stairs = [("N stair bottom", np.array([80.6, 41.7]), 2484, -13.1, 2440), ("N stair top", np.array([60.3, 38.9]), 2439, -9.9, 2185)]
def proj(p, xz, y=None):
    cx, cz, yaw, f, cy, pitch = p
    d = xz - np.array([cx, cz]); fwd = np.array([np.sin(yaw), -np.cos(yaw)]); right = np.array([np.cos(yaw), np.sin(yaw)])
    zc = d @ fwd; xc = d @ right
    ix = W / 2 + f * xc / zc
    if y is None: return ix, None
    t = np.arctan2(y - cy, zc) - pitch
    return ix, H / 2 - f * np.tan(t)
allf = feat + [(k, P(u), x) for k, (u, x) in win.items()]
A, B = np.array([98.5, 53.5]), np.array([145.15, 62.42])   # osm-way-708771294, the lawn path the photo stands on
def solve(f_fixed=None, sb_dx=0.0, sb_dy=0.0, cam_h=1.45, sb_y=-13.1):
    def r(q):
        t, yaw, f = q[0], q[1], (f_fixed or q[2]); c = A + t * (B - A)
        pp = [c[0], c[1], yaw, f, -13.9 + cam_h, 0.0]
        return [proj(pp, xz)[0] - x for _, xz, x in allf] + [3 * (proj(pp, stairs[0][1])[0] - stairs[0][2] - sb_dx)]
    q = least_squares(r, [0.9, -1.4, 6000.0]).x
    c = A + q[0] * (B - A); f = f_fixed or q[2]; cy = -13.9 + cam_h
    # pitch: the north stair's bottom (OSM node elevation -13.1 m) at image row 2440
    zc = (stairs[0][1] - c) @ np.array([np.sin(q[1]), -np.cos(q[1])])
    pitch = np.arctan2(sb_y - cy, zc) - np.arctan((H / 2 - stairs[0][4] - sb_dy) / f)
    return [c[0], c[1], q[1], f, cy, pitch], np.sqrt(np.mean(np.square(r(q)[:-1])))
p, rms = solve()
print("camera x z", np.round(p[:2], 2), "y", p[4], "yaw", np.degrees(p[2]).round(2), "f", round(p[3]), "(iPhone 2x = 6056)", "pitch", np.degrees(p[5]).round(2), "facade rms px", rms.round(1))
print("distance to facade centre", np.linalg.norm(P(20.75) - p[:2]).round(1))
from scipy.optimize import brentq
print("window axes (u from NE corner): model v2 -> photo")
for k, (u, x) in win.items():
    uu = brentq(lambda t: proj(p, P(t))[0] - x, -5, 50); print(" ", k, u, "->", round(uu, 2))
def elev(u, iy, v=0.0):
    cx, cz, yaw, f, cy, pitch = p
    d = P(u, v) - np.array([cx, cz]); zc = d @ np.array([np.sin(yaw), -np.cos(yaw)])
    return cy + zc * np.tan(pitch + np.arctan((H / 2 - iy) / f))
p = list(p)
rows = {"roof edge (cornice top) centre": (20.75, 1021, -0.8), "eave soffit centre": (20.75, 1044, -0.6), "top-floor window head": (20.75, 1091, 0), "top-floor window sill": (20.75, 1224, 0),
        "band under top floor": (20.75, 1267, -0.1), "3rd-floor window head (arch crown)": (20.75, 1349, 0), "3rd-floor window sill": (20.75, 1543, 0),
        "2nd-floor window head (S bay)": (30.95, 1672, 0), "2nd-floor window sill (S bay)": (30.95, 1813, 0), "lowest lit wall (S bay)": (30.95, 2054, 0),
        "roof ridge": (20.75, 915, 8.3), "N bay parapet top": (10.55, 862, 0), "S bay parapet top": (30.95, 889, 0)}
out = {"camera": {"x": p[0], "z": p[1], "y": p[4], "yaw_deg": float(np.degrees(p[2])), "pitch_deg": float(np.degrees(p[5])), "f_px": p[3]}, "elevations": {}}
BASE = -9.896
var = {"stair row +-45 px": [dict(sb_dy=45), dict(sb_dy=-45)], "stair elevation +-0.5 m": [dict(sb_y=-12.6), dict(sb_y=-13.6)], "focal 2x fixed": [dict(f_fixed=6056)], "eye 1.3-1.6 m": [dict(cam_h=1.3), dict(cam_h=1.6)]}
for k, (u, iy, v) in rows.items():
    e = float(elev(u, iy, v)); alts = []
    for vv in var.values():
        for kw in vv:
            p_save = list(p); p[:] = solve(**kw)[0]; alts.append(float(elev(u, iy, v))); p[:] = p_save
    lo, hi = min(alts + [e]), max(alts + [e])
    out["elevations"][k] = {"y": round(e, 2), "above_model_base": round(e - BASE, 2), "range": [round(lo - BASE, 2), round(hi - BASE, 2)]}
    print(f"  {k:38s} y = {e:7.2f}  above base {e-BASE:6.2f}  [{lo-BASE:5.2f} .. {hi-BASE:5.2f}]")
json.dump(out, open("../../work/v20/night_pose.json", "w"), indent=1, default=float)
