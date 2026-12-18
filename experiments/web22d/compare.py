import sys, json, numpy as np, cv2
def ssim(x, y):
    x = x.astype(np.float64); y = y.astype(np.float64); C1, C2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    g = lambda z: cv2.GaussianBlur(z, (11, 11), 1.5)
    mx, my = g(x), g(y); sx, sy, sxy = g(x * x) - mx * mx, g(y * y) - my * my, g(x * y) - mx * my
    return float((((2 * mx * my + C1) * (2 * sxy + C2)) / ((mx * mx + my * my + C1) * (sx + sy + C2))).mean())
a, b = sys.argv[1], sys.argv[2]; cams = [c['name'] for c in json.load(open('cams22d.json'))]; res = {}
for c in cams:
    A = cv2.imread(f'out/{a}/{c}.png').astype(np.float32); B = cv2.imread(f'out/{b}/{c}.png').astype(np.float32)
    mse = ((A - B) ** 2).mean(); res[c] = {'psnr': round(float(10 * np.log10(255 ** 2 / max(mse, 1e-9))), 2),
        'ssim': round(float(ssim(cv2.cvtColor(A.astype(np.uint8), cv2.COLOR_BGR2GRAY), cv2.cvtColor(B.astype(np.uint8), cv2.COLOR_BGR2GRAY))), 4),
        'p99_abs': float(np.percentile(np.abs(A - B).max(2), 99))}
print(json.dumps(res, indent=0)); json.dump(res, open(f'out/{b}/vs_{a}.json', 'w'), indent=1)
