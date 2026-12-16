"""Step 18A corrected ground. Heights come from the running app's own support functions (read-only query, see
support_query.mjs): every paving vertex = height of the support floor that owns its piece + 0.015 m, the exact value the
engine's conformGround would move it to. Paving is split at support-region boundaries (priority order identical to
infrastructure.coverage), so terrace / walkway height steps become vertical curb faces; staircase footprints are cut and
the existing stair visuals are kept; collision ramps are never rendered. Winding is +Y up; degenerate faces dropped.
  python ground18.py pieces   -> work/v18/support/points.json  (then: node support_query.mjs points.json heights.json)
  python ground18.py build    -> work/v18/ground/guney_ground_lod{0,1}.glb"""
import json
import sys

import numpy as np
import trimesh
from shapely.geometry import LineString, Polygon, box, Point
from shapely.ops import unary_union

from common_ng import NG, CAMPUS
from glb_writer import GLB
import ground_prod as G16

S = NG / "work/v18/support"; OUT = NG / "work/v18/ground"
# staircase footprints with no stair visual over them stay paved (stairfit18.py); the others are cut so the visual shows
PAVE = json.load(open(OUT / "stair_pave.json")) if (OUT / "stair_pave.json").exists() else {}
ZONE = G16.ZONE; LIFT = 0.015
CELLS = [(1.0, 1024), (2.5, 512)]


def nearest_poly(x, z, pts):
    """three nearestPolyline: nearest point over segments in xz, y interpolated."""
    P = np.asarray(pts, float); best = (1e18, 0.0)
    for a, b in zip(P[:-1], P[1:]):
        d = b[[0, 2]] - a[[0, 2]]; L2 = max(d @ d, 1e-18)
        t = np.clip(((x - a[0]) * d[0] + (z - a[2]) * d[1]) / L2, 0, 1)
        q = a + (b - a) * t; dist = np.hypot(x - q[0], z - q[2])
        if dist < best[0]:
            best = (dist, q[1])
    return best


def profile(c):
    pts = [list(p) for p in c["points"]]
    if c["kind"] == "staircase" and c.get("assetId"):
        L = np.cumsum([0] + [np.hypot(pts[i][0] - pts[i - 1][0], pts[i][2] - pts[i - 1][2]) for i in range(1, len(pts))])
        for i in range(len(pts)):
            pts[i][1] = c["points"][0][1] + (c["points"][-1][1] - c["points"][0][1]) * L[i] / max(L[-1], 1e-9)
    if c.get("landings"):
        raise NotImplementedError("landings")
    a, b, e, p = np.array(pts[0]), np.array(pts[1]), np.array(pts[-1]), np.array(pts[-2])
    d = (b - a)[[0, 2]]; d /= np.linalg.norm(d); pts[0][0] -= .25 * d[0]; pts[0][2] -= .25 * d[1]
    d = (e - p)[[0, 2]]; d /= np.linalg.norm(d); pts[-1][0] += .25 * d[0]; pts[-1][2] += .25 * d[1]
    return pts


def regions():
    """Support regions in coverage order: list of dict(id, kind, poly, height_kind, data)."""
    camp = json.loads((CAMPUS / "campus.json").read_text(encoding="utf-8"))
    meta = json.load(open(S / "meta.json"))["meta"]
    fl = {f["id"]: f for f in meta["floors"]}
    out = []
    for a in camp["areas"]:
        if a.get("enabled") is False or a["id"] not in fl or not fl[a["id"]]["collidable"]:
            continue
        p = Polygon(a["polygon"], a.get("holes") or []);  p = p if p.is_valid else p.buffer(0)
        out.append(dict(id=a["id"], kind="area", pri=fl[a["id"]]["priority"], poly=p, dil=p, levelY=a.get("levelY")))
    for c in meta["connections"]:
        if c.get("enabled") is False or c["id"] not in fl or not fl[c["id"]]["collidable"]:
            continue
        pts = profile(c); ls = LineString([(q[0], q[2]) for q in pts])
        out.append(dict(id=c["id"], kind=fl[c["id"]]["kind"], pri=fl[c["id"]]["priority"], poly=ls.buffer(c["width"] / 2, cap_style=2, join_style=1, resolution=8),
                        dil=ls.buffer(c["width"] / 2 + .35, cap_style=2, join_style=1, resolution=8), pts=pts))
    out.sort(key=lambda r: -r["pri"])                        # stable, like Array.sort in V8
    zone = box(*ZONE).buffer(5)
    out = [r for r in out if r["poly"].intersects(zone)]
    taken = None
    for i, r in enumerate(out):
        higher = unary_union([h["dil"] for h in out[:i] if h["pri"] > r["pri"]] or [Polygon()])
        same = unary_union([h["poly"] for h in out[:i] if h["pri"] == r["pri"]] or [Polygon()])
        r["own"] = r["poly"].difference(higher).difference(same).buffer(0)
    return out


