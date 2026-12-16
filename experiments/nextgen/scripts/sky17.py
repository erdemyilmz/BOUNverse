"""Sky for the Step 17A bake: the app's daylight.hdr with the sun disk removed (the sun stays a real-time light),
remapped into Blender's equirectangular convention including the app's 0.35 rad environment rotation.
Also writes the sun direction exactly as frontend/src/daylight-analysis.ts derives it."""
import json, cv2, numpy as np
from common_ng import NG, CAMPUS
OUT = NG / "work/bake17"; OUT.mkdir(parents=True, exist_ok=True)
ROT = .35


def main():
    src = cv2.imread(str(CAMPUS.parent / "environment/sky/daylight.hdr"), cv2.IMREAD_UNCHANGED)[:, :, ::-1].astype(np.float64)
    h, w, _ = src.shape
    L = src @ [.2126, .7152, .0722]
    # sun direction (same sampling as analyzeDaylight: every 2nd pixel of the top 48 %)
    ys, xs = np.mgrid[0:int(np.ceil(h * .48)):2, 0:w:2]; ys = ys[ys < h * .48].reshape(-1); xs = np.mgrid[0:int(np.ceil(h * .48)):2, 0:w:2][1].reshape(-1)[:len(ys)]
    l = L[ys, xs]; peak = l.max(); m = l >= peak * .75
    lat = np.pi * (.5 - (ys[m] + .5) / h); lon = 2 * np.pi * ((xs[m] + .5) / w - .5); k = l[m] * np.cos(lat)
    d = (np.stack([np.cos(lat) * np.cos(lon), np.sin(lat), np.cos(lat) * np.sin(lon)], 1) * k[:, None]).sum(0); d /= np.linalg.norm(d)
    c, s = np.cos(ROT), np.sin(ROT); sun = np.array([d[0] * c + d[2] * s, d[1], -d[0] * s + d[2] * c])
    # remove the sun: every upper-hemisphere pixel above 0.5 % of the peak, dilated, filled from a ring around it
    up = (np.arange(h) < h / 2)[:, None]
    mask = ((L >= .005 * L.max()) & up).astype(np.uint8)
    mask = cv2.dilate(mask, np.ones((5, 5), np.uint8))
    ring = cv2.dilate(mask, np.ones((15, 15), np.uint8)) & (1 - mask)
    sky = src.copy(); sky[mask > 0] = np.median(src[ring > 0], 0)
    def e_up(im):
        lat = np.pi * (.5 - (np.arange(h) + .5) / h)
        wgt = np.clip(np.sin(lat), 0, None) * np.cos(lat) * (2 * np.pi / w) * (np.pi / h)
        return (im * wgt[:, None, None]).sum((0, 1))
    # Blender convention: u = -atan2(by, bx)/(2pi) + .5, v (from bottom) = asin(bz)/pi + .5 ; three dir t = (bx, bz, -by)
    W, H = 2048, 1024
    u = (np.arange(W) + .5) / W; v = 1 - (np.arange(H) + .5) / H          # image rows top->bottom
    lonB = (.5 - u) * 2 * np.pi; latB = (v - .5) * np.pi
    LON, LAT = np.meshgrid(lonB, latB)
    bx, by, bz = np.cos(LAT) * np.cos(LON), np.cos(LAT) * np.sin(LON), np.sin(LAT)
    tx, ty, tz = bx, bz, -by
    c, s = np.cos(-ROT), np.sin(-ROT)                                        # world dir -> panorama dir (inverse rotation)
    px, pz = tx * c + tz * s, -tx * s + tz * c
    lon3 = np.arctan2(pz, px); lat3 = np.arcsin(np.clip(ty, -1, 1))
    X = ((lon3 / (2 * np.pi) + .5) * w - .5).astype(np.float32) % w; Y = ((.5 - lat3 / np.pi) * h - .5).astype(np.float32)
    for name, im in (("sky_nosun", sky), ("sky_full", src)):
        big = np.concatenate([im, im[:, :1]], 1).astype(np.float32)
        out = cv2.remap(big, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        cv2.imwrite(str(OUT / f"{name}_blender.hdr"), out[:, :, ::-1])
    info = {"sun_dir_three": sun.round(5).tolist(), "sun_dir_blender": [sun[0], -sun[2], sun[1]],
            "removed_pixels": int(mask.sum()), "E_up_full": e_up(src).round(3).tolist(), "E_up_sky_only": e_up(sky).round(3).tolist(),
            "env_intensity": .95, "rotation_rad": ROT}
    (OUT / "sky.json").write_text(json.dumps(info, indent=1)); print(info)


if __name__ == "__main__":
    main()
