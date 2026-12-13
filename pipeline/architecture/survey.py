"""Timestamped contact sheets of video sequences (for identifying buildings)."""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
VIDEOS = ROOT / "data" / "videos"


def grab(video: str, t: float, width=480) -> Image.Image:
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "f.png"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{t:.3f}", "-i", str(VIDEOS / f"{video}.mp4"),
                        "-frames:v", "1", "-vf", f"scale={width}:-1", str(out)], check=True)
        return Image.open(out).convert("RGB")


def sheet(video, t0, t1, step, out, cols=6, width=320, title=None, notes=None, times=None):
    ts = list(times) if times is not None else []
    if times is None:
        t = t0
        while t <= t1 + 1e-6:
            ts.append(round(t, 3))
            t += step
    ims = [grab(video, t, width) for t in ts]
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    head = 40 if title else 0
    S = Image.new("RGB", (cols * w, rows * h + head), (20, 20, 20))
    d = ImageDraw.Draw(S)
    f = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 16)
    if title:
        d.text((8, 10), title, fill=(255, 255, 255), font=f)
    for i, (t, im) in enumerate(zip(ts, ims)):
        x, y = (i % cols) * w, (i // cols) * h + head
        S.paste(im, (x, y))
        lab = f"{video} {t:.1f}s" + (f"  {notes[t]}" if notes and t in notes else "")
        d.rectangle([x, y, x + 8 + 8 * len(lab), y + 20], fill=(0, 0, 0))
        d.text((x + 4, y + 2), lab, fill=(255, 230, 0), font=f)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    S.save(out, quality=88)
    return out


if __name__ == "__main__":
    v, a, b, s, o = sys.argv[1:6]
    print(sheet(v, float(a), float(b), float(s), o))
