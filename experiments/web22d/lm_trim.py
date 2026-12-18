"""Mantissa trimming of RGBA16F lightmaps: same KTX2 format (app-compatible), fewer significant bits -> zstd compresses better."""
import sys, tempfile, subprocess
from pathlib import Path
import numpy as np, cv2
KTX = Path(__file__).resolve().parents[1] / "nextgen/tools/ktx/bin/ktx.exe"
def encode(E, keep_bits, out, level=19):
    h = np.concatenate([E, np.ones_like(E[..., :1])], 2).astype(np.float16)
    if keep_bits < 10:
        u = h.view(np.uint16).astype(np.uint32); drop = 10 - keep_bits
        u = ((u + (1 << (drop - 1))) >> drop) << drop               # round to nearest, keep sign/exponent
        h = np.minimum(u, 0x7BFF).astype(np.uint16).view(np.float16)
    raw = Path(tempfile.mkdtemp()) / "lm.raw"; raw.write_bytes(h.tobytes())
    subprocess.run([str(KTX), "create", "--raw", "--width", str(E.shape[1]), "--height", str(E.shape[0]), "--format", "R16G16B16A16_SFLOAT", "--assign-tf", "linear", "--zstd", str(level), str(raw), str(out)], check=True, capture_output=True)
    return h[..., :3].astype(np.float32)
if __name__ == "__main__":
    for p in sys.argv[1:]:
        E = cv2.imread(p, cv2.IMREAD_UNCHANGED)[..., ::-1].astype(np.float32); t = Path(tempfile.mkdtemp())
        for k in (10, 8, 7, 6, 5):
            d = encode(E, k, t / f"{k}.ktx2"); m = E.max(-1) > 1e-3
            err = np.abs(d - E)[m] / np.maximum(E[m], 1e-3)
            print(Path(p).name, k, f"{(t / f'{k}.ktx2').stat().st_size/1e6:.2f} MB", f"rel err p99 {np.percentile(err,99):.4f} max {err.max():.4f}")
