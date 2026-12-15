"""Camera coverage map: which facades of which buildings are seen, from which direction, by which video.

For every footprint edge (GIS footprints, campus.json) within reach of the cameras, a camera observes the edge when
its midpoint at 3 m height is inside the frustum, closer than max_dist, the view hits the facade's outer side at
less than max_incidence degrees from its normal, and the sight line crosses no footprint (2D occlusion test).
Output: data/local_reconstruction/coverage/coverage.json (+ coverage_map.png).
usage: python -m local_reconstruction.coverage REG_NAME [REG_NAME...]
"""
from __future__ import annotations

import sys

import cv2
import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.strtree import STRtree

from common import CAMPUS_DIR, DATA_DIR, read_json, write_json
from atlas_refined import geometry as g
from local_reconstruction import extra_cams as XC

OUT = DATA_DIR / "local_reconstruction/coverage"
FOCUS = {"BSC-018": "Washburn Hall", "BSC-021": "Hamlin Hall", "BSC-057": "Albert Long Hall", "BSC-050": "Anderson Hall",
         "BSC-041": "Henrietta Washburn Hall", "BSC-074": "Dodge Hall", "BSC-014": "Theodorus Hall",
         "BSC-053": "Van Millingen Library (Rectorate)", "BSC-023": "Gates Hall", "BSC-048": "Infirmary"}
COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def cameras(regs):
    cams = []
    for n in g.views().names:
        R, C = g.cam_matrices(n)
        cams.append({"src": "TMsyf4WBJ9Q", "C": C + g.OFFSET, "R": R, "fx": g.FX, "fy": g.FY, "cx": g.CX, "cy": g.CY,
                     "w": 1280, "h": 720})
    seen = set()
    for reg in regs:
        for c in XC.read(reg, ("KM", "KM2", "HW")):
            if c["image"] in seen:
                continue
            seen.add(c["image"])
            p = c["camera"]["params"]
            cams.append({"src": c["video"], "C": c["C"] + g.OFFSET, "R": c["R_w2c"], "fx": p[0], "fy": p[1], "cx": p[2],
                         "cy": p[3], "w": c["camera"]["w"], "h": c["camera"]["h"]})
    return cams


