"""Step 24A: near-band Istanbul buildings (the 1 km building chunks within 1.6 km of the campus centre).

Same buildings as 23A (records reproduced exactly: Overture / OSM footprints, observed / estimated / inferred heights,
families, colours), rebuilt with an architectural kit for the band seen from South Campus:
  * facade v24 material set (relief normal + AO/roughness maps, timber siding on yalis, lit-window night maps),
  * real balcony slabs on the facade's balcony bays (apartments): solid parapets (1960s-80s apartment_old) or metal
    railings (apartment_modern), placed exactly on the texture's balcony doors,
  * cumba (projecting upper-floor bay, 0.6 m) on the longest wall of traditional houses and yalis of two storeys or more,
  * hipped terracotta roofs at real tile scale with fascia boards and soffits (yali eaves 1.2 m), chimneys,
  * flat-roof parapets with coping, 23A roof clutter (water heaters, stair housings),
  * stone retaining plinths (true-colour stone scan) where a building steps down a slope.
All kit elements are INFERRED (typical Bosphorus architecture); footprints and heights keep the 23A evidence labels.
Chunks: 500 m tiles covering exactly the replaced 23A 1 km chunks (listed in buildings24.json) so the runtime can drop
those 23A chunks and draw these instead.  lod0 = full kit; lod1 = facade v24 walls and roofs only (no modules).
usage: python -m env24.buildings24"""
from __future__ import annotations

import json
import math

import cv2
import numpy as np
from shapely.geometry import Polygon

from env24.common24 import WORK, LIBSRC
from env24._b23rec import records
from env24 import glbw24
import bosphorus23.buildings23 as B
from bosphorus23.facades23 import FAM

OUT = WORK / "buildings"
NEAR_R = 1600.0; SUB = 500.0
C0 = np.array([150.0, 80.0])
LOD_D = [700.0, 2600.0]          # lod0 when the 500 m sub-chunk centre is within 700 m of the camera, lod1 beyond


def railing_tex():
    """metal balcony railing (alpha-tested): top rail, bottom rail, balusters every 0.12 m; 1 m wide x 1 m high"""
    W = H = 256; a = np.zeros((H, W, 4), np.uint8)
    col = (52, 54, 56)
    a[4:18, :] = (*col, 255); a[H - 24:H - 14, :] = (*col, 255)
    for x in range(0, W, 31): a[18:H - 14, x:x + 6] = (*col, 255)
    a[..., :3] = np.where(a[..., 3:] > 0, a[..., :3], 60)
    cv2.imwrite(str(OUT / "tex/railing_rgba.png"), cv2.cvtColor(a, cv2.COLOR_RGBA2BGRA))


