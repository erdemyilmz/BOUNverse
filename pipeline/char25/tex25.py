"""Stage 6: paint the atlases. maps/*.npz -> tex/{top,bottom,skin}_{basecolor,normal,orm}.png, tex/hair_atlas.png, tex/eyes_basecolor.png
usage: tex25.py [top|bottom|skin|small]. Detail is a height field in metres turned into a tangent-space normal, on top of the baked drape."""
import numpy as np, cv2, os, sys, time
D = os.path.dirname(os.path.abspath(__file__)); W = os.path.join(D, "../../experiments/nextgen/work/char25"); M = W + "/maps/"; T = W + "/tex/"; DL = W + "/dl/"; S = 2048
rng = np.random.default_rng(25); st = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
def noise(s, seed, size=S):
    r = np.random.default_rng(seed).standard_normal((size, size)).astype(np.float32); g = cv2.GaussianBlur(r, (0, 0), s) if s > .3 else r; return g / g.std()
def raster(d, names, tang=False):
    out = {k: np.zeros((S, S, d[k].shape[1]), np.float32) for k in names}; mask = np.zeros((S, S), bool); part = np.full((S, S), -1, np.int16); mat = np.zeros((S, S), np.int8)
    if tang: TT, BB = np.zeros((S, S, 3), np.float32), np.zeros((S, S, 3), np.float32)
    uv = d["uv"] * [S, -S] + [-.5, S - .5]; tri = d["tri"]
    for i, t in enumerate(tri):
        a, b, c = uv[t]; x0, y0 = np.floor(np.minimum(np.minimum(a, b), c)).astype(int).clip(0, S - 1); x1, y1 = np.ceil(np.maximum(np.maximum(a, b), c)).astype(int).clip(0, S - 1); e1, e2 = b - a, c - a; det = e1[0] * e2[1] - e1[1] * e2[0]
        if abs(det) < 1e-9: continue
        X = np.arange(x0, x1 + 1) - a[0]; Y = (np.arange(y0, y1 + 1) - a[1])[:, None]; u = (X * e2[1] - Y * e2[0]) / det; v = (e1[0] * Y - e1[1] * X) / det; k = (u >= -.02) & (v >= -.02) & (u + v <= 1.02)
        if not k.any(): continue
        sl = (slice(y0, y1 + 1), slice(x0, x1 + 1)); w = np.stack([1 - u - v, u, v], -1)[k]
        for n in names: out[n][sl][k] = w @ d[n][t]
        mask[sl][k] = True; part[sl][k] = d["part"][i]; mat[sl][k] = d["mat"][i]
        if tang:
            p = d["pos"][t]; E1, E2 = p[1] - p[0], p[2] - p[0]; f1, f2 = (d["uv"][t[1]] - d["uv"][t[0]]), (d["uv"][t[2]] - d["uv"][t[0]]); q = f1[0] * f2[1] - f1[1] * f2[0]; TT[sl][k] = (E1 * f2[1] - E2 * f1[1]) / q; BB[sl][k] = (E2 * f1[0] - E1 * f2[0]) / q
    if tang: out["T"], out["B"] = TT, BB
    return out, mask, part, mat
nz = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
def frame(lo, mask):         # orthonormal tangent frame + texel size in metres
    N = nz(lo["nor"]); mx = np.linalg.norm(lo["T"], axis=-1); my = np.linalg.norm(lo["B"], axis=-1); t = nz(lo["T"] - N * (lo["T"] * N).sum(-1, keepdims=True)); b = nz(lo["B"] - N * (lo["B"] * N).sum(-1, keepdims=True)); return N, t, b, mx / S, my / S
def height(H, sx, sy):       # H metres -> tangent normal xy
    gx = np.gradient(H, axis=1) / np.maximum(sx, 1e-5); gy = -np.gradient(H, axis=0) / np.maximum(sy, 1e-5); return -gx, -gy
def combine(xy, gx, gy, k=1.1):
    x = np.clip(xy[..., 0] + gx, -k, k); y = np.clip(xy[..., 1] + gy, -k, k); n = np.stack([x, y, np.ones_like(x)], -1); return nz(n)
