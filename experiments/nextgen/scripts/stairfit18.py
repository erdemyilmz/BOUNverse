"""Which staircase footprints may be left unpaved? The paving is cut over a staircase's collision footprint so the
existing stair visual shows; that only works where the visual actually covers the footprint at the support height.
For each staircase region: grid points in its owned footprint, runtime support height (support_query.mjs), visual
height = nearest stair-tread vertex (xz). Footprints where the visual is missing, off by > 0.2 m (median) or > 0.45 m (p95)
stay paved; a visual that disagrees that much with the walkable surface is also hidden (hide_visual), it would poke
through the paving or leave a trench, following the runtime support as all other paving does (no stair geometry is made from the
collision ramp). Writes work/v18/ground/stair_pave.json.  stage 1: python stairfit18.py points; then node
support_query.mjs; stage 2: python stairfit18.py decide"""
import json, subprocess, sys
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import Point
from common_ng import NG
import ground18 as G18
import windpack18 as W
D = NG / "work/v18/ground"


def treads():
    j, b = W.read(D / "guney_ground_lod0.glb"); out = {}
    for n in j["nodes"]:
        if n.get("name", "").startswith("stairs-"):
            p = j["meshes"][n["mesh"]]["primitives"][0]; pos = W.acc(j, b, p["attributes"]["POSITION"]).astype(float); nr = W.acc(j, b, p["attributes"]["NORMAL"]).astype(float)
            idx = W.acc(j, b, p["indices"]).reshape(-1, 3); up = nr[idx[:, 0], 1] > .9
            out[n["name"]] = pos[idx[up]]                     # (T, 3, 3) tread triangles
    return out


def points():
    regs = [r for r in G18.regions() if r["kind"] == "staircase"]
    P, ids = [], []
    for r in regs:
        own = r["own"]
        if own.is_empty:
            continue
        x0, z0, x1, z1 = own.bounds
        for x in np.arange(x0, x1, .4):
            for z in np.arange(z0, z1, .4):
                if own.contains(Point(x, z)):
                    P += [float(x), float(z)]; ids.append(r["id"])
    json.dump({"points": P}, open(D / "stairfit_q.json", "w")); json.dump(ids, open(D / "stairfit_ids.json", "w"))
    print(len(ids), "points in", len(set(ids)), "staircases")


def decide():
    q = json.load(open(D / "stairfit_q_out.json")); ids = json.load(open(D / "stairfit_ids.json"))
    P = np.array(json.load(open(D / "stairfit_q.json"))["points"]).reshape(-1, 2); H = np.array(q["heights"], float)
    T = np.vstack(list(treads().values()))            # (n, 3, 3) tread triangles
    a, b, c = T[:, 0][:, [0, 2]], T[:, 1][:, [0, 2]], T[:, 2][:, [0, 2]]
    v0, v1 = b - a, c - a; den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]; ok = np.abs(den) > 1e-9
    vis = np.full(len(P), np.nan)
    for i, p in enumerate(P):                         # height of the tread actually under the point (highest if several)
        w = p - a; l1 = (w[:, 0] * v1[:, 1] - v1[:, 0] * w[:, 1]) / np.where(ok, den, 1); l2 = (v0[:, 0] * w[:, 1] - w[:, 0] * v0[:, 1]) / np.where(ok, den, 1)
        inside = ok & (l1 >= -.01) & (l2 >= -.01) & (l1 + l2 <= 1.01)
        if inside.any():
            y = T[inside, 0, 1] * (1 - l1[inside] - l2[inside]) + T[inside, 1, 1] * l1[inside] + T[inside, 2, 1] * l2[inside]
            vis[i] = y.max()
    dist = np.where(np.isnan(vis), 9.0, 0.0); vis = np.nan_to_num(vis)
    res = {}
    for sid in sorted(set(ids)):
        m = np.array(ids) == sid
        miss = float((dist[m] > .6).mean()); off = float(np.median(np.abs(vis[m] - H[m])[dist[m] <= .6])) if (dist[m] <= .6).any() else 9.0
        cov = m & (dist <= .6)
        p95 = float(np.percentile(np.abs(vis[cov] - H[cov]), 95)) if cov.any() else 9.0
        res[sid] = {"points": int(m.sum()), "uncovered_share": round(miss, 2), "median_abs_offset_m": round(off, 3), "p95_abs_offset_m": round(p95, 3),
                    "pave": bool(miss > .25 or off > .2 or p95 > .45),
                    "hide_visual": bool(cov.any() and p95 > .45)}
        print(sid, res[sid])
    json.dump(res, open(D / "stair_pave.json", "w"), indent=1)


if __name__ == "__main__":
    {"points": points, "decide": decide}[sys.argv[1]]()