def tread_cover():
    """xz footprint of the stair visuals' treads (up-facing triangles of every campus stair reaching the zone)"""
    camp = json.loads((CAMPUS / "campus.json").read_text(encoding="utf-8")); polys = []
    for a in camp["assets"]:
        if not a["id"].startswith("stairs-"):
            continue
        m = trimesh.load(CAMPUS / a["url"], force="mesh").copy(); m.apply_translation(a["position"])
        lo, hi = m.bounds
        if hi[0] < ZONE[0] or lo[0] > ZONE[2] or hi[2] < ZONE[1] or lo[2] > ZONE[3]:
            continue
        for t in m.triangles[m.face_normals[:, 1] > .9]:
            p = Polygon(t[:, [0, 2]])
            if p.is_valid and p.area > 1e-6:
                polys.append(p)
    return unary_union(polys).buffer(.02)


def pieces():
    groups, fps = mat_groups()
    TC = tread_cover()
    regs = regions()
    covered = unary_union([r["own"] for r in regs])
    res = {}
    for lod, (cell, _) in enumerate(CELLS):
        taken = None; items = []
        for m in sorted(groups, key=lambda k: ["court", "cobblestone", "concrete"].index(k) if k in ["court", "cobblestone", "concrete"] else 9):
            poly = unary_union([p for _, p in groups[m]]).intersection(box(*ZONE)).difference(fps.buffer(0.05))
            if taken is not None:
                poly = poly.difference(taken)
            taken = poly if taken is None else taken.union(poly)
            parts = [(r["id"], r["kind"], poly.intersection(r["own"])) for r in regs] + [("terrain", "terrain", poly.difference(covered))]
            for rid, kind, pc in parts:
                if kind == "staircase" and not PAVE.get(rid, {}).get("pave"):
                    pc = pc.difference(TC).buffer(0)          # cut only where a stair visual's treads actually lie
                if pc.is_empty or pc.area < 0.02:
                    continue
                V2, F = G16.grid_mesh(pc, cell)
                items.append({"material": m, "region": rid, "V2": V2.tolist(), "F": F.tolist()})
        # gaps beside stair visuals: a staircase footprint (and 0.3 m around it) not covered by paving or treads would
        # show the terrain through the cut, so it gets concrete paving at the support height
        for r in regs:
            if r["kind"] != "staircase" or PAVE.get(r["id"], {}).get("pave"):
                continue
            gap = r["own"].buffer(.3).intersection(box(*ZONE)).difference(TC).difference(taken).difference(fps.buffer(0.05)).buffer(0)
            for rr in regs + [{"id": "terrain", "own": box(*ZONE).difference(covered)}]:
                pc = gap.intersection(rr["own"]) if rr["id"] != "terrain" else gap.intersection(rr["own"])
                if pc.is_empty or pc.area < 0.02:
                    continue
                gap = gap.difference(pc); taken = taken.union(pc)
                V2, F = G16.grid_mesh(pc, cell)
                items.append({"material": "concrete", "region": rr["id"], "V2": V2.tolist(), "F": F.tolist()})
        # small enclosed holes (< 60 m2) left between paving, stair treads and walls are paved too, at the height of
        # whatever support owns them (mostly terrain at grade): otherwise the pale terrain texture shows as slots
        solid = taken.union(TC).union(fps.buffer(.05)).buffer(.01)
        holes = []
        for g in getattr(solid, "geoms", [solid]):
            holes += [Polygon(r) for r in g.interiors if Polygon(r).area < 60]
        if holes:
            gap = unary_union(holes).difference(solid).buffer(0)
            for rr in regs + [{"id": "terrain", "own": box(*ZONE).difference(covered)}]:
                pc = gap.intersection(rr["own"]).buffer(0)
                if pc.is_empty or pc.area < 0.02:
                    continue
                gap = gap.difference(pc); taken = taken.union(pc)
                V2, F = G16.grid_mesh(pc, cell)
                items.append({"material": "concrete", "region": rr["id"], "V2": V2.tolist(), "F": F.tolist()})
        res[f"lod{lod}"] = items
        print("lod", lod, len(items), "pieces", sum(len(i["V2"]) for i in items), "vertices")
    json.dump(res, open(S / "pieces.json", "w"))
    allv = np.vstack([np.array(i["V2"]) for L in res.values() for i in L])
    u = np.unique(np.round(allv, 4), axis=0)
    json.dump({"points": u.ravel().round(4).tolist()}, open(S / "points.json", "w"))
    print("query points", len(u))


