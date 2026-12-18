"""Vegetation placement and evidence map (plan view) for Step 21A: new placements coloured by status, crown discs,
hidden 18A/19A items, existing production vegetation, the new meshes and the photo cameras used as evidence."""
import json, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from common21 import *

def main(box, out, S=7):
    x0, z0, x1, z1 = box
    im = Image.new("RGB", (int((x1 - x0) * S), int((z1 - z0) * S) + 90), (246, 244, 238)); d = ImageDraw.Draw(im)
    f = ImageFont.truetype("arial.ttf", 13); fb = ImageFont.truetype("arialbd.ttf", 15)
    P = lambda x, z: ((x - x0) * S, (z - z0) * S)
    c = campus()
    for p in c.get("paths", []):
        pts = [P(*q[:2]) if len(q) == 2 else P(q[0], q[2]) for q in p.get("points", [])]
        if len(pts) > 1: d.line(pts, fill=(228, 224, 215), width=max(2, int(min(p.get("width", 3), 4) * S * .6)))
    for b in c["buildings"]:
        F = [P(*q) for q in b["footprint"]]
        if max(q[0] for q in F) < 0 or min(q[0] for q in F) > im.width: continue
        d.polygon(F, fill=(205, 203, 198), outline=(90, 90, 90))
        n = b.get("name") or ""
        if n: cx, cz = np.mean(b["footprint"], 0); d.text(P(cx, cz), n[:26], fill=(40, 40, 40), font=f, anchor="mm")
    s_, _, _ = support()
    for fl in s_["floors"]:
        if fl["kind"] != "staircase": continue
        V = np.array(fl["vertices"]).reshape(-1, 3); I = np.array(fl["indices"]).reshape(-1, 3)
        for t in I: d.polygon([P(V[k, 0], V[k, 2]) for k in t], fill=(196, 160, 150))
    L = json.load(open(W21 / "landscape21.json", encoding="utf-8"))
    gc = np.array([g["xz"] for g in L["groundcover"]]) if L.get("groundcover") else np.zeros((0, 2))
    for x, z in gc: d.point(P(x, z), fill=(150, 175, 120))
    it = json.load(open(ROOT / "frontend/public/environment/production/placements.json", encoding="utf-8"))["items"]
    hidden = set(L["hides"]) | set(L.get("codex_inferred_plants_to_retire", []))
    for v in it:
        x, z = v["xz"]
        if v["id"] in hidden:
            if "to" in v: d.line([P(x, z), P(*v["to"])], fill=(200, 40, 40), width=3)
            d.line([P(x - 1.2, z - 1.2), P(x + 1.2, z + 1.2)], fill=(200, 40, 40), width=3); d.line([P(x - 1.2, z + 1.2), P(x + 1.2, z - 1.2)], fill=(200, 40, 40), width=3)
        elif any(k in v.get("kind", "") for k in ("tree", "shrub", "hedge", "cypress", "juniper")):
            r = (3.0 if "tree" in v["kind"] else 1.0) * S; X, Z = P(x, z); d.ellipse([X - r, Z - r, X + r, Z + r], outline=(140, 140, 140), width=1)
    col = {"observed": (30, 130, 60), "estimated": (220, 140, 20), "inferred": (120, 120, 160)}
    kr = lambda a, h: h * (.45 if "stonepine" in a else .22 if "cedar" in a or "column" in a else .33 if "21_" in a else .5)
    for p in L["placements"]:
        x, z = p["xz"]; X, Z = P(x, z); r = max(kr(p["asset"], p["height_m"]) * S, 3); cl = col.get(p["status"].split()[0], (0, 0, 0))
        d.ellipse([X - r, Z - r, X + r, Z + r], fill=tuple(int(v * .35 + 246 * .65) for v in cl), outline=cl, width=2)
        d.ellipse([X - 3, Z - 3, X + 3, Z + 3], fill=cl)
        if p["asset"] != "hedge_box21" and p["height_m"] > 1.0:
            d.text((X + r * .7 + 2, Z - 8), f'{p["id"]} {p["asset"].replace("21", "")} {p["height_m"]:.0f}m', fill=cl, font=f)
    cams = json.load(open(W21 / "cams21.json")); cams.update({r["id"]: r["qa"] for r in json.load(open(NG / "work/v19/refs/refs19.json"))})
    from scipy.spatial.transform import Rotation as Rot
    for k in ("gece", "night", "day16", "r09_cafe_terrace", "r10_cafe_summer", "r04_path_hedges_hamlin"):
        if k not in cams: continue
        cm = cams[k]; x, _, z = cm["position"]; fw = Rot.from_quat(cm["quaternion"]).apply([0, 0, -1]); hd = math.atan2(fw[2], fw[0])
        hf = math.atan(cm.get("cx", 640) / cm["fx"]); X, Z = P(x, z); R = 22 * S
        d.polygon([(X, Z), (X + R * math.cos(hd - hf), Z + R * math.sin(hd - hf)), (X + R * math.cos(hd + hf), Z + R * math.sin(hd + hf))], outline=(60, 90, 200))
        d.ellipse([X - 5, Z - 5, X + 5, Z + 5], fill=(60, 90, 200)); d.text((X + 6, Z + 4), "photo " + k, fill=(60, 90, 200), font=f)
    y = im.height - 80
    d.text((10, y), "Step 21A vegetation placement and evidence map (plan, north up = -z, 1 m = %d px)" % S, fill=(0, 0, 0), font=fb)
    for i, (k, cl) in enumerate(col.items()):
        d.ellipse([12 + i * 170, y + 30, 26 + i * 170, y + 44], fill=cl); d.text((32 + i * 170, y + 30), k, fill=cl, font=f)
    d.line([(530, y + 37), (560, y + 37)], fill=(200, 40, 40), width=3); d.text((566, y + 30), "hidden / retired 18A-19A item", fill=(200, 40, 40), font=f)
    d.ellipse([800, y + 30, 814, y + 44], outline=(140, 140, 140)); d.text((820, y + 30), "existing production vegetation", fill=(110, 110, 110), font=f)
    d.point((1100, y + 37), fill=(150, 175, 120)); d.text((1106, y + 30), "bank groundcover (inferred); stairs in brown", fill=(110, 140, 90), font=f)
    d.polygon([(1340, y + 37), (1365, y + 28), (1365, y + 46)], outline=(60, 90, 200)); d.text((1370, y + 30), "photo camera", fill=(60, 90, 200), font=f)
    im.save(out, quality=90); print(out, im.size)

if __name__ == "__main__":
    import sys
    main((40, 20, 140, 80), str(NG / "eval21/sheets/evmap_anderson.jpg"), 14)
    main((40, 20, 285, 110), str(NG / "eval21/sheets/evmap_all.jpg"), 7)
