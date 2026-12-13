"""Calibrated video views of a reconstruction segment, in the campus local frame.

COLMAP's undistorted model (dense/sparse, PINHOLE) gives poses for every registered frame. Atlas
was posed on 32 of those frames; a similarity fitted on those 32 camera centres maps COLMAP into
the Atlas frame, and georef.json maps Atlas into the campus local frame (reconstruction.integrate).
Result: for every frame, a projection local xyz -> pixel in dense/images (lens distortion removed).
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np

from common import RECON_DIR


def _qrot(qw, qx, qy, qz):
    return np.array([
        [1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy - qz * qw), 2 * (qx * qz + qy * qw)],
        [2 * (qx * qy + qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz - qx * qw)],
        [2 * (qx * qz - qy * qw), 2 * (qy * qz + qx * qw), 1 - 2 * (qx * qx + qy * qy)]])


def _umeyama(src, dst):
    ms, md = src.mean(0), dst.mean(0)
    A, B = src - ms, dst - md
    U, S, Vt = np.linalg.svd(B.T @ A / len(src))
    D = np.eye(3)
    if np.linalg.det(U @ Vt) < 0:
        D[2, 2] = -1
    R = U @ D @ Vt
    s = np.trace(np.diag(S) @ D) / (A ** 2).sum(1).mean()
    return s, R, md - s * R @ ms


class Views:
    def __init__(self, group: str):
        ws = RECON_DIR / group
        self.ws = ws
        cam = [l for l in (ws / "dense/sparse_txt/cameras.txt").read_text().splitlines() if l and l[0] != "#"][0].split()
        self.W, self.H = int(cam[2]), int(cam[3])
        self.fx, self.fy, self.cx, self.cy = map(float, cam[4:8])
        lines = [l for l in (ws / "dense/sparse_txt/images.txt").read_text().splitlines() if l and l[0] != "#"]
        self.names, Rs, ts = [], [], []
        for l in lines[0::2]:
            p = l.split()
            Rs.append(_qrot(*map(float, p[1:5])))
            ts.append(np.array(list(map(float, p[5:8]))))
            self.names.append(p[9])
        order = np.argsort(self.names)
        self.names = [self.names[i] for i in order]
        self.R = np.array([Rs[i] for i in order])
        self.t = np.array([ts[i] for i in order])
        self.C = np.einsum("nji,nj->ni", self.R, -self.t)          # camera centres (COLMAP)
        # COLMAP -> Atlas similarity from the 32 frames Atlas posed
        plan = sorted((ws.parent.parent / "processed/atlas/plans").glob(f"atlas-{group}-*.json"))[-1]
        frames = [re.split(r"[\\/]", f)[-1] for f in json.loads(plan.read_text())["steps"][0]["frames"]]
        atl = json.loads((ws / "atlas_cameras.json").read_text())
        A = np.array([c["extrinsics"]["position"] for c in atl])
        idx = [self.names.index(f) for f in frames]
        self.s, self.Rs, self.T = _umeyama(self.C[idx], A)
        res = np.linalg.norm((self.s * (self.Rs @ self.C[idx].T)).T + self.T - A, axis=1)
        self.fit_rms_atlas = float(np.sqrt((res ** 2).mean()))
        g = json.loads((ws / "georef.json").read_text())
        th = g["theta_rad"]
        self.R2 = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
        self.gs, self.gt, self.gty = g["scale"], np.array(g["translation_xz"]), g["ty"]
        self.fit_rms_m = self.fit_rms_atlas * self.gs
        # camera centres in local frame
        self.CL = self.colmap_to_local(self.C)

    # --- frames
    def atlas_to_local(self, X):
        xz = (X[:, [0, 2]] @ self.R2.T) * self.gs + self.gt
        return np.column_stack([xz[:, 0], X[:, 1] * self.gs + self.gty, xz[:, 1]])

    def local_to_atlas(self, L):
        xz = ((L[:, [0, 2]] - self.gt) / self.gs) @ self.R2
        return np.column_stack([xz[:, 0], (L[:, 1] - self.gty) / self.gs, xz[:, 1]])

    def colmap_to_local(self, X):
        return self.atlas_to_local((self.s * (self.Rs @ X.T)).T + self.T)

    def local_to_colmap(self, L):
        A = self.local_to_atlas(L)
        return (self.Rs.T @ ((A - self.T).T)).T / self.s

    def project(self, i, L):
        """local points (n,3) -> pixels (n,2), depth (n,) for frame i."""
        X = self.local_to_colmap(np.asarray(L, float))
        c = (self.R[i] @ X.T).T + self.t[i]
        z = c[:, 2]
        uv = np.column_stack([self.fx * c[:, 0] / z + self.cx, self.fy * c[:, 1] / z + self.cy])
        return uv, z * self.s * self.gs          # depth in metres

    def image_path(self, i) -> Path:
        return self.ws / "dense/images" / self.names[i]
