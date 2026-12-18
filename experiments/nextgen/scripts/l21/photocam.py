"""Pinhole photo cameras from the 20A/21A solves: project world points, cast pixel rays onto the support surface."""
import json, math, numpy as np
from common21 import sy, NG, W21, ROOT

class Cam:
    def __init__(self, x, y, z, yaw_deg, pitch_deg, f, W, H, roll_deg=0.0):
        self.c = np.array([x, y, z], float); self.f = f; self.W, self.H = W, H
        yw, p = math.radians(yaw_deg), math.radians(pitch_deg)
        fwd_h = np.array([math.sin(yw), 0, -math.cos(yw)]); right = np.array([math.cos(yw), 0, math.sin(yw)])
        up = np.array([0, 1.0, 0])
        self.fwd = fwd_h * math.cos(p) + up * math.sin(p); self.up = np.cross(right, self.fwd); self.right = right
        if roll_deg:
            r = math.radians(roll_deg); R0, U0 = self.right.copy(), self.up.copy()
            self.right = R0 * math.cos(r) + U0 * math.sin(r); self.up = U0 * math.cos(r) - R0 * math.sin(r)
    def project(self, P):
        d = np.asarray(P, float) - self.c; z = d @ self.fwd
        return np.array([self.W / 2 + self.f * (d @ self.right) / z, self.H / 2 - self.f * (d @ self.up) / z]), z
    def ray(self, px, py):
        v = self.fwd + (px - self.W / 2) / self.f * self.right + (self.H / 2 - py) / self.f * self.up; return v / np.linalg.norm(v)
    def ground_hit(self, px, py, tmax=200, step=.1):
        v = self.ray(px, py)
        for t in np.arange(1, tmax, step):
            P = self.c + t * v
            if P[1] <= sy(P[0], P[2]): return P
        return None
    def bearing_point(self, px, dist_h):
        """point on the pixel column's vertical plane at horizontal distance dist_h (along the ray's ground track)."""
        v = self.ray(px, self.H / 2); h = np.array([v[0], 0, v[2]]); h /= np.linalg.norm(h); return self.c + h * dist_h
    def height_at(self, py, P):
        """world y of the pixel row at the horizontal position of P (on the camera's vertical plane through P)."""
        d = np.asarray(P, float) - self.c; dh = math.hypot(d[0], d[2])
        pitch = math.atan2(self.fwd[1], math.hypot(self.fwd[0], self.fwd[2]))
        # angle of the row relative to the optical axis (approx: on-axis column)
        a = pitch + math.atan((self.H / 2 - py) / self.f)
        return self.c[1] + dh * math.tan(a)

def cams():
    g = json.load(open(W21 / "gece_pose.json"))["camera"]; n = json.load(open(NG / "work/v20/night_pose.json"))["camera"]; d = json.load(open(NG / "work/v20/day16_pose.json"))["camera"]
    return {"gece": Cam(g["x"], g["y"], g["z"], g["yaw_deg"], g["pitch_deg"], g["f_px"], 1600, 1200, g.get("roll_deg", 0.0)),
            "night": Cam(n["x"], n["y"], n["z"], n["yaw_deg"], n["pitch_deg"], n["f_px"], 3024, 4025),
            "day16": Cam(d["x"], d["y"], d["z"], d["yaw_deg"], d["pitch_deg"], d["f_px"], 3516, 2443)}

PHOTOS = {"gece": ROOT / "data/references/commons20/Boğaziçi_Üniversitesi_gece.jpg", "night": ROOT / "data/references/anderson20/owner_night_lower_approach.jpg",
          "day16": ROOT / "data/references/commons20/Anderson_Hall_Boğaziçi_University_-_December_2016.jpg"}
