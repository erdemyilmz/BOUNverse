"""Hair card atlas: 6 strand columns, v 0 = root, 1 = tip. Colour + alpha, authored from scratch."""
import numpy as np, cv2, os
W = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../experiments/nextgen/work/char25/tex"); S = 2048; C = 6; r = np.random.default_rng(25)
base = np.array([50, 35, 26.]); rgb = np.ones((S, S, 3), np.float32) * base * .8; A = np.zeros((S, S), np.float32); cw = S / C
for c in range(C):
    n = [95, 80, 66, 54, 40, 22][c]; clump = r.uniform(.15, .85, 5)
    for k in range(n):
        x0 = r.uniform(.07, .93); cl = clump[np.argmin(abs(clump - x0))]; L = 1 - .55 * r.random() ** 1.3; t = np.linspace(0, 1, 40); pull = (.55 if c else .25) * t ** 1.6
        x = x0 + (cl - x0) * pull + .018 * np.sin(t * r.uniform(2, 6) + r.uniform(0, 6)) * t; x = np.clip(x, .03, .97); t0 = r.uniform(0, .16); y = (1 - (t0 + t * (L - t0))) * (S - 1); w = r.uniform(3.2, 7.0) * (.8 if c > 3 else 1)
        col = base * r.uniform(.62, 1.45) * np.array([1, r.uniform(.96, 1.03), r.uniform(.92, 1.05)])
        P = np.stack([(c + x) * cw, y], 1)
        for i in range(39):
            q = max(1, int(round(w * (1 - .8 * t[i] ** 2) * min(1, .45 + t[i] * 5)))); a, b = [tuple(np.round(v * 16).astype(int).tolist()) for v in (P[i], P[i + 1])]; g = .72 + .42 * t[i]
            cv2.line(rgb, a, b, (col * g).tolist(), q, cv2.LINE_AA, 4); cv2.line(A, a, b, 1., q, cv2.LINE_AA, 4)
rgb = cv2.resize(rgb, (1024, 1024), interpolation=cv2.INTER_AREA); A = cv2.resize(A, (1024, 1024), interpolation=cv2.INTER_AREA)
cv2.imwrite(os.path.join(W, "hair_basecolor.png"), np.dstack([rgb[..., ::-1], np.clip(A, 0, 1) * 255]).clip(0, 255).astype(np.uint8)); print("alpha cover", [(A[:, int(c * 1024 / 6):int((c + 1) * 1024 / 6)] > .4).mean().round(2) for c in range(6)])