def flat_tex():
    d = LIBSRC / "tex_concrete_floor_02"
    for k, src in (("albedo", "Diffuse.jpg"), ("normal", "nor_gl.jpg"), ("arm", "arm.jpg")):
        im = cv2.resize(cv2.imread(str(d / src)), (512, 512), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(OUT / f"tex/roof_flat_{k}.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 88])


class K:
    """kit builder on top of the 23A Mesh"""
    def __init__(self, M): self.M = M

    def quad(self, mat, P, UV, col):
        self.M.add(mat, P, [0, 2, 1, 0, 3, 2], UV, col)

    def boxw(self, mat, a, b, n, y0, y1, depth, col, uvs=1.0, faces="all"):
        """box standing on wall segment a->b (x/z), protruding `depth` along outward normal n (unit), y0..y1"""
        a2, b2 = a + n * depth, b + n * depth
        L = float(np.linalg.norm(b - a)); H = y1 - y0
        q = []
        q.append(([(a2[0], y0, a2[1]), (b2[0], y0, b2[1]), (b2[0], y1, b2[1]), (a2[0], y1, a2[1])], [(0, 0), (L / uvs, 0), (L / uvs, H / uvs), (0, H / uvs)]))   # front
        q.append(([(a[0], y0, a[1]), (a2[0], y0, a2[1]), (a2[0], y1, a2[1]), (a[0], y1, a[1])], [(0, 0), (depth / uvs, 0), (depth / uvs, H / uvs), (0, H / uvs)]))  # side a
        q.append(([(b2[0], y0, b2[1]), (b[0], y0, b[1]), (b[0], y1, b[1]), (b2[0], y1, b2[1])], [(0, 0), (depth / uvs, 0), (depth / uvs, H / uvs), (0, H / uvs)]))  # side b
        q.append(([(a[0], y1, a[1]), (a2[0], y1, a2[1]), (b2[0], y1, b2[1]), (b[0], y1, b[1])], [(0, 0), (0, depth / uvs), (L / uvs, depth / uvs), (L / uvs, 0)]))  # top
        q.append(([(a[0], y0, a[1]), (b[0], y0, b[1]), (b2[0], y0, b2[1]), (a2[0], y0, a2[1])], [(0, 0), (L / uvs, 0), (L / uvs, depth / uvs), (0, depth / uvs)]))  # bottom
        for P, UV in q:
            P = np.array(P); c = np.r_[(a[0] + b2[0]) / 2, (y0 + y1) / 2, (a[1] + b2[1]) / 2]
            nrm = np.cross(P[1] - P[0], P[2] - P[0])
            F = [0, 1, 2, 0, 2, 3] if np.dot(nrm, P.mean(0) - c) > 0 else [0, 2, 1, 0, 3, 2]
            self.M.add(mat, P, F, UV, col)


def segs(ring):
    c = ring.mean(0); out = []
    for a, b in zip(ring, np.roll(ring, -1, 0)):
        L = float(np.hypot(*(b - a)))
        n = np.array([b[1] - a[1], -(b[0] - a[0])]) / max(L, 1e-9)
        if np.dot(n, (a + b) / 2 - c) < 0: n = -n
        out.append((a, b, L, n))
    return out


def walls_u(ring):
    """running u start (metres) of each segment, matching 23A wall_band (which may swap a/b for outward winding)"""
    s = 0.0; out = []
    c = ring.mean(0)
    for a, b in zip(ring, np.roll(ring, -1, 0)):
        L = float(np.hypot(*(b - a)))
        if L < 0.3: out.append(None); continue
        n = np.array([b[1] - a[1], -(b[0] - a[0])])
        if np.dot(n, (a + b) / 2 - c) < 0: a, b = b, a
        out.append((a.copy(), b.copy(), s, L)); s += L
    return out


def soffit_fascia(M, rc, ax, sx, sz, y, eave, pitch, col_wall):
    ax = ax / np.linalg.norm(ax); ay = np.array([-ax[1], ax[0]])
    if sx < sz: sx, sz, ax, ay = sz, sx, ay, -ax
    hx, hz = sx / 2 + eave, sz / 2 + eave; ix, iz = sx / 2, sz / 2
    P = lambda u, v, yy: (rc[0] + ax[0] * u + ay[0] * v, yy, rc[1] + ax[1] * u + ay[1] * v)
    ye = y - eave * pitch
    outer = [(-hx, -hz), (hx, -hz), (hx, hz), (-hx, hz)]; inner = [(-ix, -iz), (ix, -iz), (ix, iz), (-ix, iz)]
    for k in range(4):
        o0, o1, i0, i1 = outer[k], outer[(k + 1) % 4], inner[k], inner[(k + 1) % 4]
        V = np.array([P(*o0, ye), P(*o1, ye), P(*i1, ye), P(*i0, ye)])
        M.add("soffit", V, [0, 1, 2, 0, 2, 3], V[:, [0, 2]] / 2.0, col_wall * 0.9)                   # faces down
        F = np.array([P(*o0, ye - 0.18), P(*o1, ye - 0.18), P(*o1, ye + 0.02), P(*o0, ye + 0.02)])
        M.add("soffit", F, [0, 2, 1, 0, 3, 2], F[:, [0, 2]] / 2.0, np.array([0.9, 0.9, 0.88]))       # fascia board (outward)


def build24(M, b, lod, fac):
    fam = b["fam"]
    if fam == "shed":
        B.build(M, b, 0 if lod == 0 else 1); return
    h = b["h"]; base = b["gmin"] - 1.0; top = b["gmax"] + h; wall = b["wall"]
    F = FAM[fam]; tw, th = 4 * F["bay"], 4 * F["st"]
    ring = b["ring"]
    rng = np.random.default_rng(b["seed"])
    kit = K(M)
    if b["gmax"] - base > 2.5:                                          # stone retaining plinth (true-colour scan, world-scaled UV)
        B.wall_band(M, "stone", ring, base, b["gmax"] - 0.4, 3.0, 3.0, top, np.array([1.0, 1.0, 1.0]), b["u0"])
        base = b["gmax"] - 0.4
    gtop = min(top, base + 3.4)
    if h > 5.0:
        B.wall_band(M, f"{fam}_ground", ring, base, gtop, tw, 3.4, gtop, wall, b["u0"])
        B.wall_band(M, f"{fam}_upper", ring, gtop, top, tw, th, top, wall, b["u0"])
    else:
        B.wall_band(M, f"{fam}_upper", ring, base, top, tw, th, top, wall, b["u0"])
    eave = 1.2 if fam == "yali" else 0.6
    if b["pitched"]:
        B.hip_roof(M, "roof_tile", b["rc"], b["ax"], b["sx"], b["sz"], top, np.array([1.0, 1.0, 1.0]) * (b["roof"] / np.array([0.66, 0.33, 0.24])).clip(0.75, 1.15).mean(), eave=eave, uv_tile=2.5)
        if lod == 0:
            soffit_fascia(M, b["rc"], b["ax"], b["sx"], b["sz"], top, eave, 0.30, wall)
            if fam in ("traditional", "yali") and rng.random() < 0.8:          # chimney(s)
                for _ in range(int(rng.integers(1, 3))):
                    p = b["rc"] + b["ax"] / np.linalg.norm(b["ax"]) * rng.uniform(-0.3, 0.3) * max(b["sx"], b["sz"])
                    B.box(M, "plain", p, 0.3, 0.3, top, top + 0.3 * min(b["sx"], b["sz"]) * 0.95 + 0.9, -math.atan2(b["ax"][1], b["ax"][0]), np.array([0.72, 0.62, 0.55]))
    else:
        poly = b["poly"]
        B.flat_cap(M, "roof_flat", poly, top, np.array([1.0, 1.0, 1.0]) * (0.85 + 0.25 * ((b["seed"] % 7) / 7)), uv_tile=6.0)
        if lod == 0 and fam in ("apartment_old", "apartment_modern", "civic"):   # parapet with coping
            inner = poly.buffer(-0.2, join_style=2)
            if not inner.is_empty and inner.geom_type == "Polygon":
                ir = np.array(inner.exterior.coords)[:-1]
                B.wall_band(M, "plain", ir, top, top + 0.9, 1, 1, top, wall * 0.92, 0)
                B.wall_band(M, "plain", ring, top, top + 0.95, 1, 1, top, wall * 0.97, 0)
            if b["poly"].area > 60:                                        # 23A clutter (solar heaters, stair housing)
                yaw = -math.atan2(b["ax"][1], b["ax"][0])
                for _ in range(int(rng.integers(1, 4))):
                    p = b["poly"].representative_point(); off = rng.uniform(-0.3, 0.3, 2) * np.array([b["sx"], b["sz"]])
                    c = (p.x + off[0], p.y + off[1])
                    if not b["poly"].buffer(-1.5).contains(Polygon([(c[0] - 1, c[1] - 1), (c[0] + 1, c[1] - 1), (c[0] + 1, c[1] + 1), (c[0] - 1, c[1] + 1)])): continue
                    B.box(M, "clutter", c, 1.0, 0.9, top, top + 0.9, yaw, np.array([0.10, 0.14, 0.24]))
                    B.box(M, "clutter", c, 0.9, 0.3, top + 0.9, top + 1.5, yaw, np.array([0.88, 0.88, 0.86]))
                if rng.random() < 0.7:
                    p = b["poly"].representative_point()
                    B.box(M, "plain", (p.x, p.y), 1.6, 1.6, top, top + 2.4, yaw, wall * 0.95)
    if lod != 0 or h <= 5.0:
        return
    # ---- facade modules (lod0) ----
    nst = int((top - gtop) / F["st"] + 0.01)
    W = walls_u(ring)
    if fam in ("apartment_old", "apartment_modern"):
        bays = fac["families"][fam]["balcony_bays"]
        depth = 1.1 if fam == "apartment_modern" else 0.9
        bw = F["bay"] * (0.95 if F["balcony"] == "all" else 0.8)
        for w in W:
            if w is None: continue
            a, bb, s0, L = w
            if L < F["bay"] * 1.1: continue
            d = (bb - a) / L; n = np.array([d[1], -d[0]])
            if np.dot(n, (a + bb) / 2 - ring.mean(0)) < 0: n = -n
            for (bay, st) in bays:
                # floors of this tile storey in world y: y = top - k*th - (st+1)*st_h + 0.18
                for kk in range(0, 8):
                    yf = top - kk * th - (st + 1) * F["st"] + 0.18
                    if yf < gtop + 0.4 or yf > top - 1.5: continue
                    # bay centres along the run: run = j*tw + (bay+0.5)*bay_m - u0
                    j0 = math.floor((s0 + b["u0"]) / tw) - 1
                    for j in range(j0, j0 + int(L / tw) + 3):
                        r = j * tw + (bay + 0.5) * F["bay"] - b["u0"]
                        if r - bw / 2 < s0 + 0.3 or r + bw / 2 > s0 + L - 0.3: continue
                        p0 = a + d * (r - s0 - bw / 2); p1 = a + d * (r - s0 + bw / 2)
                        kit.boxw("slab", p0, p1, n, yf - 0.18, yf, depth, np.array([0.86, 0.86, 0.84]), 1.0)
                        if fam == "apartment_old":                       # solid parapet (painted like the wall)
                            q0, q1 = p0 + n * (depth - 0.1), p1 + n * (depth - 0.1)
                            kit.boxw("plain", q0, q1, n, yf, yf + 1.0, 0.1, wall * 0.97)
                            for e, sgn in ((p0, 1), (p1, -1)):
                                kit.boxw("plain", e, e + d * 0.1 * sgn, n, yf, yf + 1.0, depth - 0.1, wall * 0.97)
                        else:                                            # metal railing (alpha card, both faces)
                            q0, q1 = p0 + n * depth, p1 + n * depth
                            V = np.array([(q0[0], yf, q0[1]), (q1[0], yf, q1[1]), (q1[0], yf + 1.05, q1[1]), (q0[0], yf + 1.05, q0[1])])
                            UV = [(0, 1), (bw, 1), (bw, 0), (0, 0)]
                            M.add("railing", V, [0, 1, 2, 0, 2, 3], UV, np.ones(3)); M.add("railing", V, [0, 2, 1, 0, 3, 2], UV, np.ones(3))
                            for e in (p0, p1):
                                V = np.array([(e[0], yf, e[1]), (e[0] + n[0] * depth, yf, e[1] + n[1] * depth), (e[0] + n[0] * depth, yf + 1.05, e[1] + n[1] * depth), (e[0], yf + 1.05, e[1])])
                                UV = [(0, 1), (depth, 1), (depth, 0), (0, 0)]
                                M.add("railing", V, [0, 1, 2, 0, 2, 3], UV, np.ones(3)); M.add("railing", V, [0, 2, 1, 0, 3, 2], UV, np.ones(3))
    if fam in ("traditional", "yali") and nst >= 1 and top - gtop >= 2.8:
        cand = [w for w in W if w is not None and w[3] >= 2 * F["bay"] + 1.0]
        if cand and rng.random() < (0.75 if fam == "traditional" else 0.5):
            a, bb, s0, L = max(cand, key=lambda w: w[3])
            d = (bb - a) / L; n = np.array([d[1], -d[0]])
            if np.dot(n, (a + bb) / 2 - ring.mean(0)) < 0: n = -n
            wdt = min(L - 1.0, 2 * F["bay"]); r0 = (L - wdt) / 2
            p0, p1 = a + d * r0, a + d * (r0 + wdt)
            y0 = gtop + 0.3; y1 = top - 0.25; dep = 0.6
            # front + sides textured with the family's upper facade (same u / v mapping as the wall behind)
            for P, u in (((p0 + n * dep, p1 + n * dep), (s0 + r0, s0 + r0 + wdt)),):
                q0, q1 = P
                V = np.array([(q0[0], y0, q0[1]), (q1[0], y0, q1[1]), (q1[0], y1, q1[1]), (q0[0], y1, q0[1])])
                UV = [((u[0] + b["u0"]) / tw, (top - y0) / th), ((u[1] + b["u0"]) / tw, (top - y0) / th), ((u[1] + b["u0"]) / tw, (top - y1) / th), ((u[0] + b["u0"]) / tw, (top - y1) / th)]
                M.add(f"{fam}_upper", V, [0, 2, 1, 0, 3, 2] if np.dot(np.cross(V[1] - V[0], V[2] - V[0]), np.r_[n[0], 0, n[1]]) < 0 else [0, 1, 2, 0, 2, 3], UV, wall)
            for e in (p0, p1):
                V = np.array([(e[0], y0, e[1]), (e[0] + n[0] * dep, y0, e[1] + n[1] * dep), (e[0] + n[0] * dep, y1, e[1] + n[1] * dep), (e[0], y1, e[1])])
                UV = [(0.02, (top - y0) / th), (0.02 + dep / tw, (top - y0) / th), (0.02 + dep / tw, (top - y1) / th), (0.02, (top - y1) / th)]
                M.add(f"{fam}_upper", V, [0, 1, 2, 0, 2, 3], UV, wall); M.add(f"{fam}_upper", V, [0, 2, 1, 0, 3, 2], UV, wall)
            # corbelled underside (slanted) and cap under the eave
            q0, q1 = p0 + n * dep, p1 + n * dep
            V = np.array([(p0[0], y0 - 0.5, p0[1]), (p1[0], y0 - 0.5, p1[1]), (q1[0], y0, q1[1]), (q0[0], y0, q0[1])])
            M.add("plain", V, [0, 1, 2, 0, 2, 3], None, wall * 0.85); M.add("plain", V, [0, 2, 1, 0, 3, 2], None, wall * 0.85)
            V = np.array([(p0[0], y1, p0[1]), (p1[0], y1, p1[1]), (q1[0], y1, q1[1]), (q0[0], y1, q0[1])])
            M.add("plain", V, [0, 1, 2, 0, 2, 3], None, wall * 0.9); M.add("plain", V, [0, 2, 1, 0, 3, 2], None, wall * 0.9)


def materials(fac):
    mats, mi = [], {}
    def mat(name, **kw):
        mi[name] = len(mats); mats.append(dict(name=name, **kw))
    for f in FAM:
        for band in ("upper", "ground"):
            e = fac["families"][f][band]
            mat(f"{f}_{band}", color=[1, 1, 1, 1], rough=1.0, metal=1.0, tex=f"../tex/{e['albedo']}", ntex=f"../tex/{e['normal']}", otex=f"../tex/{e['arm']}",
                etex=f"../tex/{e['night']}", emissive=[0, 0, 0], extras={"night_emissive": [1, 1, 1], "night_emissive_strength": 1.0, "family": f, "kit": "facade24"})
    s = fac["surfaces"]
    mat("roof_tile", color=[1, 1, 1, 1], rough=1.0, metal=1.0, tex=f"../tex/{s['roof_tile']['albedo']}", ntex=f"../tex/{s['roof_tile']['normal']}", otex=f"../tex/{s['roof_tile']['arm']}")
    mat("stone", color=[1, 1, 1, 1], rough=1.0, metal=1.0, tex=f"../tex/{s['stone']['albedo']}", ntex=f"../tex/{s['stone']['normal']}", otex=f"../tex/{s['stone']['arm']}")
    mat("roof_flat", color=[1, 1, 1, 1], rough=1.0, metal=1.0, tex="../tex/roof_flat_albedo.jpg", ntex="../tex/roof_flat_normal.jpg", otex="../tex/roof_flat_arm.jpg")
    mat("railing", color=[1, 1, 1, 1], rough=0.5, metal=0.6, tex="../tex/railing_rgba.png", alpha="MASK", alphaCutoff=0.5)
    mat("slab", color=[1, 1, 1, 1], rough=0.85)
    mat("soffit", color=[1, 1, 1, 1], rough=0.85)
    mat("plain", color=[1, 1, 1, 1], rough=0.85)
    mat("clutter", color=[1, 1, 1, 1], rough=0.6, metal=0.1)
    return mats, mi


def main():
    (OUT / "chunks").mkdir(parents=True, exist_ok=True); (OUT / "tex").mkdir(parents=True, exist_ok=True)
    railing_tex(); flat_tex()
    fac = json.load(open(OUT / "tex/facades24.json"))
    recs = records()
    CH = B.CH
    # 23A chunks replaced: 1 km chunks whose square intersects the 1.6 km circle
    rep = set()
    for b in recs:
        k = (int(math.floor(b["c"][0] / CH)), int(math.floor(b["c"][1] / CH)))
        cx, cz = np.clip(C0, [k[0] * CH, k[1] * CH], [(k[0] + 1) * CH, (k[1] + 1) * CH])
        if math.hypot(cx - C0[0], cz - C0[1]) < NEAR_R: rep.add(k)
    near = [b for b in recs if (int(math.floor(b["c"][0] / CH)), int(math.floor(b["c"][1] / CH))) in rep]
    print("replaced 23A chunks", len(rep), "buildings", len(near))
    mats, mi = materials(fac)
    groups = {}
    for b in near:
        groups.setdefault((int(math.floor(b["c"][0] / SUB)), int(math.floor(b["c"][1] / SUB))), []).append(b)
    chunks = []; tot = {"lod0": [0, 0], "lod1": [0, 0]}; fam_n = {}
    for (cx, cz), bs in sorted(groups.items()):
        cc = np.array([(cx + 0.5) * SUB, (cz + 0.5) * SUB])
        entry = {"id": f"n_{cx}_{cz}", "bounds_xz": [cx * SUB, cz * SUB, (cx + 1) * SUB, (cz + 1) * SUB], "buildings": len(bs),
                 "distance_from_campus_centre_m": round(float(np.linalg.norm(cc - C0))), "lods": {}}
        for b in bs: fam_n[b["fam"]] = fam_n.get(b["fam"], 0) + 1
        for lod in (0, 1):
            M = B.Mesh()
            for b in bs: build24(M, b, lod, fac)
            name = f"n_{cx}_{cz}_lod{lod}.glb"
            n = glbw24.write(OUT / "chunks" / name, [(f"n_{cx}_{cz}_lod{lod}", M.prims(mi), {"lod": lod})], mats)
            entry["lods"][f"lod{lod}"] = {"file": f"chunks/{name}", "bytes": n, "triangles": M.tris()}
            tot[f"lod{lod}"][0] += n; tot[f"lod{lod}"][1] += M.tris()
        chunks.append(entry)
        print(entry["id"], len(bs), entry["lods"]["lod0"]["triangles"], entry["lods"]["lod1"]["triangles"], flush=True)
    ev = {"observed": 0, "estimated": 0, "inferred": 0}
    for b in near: ev[b["ev"]] += 1
    info = {"schema": "bounverse.near-buildings.v24", "step": "24A",
            "frame": "campus-local metres, absolute positions; 500 m chunks",
            "replaces_23a_chunks": sorted(f"b_{a}_{c}" for a, c in rep),
            "lod_rule": "per 500 m chunk: lod0 when the horizontal distance from the camera to the chunk centre < lod_distance_m[0], else lod1",
            "lod_distance_m": LOD_D, "buildings": len(near), "families": fam_n, "height_evidence": ev, "chunks": chunks,
            "totals": {k: {"MB_master": round(v[0] / 1e6, 2), "triangles": v[1]} for k, v in tot.items()},
            "evidence": {"footprints": "Overture Maps / OSM (ODbL), observed", "heights": "OSM tags observed / Copernicus DSM-DTM estimated / typology inferred (per-building counts above)",
                         "family": "inferred from height, area and distance to the water (yalis observed where OSM names them)",
                         "kit": "balconies, cumbas, eaves, chimneys, parapets, plinths, facade layouts: INFERRED from typical Bosphorus architecture, not surveyed per building"},
            "materials": "../tex/ (facades24.json); COLOR_0 (linear) multiplies the near-white facade albedo"}
    json.dump(info, open(OUT / "buildings24.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(info["totals"])


if __name__ == "__main__":
    main()
