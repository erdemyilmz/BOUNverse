"""Top-view diagnostic drawing (cv2): points, camera path and footprints in campus local x/z."""
from __future__ import annotations

import json

import cv2
import numpy as np

from common import PROCESSED_DIR, read_json
from geospatial.projection import LocalFrame


def footprints():
    sc = read_json(PROCESSED_DIR / "scene.json")["frame"]
    fr = LocalFrame(sc["lat"], sc["lon"], sc["elevation"])
    out = []
    for f in json.loads((PROCESSED_DIR / "building_footprints.geojson").read_text())["features"]:
        c = np.array(f["geometry"]["coordinates"][0])
        x, z = fr.lonlat_to_xz(c[:, 0], c[:, 1])
        out.append((f["properties"], np.column_stack([x, z])))
    return out


class Canvas:
    def __init__(self, x0, x1, z0, z1, ppm=6):
        self.x0, self.z0, self.ppm = x0, z0, ppm
        self.im = np.full((int((z1 - z0) * ppm), int((x1 - x0) * ppm), 3), 255, np.uint8)
        for gx in range(int(x0 // 10 * 10), int(x1) + 1, 10):
            cv2.line(self.im, self.px([gx, z0]), self.px([gx, z1]), (235, 235, 235), 1)
            cv2.putText(self.im, str(gx), self.px([gx, z0 + 2]), 0, 0.35, (150, 150, 150), 1)
        for gz in range(int(z0 // 10 * 10), int(z1) + 1, 10):
            cv2.line(self.im, self.px([x0, gz]), self.px([x1, gz]), (235, 235, 235), 1)
            cv2.putText(self.im, str(gz), self.px([x0 + 1, gz]), 0, 0.35, (150, 150, 150), 1)

    def px(self, p):
        return int((p[0] - self.x0) * self.ppm), int((p[1] - self.z0) * self.ppm)

    def points(self, P, col, r=1):
        for p in P:
            cv2.circle(self.im, self.px(p), r, col, -1)

    def poly(self, P, col, w=1, closed=True):
        cv2.polylines(self.im, [np.array([self.px(p) for p in P], np.int32)], closed, col, w, cv2.LINE_AA)

    def text(self, p, s, col=(0, 0, 0), size=0.4):
        cv2.putText(self.im, s, self.px(p), 0, size, col, 1, cv2.LINE_AA)

    def save(self, path):
        cv2.imwrite(str(path), self.im)