def mat_groups():
    camp = json.loads((CAMPUS / "campus.json").read_text(encoding="utf-8"))
    zone = box(*ZONE)
    fps = unary_union([Polygon(b["footprint"]) for b in camp["buildings"] if Polygon(b["footprint"]).intersects(zone)])
    groups = {}
    for a in camp["areas"]:
        p = Polygon(a["polygon"], a.get("holes") or []); p = p if p.is_valid else p.buffer(0)
        if not p.intersects(zone):
            continue
        m = "court" if a["kind"] == "court" else (a.get("material") or "concrete")
        groups.setdefault(m, []).append((a["id"], p))
    for pth in camp["paths"]:
        if pth["type"] not in ("footway", "path", "service", "pedestrian"):
            continue
        ls = LineString([(q[0], q[2]) for q in pth["points"]])
        if ls.intersects(zone):
            groups.setdefault("concrete", []).append((pth["id"], ls.buffer(pth["width"] / 2, cap_style=2, join_style=2)))
    hw = unary_union([Polygon(b["footprint"]) for b in camp["buildings"] if b.get("registryId") in ("BSC-018", "BSC-021")])
    groups.setdefault("concrete", []).append(("estimated-hamlin-washburn-passage", hw.convex_hull.intersection(hw.buffer(8.0)).difference(hw)))
    return groups, fps