def compass(nx, nz):
    # campus local: x east, z south (y up, right-handed) -> north = -z
    ang = (np.degrees(np.arctan2(nx, -nz)) + 360) % 360
    return COMPASS[int(((ang + 22.5) % 360) // 45)], round(float(ang), 1)


def run(regs, max_dist=60.0, max_incidence=75.0):
    camp = read_json(CAMPUS_DIR / "campus.json")
    blds = [(b.get("registryId"), b.get("name") or "", Polygon(b["footprint"])) for b in camp["buildings"]
            if len(b["footprint"]) >= 3]
    polys = [p for *_, p in blds]
    tree = STRtree(polys)
    cams = cameras(regs)
    Cp = np.array([c["C"] for c in cams])
    res = {}
    for rid, name, P in blds:
        if not P.is_valid or P.distance(LineString(Cp[:, [0, 2]])) > max_dist:
            continue
        ring = np.array(P.exterior.coords)
        ccw = P.exterior.is_ccw
        edges = []
        for a, b in zip(ring[:-1], ring[1:]):
            L = np.linalg.norm(b - a)
            if L < 2.0:
                continue
            d = (b - a) / L
            nrm = np.array([d[1], -d[0]]) if ccw else np.array([-d[1], d[0]])   # outward normal in (x, z)
            m2 = (a + b) / 2
            if P.contains(Point(*(m2 + nrm * 0.05))):            # make sure the normal points outwards
                nrm = -nrm
            mid = np.array([m2[0], 0.0, m2[1]])
            obs = {}
            for c, C in zip(cams, Cp):
                v = mid[[0, 2]] - C[[0, 2]]
                dist = float(np.linalg.norm(v))
                if dist > max_dist or dist < 1.0:
                    continue
                if np.degrees(np.arccos(np.clip(-v @ nrm / dist, -1, 1))) > max_incidence:
                    continue
                X = np.array([m2[0], C[1] + 1.5, m2[1]])                       # ~3 m above ground
                pc = c["R"] @ (X - C)
                if pc[2] <= 0.5:
                    continue
                u, w = c["fx"] * pc[0] / pc[2] + c["cx"], c["fy"] * pc[1] / pc[2] + c["cy"]
                if not (0 <= u < c["w"] and -0.2 * c["h"] <= w < 1.2 * c["h"]):
                    continue
                ray = LineString([C[[0, 2]], m2 + nrm * 0.3])
                if any(polys[i].intersects(ray) for i in tree.query(ray)):
                    continue
                o = obs.setdefault(c["src"], {"n": 0, "dist": [], "bearing": []})
                o["n"] += 1
                o["dist"].append(dist)
                o["bearing"].append(compass(-v[0], -v[1])[1])           # direction from the facade to the camera
            if obs:
                face, ang = compass(*nrm)
                edges.append({"facing": face, "normal_bearing_deg": ang, "length_m": round(float(L), 1),
                              "a": a.round(2).tolist(), "b": b.round(2).tolist(),
                              "sources": {s: {"frames": o["n"], "dist_m_min_med": [round(min(o["dist"]), 1),
                                                                                   round(float(np.median(o["dist"])), 1)],
                                              "view_spread_deg": round(float(np.ptp(o["bearing"])), 1)}
                                          for s, o in obs.items()}})
        if edges:
            res[rid or name] = {"name": FOCUS.get(rid, name), "facades_seen": edges,
                                "faces_by_video": {s: sorted({e["facing"] for e in edges if s in e["sources"]})
                                                   for s in sorted({s for e in edges for s in e["sources"]})}}
    OUT.mkdir(parents=True, exist_ok=True)
    write_json(OUT / "coverage.json", {"registrations": regs, "cameras": {s: int(sum(1 for c in cams if c["src"] == s))
                                                                            for s in {c["src"] for c in cams}},
                                        "rule": {"max_dist_m": max_dist, "max_incidence_deg": max_incidence,
                                                 "occlusion": "2D sight line vs GIS footprints"},
                                        "buildings": res})
    draw(cams, blds, res)
    return res


def draw(cams, blds, res, px=6.0):
    C = np.array([c["C"] for c in cams])
    x0, x1 = C[:, 0].min() - 70, C[:, 0].max() + 70
    z0, z1 = C[:, 2].min() - 60, C[:, 2].max() + 60
    W, H = int((x1 - x0) * px), int((z1 - z0) * px)
    im = np.full((H, W, 3), 250, np.uint8)
    P = lambda x, z: (int((x - x0) * px), int((z - z0) * px))
    for rid, name, poly in blds:
        pts = np.array([P(x, z) for x, z in np.array(poly.exterior.coords)], np.int32)
        cv2.fillPoly(im, [pts], (215, 215, 215))
        cv2.polylines(im, [pts], True, (150, 150, 150), 1)
    col = {"TMsyf4WBJ9Q": (200, 110, 30), "kmAyQmmXuNQ": (40, 160, 40), "HWS0S5J4CrM": (40, 40, 210)}
    nsrc_col = {1: (90, 190, 250), 2: (60, 170, 60), 3: (30, 110, 20)}
    for k, b in res.items():
        for e in b["facades_seen"]:
            cv2.line(im, P(*e["a"]), P(*e["b"]), nsrc_col[min(3, len(e["sources"]))], 4)
    for c in cams[::2]:
        f = c["R"][2]
        p0 = P(c["C"][0], c["C"][2])
        p1 = P(c["C"][0] + f[0] * 4, c["C"][2] + f[2] * 4)
        cv2.arrowedLine(im, p0, p1, col.get(c["src"], (0, 0, 0)), 1, tipLength=0.3)
    for k, b in res.items():
        if k in FOCUS:
            poly = next(p for r, _, p in blds if r == k)
            cx, cz = poly.centroid.x, poly.centroid.y
            cv2.putText(im, FOCUS[k], P(cx - 10, cz), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1, cv2.LINE_AA)
    y = 20
    for s, cc in col.items():
        cv2.putText(im, f"camera: {s}", (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, cc, 1, cv2.LINE_AA); y += 20
    for n, cc in nsrc_col.items():
        cv2.putText(im, f"facade seen by {n}{'+' if n == 3 else ''} video(s)", (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, cc, 2, cv2.LINE_AA); y += 20
    cv2.putText(im, "N up (campus local, metres)", (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
    cv2.imwrite(str(OUT / "coverage_map.png"), im)


if __name__ == "__main__":
    r = run(sys.argv[1:] or ["km_hw"])
    for k, b in r.items():
        print(k, b["name"], b["faces_by_video"])
