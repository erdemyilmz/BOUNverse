"""Stage 4: hair cards grown from the scalp. kit.blend -> hair.blend. short02 (CC0) only marks the hair-bearing area."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bl25 import *
import numpy as np
from mathutils import noise
from mathutils.bvhtree import BVHTree
load("kit.blend"); sc = bpy.context.scene; hu = bpy.data.objects["Human"]; sh = bpy.data.objects["short02"]; rng = np.random.default_rng(11)
dg = bpy.context.evaluated_depsgraph_get()
HV = [v.co.copy() for v in hu.data.vertices]; HF = [tuple(p.vertices) for p in hu.data.polygons if min(HV[i].z for i in p.vertices) > 1.5]; T = BVHTree.FromPolygons(HV, HF)
S = BVHTree.FromPolygons([v.co for v in sh.data.vertices], [p.vertices for p in sh.data.polygons]); sv = np.array([list(v.co) for v in sh.data.vertices]); ztop = max(v.z for v in HV); print("shell", sv.min(0).round(3), sv.max(0).round(3), "head top", round(ztop, 3))
used = {i for f in HF for i in f}; Hz = np.array([list(HV[i]) for i in used if HV[i].z > ztop - .16]); cy = (Hz[:, 1].min() + Hz[:, 1].max()) / 2; C = Vector((0, cy + .01, ztop - .095)); print("centre", tuple(round(x, 3) for x in C))
st = lambda x: float(np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1)))
def cover(p, n):            # hair-bearing if the marker shell lies just above the skin
    if S.ray_cast(p - n * .004, n, .05)[0] is None: return False
    return edge(p) > 0
def edge(p):                # signed distance (m) inside an explicit hairline: forehead arc, temple corner, sideburn, round the ear, nape
    ax = abs(p.x); y = p.y - C.y; w = .003 * noise.noise(p * 160) + .003 * noise.noise(p * 60)
    front = ztop - .051 - .10 * max(0, ax - .035) - 9 * max(0, .012 - abs(ax - .045)) ** 2          # height of the front hairline
    yf = -.029 + .17 * np.clip(ztop - .051 - p.z, 0, .08) + 1.5 * w                                  # sideburn narrows downwards
    if y < yf: return max(p.z - front, min(-.9 * (yf - y), p.z - (ztop - .124))) + w * .5                                                            # forehead and temples
    if y < -.004: return p.z - (ztop - .124) + w if True else 0   # short sideburn
    if y < .038: return p.z - (ztop - .108 + .010 * np.cos((y - .017) / .021 * np.pi / 2)) + w        # over the ear
    return p.z - (ztop - .108 - .060 * st((y - .038) / .03)) + w                                     # nape
crown = Vector((.012, C.y + .045, ztop - .008))
def style(p):               # flow direction, length, lift for a root
    d = p - C; up = st((p.z - (ztop - .062)) / .045); fr = st((C.y - .012 - p.y) / .07); bk = st((p.y - C.y - .02) / .06)
    away = (p - crown); away.z = 0; away = away.normalized() if away.length > 1e-4 else Vector((0, -1, 0))
    top = (Vector((.80, -.62, 0)) * (.35 + .65 * fr) + away * .8 * (1 - .65 * fr)).normalized()          # forward and swept to the character's left
    side = Vector((0, .38 * (1 - bk), -1)).normalized(); f = (top * up + side * (1 - up)); low = st((ztop - .085 - p.z) / .10)
    return f, .019 + .034 * up + .017 * up * fr - .008 * low, .0030 + .0125 * up + .007 * up * fr - .0018 * low
area = np.array([(lambda a, b, c: (b - a).cross(c - a).length)(HV[f[0]], HV[f[1]], HV[f[2]]) for f in HF]); cum = np.cumsum(area) / area.sum()
def roots(n, mind):
    out = []; tries = 0
    from mathutils.kdtree import KDTree
    grid = {}
    while len(out) < n and tries < n * 60:
        tries += 1; f = HF[np.searchsorted(cum, rng.random())]; w = rng.dirichlet(np.ones(len(f))); p = sum((HV[i] * float(x) for i, x in zip(f, w)), Vector()); l, nn, _, _ = T.find_nearest(p)
        if nn.dot(p - C) < 0 or not cover(p, nn): continue
        k = tuple(int(np.floor(x / mind)) for x in p)
        if any((q - p).length < mind for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) for q in grid.get((k[0] + a, k[1] + b, k[2] + c), [])): continue
        grid.setdefault(k, []).append(p); out.append((p, nn))
    return out
V, F, UV, NR = [], [], [], []
def card(p, n, seg, wid, col, ls, lf, jit, layer):
    f, L, lift = style(p); ed = st(edge(p) / .016); L *= ls * rng.uniform(.82, 1.16) * (.55 + .45 * ed); wid *= .6 + .4 * ed; lift *= .5 + .5 * ed; lift = lift * lf * rng.uniform(.75, 1.2); a = noise.noise(p * 38) * .9 * jit + rng.normal(0, .16 * jit); f = f - n * f.dot(n)
    if f.length < 1e-4: f = n.orthogonal()
    f.normalize(); f = (f * np.cos(a) + n.cross(f) * np.sin(a)).normalized(); q = p - n * .001; pts = [q.copy()]; nn = n.copy(); ds = L / seg; ns = [n.copy()]; h = 0
    for i in range(seg):
        t = (i + 1) / seg; g, _, _ = style(q); g = g - nn * g.dot(nn); g = g.normalized() if g.length > 1e-4 else f; f = (f * .72 + g * .28).normalized(); q = q + f * ds; l, nn, _, _ = T.find_nearest(q); hh = .0012 * layer + lift * np.sin(np.pi * min(t * .62 + .06, 1)) ** .8; q = l + nn * hh; pts.append(q.copy()); ns.append(nn.copy())
    tw = rng.normal(0, .22); b0 = len(V)
    for i, (q, m) in enumerate(zip(pts, ns)):
        t = (pts[min(i + 1, seg)] - pts[max(i - 1, 0)]).normalized(); s = t.cross(m).normalized(); s = (s * np.cos(tw) + m * np.sin(tw)).normalized(); w = wid * (.80 + .45 * np.sin(np.pi * min(i / seg * .8 + .15, 1))) / 2; k = i / seg
        nr = (m * .8 + (q - C).normalized() * .6 - t * .15).normalized()
        for x in (-1, 1): V.append(q + s * (x * w)); UV.append(((col + (.04 if x < 0 else .96)) / 6, k * .985 + .004)); NR.append((nr + s * (x * .35)).normalized())
    F.extend((b0 + 2 * i, b0 + 2 * i + 1, b0 + 2 * i + 3, b0 + 2 * i + 2) for i in range(seg))
cnt = []
for layer, (n, md, seg, wid, cols, ls, lf, jit) in enumerate([(520, .0062, 3, .0130, (0, 1, 1), .95, .45, .7), (430, .0068, 4, .0120, (1, 2, 3), 1.0, .85, 1.0), (230, .0092, 4, .0095, (3, 4, 4), 1.10, 1.15, 1.3), (60, .017, 4, .0080, (5,), 1.15, 1.45, 1.8)]):
    R = roots(n, md); cnt.append(len(R))
    for p, nn in R: card(p, nn, seg, wid, int(rng.choice(cols)), ls, lf, jit, layer)
me = bpy.data.meshes.new("hair"); me.from_pydata([tuple(v) for v in V], [], F); l = me.uv_layers.new(name="UVMap")
for p in me.polygons:
    for li in p.loop_indices: l.data[li].uv = UV[me.loops[li].vertex_index]
me.polygons.foreach_set("use_smooth", [True] * len(F)); me.normals_split_custom_set_from_vertices([tuple(n) for n in NR])
m = bpy.data.materials.new("hair"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(os.path.join(W, "tex", "hair_basecolor.png")); g = nt.nodes.new("ShaderNodeMath"); g.operation = "GREATER_THAN"; g.inputs[1].default_value = .4
nt.links.new(t.outputs["Color"], b.inputs["Base Color"]); nt.links.new(t.outputs["Alpha"], g.inputs[0]); nt.links.new(g.outputs[0], b.inputs["Alpha"]); b.inputs["Roughness"].default_value = .55; me.materials.append(m)
o = bpy.data.objects.new("hair", me); sc.collection.objects.link(o); gr = o.vertex_groups.new(name="head"); gr.add(list(range(len(V))), 1, "REPLACE"); md = o.modifiers.new("Armature", "ARMATURE"); md.object = bpy.data.objects["Rig"]
print("cards", cnt, "tris", 2 * len(F))
# dark scalp under the cards (painted into the skin texture later; a thin preview cap here)
sc_f = [f for f in HF if all(cover(HV[i], hu.data.vertices[i].normal) for i in f)]; ids = sorted({i for f in sc_f for i in f}); mp = {i: k for k, i in enumerate(ids)}; cm = bpy.data.meshes.new("cap"); cm.from_pydata([tuple(HV[i] + hu.data.vertices[i].normal * .0008) for i in ids], [], [tuple(mp[i] for i in f) for f in sc_f])
mc = bpy.data.materials.new("cap"); mc.use_nodes = True; mc.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.022, .013, .009, 1); mc.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .8; cm.materials.append(mc); sc.collection.objects.link(bpy.data.objects.new("cap_preview", cm))
bpy.data.objects.remove(sh); save("hair.blend"); z = C.z - .02
shots("hair", {"front": ((-.12, -.95, z + .06), (0, 0, z), 75), "q": ((.62, -.72, z + .10), (0, 0, z), 75), "side": ((-.95, 0, z + .05), (0, 0, z), 75), "back": ((.35, .9, z + .22), (0, 0, z), 75)}, res=(620, 700))
