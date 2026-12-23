"""Stage 3: modelled garment details on the draped hoodie: hood, kangaroo pocket, draw cords, and the backpack with its straps.
hoodie.blend -> kit.blend. New objects carry vertex groups for the shared skeleton."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bl25 import *
import bmesh, numpy as np
from mathutils import noise
from functools import reduce
from mathutils.bvhtree import BVHTree
load("hoodie.blend"); sc = bpy.context.scene; h = bpy.data.objects["hoodie_sim"]; hu = bpy.data.objects["Human"]
for m in list(h.modifiers): h.modifiers.remove(m)
def rebuild_hem():
    """The simulated cloth bunches at the hem. Its mesh is a grid there, so walk each column up from the hem edge and rebuild it:
    flat rib band just off the jeans, then a soft blouse fold that joins the untouched drape."""
    BN = np.load(os.path.join(W, "hoodie_band.npy")); je = bpy.data.objects["mindfront_male_trousers_1"]
    T = [BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [p.vertices for p in o.data.polygons]) for o in (je, hu)]
    bm = bmesh.new(); bm.from_mesh(h.data); bm.verts.ensure_lookup_table()
    hem = [v for v in bm.verts if v.is_boundary and BN[v.index, 1] < 1e-4]; st = max(hem, key=lambda v: v.co.y); ring = [st]; prev = None
    while True:
        n = [e.other_vert(ring[-1]) for e in ring[-1].link_edges if e.is_boundary]; n = [v for v in n if v is not prev]; prev = ring[-1]
        if n[0] is st: break
        ring.append(n[0])
    cols = []
    for v in ring:
        c = [v]; q = [e.other_vert(v) for e in v.link_edges if not e.is_boundary]
        while q and len(c) < 60:
            c.append(q[0]); e0 = [e for e in c[-1].link_edges if e.other_vert(c[-1]) is c[-2]][0]; q = [e.other_vert(c[-1]) for e in c[-1].link_edges if not set(e.link_faces) & set(e0.link_faces)] if len(c[-1].link_edges) == 4 else []
        cols.append(c)
    N = len(cols); D = [np.array([BN[v.index, 1] for v in c]) for c in cols]; print("hem columns", N, "len", min(map(len, cols)), max(map(len, cols)), "reach", round(min(d.max() for d in D), 3))
    BT, TOP = .058, .175; zh = .893
    cx, cy = np.mean([v.co.x for v in ring]), np.mean([v.co.y for v in ring]); a = np.unwrap([np.arctan2(v.co.y - cy, v.co.x - cx) for v in ring]); sg = np.sign(a[-1] - a[0])
    L = lambda x, k: reduce(lambda y, _: (np.roll(y, 1) + 2 * y + np.roll(y, -1)) / 4, range(k), x)
    base = a[0] + sg * 2 * np.pi * np.arange(N) / N; a = base + L(a - base, 12)
    def rad(z):
        r = []
        for t in a:
            d = Vector((np.cos(t), np.sin(t), 0)); best = .10
            for tr in T:
                l = tr.ray_cast(Vector((cx, cy, z)) + d * .4, -d, .4)[0]
                if l: best = max(best, (Vector((l.x - cx, l.y - cy, 0))).length)
            r.append(best)
        r = np.array(r); return np.maximum(L(r, 10), r)
    R0 = L(np.max([rad(z) for z in (zh, zh + .02, zh + .04, zh + .06)], 0), 6) + .007
    n = 0
    for j, c in enumerate(cols):
        d = D[j]; e = np.array([np.cos(a[j]), np.sin(a[j]), 0]); it = next((i for i, x in enumerate(d) if x > TOP), len(d) - 1); top = np.array(c[it].co); up = np.array(c[min(it + 2, len(c) - 1)].co) - top; up /= np.linalg.norm(up) + 1e-9
        P0 = np.array([cx, cy, zh + BT]) + e * R0[j]; dr = np.dot(top[:2] - P0[:2], e[:2])
        for i in range(it):
            x = d[i]
            if x <= BT: q = np.array([cx, cy, zh + x]) + e * (R0[j] + .0015 * np.sin(np.pi * x / BT))
            else:
                u = (x - BT) / (d[it] - BT); H = top[2] - P0[2]; m0 = e * .055 + np.array([0, 0, .012]); m1 = up * H * 1.1
                q = (2 * u**3 - 3 * u**2 + 1) * P0 + (u**3 - 2 * u**2 + u) * m0 + (-2 * u**3 + 3 * u**2) * top + (u**3 - u**2) * m1
                q = q + e * (.0035 * np.sin(np.pi * u) * noise.noise(Vector((np.cos(a[j]) * 5, np.sin(a[j]) * 5, u * 1.2))) * 2)
            c[i].co = Vector(q); n += 1
    fr = {v for c in cols for v in c if .055 < BN[v.index, 1] < .24}
    for _ in range(4):
        new = {v: sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges) for v in fr if BN[v.index, 1] > .062}
        for v, q in new.items(): v.co = v.co.lerp(q, .5)
    bm.to_mesh(h.data); bm.free(); print("hem rebuilt", n)
rebuild_hem()
HP = [v.co.copy() for v in h.data.vertices]; bvh = BVHTree.FromPolygons(HP, [p.vertices for p in h.data.polygons]); hb = BVHTree.FromPolygons([v.co for v in hu.data.vertices], [p.vertices for p in hu.data.polygons])
MAT = {}
def mat(n, c, r=.85, met=0):
    m = bpy.data.materials.get(n) or bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Roughness"].default_value = r; b.inputs["Metallic"].default_value = met; return m
for a in [("hoodie", (.27, .28, .30)), ("pack_fabric", (.022, .03, .045)), ("pack_base", (.16, .085, .045), .6), ("pack_web", (.012, .014, .018)), ("pack_metal", (.45, .45, .46), .35, 1), ("cord", (.62, .6, .56))]: MAT[a[0]] = mat(*a)
def obj(name, verts, faces, m, uv=None, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces); me.materials.append(MAT[m]); me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    if uv is not None:
        l = me.uv_layers.new(name="UVMap")
        for p in me.polygons:
            for li in p.loop_indices: l.data[li].uv = uv[me.loops[li].vertex_index]
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o
def fix(o):
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()
sm = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
# ---- hood, worn down -------------------------------------------------------------------------------------------------------------
bm = bmesh.new(); bm.from_mesh(h.data); ring = [v.co.copy() for v in {v for e in bm.edges if e.is_boundary for v in e.verts} if v.co.z > 1.4 and abs(v.co.x) < .16]; bm.free()
c0 = np.mean([list(p) for p in ring], 0); th = np.array([np.arctan2(p.x - c0[0], -(p.y - c0[1])) for p in ring]); o_ = np.argsort(th); rp = np.array([list(p) for p in ring])[o_]; th = th[o_]
per = lambda t: np.stack([np.interp(t, np.r_[th - 2 * np.pi, th, th + 2 * np.pi], np.tile(rp[:, i], 3)) for i in range(3)], -1)
BACK = np.array([(-.2, -1.2), (1.6, -1.8), (3.0, -4.6), (4.6, -7.6), (6.6, -8.8), (8.4, -7.4), (9.0, -4.2), (8.2, -.8), (6.4, 1.8), (4.4, 2.9), (2.7, 2.3), (1.5, .4), (.7, -1.8), (.2, -3.2)]) / 100
SIDE = np.array([(-.2, -1.2), (1.0, -.7), (1.9, .6), (2.7, 2.0), (3.2, 3.4), (3.3, 4.6), (2.9, 5.5), (2.3, 5.8), (1.6, 5.4), (1.2, 4.2), (.9, 2.8), (.6, 1.4), (.3, 0), (.1, -1.4)]) / 100
FRNT = np.array([(-.1, -1.0), (.7, -.8), (1.2, -.2), (1.6, .6), (1.8, 1.4), (1.9, 2.1), (1.7, 2.6), (1.3, 2.8), (.9, 2.5), (.7, 1.8), (.5, 1.1), (.3, .4), (.2, -.3), (0, -1.0)]) / 100
def dense(P, k=2):
    from scipy.interpolate import CubicSpline
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; return CubicSpline(np.linspace(0, 1, len(P)), P)(np.linspace(0, 1, (len(P) - 1) * k + 1))
try: BACK, SIDE, FRNT = dense(BACK), dense(SIDE), dense(FRNT)
except ImportError:
    lin = lambda P: np.stack([np.interp(np.linspace(0, len(P) - 1, 2 * len(P) - 1), np.arange(len(P)), P[:, i]) for i in (0, 1)], 1); BACK, SIDE, FRNT = lin(BACK), lin(SIDE), lin(FRNT)
NU, NV = 96, len(BACK); V, UV = [], []
for i in range(NU + 1):
    t = -np.pi + 2 * np.pi * i / NU; a = abs(t); base = per(np.array([t]))[0]; out = np.array([np.sin(t), -np.cos(t), 0]); wb = sm((a - 1.55) / 1.25); wf = 1 - sm((a - .12) / .55); P = (SIDE * (1 - wf) + FRNT * wf) * (1 - wb) + BACK * wb
    for j in range(NV):
        r, z = P[j]; k = np.sin(np.pi * j / (NV - 1)); q = base + out * r * (1 - .25 * wf) + np.array([0, 0, z * (1 - .35 * wf) - .020 * wf * np.exp(-(a / .30) ** 2) * k])
        n = noise.noise(Vector((np.sin(t) * 2.2, np.cos(t) * 2.2, j / NV * 1.6 + 5))) * .010 + noise.noise(Vector((t * 4.2, j / NV * 2.2, 9))) * .0045 + .0035 * np.sin(t * 9 + j * .25) * wb
        q = q + (out * .8 + np.array([0, 0, .5])) * n * k
        V.append(q); UV.append((i / NU, j / (NV - 1)))
F = [(i * NV + j, (i + 1) * NV + j, (i + 1) * NV + j + 1, i * NV + j + 1) for i in range(NU) for j in range(NV - 1)]
V = [Vector(v) for v in V]
for i, v in enumerate(V):       # never inside the hoodie or the neck
    j = i % NV
    if 1 < j < NV - 6:
        l, n, _, d = bvh.find_nearest(v)
        if (v - l).dot(n) < .003: V[i] = l + n * .003
    l, n, _, d = hb.find_nearest(V[i])
    if (V[i] - l).dot(n) < .003: V[i] = l + n * .003
hood = obj("hood", V, F, "hoodie", UV); fix(hood)
bm = bmesh.new(); bm.from_mesh(hood.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True); bm.to_mesh(hood.data); bm.free()
# ---- surface-following strips -----------------------------------------------------------------------------------------------------
def ray(o, d):
    l, n, i, _ = bvh.ray_cast(Vector(o), Vector(d)); return (l, n) if l else (None, None)
front = lambda x, z: ray((x, -1, z), (0, 1, 0))
hemz = min(p.z for p in HP); z0, z1 = hemz + .070, hemz + .255; NX, NZ = 36, 24; V, UV = [], []
for j in range(NZ + 1):
    v = j / NZ; z = z0 + (z1 - z0) * v; w = .158 - .052 * sm((v - .28) / .72)
    for i in range(NX + 1):
        x = (i / NX * 2 - 1) * w; l, n = front(x, z); e = min(i, NX - i, j, NZ - j); V.append(l + n * (.0005 if e == 0 else .0052 + .004 * np.sin(np.pi * i / NX) * np.sin(np.pi * v)) ); UV.append((i / NX, v))
pocket = obj("pocket", V, [(j * (NX + 1) + i, j * (NX + 1) + i + 1, (j + 1) * (NX + 1) + i + 1, (j + 1) * (NX + 1) + i) for j in range(NZ) for i in range(NX)], "hoodie", UV)
bm = bmesh.new(); bm.from_mesh(pocket.data); bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=.4, use_axis_x=True, use_axis_y=True, use_axis_z=True); bm.to_mesh(pocket.data); bm.free()
def tube(name, pts, r, m, seg=8, cap=True):
    pts = [Vector(p) for p in pts]; V, UV = [], []; up = Vector((1, 0, .01))
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized(); a = t.cross(up).normalized(); b = t.cross(a); rr = r(i / (len(pts) - 1)) if callable(r) else r
        for k in range(seg): V.append(p + (a * np.cos(2 * np.pi * k / seg) + b * np.sin(2 * np.pi * k / seg)) * rr); UV.append((k / seg, i / (len(pts) - 1)))
    F = [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(len(pts) - 1) for k in range(seg)]
    if cap: F += [tuple(range(seg))[::-1], tuple((len(pts) - 1) * seg + k for k in range(seg))]
    o = obj(name, V, F, m, UV); fix(o); return o
for s, L in ((1, .185), (-1, .165)):
    pts = []
    for i in range(18):
        t = i / 17; x = s * (.026 + .016 * t + .003 * np.sin(6 * t)); z = c0[2] - .052 - L * t; l, n = front(x, z); pts.append(l + n * (.0065 if i else .012))
    tube(f"cord_{'l' if s > 0 else 'r'}", pts, .0026, "cord"); a = pts[-1]; tube(f"aglet_{'l' if s > 0 else 'r'}", [a + Vector((0, 0, .004)), a - Vector((0, 0, .008)), a - Vector((0, 0, .019))], .0031, "pack_metal")
# ---- backpack ---------------------------------------------------------------------------------------------------------------------
backy = max(p.y for p in HP if abs(p.x) < .08 and 1.10 < p.z < 1.35); PT, PB = 1.405, .985; print("back surface y", round(backy, 3))
def bag(name, cx, cy, cz, hx, hy, hz, m, ex=4.5, ez=5.5, n=(20, 10, 26), sag=.012, taper=.12, seed=1):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2); bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=15, use_grid_fill=True); uvl = bm.loops.layers.uv.new("UVMap")
    for v in bm.verts:
        p = np.array(v.co); r = (abs(p[0]) ** ex + abs(p[2]) ** ex) ** (1 / ex); q = p.copy(); mx = max(abs(p[0]), abs(p[2]))
        if r > 0: q[[0, 2]] *= mx / r
        ry = (abs(p[1]) ** 3 + mx ** 7) ** (1 / 3.2); q[1] *= max(abs(p[1]), .001) / max(ry, 1e-3) if ry > 1 else 1; k = 1 - .10 * abs(p[1]) ** 3; q[[0, 2]] *= k
        z = q[2]; tz = (z + 1) / 2; q[0] *= 1 - taper * tz ** 2; q[1] = q[1] * (1 + .16 * (1 - tz) - .14 * tz)
        nn = noise.noise(Vector(q * 1.7) + Vector((seed, 0, 0))) * sag + noise.noise(Vector(q * 4.5) + Vector((0, seed, 0))) * sag * .35; v.co = Vector((cx + q[0] * hx, cy + q[1] * hy, cz + q[2] * hz)) + v.normal * nn
    bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(MAT[m]); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o
H = (PT - PB) / 2; D = .068; cy = backy + D * .93 - .012; main = bag("pack_main", 0, cy, PB + H, .148, D, H, "pack_fabric", sag=.010)
fy = cy + D; fp = bag("pack_pocket", 0, fy + .004, PB + .125, .118, .030, .108, "pack_fabric", seed=4, sag=.008, taper=.06)
for s in (1, -1): bag(f"pack_side_{'l' if s > 0 else 'r'}", s * .143, cy, PB + .095, .018, .050, .085, "pack_fabric", seed=6 + s, sag=.005, taper=0)
# base wrap in a tan synthetic leather: lowest faces of the main bag and pocket
me = main.data; me.materials.append(MAT["pack_base"])
for p in me.polygons:
    if p.center.z < PB + .062: p.material_index = 1
pb = BVHTree.FromPolygons([v.co for v in main.data.vertices], [p.vertices for p in main.data.polygons]); pf = BVHTree.FromPolygons([v.co for v in fp.data.vertices], [p.vertices for p in fp.data.polygons])
def strip(name, C, N, wd, th, m, seg=4, closed=False, wfun=None):
    """flat padded band along centreline C with surface normals N"""
    C = [Vector(c) for c in C]; V, UV = [], []; L = np.r_[0, np.cumsum([(C[i + 1] - C[i]).length for i in range(len(C) - 1)])]
    for i, c in enumerate(C):
        t = (C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized(); n = Vector(N[i]); n = (n - t * n.dot(t)).normalized(); b = t.cross(n); w = (wfun(i / (len(C) - 1)) if wfun else 1) * wd / 2
        prof = [(-1, 0), (-1.0, .55), (-.86, 1.0)] + [(-.86 + 1.72 * k / seg, 1.0 + .12 * np.sin(np.pi * k / seg)) for k in range(1, seg)] + [(.86, 1.0), (1.0, .55), (1, 0)]
        for k, (x, y) in enumerate(prof): V.append(c + b * (x * w) + n * (y * th)); UV.append((k / (len(prof) - 1), L[i]))
    np_ = len(prof); F = [(i * np_ + k, i * np_ + k + 1, (i + 1) * np_ + k + 1, (i + 1) * np_ + k) for i in range(len(C) - 1) for k in range(np_ - 1)] + [tuple(range(np_)), tuple((len(C) - 1) * np_ + k for k in range(np_))[::-1]]
    o = obj(name, V, F, m, UV); fix(o); return o
def resamp(P, n):
    P = np.array([list(p) for p in P]); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; return np.stack([np.interp(np.linspace(0, L[-1], n), L, P[:, i]) for i in range(3)], 1)
def smoothp(P, k):
    P = P.copy()
    for _ in range(k): P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
    return P
for s in (1, -1):
    sd = "l" if s > 0 else "r"; top = [(s * .072, backy + .012, PT - .035), (s * .082, backy - .005, 1.43)]; key = top + [(s * .098, .03, 1.52), (s * .108, -.03, 1.51), (s * .116, -.16, 1.42), (s * .122, -.20, 1.33), (s * .134, -.20, 1.24), (s * .158, -.15, 1.165), (s * .20, -.05, 1.12)]
    P = smoothp(resamp(key, 40), 10); C, N = [], []
    for p in P:
        l, n, _, _ = bvh.find_nearest(Vector(p)); C.append(l + n * .0025); N.append(n)
    C = [Vector(c) for c in smoothp(np.array([list(c) for c in C]), 3)]; N = [Vector(n) for n in smoothp(np.array([list(n) for n in N]), 4)]
    for i, c in enumerate(C):
        l, n, _, _ = bvh.find_nearest(c)
        if (c - l).dot(n) < .002: C[i] = l + n * .002
    strip(f"strap_{sd}", C, N, .062, .011, "pack_fabric", wfun=lambda t: 1 - .28 * sm((t - .62) / .38) - .10 * (1 - sm(t / .15)))
    strip(f"strapweb_{sd}", [c + n * .0115 for c, n in zip(C[6:], N[6:])], N[6:], .020, .0016, "pack_web", seg=1)
    e = C[-1]; key = [e, (s * .205, .02, 1.085), (s * .185, .08, 1.05), (s * .150, cy - .035, PB + .05)]; P = smoothp(resamp(key, 18), 4); Cw, Nw = [], []
    for i, p in enumerate(P):
        l, n, _, _ = bvh.find_nearest(Vector(p)); q = Vector(p); q = l + n * .004 if (q - l).dot(n) < .004 else q; Cw.append(q); Nw.append(n)
    strip(f"web_{sd}", Cw, Nw, .024, .002, "pack_web", seg=1)
    t = (C[-1] - C[-2]).normalized(); n = N[-1]; b = t.cross(n); q = [C[-1] + t * dt + b * dx + n * .009 for dt, dx in ((-.012, -.018), (-.012, .018), (.012, .018), (.012, -.018), (-.012, -.018))]; tube(f"buckle_{sd}", resamp(q, 21), .0028, "pack_metal", 6)
# handle, zips, pullers, label
hp = [(-.045, cy - .035, PT - .012), (-.036, cy - .038, PT + .016), (0, cy - .040, PT + .026), (.036, cy - .038, PT + .016), (.045, cy - .035, PT - .012)]; P = smoothp(resamp(hp, 17), 2); strip("handle", P, [Vector((0, .15, 1)) + Vector((p[0] * 14, 0, 0)) for p in P], .024, .005, "pack_web", seg=2)
def zipline(name, tree, pts, w=.010):
    C, N = [], []
    for p, d in pts:
        l, n, _, _ = tree.ray_cast(Vector(p), Vector(d))
        if l: C.append(l + n * .0004); N.append(n)
    C = smoothp(np.array([list(c) for c in C]), 2); strip(name, C, N, w, .0016, "pack_web", seg=1); return C, N
arc = [(np.cos(a), np.sin(a)) for a in np.linspace(np.pi * 1.02, -.02 * np.pi, 48)]
zc, zn = zipline("zip_main", pb, [((.112 * x * (1 + .1 * (1 - y)), cy + .5, PT - .165 + .128 * max(y, -.1)), (0, -1, 0)) for x, y in [(-1, -1.0 + k / 6) for k in range(6)] + arc + [(1, -k / 6) for k in range(1, 7)]] if False else [((.110 * x, cy + .5, PT - .150 + .115 * y), (0, -1, 0)) for x, y in arc])
zp, zq = zipline("zip_pocket", pf, [((x, fy + .5, PB + .196 - .010 * (x / .1) ** 2), (0, -1, 0)) for x in np.linspace(-.088, .088, 30)])
for nm, c, n in (("pull_a", zc[30], zn[30]), ("pull_b", zp[6], zq[6])):
    c = Vector(c); n = Vector(n); tube(nm, [c + n * .003, c + n * .005 - Vector((0, 0, .012)), c + n * .005 - Vector((0, 0, .032))], lambda t: .0026 if t < .5 else .0034, "pack_metal", 6)
l, n, _, _ = pb.ray_cast(Vector((0, cy + .5, PB + .285)), Vector((0, -1, 0))); V = []; UV = []
for j in range(5):
    for i in range(7): q, m_, _, _ = pb.ray_cast(Vector(((i / 6 - .5) * .052, cy + .5, PB + .262 + (j / 4 - .5) * .034)), Vector((0, -1, 0))); V.append(q + m_ * .0016); UV.append((i / 6, j / 4))
obj("label", V, [(j * 7 + i, j * 7 + i + 1, (j + 1) * 7 + i + 1, (j + 1) * 7 + i) for j in range(4) for i in range(6)], "pack_base", UV); fix(bpy.data.objects["label"])
# ---- weights: soft parts copy the nearest hoodie skin, the pack is rigid on its bone ------------------------------------------------
from mathutils.kdtree import KDTree
k = KDTree(len(HP)); [k.insert(p, i) for i, p in enumerate(HP)]; k.balance(); gn = {g.index: g.name for g in h.vertex_groups if g.name not in ("pin", "shrink")}
WS = [{gn[g.group]: g.weight for g in v.groups if g.group in gn} for v in h.data.vertices]
def skin(o, f):
    acc = {}
    for v in o.data.vertices:
        for n, w in f(v.co).items(): acc.setdefault(n, []).append((v.index, w))
    for n, L in acc.items():
        g = o.vertex_groups.new(name=n)
        for i, w in L: g.add([i], w, "REPLACE")
def near(co, n=4):
    r = {}; ds = k.find_n(co, n); S = sum(1 / (d + 1e-4) for _, _, d in ds)
    for _, i, d in ds:
        for a, w in WS[i].items(): r[a] = r.get(a, 0) + w / (d + 1e-4) / S
    t = sum(r.values()); return {a: w / t for a, w in r.items()}
def strapw(co):         # straps follow the torso, not the arm, and hand over to the pack bone at both ends
    r = {a: w for a, w in near(co).items() if not a.startswith(("upperarm", "lowerarm"))}; t = sum(r.values()) or 1; r = {a: w / t for a, w in r.items()} or {"spine_03": 1}
    b = float(sm((co.y - .045) / .07)); r = {a: w * (1 - b) for a, w in r.items()}; r["backpack"] = r.get("backpack", 0) + b; return r
for o in list(sc.collection.objects):
    if o.type != "MESH" or o.vertex_groups: continue
    n = o.name
    if n.startswith(("hood", "pocket", "cord", "aglet")): skin(o, (lambda c: {**{a: w * (1 - .0) for a, w in near(c, 6).items() if not a.startswith(("upperarm", "lowerarm"))}} or {"spine_03": 1}))
    elif n.startswith(("strap", "web", "buckle")): skin(o, strapw)
    elif n.startswith(("pack", "handle", "zip", "pull", "label")): skin(o, lambda c: {"backpack": 1.0})
    else: continue
    m = o.modifiers.new("Armature", "ARMATURE"); m.object = bpy.data.objects["Rig"]
print({o.name: len(o.data.polygons) for o in sc.collection.objects if o.type == "MESH"}); save("kit.blend")
for v in h.data.polygons: v.use_smooth = True
shots("kit", {"neck": ((-.45, -.95, 1.62), (0, 0, 1.46), 62), "front": ((0, -1.1, 1.42), (0, 0, 1.42), 62), "hem": ((-.5, -.95, 1.05), (0, 0, .98), 62), "hemb": ((.6, .95, 1.1), (0, 0, 1.0), 62)}, res=(620, 620))