def build():
    from collections import defaultdict
    from atlas_refined import compare as Cm
    regs = {r["id"]: r for r in regions()}
    P = json.load(open(S / "pieces.json")); Q = json.load(open(S / "points.json"))["points"]; H = json.load(open(S / "heights.json"))
    key = lambda x, z: (int(round(x * 1e4)), int(round(z * 1e4)))
    q = np.array(Q).reshape(-1, 2); look = {key(*p): i for i, p in enumerate(q)}
    sup, cov, ter = H["heights"], H["coverage"], H["terrain"]
    OUT.mkdir(parents=True, exist_ok=True)
    camp = json.loads((CAMPUS / "campus.json").read_text(encoding="utf-8"))
    meta = {"schema": "bounverse.ground.v18", "supportConformed": "bounverse.runtime-support-reference.v1", "lift_m": LIFT, "lods": {}, "validation": {}}

    def hfun(rid, x, z, i):
        if rid == "terrain":
            return ter[i]
        r = regs[rid]
        if r["kind"] == "area":
            return (r["levelY"] if r["levelY"] is not None else ter[i]) + .035
        return nearest_poly(x, z, r["pts"])[1] + .025

    for lod, (cell, tsize) in enumerate(CELLS):
        Gb = GLB(); root = Gb.group("guney-ground", extras={"lod": lod, "supportConformed": meta["supportConformed"]})
        mats = {}
        def mat(m):
            if m not in mats:
                tid, size, tgt, note = G16.MATS.get(m, G16.MATS["concrete"])
                b_, n_, a_ = G16.tex_set(tid, tgt, tsize)
                mats[m] = (Gb.material(f"ground_{m}", base=Gb.texture(f"{tid}_base_{tsize}", *G16.enc(b_)), normal=Gb.texture(f"{tid}_normal_{tsize}", *G16.enc(n_, 94)),
                                       mr=Gb.texture(f"{tid}_arm_{tsize}", *G16.enc(a_)), occlusion=Gb.texture(f"{tid}_arm_{tsize}", *G16.enc(a_)),
                                       roughness=1.0, metallic=1.0, extras={"surface": m, "texture": tid, "note": note}), size)
            return mats[m]
        bymat = defaultdict(lambda: {"pos": [], "uv": [], "idx": [], "n": 0})
        edges = defaultdict(list); dev = []; ndeg = 0
        for pi, it in enumerate(P[f"lod{lod}"]):
            V2 = np.array(it["V2"]); F = np.array(it["F"]); rid = it["region"]
            idx = [look[key(*v)] for v in V2]
            y = np.array([hfun(rid, v[0], v[1], i) for v, i in zip(V2, idx)]) + LIFT
            for v, i, yy in zip(V2, idx, y):                    # validation against the engine's own answer
                if cov[i] == (None if rid == "terrain" else rid) and sup[i] is not None:
                    dev.append(abs(yy - LIFT - sup[i]))
            Pp = np.c_[V2[:, 0], y, V2[:, 1]]
            # upward winding: (b-a)x(c-a) . +Y > 0
            n = np.cross(Pp[F[:, 1]] - Pp[F[:, 0]], Pp[F[:, 2]] - Pp[F[:, 0]])
            F = np.where((n[:, 1] < 0)[:, None], F[:, [0, 2, 1]], F)
            area = np.linalg.norm(np.cross(Pp[F[:, 1]] - Pp[F[:, 0]], Pp[F[:, 2]] - Pp[F[:, 0]]), axis=1)
            ndeg += int((area < 1e-6).sum()); F = F[area >= 1e-6]
            m, size = mat(it["material"])
            b = bymat[it["material"]]; b["pos"].append(Pp); b["uv"].append(V2 / size); b["idx"].append(F + b["n"]); b["n"] += len(Pp)
            # boundary edges of this piece
            cnt = defaultdict(int)
            for f in F:
                for a, c in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
                    cnt[(min(a, c), max(a, c))] += 1
            for f in F:
                for a, c, o in ((f[0], f[1], f[2]), (f[1], f[2], f[0]), (f[2], f[0], f[1])):
                    if cnt[(min(a, c), max(a, c))] == 1:
                        ka, kc = key(*V2[a]), key(*V2[c])
                        edges[(min(ka, kc), max(ka, kc))].append((pi, Pp[a], Pp[c], V2[o], ter[idx[a]], ter[idx[c]]))
        # curb faces and skirts
        CP, CU, CI = [], [], []
        def quad(p0, p1, q1, q0, inside_xz):
            """vertical quad p0-p1 (top) to q0-q1 (bottom), facing away from inside_xz."""
            v = np.array([p0, p1, q1, q0], float)
            nrm = np.cross(v[1] - v[0], v[3] - v[0]); mid = v.mean(0)
            out = np.array([mid[0] - inside_xz[0], 0, mid[2] - inside_xz[1]])
            f = [[0, 1, 2], [0, 2, 3]] if nrm @ out > 0 else [[0, 2, 1], [0, 3, 2]]
            L = np.hypot(*(v[1] - v[0])[[0, 2]])
            k = sum(len(x) for x in CP); CP.append(v); CI.append(np.array(f) + k)
            CU.append(np.array([[0, -v[0, 1]], [L, -v[1, 1]], [L, -v[2, 1]], [0, -v[3, 1]]]) / 0.6)
        ncurb = nskirt = 0
        for e, lst in edges.items():
            if len(lst) >= 2:
                a, b = lst[0], lst[1]
                if a[0] == b[0]:
                    continue
                hi, lo = (a, b) if a[1][1] + a[2][1] > b[1][1] + b[2][1] else (b, a)
                # match orientation: lo's endpoints in hi's order
                la, lc = (lo[1], lo[2]) if np.allclose(lo[1][[0, 2]], hi[1][[0, 2]], atol=1e-3) else (lo[2], lo[1])
                if max(hi[1][1] - la[1], hi[2][1] - lc[1]) > 0.01:
                    quad(hi[1], hi[2], lc, la, hi[3]); ncurb += 1
            else:
                pi, pa, pc, o, ta, tc = lst[0]
                ba, bc = min(ta, pa[1]) - 0.12, min(tc, pc[1]) - 0.12
                quad(pa, pc, [pc[0], bc, pc[2]], [pa[0], ba, pa[2]], o); nskirt += 1
        for m, b in bymat.items():
            pos = np.vstack(b["pos"]); idx = np.vstack(b["idx"])
            nrm = trimesh.Trimesh(pos, idx, process=False).vertex_normals
            Gb.mesh(f"ground_{m}", [{"pos": pos, "nrm": nrm, "uv": np.vstack(b["uv"]), "idx": idx, "material": mats[m][0]}], parent=root)
        tid, size, tgt, note = G16.MATS["stairs"]
        b_, n_, a_ = G16.tex_set(tid, tuple(np.array(tgt) * 0.92), tsize)
        cmat = Gb.material("ground_curb", base=Gb.texture(f"curb_base_{tsize}", *G16.enc(b_)), normal=Gb.texture(f"curb_normal_{tsize}", *G16.enc(n_, 94)),
                           mr=Gb.texture(f"curb_arm_{tsize}", *G16.enc(a_)), occlusion=Gb.texture(f"curb_arm_{tsize}", *G16.enc(a_)),
                           roughness=1.0, metallic=1.0, extras={"surface": "curb", "note": "vertical curb / terrace edge faces generated where support heights step; skirts close paving edges into the terrain"})
        cp = np.vstack(CP); ci = np.vstack(CI); cu = np.vstack(CU)
        fn = np.cross(cp[ci[:, 1]] - cp[ci[:, 0]], cp[ci[:, 2]] - cp[ci[:, 0]]); fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12
        cn = np.zeros_like(cp); np.add.at(cn, ci[:, 0], fn); np.add.at(cn, ci[:, 1], fn); np.add.at(cn, ci[:, 2], fn)
        Gb.mesh("ground_curbs", [{"pos": cp, "nrm": cn / (np.linalg.norm(cn, axis=1, keepdims=True) + 1e-12), "uv": cu, "idx": ci, "material": cmat}], parent=root)
        # stair visuals unchanged (as 16A)
        b_, n_, a_ = G16.tex_set(tid, tuple(np.array(tgt) * 0.74), tsize)       # worn stone steps read darker than new curbs
        smat = Gb.material("ground_stairs_stone", base=Gb.texture(f"stairs_base_{tsize}", *G16.enc(b_)), normal=Gb.texture(f"curb_normal_{tsize}", *G16.enc(n_, 94)),
                           mr=Gb.texture(f"curb_arm_{tsize}", *G16.enc(a_)), occlusion=Gb.texture(f"curb_arm_{tsize}", *G16.enc(a_)), roughness=1.0, metallic=1.0,
                           extras={"surface": "stairs", "texture": tid, "note": note})
        stairs = []
        for a in camp["assets"]:
            if not a["id"].startswith("stairs-"):
                continue
            s = trimesh.load(CAMPUS / a["url"], force="mesh"); mesh = s.copy(); mesh.apply_translation(a["position"])
            lo, hi = mesh.bounds                       # any stair whose geometry reaches into the zone (not just its origin)
            if hi[0] < ZONE[0] or lo[0] > ZONE[2] or hi[2] < ZONE[1] or lo[2] > ZONE[3]:
                continue
            tri = mesh.triangles.reshape(-1, 3); fnn = np.repeat(mesh.face_normals, 3, 0); ax = np.argmax(np.abs(fnn), 1)
            uv = np.where(ax[:, None] == 0, tri[:, [2, 1]], np.where(ax[:, None] == 1, tri[:, [0, 2]], tri[:, [0, 1]])) / size
            Gb.mesh(a["id"], [{"pos": tri, "nrm": fnn, "uv": uv, "idx": np.arange(len(tri)).reshape(-1, 3), "material": smat}], parent=root, extras={"replaces_asset": a["id"]})
            stairs.append(a["id"])
        fn_ = OUT / f"guney_ground_lod{lod}.glb"
        sz = Gb.save(fn_, scene_extras={"assetId": "guney-ground", "lod": lod, "supportConformed": meta["supportConformed"]})
        dev = np.array(dev)
        meta["lods"][f"lod{lod}"] = {"file": fn_.name, "bytes": sz, "cell_m": cell, "texture_px": tsize, "curb_faces": ncurb, "skirt_faces": nskirt, "degenerate_dropped": ndeg}
        meta["validation"][f"lod{lod}"] = {"vertices_checked": int(len(dev)), "max_abs_dev_m": float(dev.max()), "p99_m": float(np.percentile(dev, 99)), "over_5mm": int((dev > .005).sum())}
        meta["stairs"] = stairs
        print(fn_.name, round(sz / 1e6, 1), "MB", meta["lods"][f"lod{lod}"], meta["validation"][f"lod{lod}"])
    json.dump(meta, open(OUT / "meta.json", "w"), indent=1)


if __name__ == "__main__":
    {"pieces": pieces, "build": build}[sys.argv[1]]()
