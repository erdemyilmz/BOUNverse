"""Tiny single-channel OpenEXR reader/writer (scanline; NONE, ZIPS, ZIP compression; HALF or FLOAT).

OpenCV 5.1 in the pipeline venv cannot decode Atlas's depth EXRs, and no OpenEXR binding is installed.
This covers exactly what Atlas returns and accepts: one channel (named "Y"), linear depth.
"""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

import numpy as np

_LINES = {0: 1, 2: 1, 3: 16}


def _attrs(b: bytes):
    o = 8
    at = {}
    while b[o] != 0:
        e = b.index(b"\0", o)
        name = b[o:e].decode()
        o = e + 1
        e = b.index(b"\0", o)
        typ = b[o:e].decode()
        o = e + 1
        size = struct.unpack_from("<i", b, o)[0]
        o += 4
        at[name] = (typ, b[o:o + size])
        o += size
    return at, o + 1


def _unpredict(t: bytes) -> bytes:
    a = np.frombuffer(t, np.uint8).astype(np.int32)
    a[1:] -= 128
    a = (np.cumsum(a) & 0xFF).astype(np.uint8)
    n = len(a)
    h = (n + 1) // 2
    out = np.empty(n, np.uint8)
    out[0::2] = a[:h]
    out[1::2] = a[h:]
    return out.tobytes()


def _predict(raw: bytes) -> bytes:
    r = np.frombuffer(raw, np.uint8)
    t = np.concatenate([r[0::2], r[1::2]]).astype(np.int32)
    d = t.copy()
    d[1:] = (t[1:] - t[:-1] + 128) & 0xFF
    return d.astype(np.uint8).tobytes()


def read(path) -> np.ndarray:
    b = Path(path).read_bytes()
    at, o = _attrs(b)
    ch = at["channels"][1]
    e = ch.index(b"\0")
    ptype = struct.unpack_from("<i", ch, e + 1)[0]
    comp = at["compression"][1][0]
    x0, y0, x1, y1 = struct.unpack("<4i", at["dataWindow"][1])
    w, h = x1 - x0 + 1, y1 - y0 + 1
    if comp not in _LINES:
        raise ValueError(f"unsupported EXR compression {comp}")
    nl = _LINES[comp]
    nblocks = -(-h // nl)
    offs = struct.unpack_from(f"<{nblocks}Q", b, o)
    dt = np.float16 if ptype == 1 else np.float32
    img = np.empty((h, w), np.float32)
    for off in offs:
        y, size = struct.unpack_from("<ii", b, off)
        data = b[off + 8: off + 8 + size]
        rows = min(nl, y1 - y + 1)
        need = rows * w * np.dtype(dt).itemsize
        if comp != 0 and size < need:
            data = _unpredict(zlib.decompress(data))
        img[y - y0: y - y0 + rows] = np.frombuffer(data, dt, rows * w).reshape(rows, w)
    return img


def write(path, img: np.ndarray, half: bool = False) -> None:
    img = np.ascontiguousarray(img, np.float16 if half else np.float32)
    h, w = img.shape
    ptype = 1 if half else 2

    def attr(name, typ, data):
        return name.encode() + b"\0" + typ.encode() + b"\0" + struct.pack("<i", len(data)) + data

    hdr = b"".join([
        attr("channels", "chlist", b"Y\0" + struct.pack("<iB3xii", ptype, 0, 1, 1) + b"\0"),
        attr("compression", "compression", bytes([3])),
        attr("dataWindow", "box2i", struct.pack("<4i", 0, 0, w - 1, h - 1)),
        attr("displayWindow", "box2i", struct.pack("<4i", 0, 0, w - 1, h - 1)),
        attr("lineOrder", "lineOrder", bytes([0])),
        attr("pixelAspectRatio", "float", struct.pack("<f", 1.0)),
        attr("screenWindowCenter", "v2f", struct.pack("<2f", 0, 0)),
        attr("screenWindowWidth", "float", struct.pack("<f", 1.0)),
    ]) + b"\0"
    head = struct.pack("<ii", 20000630, 2) + hdr
    nb = -(-h // 16)
    chunks = []
    for k in range(nb):
        raw = img[k * 16:(k + 1) * 16].tobytes()
        z = zlib.compress(_predict(raw), 6)
        data = z if len(z) < len(raw) else raw
        chunks.append(struct.pack("<ii", k * 16, len(data)) + data)
    table_pos = len(head)
    first = table_pos + 8 * nb
    offs, pos = [], first
    for c in chunks:
        offs.append(pos)
        pos += len(c)
    Path(path).write_bytes(head + struct.pack(f"<{nb}Q", *offs) + b"".join(chunks))