def pad(img, mask, it=14):   # bleed island colours outwards so mips do not pull in background
    img = img.copy(); m = mask.astype(np.float32)
    for r in (1.2, 2.5, 5, 12, 40):
        w = cv2.GaussianBlur(m, (0, 0), r); b = cv2.GaussianBlur(img * m[..., None], (0, 0), r); k = (m < .5) & (w > 1e-3); img[k] = (b[k] / w[k][:, None]); m = np.where(k, 1, m).astype(np.float32)
    k = m < .5; img[k] = img[mask].mean(0); return img
def save(n, rgb, size=S): cv2.imwrite(T + n + ".png", cv2.resize(np.clip(rgb, 0, 255), (size, size), interpolation=cv2.INTER_AREA)[..., ::-1].round().astype(np.uint8))
def ao(n, mask, lo=.35):
    a = cv2.resize(cv2.imread(M + f"ao_{n}.png", 0), (S, S), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255; return lo + (1 - lo) * np.clip(cv2.GaussianBlur(a, (0, 0), 1.6), 0, 1)
def finish(n, col, nor, rough, met, a, mask, sizes=(S, S, 1024)):
    save(n + "_basecolor", pad(col, mask), sizes[0]); save(n + "_normal", pad((nor * .5 + .5) * 255, mask), sizes[1]); save(n + "_orm", pad(np.stack([a, rough, met], -1) * 255, mask), sizes[2])
def sample(img, uv):
    h, w = img.shape[:2]; return cv2.remap(img, (uv[..., 0] * w - .5).astype(np.float32), ((1 - uv[..., 1]) * h - .5).astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
def top():
    hi, mask, part, mat = raster(dict(np.load(M + "top_hi.npz")), ["pos", "nor", "lx", "band"]); lo, ml, _, _ = raster(dict(np.load(M + "top_lo.npz")), ["nor"], True); N, t, b, sx, sy = frame(lo, ml); nh = nz(hi["nor"]); z = np.maximum((nh * N).sum(-1), .35)
    xy = np.stack([(nh * t).sum(-1) / z, (nh * b).sum(-1) / z], -1); xy[~(mask & ml)] = 0; f = np.isin(part, (10, 11, 12)); xy[f] *= .7; xy = np.clip(xy, -1.2, 1.2); P = hi["pos"]; lx, ly = hi["lx"][..., 0], hi["lx"][..., 1]; X, Y = np.meshgrid(np.arange(S), np.arange(S)); X = X.astype(np.float32); Y = Y.astype(np.float32)
    H = np.zeros((S, S), np.float32); col = np.zeros((S, S, 3), np.float32); rough = np.full((S, S), .9, np.float32); met = np.zeros((S, S), np.float32); fine, mid, big = noise(.6, 1), noise(2.2, 2), noise(60, 3)
    # hoodie jersey: heather grey melange, soft surface, ribs, seams, double needle stitching
    c = np.isin(part, (1, 2, 3)); fib = cv2.GaussianBlur(np.random.default_rng(7).standard_normal((S, S)).astype(np.float32), (0, 0), sigmaX=.6, sigmaY=2.4); fib /= fib.std(); base = np.array([133, 132, 131.]); mel = 1 + .036 * fib + .012 * mid + .010 * big
    col[c] = (base * mel[..., None])[c]; H += np.where(c, .00006 * fib + .00005 * mid, 0); rough[c] = .93
    dn, dh, dc = [hi["band"][..., i] for i in range(3)]; one = part == 1; rib = one & ((dh < .056) | (dc < .052)); R_ = np.sin(2 * np.pi * X / 6.4); H += np.where(rib, .00045 * R_, 0); col[rib] *= (1 + .07 * R_[..., None])[rib]
    def groove(d, w, depth): return -depth * np.exp(-(d / w) ** 2)
    for d, e in ((dh, .058), (dc, .054)): q = one & (abs(d - e) < .02); H += np.where(q, groove(d - e, .0022, .0011) + .0006 * np.exp(-((d - e - .005) / .003) ** 2), 0); col[q] *= (1 - .22 * np.exp(-((d - e) / .0018) ** 2))[..., None][q]
    def stitch(on, d, off, w=.0011, per=4.2, c0=1.18):      # dashed thread line at distance `off` from an edge
        k = on & (abs(d - off) < w * 2); a = np.exp(-((d - off) / w) ** 2); dash = (np.sin(2 * np.pi * (X + Y) / per) > -.45); H[k] += (.00035 * a * dash - .00022 * a)[k]; col[k] *= (1 + (c0 - 1) * (a * dash) - .10 * a * ~dash)[..., None][k]
    ed = cv2.distanceTransform(one.astype(np.uint8), cv2.DIST_L2, 5) * np.where(one, (sx + sy) / 2, 0); nb = one & (dh > .062) & (dc > .058); H += np.where(nb, groove(ed, .0022, .0010), 0); stitch(nb, ed, .0065)
    q = part == 3; e = np.minimum(np.minimum(lx, 1 - lx) * .30, np.minimum(ly, 1 - ly) * .185); H += np.where(q, .0006 * st(e / .002) - .0006, 0); stitch(q, e, .0045); stitch(q, e, .0105)
    q = part == 2; e = np.minimum(ly, 1 - ly) * .24; stitch(q, e, .018)
    q = part == 4; col[q] = np.array([214, 210, 200]); H += np.where(q, .0004 * np.sin(2 * np.pi * (lx * 3 + ly * 46)), 0)
    # backpack: navy cordura, webbing, tan synthetic leather, dark metal
    wv = np.sin(2 * np.pi * X / 3.1) * np.sin(2 * np.pi * Y / 3.1); q = np.isin(part, (6, 10, 11, 12)) & (mat == 3); navy = np.array([43, 47, 55.]); col[q] = (navy * (1 + .10 * wv + .06 * fine + .05 * big)[..., None])[q]; H += np.where(q, .00010 * wv + .00004 * fine, 0); rough[q] = .80
    q = mat == 4; lea = noise(3.0, 9); col[q] = (np.array([122, 84, 56.]) * (1 + .05 * lea + .05 * big)[..., None])[q]; H += np.where(q, .00016 * np.minimum(lea, .6), 0); rough[q] = (.58 + .05 * lea)[q]
    q = mat == 5; ln = np.sin(2 * np.pi * Y / 3.4); col[q] = (np.array([27, 29, 34.]) * (1 + .14 * ln)[..., None])[q]; H += np.where(q, .00018 * ln, 0); rough[q] = .72
    q = mat == 2; col[q] = np.array([150, 150, 152.]); met[q] = 1; rough[q] = .36
    q = part == 14; d = abs(lx - .5); tooth = (np.sin(2 * np.pi * ly / .0052) > 0); k = q & (d < .11); H += np.where(k, .0006 * tooth, 0); col[k] = np.where(tooth[..., None], 118, 40)[k]; met[k] = 1. * tooth[k]; rough[k] = .42; stitch(q, d, .36, .03, 4.2, 2.2)
    q = part == 6; e = np.minimum(lx, 1 - lx); pip = np.exp(-((e - .10) / .022) ** 2); H += np.where(q, .0009 * pip, 0); col[q] *= (1 - .35 * np.exp(-((e - .145) / .012) ** 2))[..., None][q]; stitch(q, e, .19, .010, 4.2, 1.9)
    q = part == 16; e = np.minimum(np.minimum(lx, 1 - lx) * .052, np.minimum(ly, 1 - ly) * .034); stitch(q, e, .0032, .0009, 4.6, 1.5)
    q = part == 10; my = P[q][:, 1]; y0, y1 = my.min(), my.max(); z0 = P[q][:, 2].min()                # piping round the front panel, lower wrap seam
    for y in (y0 + .30 * (y1 - y0), y0 + .74 * (y1 - y0)): r = np.where(q & (abs(N[..., 1]) < .80), np.exp(-((P[..., 1] - y) / .0024) ** 2), 0); H += .0014 * r; col *= (1 - .30 * r)[..., None]
    r = np.where(q | (part == 11), np.exp(-((P[..., 2] - (z0 + .066)) / .0016) ** 2), 0) * (part == 10); H -= .0008 * r; col *= (1 - .4 * r)[..., None]
    q = part == 11; my = P[q][:, 1]; y = my.min() + .55 * (my.max() - my.min()); r = np.where(q & (abs(N[..., 1]) < .85), np.exp(-((P[..., 1] - y) / .0022) ** 2), 0); H += .0012 * r; col *= (1 - .30 * r)[..., None]
    gx, gy = height(cv2.GaussianBlur(H, (0, 0), .7), sx, sy); a = ao("top_lo", mask); finish("top", col * (.78 + .22 * a)[..., None], combine(xy, gx, gy), rough, met, a, mask)
def bottom():
    d = dict(np.load(M + "bottom.npz")); m_, mask, part, mat = raster(d, ["pos", "nor", "lx"], True); N, t, b, sx, sy = frame(m_, mask); J = DL + "pants02/x/clothes/mindfront_male_trousers_1/M_Trousers_01"; K = DL + "shoes02/x/clothes/punkduck_tennis_shoes/tennisshoes"
    rd = lambda p: cv2.imread(p)[..., ::-1].astype(np.float32); half = lambda i: cv2.resize(i, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA); jc, jn = half(rd(J + ".png")), half(rd(J + "_NRM.png")); kc, kn = rd(K + ".png"), rd(K + "_normals.png")
    y, x = np.mgrid[0:2048, 0:2048] / 2048; k = (x > .05) & (x < .235) & (y > .125) & (y < .215); jc[k] = np.median(jc[k], 0) * (1 + .05 * noise(1.2, 5)[k])[:, None]; jn[k] = [128, 128, 255]                  # maker's text on the inner label
    k = (x > .55) & (x < .625) & (y > .385) & (y < .43); jc[k] = cv2.GaussianBlur(jc, (0, 0), 9)[k]
    q = rd(DL + "shoes02/x/clothes/punkduck_running_shoes_01/runningshoes.png"); y, x = np.mgrid[0:q.shape[0], 0:q.shape[1]] / q.shape[0]; hsv = cv2.cvtColor(q.astype(np.uint8), cv2.COLOR_RGB2HSV); yel = (hsv[..., 0] > 15) & (hsv[..., 0] < 40) & (hsv[..., 1] > 70) & (hsv[..., 2] > 45)
    lace = (x < .22) & (y < .24); logo = ((y > .74) | ((x > .7) & (y < .25))) & yel; ink = (q.max(-1) < 125) & (y > .49) & (y < .64) & (((x > .355) & (x < .40)) | ((x > .58) & (x < .625))) ; f_ = cv2.dilate((logo | ink).astype(np.uint8), np.ones((11, 11))); q = cv2.inpaint(q.astype(np.uint8), f_, 7, cv2.INPAINT_TELEA).astype(np.float32)      # no maker logos or name
    g = q.mean(-1, keepdims=True); tread = yel & ~logo & ~lace; q[tread] = (g * .55 * np.array([1, 1, 1.03]))[tread]; q[lace] = (np.array([196, 193, 186.]) * (.80 + .20 * np.clip(g / 130, 0, 1)))[lace]; q = np.clip(q, 0, 236)
    cloth = (q.max(-1) < 95) & ~lace; q[cloth] = (q[cloth].mean(-1, keepdims=True) - 32) * 1.5 + np.array([60, 60, 60.]); mesh_ = np.sin(2 * np.pi * x * 300) * np.sin(2 * np.pi * y * 300); q[cloth] *= (1 + .10 * mesh_[cloth])[:, None]; sq = q; sb = np.where(cloth, .00012 * mesh_, 0).astype(np.float32) + (cv2.GaussianBlur(q.mean(-1), (0, 0), 1.2) * 1.6e-6).astype(np.float32)
    u = m_["lx"]; jeans = part == 20; g = sample(jc, u); L = g.mean(-1, keepdims=True); den = np.array([50, 55, 67.]) * (np.clip(L / 78., .25, 2.4) ** 1.15); warp = np.sin(2 * np.pi * (np.mgrid[0:S, 0:S][1] + np.mgrid[0:S, 0:S][0]) / 2.9)[..., None]; den *= 1 + .05 * warp + .04 * noise(.6, 12)[..., None]
    sock = part == 22; sh = np.where(sock[..., None], sample(kc, u) * .17, sample(sq, u)); dirt = np.clip(noise(26, 21) * .5 + .3, 0, 1)[..., None]; low = st((.045 - m_["pos"][..., 2]) / .06)[..., None]; sh *= 1 - .16 * low * dirt - .02 * dirt
    col = np.where(jeans[..., None], den, sh); nn = np.where(jeans[..., None], sample(jn, u), [128., 128., 255.]) / 127.5 - 1; nn[..., 2] = np.maximum(nn[..., 2], .4); xy = nn[..., :2] / nn[..., 2:] * np.where(jeans, 1.0, .9)[..., None]
    H = np.where(jeans, .00005 * warp[..., 0], sample(sb, u) * ~sock); gx, gy = height(H.astype(np.float32), sx, sy); rough = np.where(jeans, .88 - .08 * np.clip(L[..., 0] / 110, 0, 1), np.where(sh.mean(-1) > 150, .62, .82) + .05 * dirt[..., 0]); a = ao("bottom", mask, .45); a = np.where(jeans & (m_["pos"][..., 2] > .80), np.maximum(a, .6), a); a = np.where(jeans, a, .5 + .5 * a)
    finish("bottom", col * (.6 + .4 * a)[..., None], combine(xy, gx, gy), rough, np.zeros((S, S)), a, mask)
def edge(p, ztop=1.78, cy=-.056):         # same hairline as hair25.py
    ax = abs(p[..., 0]); y = p[..., 1] - cy; z = p[..., 2]; w = .0025 * noise(9, 41) + .0015 * noise(3, 42); fr = ztop - .051 - .10 * np.maximum(0, ax - .035); back = z - (ztop - .108 - .060 * st((y - .038) / .03))
    yf = -.029 + .17 * np.clip(ztop - .051 - z, 0, .08) + 1.5 * w; return np.where(y < yf, np.maximum(z - fr, np.minimum(-.9 * (yf - y), z - (ztop - .124))), np.where(y < -.004, z - (ztop - .124), np.where(y < .038, z - (ztop - .108 + .010 * np.cos((y - .017) / .021 * np.pi / 2)), back))) + w
def brows(c, P, head):
    """project the brow cards into the skin: soft hairs instead of hard alpha-tested ones"""
    from scipy.spatial import cKDTree
    global S; keep, S = S, 1024; b, m, _, _ = raster(dict(np.load(M + "brow.npz")), ["pos"]); S = keep
    al = cv2.resize(cv2.imread(DL + "makehuman_system_assets/x/eyebrows/eyebrow012/eyebrow012.png", -1)[..., 3].astype(np.float32) / 255, (1024, 1024), interpolation=cv2.INTER_CUBIC); q = b["pos"][m]; v = np.clip(al[m], 0, 1); t = cKDTree(q); lo, hi = q.min(0) - .004, q.max(0) + .004
    k = head & ((P > lo) & (P < hi)).all(-1); d, i = t.query(P[k], k=4, distance_upper_bound=.006); w = np.where(np.isfinite(d), 1 / (d + 2e-4) ** 2, 0); i = np.minimum(i, len(q) - 1); s = w.sum(1); A = np.where(s > 0, (v[i] * w).sum(1) / np.maximum(s, 1e-9), 0) * .92; print("brow texels", int((A > .1).sum())); c[k] = c[k] * (1 - A[:, None]) + np.array([46, 33, 25.]) * A[:, None]; return c
def skin():
    d = dict(np.load(M + "skin.npz")); m_, mask, part, mat = raster(d, ["pos", "nor", "lx"], True); N, t, b, sx, sy = frame(m_, mask); src = cv2.imread(DL + "makehuman_system_assets/x/skins/young_caucasian_male/young_lightskinned_male_diffuse.png")[..., ::-1].astype(np.float32); c = sample(src, m_["lx"]); P = m_["pos"]; head = (abs(P[..., 0]) < .2) & mask
    blur = lambda x, s: cv2.GaussianBlur(x, (0, 0), s); L = c.mean(-1); hf = L - blur(L, 6)
    c = c * np.array([.90, .865, .84]); mott = blur(np.random.default_rng(3).standard_normal((S, S, 3)).astype(np.float32), 16); mott /= mott.std(); c *= 1 + (mott * .3 + mott.mean(-1, keepdims=True)) * np.array([.010, .014, .014]); pores = noise(1.0, 51); c *= (1 + .018 * pores)[..., None]
    x, y, z = P[..., 0], P[..., 1], P[..., 2]; red = np.exp(-((abs(x) - .036) / .018) ** 2 - ((z - 1.625) / .018) ** 2) * (y < -.12) + .9 * np.exp(-(x / .013) ** 2 - ((z - 1.625) / .014) ** 2) * (y < -.15); c *= 1 + red[..., None] * np.array([.02, -.055, -.055])       # cheeks and nose
    # short hair under and just past the card edge, so the cut fades into skin
    e = edge(P); fade = st((e + .012) / .020) * head * (z > 1.58); gr = noise(1.3, 61); gr2 = cv2.GaussianBlur(np.random.default_rng(8).standard_normal((S, S)).astype(np.float32), (0, 0), sigmaX=.9, sigmaY=3); gr2 /= gr2.std(); k = np.clip(fade * (1.02 + (.05 + .25 * (1 - fade)) * gr + .08 * gr2), 0, .96) * (fade > .01); c = c * (1 - k[..., None]) + np.array([34, 25, 20.]) * k[..., None]
    c = brows(c, P, head); a = ao("skin", mask, .5); raw = ao("skin", mask, 0); mouth = (abs(x) < .045) & (z > 1.545) & (z < 1.600) & (y < -.08) & head; c *= np.where(mouth, .10 + .90 * st((raw - .12) / .38), 1)[..., None]          # no sunlit slit between the lips
    H = .000035 * pores * (1 - .5 * k) + .00004 * noise(2.4, 52) + .00002 * np.clip(hf, -12, 12) / 4; gx, gy = height(blur(H.astype(np.float32), .6), sx, sy); lip = mat == 2; c = np.where((lip & head)[..., None], c * np.array([.93, .97, .96]), c)
    tz = np.exp(-(x / .022) ** 2) * st((z - 1.60) / .03) * (y < -.10); rough = .56 + .03 * noise(5, 53) - .09 * tz + .2 * k; rough = np.where(lip, .46, rough); rough = np.where(mouth, rough + (.96 - rough) * (1 - st((raw - .15) / .50)), rough); nail = mat == 3; rough = np.where(nail, .34, rough); rough = np.where(head, rough, np.where(nail, .34, .60))
    finish("skin", c * (.72 + .28 * a)[..., None], combine(np.zeros((S, S, 2)), gx, gy, .5), rough, np.zeros((S, S)), a, mask, (S, 1024, 1024))
def small():
    """hair atlas: strands in u 0-.75, brows and lashes in the right quarter; eyes 512"""
    A = np.zeros((1024, 1024, 4), np.float32); A[..., :3] = [40, 29, 22]; h = cv2.imread(T + "hair_basecolor.png", -1).astype(np.float32)[..., [2, 1, 0, 3]]; A[:, :768] = cv2.resize(h, (768, 1024), interpolation=cv2.INTER_AREA)
    for i, (p, c, g) in enumerate((("eyebrows/eyebrow012/eyebrow012.png", (58, 42, 32), .82), ("eyelashes/eyelashes01/eyelashes01.png", (22, 16, 13), 1.15))):
        s = cv2.imread(DL + "makehuman_system_assets/x/" + p, -1).astype(np.float32); al = cv2.resize(s[..., 3], (256, 256), interpolation=cv2.INTER_AREA); y = 0 if i == 0 else 512; A[y:y + 256, 768:, 3] = np.clip(al * g, 0, 255); A[y:y + 256, 768:, :3] = c
    cv2.imwrite(T + "hair_atlas.png", A[..., [2, 1, 0, 3]].clip(0, 255).astype(np.uint8))
    e = cv2.imread(DL + "makehuman_system_assets/x/eyes/materials/brown_eye.png")[..., :3][..., ::-1].astype(np.float32); hsv = e.max(-1) - e.min(-1); e = cv2.resize(e, (512, 512), interpolation=cv2.INTER_AREA); yy, xx = np.mgrid[0:512, 0:512] / 512
    for cx, cy in ((.708, .297), (.292, .708)):
        r = np.hypot(xx - cx, yy - cy); ir = 1 - st((r - .108) / .012); g = e.mean(-1, keepdims=True); br = np.clip(e * .55 + g * np.array([.95, .66, .42]), 0, 255); e = e * (1 - ir[..., None]) + br * ir[..., None]; e *= (1 - .30 * st((r - .16) / .11) * (r < .30))[..., None] * np.where(r < .3, .90, 1)[..., None]
    save("eyes_basecolor", e, 512)
t0 = time.time(); [globals()[n]() for n in (sys.argv[1:] or ["top", "bottom", "skin", "small"])]; print(sys.argv[1:], round(time.time() - t0, 1), "s")
