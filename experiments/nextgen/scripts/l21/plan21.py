"""Plan of an area: support heights, floors, footprints, existing vegetation placements, cameras."""
import json, sys
import numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from common21 import *

def main(x0, z0, x1, z1, out, extra=None):
    s, (gx, gz), H = support()
    fig, ax = plt.subplots(figsize=(14, 14 * (z1 - z0) / (x1 - x0)))
    X = np.arange(H.shape[1]) + gx; Z = np.arange(H.shape[0]) + gz
    cs = ax.contour(X, Z, H, levels=np.arange(-25, 5, .5), linewidths=.4, cmap="terrain"); ax.clabel(cs, fontsize=6, fmt="%.1f")
    for f in s["floors"]:
        V = np.array(f["vertices"]).reshape(-1, 3); I = np.array(f["indices"]).reshape(-1, 3)
        c = "red" if f["kind"] == "staircase" else "0.6"
        if V[:, 0].max() < x0 or V[:, 0].min() > x1 or V[:, 2].max() < z0 or V[:, 2].min() > z1: continue
        ax.triplot(V[:, 0], V[:, 2], I, color=c, lw=.2 if c != "red" else .4)
        if f["kind"] == "staircase": ax.text(V[:, 0].mean(), V[:, 2].mean(), f["id"][-9:], fontsize=6, color="red")
    c = campus()
    for b in c["buildings"]:
        P = np.array(b["footprint"]); 
        if P[:, 0].max() < x0 or P[:, 0].min() > x1 or P[:, 1].max() < z0 or P[:, 1].min() > z1: continue
        ax.fill(P[:, 0], P[:, 1], fc="0.85", ec="k", lw=.6); ax.text(P[:, 0].mean(), P[:, 1].mean(), (b.get("name") or b["id"])[:22], fontsize=7, ha="center")
    for v in c["vegetation"]:
        x, _, z = v["position"]
        if x0 < x < x1 and z0 < z < z1: ax.plot(x, z, "o", ms=5, mfc="none", mec="g"); ax.text(x, z, v["type"][:10], fontsize=5, color="g")
    it = json.load(open(ROOT / "frontend/public/environment/production/placements.json", encoding="utf-8"))["items"]
    for v in it:
        x, z = v["xz"]
        if x0 < x < x1 and z0 < z < z1: ax.plot(x, z, "s", ms=4, mfc="none", mec="purple"); ax.text(x, z, v["kind"][:10], fontsize=5, color="purple")
    for i, (x, z, h) in enumerate([[63,44,7],[64,55,8.5],[71,49,5],[66,34,8],[61,63,7.5]]):
        ax.plot(x, z, "^", ms=6, mfc="none", mec="orange")
    for e in extra or []:
        ax.plot(e[0], e[1], e[2] if len(e) > 2 else "k+", ms=8); 
        if len(e) > 3: ax.text(e[0], e[1], e[3], fontsize=7)
    ax.set_xlim(x0, x1); ax.set_ylim(z1, z0); ax.set_aspect("equal"); ax.grid(lw=.2)
    fig.savefig(out, dpi=110, bbox_inches="tight")

if __name__ == "__main__":
    a = sys.argv[1:]; main(*map(float, a[:4]), a[4])
