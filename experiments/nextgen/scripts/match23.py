"""23A: solve yaw / pitch / focal for GPS-tagged Commons photos from landmark correspondences (position from GPS,
eye height assumed), and write QA cameras (work/v23/cams23.json, 1280x720 crops matching the photo aspect)."""
import json, math, sys
import numpy as np
from common_ng import NG
sys.path.insert(0, str(NG.parent.parent / "pipeline"))
from bosphorus.osmgeo import F
ROOT = NG.parent.parent
SEA = -101.118
br = {b["id"]: b for b in json.load(open(ROOT / "data/bosphorus/v23/bridges/bridges23.json"))["bridges"]}
g = np.load(ROOT / "data/bosphorus/grid.npz"); sea = g["sea"]; gx0, gz0, gst = float(g["x0"]), float(g["z0"]), float(g["step"])


def local(lat, lon):
    x, z = F.lonlat_to_xz([lon], [lat]); return float(x[0]), float(z[0])


def shore_on_ray(c, t):
    c, t = np.array(c), np.array(t); d = t - c; L = np.linalg.norm(d)
    wet = False                       # far shore = first water -> land transition after the ray has been over water
    for s in np.arange(0, L, 5):
        p = c + d / L * s; i = int(round((p[1] - gz0) / gst)); j = int(round((p[0] - gx0) / gst))
        w = bool(sea[i, j])
        if wet and not w and s > 100: return p
        wet = wet or w
    return t


def q(yaw, pitch):
    cy, sy, cp, sp = math.cos(yaw / 2), math.sin(yaw / 2), math.cos(pitch / 2), math.sin(pitch / 2)
    return np.array([cy * sp, sy * cp, -sy * sp, cy * cp])


def rot(qq):
    x, y, z, w = qq
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def project(P, C, yaw, pitch, f, cx, cy):
    R = rot(q(yaw, pitch)); v = (np.asarray(P) - C) @ R    # world -> camera (R columns = camera axes)
    return np.c_[cx + f * v[:, 0] / -v[:, 2], cy - f * v[:, 1] / -v[:, 2]]


def solve(C, pts, px, W, H):
    px = np.asarray(px, float); P = np.asarray(pts, float); cx, cy = W / 2, H / 2
    d = P[0] - C; y0 = math.atan2(-d[0], -d[2])
    best = None
    for f in np.geomspace(800, 12000, 160):
        for yaw in y0 + np.radians(np.linspace(-25, 25, 201)):
            for pitch in np.radians(np.linspace(-8, 8, 33)):
                e = np.abs(project(P, C, yaw, pitch, f, cx, cy) - px).sum()
                if best is None or e < best[0]: best = (e, yaw, pitch, f)
    e, yaw, pitch, f = best
    for _ in range(3):   # local refine
        for f2 in f * np.linspace(0.97, 1.03, 13):
            for yaw2 in yaw + np.radians(np.linspace(-0.3, 0.3, 13)):
                for p2 in pitch + np.radians(np.linspace(-0.3, 0.3, 13)):
                    e2 = np.abs(project(P, C, yaw2, p2, f2, cx, cy) - px).sum()
                    if e2 < best[0]: best = (e2, yaw2, p2, f2)
        e, yaw, pitch, f = best
    return yaw, pitch, f, e


cams = {}
# ref23_4: from the water off Bebek towards Kandilli / Vanikoy; pylon base and the shore below it
C = local(41.077075, 29.050378); pyl = np.array([710.8, -18.3, 1535.6])
sh = shore_on_ray(C, (pyl[0], pyl[2]))
cam = np.array([C[0], SEA + 3.0, C[1]])
yaw, pitch, f, e = solve(cam, [pyl, [sh[0], SEA + 1.5, sh[1]]], [(663, 217), (663, 815)], 1920, 1229)
cams["ref23_kandilli"] = dict(photo="ref23_4.jpg", yaw=yaw, pitch=pitch, f=f, err=e, pos=cam.tolist(), W=1920, H=1229)
# ref23_0: north of FSM looking SSW to Rumeli Hisari and the 15 July bridge; 15 July European tower top and its waterline
t = br["bridge_15july"]["evidence"]["tower_xz"]; t = t[int(np.argmin([math.hypot(a[0] - 150, a[1] - 80) for a in t]))]
C = local(41.095136, 29.061519); cam = np.array([C[0], SEA + 4.0, C[1]])
yaw, pitch, f, e = solve(cam, [[t[0], SEA + 165, t[1]], [t[0], SEA + 2, t[1]]], [(435, 899), (435, 1050)], 1920, 1145)
cams["ref23_rumeli"] = dict(photo="ref23_0.jpg", yaw=yaw, pitch=pitch, f=f, err=e, pos=cam.tolist(), W=1920, H=1145)
out = {}
for k, c in cams.items():
    s = 1280 / c["W"]          # render at 1280 wide, same aspect crop centred (QA renderer is 1280x720)
    out[k] = {"name": k, "position": c["pos"], "quaternion": q(c["yaw"], c["pitch"]).tolist(), "fx": c["f"] * s, "fy": c["f"] * s, "cx": 640, "cy": 360}
    print(k, "yaw", round(math.degrees(c["yaw"]), 2), "pitch", round(math.degrees(c["pitch"]), 2), "f", round(c["f"]), "err px", round(c["err"], 1))
json.dump(out, open(NG / "work/v23/cams23.json", "w"), indent=1)
json.dump(cams, open(NG / "work/v23/photo_solve23.json", "w"), indent=1)
