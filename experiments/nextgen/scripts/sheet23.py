"""23A contact sheets: rows = cameras, columns = given eval23 folders (optionally a photo column first)."""
import sys, json
from PIL import Image, ImageDraw, ImageFont
from common_ng import NG
ROOT = NG.parent.parent
out, cams, cols = sys.argv[1], sys.argv[2].split(","), sys.argv[3].split(",")
photo = "photo" in sys.argv[4:]
S = json.load(open(NG / "work/v23/photo_solve23.json"))
W, H = 640, 360
try: font = ImageFont.truetype("arial.ttf", 18)
except Exception: font = ImageFont.load_default()
ncol = len(cols) + (1 if photo else 0)
img = Image.new("RGB", (ncol * W, 28 + len(cams) * H), "white"); d = ImageDraw.Draw(img)
heads = (["real photo (Commons)"] if photo else []) + cols
for j, h in enumerate(heads): d.text((j * W + 8, 5), h, fill="black", font=font)
P21 = {"ref_pano05": "data/references/bosphorus22/panoramio_2005.jpg"}
for i, c in enumerate(cams):
    j0 = 0
    if photo:
        j0 = 1; ph = None
        if c in S:
            s = S[c]; ph = Image.open(ROOT / "data/references/bosphorus23" / s["photo"]).convert("RGB"); sc = 1280 / s["W"]
            ph = ph.resize((1280, round(s["H"] * sc))); hh = ph.size[1]; ph = ph.crop((0, (hh - 720) // 2, 1280, (hh - 720) // 2 + 720))
        else:
            f = NG / f"eval23/photos/{c}.png"
            if f.exists(): ph = Image.open(f).convert("RGB")
        if ph: img.paste(ph.resize((W, H)), (0, 28 + i * H))
    for j, col in enumerate(cols):
        f = NG / "eval23" / col / f"{c}.png"
        if f.exists(): img.paste(Image.open(f).convert("RGB").resize((W, H)), ((j + j0) * W, 28 + i * H))
    d.text((8, 28 + i * H + 6), c, fill="yellow", font=font)
img.save(NG / "eval23/sheets" / out, quality=86) if (NG / "eval23/sheets").mkdir(exist_ok=True) is None else None
print(out, img.size)
