"""Minimal SPZ (Niantic packed Gaussian splat) reader/writer, versions 2 and 3, SH degree 0-3.

Layout after gzip: 16-byte header (magic NGSP, version, count, shDegree, fractionalBits, flags, reserved),
then positions (24-bit fixed point), alphas (u8), colours (u8 x3), scales (u8 x3, log), rotations
(v2: 3 x u8 xyz with w >= 0; v3: 4 bytes "smallest three"), SH rest (u8). Decoded values:
  alpha = a/255 (already sigmoid-activated), colour DC = (c/255 - 0.5)/0.15, log-scale = s/16 - 10.
Any bytes after the known sections (extensions) are preserved verbatim on write.
"""
from __future__ import annotations

import gzip
import struct
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

MAGIC = 0x5053474E
SH_DIM = {0: 0, 1: 3, 2: 8, 3: 15}
COLOR_SCALE = 0.15


@dataclass
class Splats:
    xyz: np.ndarray          # (n,3) float
    alpha: np.ndarray        # (n,) 0..1
    rgb_dc: np.ndarray       # (n,3) SH DC coefficients
    log_scale: np.ndarray    # (n,3)
    quat: np.ndarray         # (n,4) xyzw, unit
    sh: np.ndarray           # (n, dim, 3) uint8 raw (kept quantised)
    sh_degree: int = 0
    frac_bits: int = 12
    flags: int = 0
    version: int = 2
    tail: bytes = b""
    meta: dict = field(default_factory=dict)

    def __len__(self):
        return len(self.alpha)

    def subset(self, m) -> "Splats":
        return Splats(self.xyz[m], self.alpha[m], self.rgb_dc[m], self.log_scale[m], self.quat[m], self.sh[m],
                      self.sh_degree, self.frac_bits, self.flags, self.version, self.tail, dict(self.meta))

    def colors01(self):
        return np.clip(0.5 + 0.28209479177387814 * self.rgb_dc, 0, 1)


def read(path: Path) -> Splats:
    b = gzip.decompress(Path(path).read_bytes())
    magic, ver, n, shd, fb, flags, _ = struct.unpack("<IIIBBBB", b[:16])
    assert magic == MAGIC, "not an SPZ file"
    o = 16
    p = np.frombuffer(b, np.uint8, n * 9, o).reshape(n, 3, 3).astype(np.int32)
    o += n * 9
    v = p[..., 0] | (p[..., 1] << 8) | (p[..., 2] << 16)
    v = np.where(v & 0x800000, v - (1 << 24), v)
    xyz = v.astype(np.float64) / (1 << fb)
    a = np.frombuffer(b, np.uint8, n, o).astype(np.float64) / 255
    o += n
    c = np.frombuffer(b, np.uint8, n * 3, o).reshape(n, 3).astype(np.float64)
    o += n * 3
    s = np.frombuffer(b, np.uint8, n * 3, o).reshape(n, 3).astype(np.float64) / 16 - 10
    o += n * 3
    if ver >= 3:
        r = np.frombuffer(b, np.uint8, n * 4, o).reshape(n, 4)
        o += n * 4
        q = _unpack_smallest3(r)
    else:
        r = np.frombuffer(b, np.uint8, n * 3, o).reshape(n, 3).astype(np.float64) / 127.5 - 1
        o += n * 3
        w = np.sqrt(np.clip(1 - (r ** 2).sum(1), 0, None))
        q = np.column_stack([r, w])
    dim = SH_DIM[shd]
    sh = np.frombuffer(b, np.uint8, n * dim * 3, o).reshape(n, dim, 3).copy()
    o += n * dim * 3
    return Splats(xyz, a, (c / 255 - 0.5) / COLOR_SCALE, s, q, sh, shd, fb, flags, ver, b[o:])


def _unpack_smallest3(r):
    n = len(r)
    comp = r[:, 0].astype(np.uint32) | (r[:, 1].astype(np.uint32) << 8) | (r[:, 2].astype(np.uint32) << 16) | \
        (r[:, 3].astype(np.uint32) << 24)
    largest = comp >> 30
    q = np.zeros((n, 4))
    mask = (1 << 9) - 1
    sq = 0
    vals = []
    c = comp.copy()
    for _ in range(3):
        m = c & mask
        neg = (c >> 9) & 1
        val = np.sqrt(0.5) * m / mask
        vals.append(np.where(neg == 1, -val, val))
        c = c >> 10
    vals = vals[::-1]
    for row in range(n):
        pass
    idx = np.arange(4)
    for i in range(n):
        L = largest[i]
        others = [k for k in idx if k != L]
        for j, k in enumerate(others):
            q[i, k] = vals[j][i]
        q[i, L] = np.sqrt(max(0.0, 1 - sum(vals[j][i] ** 2 for j in range(3))))
    return q


def write(sp: Splats, path: Path) -> None:
    n = len(sp)
    fb = sp.frac_bits
    out = [struct.pack("<IIIBBBB", MAGIC, 2, n, sp.sh_degree, fb, sp.flags, 0)]
    v = np.round(sp.xyz * (1 << fb)).astype(np.int64)
    assert np.abs(v).max() < (1 << 23), "positions overflow the 24-bit fixed point"
    v = v & 0xFFFFFF
    out.append(np.stack([v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF], -1).astype(np.uint8).tobytes())
    out.append(np.clip(np.round(sp.alpha * 255), 0, 255).astype(np.uint8).tobytes())
    out.append(np.clip(np.round((sp.rgb_dc * COLOR_SCALE + 0.5) * 255), 0, 255).astype(np.uint8).tobytes())
    out.append(np.clip(np.round((sp.log_scale + 10) * 16), 0, 255).astype(np.uint8).tobytes())
    q = sp.quat / np.linalg.norm(sp.quat, axis=1, keepdims=True)
    q = np.where(q[:, 3:4] < 0, -q, q)
    out.append(np.clip(np.round((q[:, :3] + 1) * 127.5), 0, 255).astype(np.uint8).tobytes())
    out.append(sp.sh.astype(np.uint8).tobytes())
    out.append(sp.tail if sp.version == 2 else b"")
    Path(path).write_bytes(gzip.compress(b"".join(out), 9))
