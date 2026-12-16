"""Sky for the Step 18A bake, matching the app's production-daylight-v1 diffuse environment exactly
(frontend/src/environment-lighting.ts makeSunless): in the top 48 % of daylight.hdr, texels within pi/15 rad of the
analysed sun direction are capped to max(1, 0.08 * peak luminance); everything else is the panorama as is.
Written in Blender's equirect convention with the app's 0.35 rad rotation (same remap as sky17.py), plus a copy in the
app's own orientation for publication (production/lighting/v18/sky_sunfree.hdr, three.js equirect, unrotated like
daylight.hdr itself)."""
import json
import cv2
import numpy as np
from common_ng import NG, CAMPUS
OUT = NG / "work/bake18"; OUT.mkdir(parents=True, exist_ok=True)
ROT = .35


def main():
    src = cv2.imread(str(CAMPUS.parent / "environment/sky/daylight.hdr"), cv2.IMREAD_UNCHANGED)[:, :, ::-1].astype(np.float64)
    h, w, _ = src.shape
    L = src @ [.2126, .7152, .0722]
    ys, xs = np.mgrid[0:h, 0:w]
    samp = (ys < h * .48) & (ys % 2 == 0) & (xs % 2 == 0)
    peak = L[samp].max(); m = samp & (L >= peak * .75)
    lat = np.pi * (.5 - (ys[m] + .5) / h); lon = 2 * np.pi * ((xs[m] + .5) / w - .5); k = L[m] * np.cos(lat)
    d = (np.stack([np.cos(lat) * np.cos(lon), np.sin(lat), np.cos(lat) * np.sin(lon)], 1) * k[:, None]).sum(0); d /= np.linalg.norm(d)
    c, s = np.cos(ROT), np.sin(ROT); sun = np.array([d[0] * c + d[2] * s, d[1], -d[0] * s + d[2] * c])   # applyAxisAngle(Y, .35)
    # makeSunless: direction of every texel (rotated like the app), cap inside the cone
    LAT = np.pi * (.5 - (ys + .5) / h); LON = 2 * np.pi * ((xs + .5) / w - .5)
    D = np.stack([np.cos(LAT) * np.cos(LON), np.sin(LAT), np.cos(LAT) * np.sin(LON)], -1)
    Dr = np.stack([D[..., 0] * c + D[..., 2] * s, D[..., 1], -D[..., 0] * s + D[..., 2] * c], -1)
    cap = max(1.0, peak * .08)
    cone = (ys < h * .48) & ((Dr @ sun) >= np.cos(np.pi / 15)) & (L > cap)
    sky = src.copy(); sky[cone] *= (cap / L[cone])[:, None]
    def e_up(im):
        wgt = np.clip(np.sin(LAT[:, 0]), 0, None) * np.cos(LAT[:, 0]) * (2 * np.pi / w) * (np.pi / h)
        return (im * wgt[:, None, None]).sum((0, 1))
    cv2.imwrite(str(OUT / "sky_sunfree_three.hdr"), sky[:, :, ::-1].astype(np.float32))
    W, H = 2048, 1024
    u = (np.arange(W) + .5) / W; v = 1 - (np.arange(H) + .5) / H
    lonB = (.5 - u) * 2 * np.pi; latB = (v - .5) * np.pi
    LO, LA = np.meshgrid(lonB, latB)
    bx, by, bz = np.cos(LA) * np.cos(LO), np.cos(LA) * np.sin(LO), np.sin(LA)
    tx, ty, tz = bx, bz, -by
    ci, si = np.cos(-ROT), np.sin(-ROT)
    px, pz = tx * ci + tz * si, -tx * si + tz * ci
    lon3 = np.arctan2(pz, px); lat3 = np.arcsin(np.clip(ty, -1, 1))
    X = ((lon3 / (2 * np.pi) + .5) * w - .5).astype(np.float32) % w; Y = ((.5 - lat3 / np.pi) * h - .5).astype(np.float32)
    big = np.concatenate([sky, sky[:, :1]], 1).astype(np.float32)
    cv2.imwrite(str(OUT / "sky_sunfree_blender.hdr"), cv2.remap(big, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)[:, :, ::-1])
    info = {"sun_dir_three": sun.round(5).tolist(), "sun_dir_blender": [sun[0], -sun[2], sun[1]], "peak": float(peak), "cap": cap, "capped_texels": int(cone.sum()),
            "E_up_full": e_up(src).round(3).tolist(), "E_up_sunfree": e_up(sky).round(3).tolist(), "env_intensity": 1.15, "rotation_rad": ROT,
            "method": "frontend/src/environment-lighting.ts makeSunless (cone pi/15, cap max(1, 0.08 peak), rows < 48 %)"}
    (OUT / "sky.json").write_text(json.dumps(info, indent=1)); print(info)


if __name__ == "__main__":
    main()
