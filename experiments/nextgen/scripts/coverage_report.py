"""Observed vs inferred surface area per building side (for the missing-viewpoint list)."""
import json
import numpy as np
from PIL import Image
from common_ng import NG
Image.MAX_IMAGE_PIXELS = None
out = {}
for G in ("BSC-018", "BSC-021", "ground"):
    z = np.load(NG / f"work/proj/{G}/mesh.npz")
    P, F, UV = z["pos"].astype(float), z["faces"], z["uv"]
    cov = np.asarray(Image.open(NG / f"work/proj/{G}/coverage.png").convert("RGB"))[::-1]
    H, W = cov.shape[:2]
    c = UV[F].mean(1)
    px = cov[np.clip((c[:, 1] * H).astype(int), 0, H - 1), np.clip((c[:, 0] * W).astype(int), 0, W - 1)]
    obs = (px[:, 2] == 0) & ((px[:, 0] > 0) | (px[:, 1] > 0))
    t = P[F]; n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); a = np.linalg.norm(n, axis=1) / 2; n /= (2 * a[:, None] + 1e-12)
    ctr = t.mean(1)
    side = np.where(n[:, 1] > 0.6, "up (roof/ground)", np.where(n[:, 1] < -0.6, "down",
           np.where(np.abs(n[:, 0]) > np.abs(n[:, 2]), np.where(n[:, 0] > 0, "east-facing", "west-facing"),
                    np.where(n[:, 2] > 0, "south-facing", "north-facing"))))
    r = {}
    for s in np.unique(side):
        k = side == s
        hk = ctr[k, 1]
        r[s] = {"area_m2": round(float(a[k].sum())), "observed_share": round(float(a[k & obs].sum() / a[k].sum()), 3)}
        if s not in ("up (roof/ground)", "down"):
            lo = hk < np.percentile(ctr[:, 1], 30)
            r[s]["observed_share_lower_storeys"] = round(float(a[k][lo & obs[k]].sum() / max(a[k][lo].sum(), 1e-9)), 3)
    out[G] = {"observed_area_share": round(float(a[obs].sum() / a.sum()), 3), "by_side": r}
(NG / "eval/coverage_by_side.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
