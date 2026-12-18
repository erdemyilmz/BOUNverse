"""Offline study: lightmap encodings for the web (sizes + error vs the .hdr master). Writes nothing outside a temp dir."""
import sys, tempfile, subprocess, json
from pathlib import Path
import numpy as np, cv2
KTX = Path(__file__).resolve().parents[1] / "nextgen/tools/ktx/bin/ktx.exe"
def rgb9e5(c):
    c = np.clip(c, 0, 65408.0).astype(np.float64); mx = c.max(-1)
    e = np.maximum(-16, np.floor(np.log2(np.maximum(mx, 1e-30)))) + 1 + 15
    e = np.clip(e, 0, 31); den = 2.0 ** (e - 15 - 9)
    m = np.floor(c / den[..., None] + 0.5)
    over = m.max(-1) == 512; e = np.where(over, e + 1, e); den = 2.0 ** (e - 15 - 9); m = np.floor(c / den[..., None] + 0.5)
    m = np.clip(m, 0, 511).astype(np.uint32)
    packed = m[..., 0] | (m[..., 1] << 9) | (m[..., 2] << 18) | (e.astype(np.uint32) << 27)
    dec = m * den[..., None]
    return packed, dec
def make(raw, w, h, fmt, out):
    subprocess.run([str(KTX), "create", "--raw", "--width", str(w), "--height", str(h), "--format", fmt, "--assign-tf", "linear", "--zstd", "19", str(raw), str(out)], check=True, capture_output=True)
    return out.stat().st_size
res = {}
for p in sys.argv[1:]:
    E = cv2.imread(p, cv2.IMREAD_UNCHANGED)[..., ::-1].astype(np.float32); h, w = E.shape[:2]; t = Path(tempfile.mkdtemp())
    r = {"hdr_bytes": Path(p).stat().st_size, "px": [w, h]}
    (t / "a").write_bytes(np.concatenate([E, np.ones_like(E[..., :1])], 2).astype(np.float16).tobytes()); r["rgba16f"] = make(t / "a", w, h, "R16G16B16A16_SFLOAT", t / "a.ktx2")
    pk, dec = rgb9e5(E); (t / "b").write_bytes(pk.tobytes()); r["rgb9e5"] = make(t / "b", w, h, "E5B9G9R9_UFLOAT_PACK32", t / "b.ktx2")
    lum = lambda x: x @ np.array([.2126, .7152, .0722]); L = lum(E); m = L > 1e-3
    r["rgb9e5_rel_err_p99"] = float(np.percentile(np.abs(lum(dec)[m] - L[m]) / L[m], 99))
    H = cv2.resize(E, (w // 2, h // 2), interpolation=cv2.INTER_AREA); pk2, _ = rgb9e5(H); (t / "c").write_bytes(pk2.tobytes()); r["rgb9e5_half"] = make(t / "c", w // 2, h // 2, "E5B9G9R9_UFLOAT_PACK32", t / "c.ktx2")
    up = cv2.resize(H, (w, h), interpolation=cv2.INTER_LINEAR); r["half_rel_err_p95"] = float(np.percentile(np.abs(lum(up)[m] - L[m]) / L[m], 95))
    res[Path(p).name] = r; print(Path(p).name, r)
json.dump(res, open(Path(__file__).parent / "lm_formats.json", "w"), indent=1)
