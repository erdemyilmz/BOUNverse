"""Step 17A materials for the Guney Meydan placeholder replacements (data/architecture/materials/p17_*).
Plaster: Poly Haven white_plaster_rough_02 (CC0), tinted to the colours read from the photos named below."""
import json
from datetime import datetime, timezone
import cv2
import numpy as np
from common_ng import NG
W = NG.parent.parent
MAT = W / "data/architecture/materials"
SRC = NG / "library/src/tex_white_plaster_rough_02"


def srgb2lin(c):
    c = np.asarray(c, float) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def lin2srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055) * 255


def plaster(name, rgb, note, rough=(.75, .95)):
    d = MAT / name; d.mkdir(parents=True, exist_ok=True)
    a = cv2.imread(str(SRC / "diff_2k.jpg"))[:, :, ::-1]
    a = cv2.resize(a, (1024, 1024), interpolation=cv2.INTER_AREA)
    lin = srgb2lin(a); m = lin.reshape(-1, 3).mean(0)
    lum = 1 + .45 * (lin.mean(2, keepdims=True) / m.mean() - 1)   # keep (softened) the plaster's light/dark texture, take the hue from the photo
    out = lin2srgb(lum * srgb2lin(rgb))
    cv2.imwrite(str(d / "albedo.jpg"), out[:, :, ::-1].astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92])
    n = cv2.resize(cv2.imread(str(SRC / "nor_gl_2k.jpg")), (1024, 1024), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(d / "normal.jpg"), n, [cv2.IMWRITE_JPEG_QUALITY, 92])
    arm = cv2.resize(cv2.imread(str(SRC / "arm_2k.jpg")), (1024, 1024), interpolation=cv2.INTER_AREA)   # BGR = M, R, AO
    r = arm[:, :, 1] / 255.0; r = rough[0] + (rough[1] - rough[0]) * (r - r.min()) / max(np.ptp(r), 1e-6)
    orm = np.dstack([np.zeros_like(r), r * 255, arm[:, :, 2]]).astype(np.uint8)      # B=metal 0, G=rough, R=AO
    cv2.imwrite(str(d / "orm.jpg"), orm, [cv2.IMWRITE_JPEG_QUALITY, 92])
    json.dump({"kind": "texture (CC0 plaster, tinted)", "licence": "CC0 1.0", "author": "Poly Haven",
               "source_page": "https://polyhaven.com/a/white_plaster_rough_02", "tile_m": 4.0, "texel_density_px_per_m": 256,
               "colour_srgb": list(rgb), "colour_source": note, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "files": ["albedo.jpg", "normal.jpg", "orm.jpg"], "size_px": [1024, 1024]}, open(d / "material.json", "w"), indent=1)


def flat(name, rgb, note, rough=.55):
    d = MAT / name; d.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(d / "albedo.jpg"), np.full((64, 64, 3), rgb[::-1], np.uint8))
    cv2.imwrite(str(d / "normal.jpg"), np.full((64, 64, 3), (255, 128, 128), np.uint8))
    cv2.imwrite(str(d / "orm.jpg"), np.full((64, 64, 3), (0, int(rough * 255), 255), np.uint8))
    json.dump({"kind": "flat colour", "tile_m": 1.0, "colour_srgb": list(rgb), "colour_source": note,
               "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "files": ["albedo.jpg", "normal.jpg", "orm.jpg"],
               "size_px": [64, 64]}, open(d / "material.json", "w"), indent=1)


if __name__ == "__main__":
    plaster("p17_plaster_cream", (206, 196, 172), "Van Millingen Hall wall between the ivy (Commons 'South Campus Rectorate Building', Ks2754, CC BY-SA 4.0), warm off-white")
    plaster("p17_plaster_grey", (176, 180, 182), "Infirmary (Revir) wall in the university GIS photo geopoi/73/126, light grey render")
    flat("p17_trim_white", (222, 220, 212), "Rectorate window and door surrounds, white (same photo)", .6)
    flat("p17_frame_brown", (88, 56, 40), "Rectorate sash frames, dark brown timber (same photo)", .5)
    flat("p17_frame_white", (226, 228, 226), "Infirmary window frames, white (geopoi/73/126)", .45)
    print("ok")
