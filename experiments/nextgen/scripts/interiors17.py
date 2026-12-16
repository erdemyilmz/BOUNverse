"""Simplified interior backing for windows (Step 17A): a 8 x 2 atlas of small rooms seen through a window, ray-cast
from a viewer 3 m in front of the glass. Plaster walls, wooden or tiled floors, ceilings, bookshelves, desks, curtains
and blinds, daylight falling off with depth. These are believable stand-ins, not reconstructions: no source shows any
interior. Also writes the matching glass roughness (smudges, per-window variation) and a faint pane-waviness normal map."""
import cv2
import numpy as np

from common_ng import NG

OUT = NG / "work/v17/interiors"; OUT.mkdir(parents=True, exist_ok=True)
CW, CH, NX, NY = 256, 512, 8, 2


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= .0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - .055)


def noise(shape, scale, rng):
    n = rng.random((max(2, shape[0] // scale + 2), max(2, shape[1] // scale + 2))).astype(np.float32)
    return cv2.resize(n, (shape[1], shape[0]), interpolation=cv2.INTER_CUBIC)


def room(rng):
    H, W = CH, CW
    # window plane z=0 spans x in [-.65,.65], y in [-1.2, 1.2]; eye at (ex, ey, 3)
    ex, ey = rng.uniform(-.4, .4), rng.uniform(-.3, .6)
    xs = (np.arange(W) + .5) / W * 1.3 - .65; ys = 1.2 - (np.arange(H) + .5) / H * 2.4
    X, Y = np.meshgrid(xs, ys)
    dx, dy, dz = X - ex, Y - ey, -3.0 * np.ones_like(X)
    hw, fl, cl, dp = rng.uniform(1.8, 2.6), -rng.uniform(1.1, 1.5), rng.uniform(1.6, 2.3), rng.uniform(3.5, 6.0)
    # ray from window point P=(X,Y,0) with dir d; t for each box face
    t_back = dp / 3.0
    def tpl(c, d, p):                 # plane coord c, ray dir d, origin p
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (c - p) / d
        return np.where(t > 0, t, np.inf)
    T = np.stack([np.full_like(X, t_back), tpl(fl, dy, Y), tpl(cl, dy, Y), tpl(-hw, dx, X), tpl(hw, dx, X)])
    face = T.argmin(0); t = T.min(0)
    px, py, pz = X + dx * t, Y + dy * t, -3.0 * t * -1 * -1        # depth along -z
    depth = 3.0 * t
    wall = np.array(rng.choice([[.62, .58, .50], [.55, .56, .52], [.50, .55, .48], [.60, .52, .42], [.45, .47, .50]]))
    floor = np.array(rng.choice([[.22, .13, .07], [.30, .20, .11], [.28, .27, .25], [.16, .10, .06]]))
    ceil = np.array([.72, .71, .68])
    col = np.zeros((H, W, 3))
    col[face == 0] = wall; col[(face == 3) | (face == 4)] = wall * .92; col[face == 1] = floor; col[face == 2] = ceil
    # floor boards / tiles
    fm = face == 1
    col[fm] *= (.85 + .15 * (np.sin(px[fm] * 2 * np.pi / .14) > 0))[:, None] if rng.random() < .6 else (.9 + .1 * ((np.floor(px[fm] / .4) + np.floor(depth[fm] / .4)) % 2))[:, None]
    # back-wall furniture: shelves, door, picture
    bm = face == 0
    bx, by = px, py
    if rng.random() < .55:                     # bookshelf
        x0 = rng.uniform(-hw + .2, hw - 1.4); w = rng.uniform(.8, 1.4); top = fl + rng.uniform(1.6, 2.1)
        s = bm & (bx > x0) & (bx < x0 + w) & (by > fl) & (by < top)
        spines = noise((H, W), 3, rng)
        bookcol = np.stack([.25 + .35 * spines, .12 + .2 * np.roll(spines, 7, 1), .08 + .15 * np.roll(spines, 13, 0)], -1)
        shelf = (np.mod(by - fl, .38) < .04)
        col[s] = np.where(shelf[s][:, None], [.18, .11, .06], bookcol[s])
    if rng.random() < .4:                      # door
        x0 = rng.uniform(-hw + .3, hw - 1.2)
        s = bm & (bx > x0) & (bx < x0 + .9) & (by > fl) & (by < fl + 2.1)
        col[s] = rng.choice([[.35, .22, .12], [.55, .52, .46]])
    if rng.random() < .5:                      # picture / board
        x0, y0 = rng.uniform(-1, .6), rng.uniform(fl + 1.3, fl + 1.7)
        s = bm & (bx > x0) & (bx < x0 + rng.uniform(.5, 1.2)) & (by > y0) & (by < y0 + .6)
        col[s] = rng.choice([[.15, .2, .15], [.6, .6, .58], [.3, .2, .15]])
    # desk: a box in front of the back wall (simple: darken floor patch + front panel band)
    if rng.random() < .6:
        dz0 = rng.uniform(1.2, dp - .8); dh = fl + .75
        tt = tpl(dh, dy, Y); topm = (tt < t) & (np.abs(X + dx * tt) < rng.uniform(.5, 1.0)) & (np.abs(3.0 * tt - dz0) < .35)
        col[topm] = rng.choice([[.30, .20, .12], [.55, .55, .52], [.20, .18, .16]])
    # lighting: daylight entering the window falls off with depth; ceiling lamp sometimes
    light = .12 + .55 * np.exp(-depth / rng.uniform(1.6, 2.6))
    light *= np.where(face == 2, .7, 1.0)
    if rng.random() < .3:
        light += .25 * np.exp(-((px - rng.uniform(-.5, .5)) ** 2 + (depth - dp / 2) ** 2) / 2.5) * np.array([1])[0]
    img = col * light[..., None]
    img *= (.92 + .16 * noise((H, W), 24, rng))[..., None]
    # curtains / blinds just inside the glass
    c = rng.random()
    if c < .45:
        cc = np.array(rng.choice([[.55, .50, .40], [.40, .12, .10], [.60, .60, .58], [.25, .28, .32], [.45, .40, .30]]))
        wl, wr = rng.uniform(.05, .35), rng.uniform(.05, .35)
        xx = (np.arange(W) + .5) / W
        m = (xx < wl) | (xx > 1 - wr)
        folds = .75 + .25 * np.sin(xx * 2 * np.pi * rng.uniform(9, 14))
        img[:, m] = (cc * .55)[None, :] * folds[m][None, :, None]
    elif c < .7:
        top = rng.uniform(.15, .7); yy = (np.arange(H) + .5) / H
        slat = (.7 + .3 * (np.mod(yy * H, 9) < 6))
        b = np.array(rng.choice([[.62, .62, .60], [.55, .50, .42]])) * .6
        img[yy < top] = b[None, :] * slat[yy < top][:, None, None]
    return np.clip(img, 0, 1)


def main(seed=17):
    rng = np.random.default_rng(seed)
    atlas = np.zeros((CH * NY, CW * NX, 3)); rough = np.zeros((CH * NY, CW * NX)); hgt = np.zeros((CH * NY, CW * NX))
    for j in range(NY):
        for i in range(NX):
            atlas[j * CH:(j + 1) * CH, i * CW:(i + 1) * CW] = room(rng)
            r0 = rng.uniform(.04, .12)
            sm = noise((CH, CW), 40, rng); sm2 = noise((CH, CW), 8, rng)
            rough[j * CH:(j + 1) * CH, i * CW:(i + 1) * CW] = r0 + .08 * np.clip(sm - .55, 0, 1) * 2 + .02 * sm2
            hgt[j * CH:(j + 1) * CH, i * CW:(i + 1) * CW] = noise((CH, CW), 60, rng) + .3 * noise((CH, CW), 20, rng)
    cv2.imwrite(str(OUT / "glass_interior_basecolor.jpg"), (srgb(atlas) * 255 + .5).astype(np.uint8)[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 88])
    mr = np.zeros(atlas.shape); mr[..., 1] = np.clip(rough, 0, 1); mr[..., 0] = 1.0       # glTF: G = roughness, B = metallic
    cv2.imwrite(str(OUT / "glass_orm.jpg"), (mr * 255 + .5).astype(np.uint8)[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90])
    gx = cv2.Sobel(hgt, cv2.CV_64F, 1, 0, ksize=5) * .02; gy = cv2.Sobel(hgt, cv2.CV_64F, 0, 1, ksize=5) * .02
    n = np.stack([-gx, gy, np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    cv2.imwrite(str(OUT / "glass_normal.jpg"), ((n * .5 + .5) * 255 + .5).astype(np.uint8)[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90])
    print("interiors", atlas.shape, "mean linear", atlas.mean().round(3))


if __name__ == "__main__":
    main()
