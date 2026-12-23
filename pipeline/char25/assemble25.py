"""Stage 5: LOD0 parts with final UV atlases. hair.blend -> build.blend + maps/*.npz (triangle soup for the texture painter).
Atlases: skin (head + hands), top (hoodie + backpack), bottom (jeans + shoes), hair (cards, brows, lashes), eyes."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bl25 import *
import bmesh, numpy as np
load("hair.blend"); sc = bpy.context.scene; O = bpy.data.objects; os.makedirs(os.path.join(W, "maps"), exist_ok=True)
def only(*o):
    bpy.ops.object.select_all(action="DESELECT"); [x.select_set(True) for x in o]; bpy.context.view_layer.objects.active = o[0]
for o in list(sc.collection.objects):
    if o.type == "MESH":
        print(o.name, len(o.data.polygons), [(m.name, [n.image.name for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]) for m in o.data.materials if m and m.use_nodes], [l.name for l in o.data.uv_layers], [m.type for m in o.modifiers])
        if o.data.shape_keys: only(o); bpy.ops.object.shape_key_add(from_mix=True); [o.shape_key_remove(k) for k in list(o.data.shape_keys.key_blocks)[:-1]]; o.shape_key_remove(o.data.shape_keys.key_blocks[0])
for n in ("teeth_base", "cap_preview"): O.remove(O[n])
# ---- skin: keep what shows (head, neck into the collar, hands into the cuffs) --------------------------------------------------------
hu = O["Human"]; [hu.modifiers.remove(m) for m in list(hu.modifiers)]; bm = bmesh.new(); bm.from_mesh(hu.data)
B = {b.name: np.array(b.head_local) for b in O["Rig"].data.bones}
def keep(f):
    c = f.calc_center_median()
    if abs(c.x) < .2: return c.z > 1.425 + .02 * (c.y > 0)
    if c.z < .7: return False
    s = "l" if c.x > 0 else "r"; a, b = B["lowerarm_" + s], B["hand_" + s]; d = (b - a) / np.linalg.norm(b - a); return np.dot(np.array(c) - b, d) > -.055
bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep(f)], context="FACES")
seen = set(); parts = []                                                                                    # drop inner-mouth and other closed-off islands
for f in bm.faces:
    if f in seen: continue
    st = [f]; seen.add(f); c = []
    while st:
        g = st.pop(); c.append(g)
        for e in g.edges:
            for h in e.link_faces:
                if h not in seen: seen.add(h); st.append(h)
    parts.append(c)
print("skin parts", [(len(c), [round(x, 3) for x in np.mean([list(f.calc_center_median()) for f in c], 0)]) for c in parts]); bmesh.ops.delete(bm, geom=[f for c in parts if len(c) < 150 for f in c], context="FACES")
be = {e for e in bm.edges if e.is_boundary}                                                                 # close pinholes in the base mesh (one sits above the lip)
while be:
    st = [be.pop()]; loop = [st[0]]
    while st:
        e = st.pop()
        for v in e.verts:
            for x in v.link_edges:
                if x in be: be.discard(x); loop.append(x); st.append(x)
    vs = {v for e in loop for v in e.verts}; c = sum((v.co for v in vs), Vector()) / len(vs); per = sum(e.calc_length() for e in loop); print("boundary", len(loop), round(per, 4), tuple(round(x, 3) for x in c))
    if per < .04: bmesh.ops.pointmerge(bm, verts=list(vs), merge_co=c)
bm.to_mesh(hu.data); bm.free(); hu.name = "skin"
# ---- hoodie: the drape's coarser grid level, same UVs; the dense drape stays as the normal-map source -------------------------------
hi = O["hoodie_sim"]; hi.name = "hoodie_hi"
def join(objs, name):
    for o in objs: o.data = o.data.copy(); [o.modifiers.remove(m) for m in list(o.modifiers)]
    for o in objs:
        while len(o.data.uv_layers) > 1: o.data.uv_layers.remove(o.data.uv_layers[-1])
        o.data.uv_layers[0].name = "UVMap"
    only(*objs); bpy.ops.object.join(); objs[0].name = name; return objs[0]
def attr(o, part):
    a = o.data.attributes.new("part", "INT", "FACE"); a.data.foreach_set("value", [part] * len(o.data.polygons)); u = np.empty(len(o.data.loops) * 2, np.float32); o.data.uv_layers[0].data.foreach_get("uv", u)      # source UVs, kept to sample the original textures
    for k, n in enumerate(("lx", "ly")): o.data.attributes.new(n, "FLOAT", "CORNER").data.foreach_set("value", u[k::2])
def edit(o, *ops):
    only(o); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    for f in ops: f()
    bpy.ops.object.mode_set(mode="OBJECT")
top = [hi, O["hood"], O["pocket"]] + [o for o in sc.collection.objects if o.type == "MESH" and o.name.startswith(("cord", "aglet", "strap", "web", "buckle", "pack", "handle", "zip", "pull", "label"))]
PART = {"hoodie_hi": 1, "hood": 2, "pocket": 3, "cord": 4, "aglet": 5, "strapweb": 7, "strap": 6, "web": 8, "buckle": 9, "pack_main": 10, "pack_pocket": 11, "pack_side": 12, "handle": 13, "zip": 14, "pull": 15, "label": 16}
for o in top:
    if o.name.startswith("pack"): edit(o, lambda: bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=.01))
    attr(o, next(v for k, v in PART.items() if o.name.startswith(k)))
def round_(o): [o.modifiers.remove(m) for m in list(o.modifiers)]; m = o.modifiers.new("s", "SUBSURF"); m.levels = 1; m.uv_smooth = "PRESERVE_BOUNDARIES"; only(o); bpy.ops.object.modifier_apply(modifier="s")
round_(O["mindfront_male_trousers_1"])                                                                      # rounder folds and cuffs in silhouette
def sneakers():
    """MakeHuman's fitting warps shoes over the bare foot. Take the undistorted running shoe and place it with the similarity transform
    that maps the raw tennis shoe onto its fitted copy (same author, same base foot). The tennis shoe only contributes its socks."""
    from mathutils.kdtree import KDTree
    base = os.path.join(W, "dl/shoes02/x/clothes"); old = O["punkduck_tennis_shoes"]; only(old)
    for m in list(old.modifiers): old.modifiers.remove(m)
    def imp(f):
        bpy.ops.wm.obj_import(filepath=os.path.join(base, f)); o = bpy.context.selected_objects[0]; only(o); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True); return o
    raw, new = imp("punkduck_tennis_shoes/" + [f for f in os.listdir(os.path.join(base, "punkduck_tennis_shoes")) if f.endswith(".obj")][0]), imp("punkduck_running_shoes_01/runningshoes.obj")
    A = np.array([list(v.co) for v in raw.data.vertices]); Bf = np.array([list(v.co) for v in old.data.vertices]); assert len(A) == len(Bf), (len(A), len(Bf)); Q = np.array([list(v.co) for v in new.data.vertices]); out = Q.copy()
    for sg in (1, -1):
        k = (A[:, 0] * sg > 0) & (A[:, 2] < np.percentile(A[:, 2], 60)); a, b = A[k], Bf[k]; ma, mb = a.mean(0), b.mean(0); yaw = lambda x: np.arctan2(*(lambda e: (e * np.sign(-e[1]))[:2])(np.linalg.svd((x - x.mean(0))[:, :2], full_matrices=False)[2][0])); t = -(yaw(b) - yaw(a)); c_, s_ = np.cos(t), np.sin(t); Rz = np.array([[c_, -s_, 0], [s_, c_, 0], [0, 0, 1]])
        if np.ptp(((a - ma) @ Rz.T)[:, 1]) == 0: raise SystemExit
        ln = lambda x: np.ptp(x @ np.linalg.svd(x[:, :2] - x[:, :2].mean(0), full_matrices=False)[2][0]) if x.shape[1] == 2 else np.ptp((x[:, :2] - x[:, :2].mean(0)) @ np.linalg.svd(x[:, :2] - x[:, :2].mean(0), full_matrices=False)[2][0]); sc_ = ln(b) / ln(a); q = Q[:, 0] * sg > 0; w = (Q[q] - ma) @ Rz.T * sc_ + mb; bc = (b.min(0) + b.max(0)) / 2; wc = (w.min(0) + w.max(0)) / 2; w[:, :2] += (bc - wc)[:2]
        z = w[:, 2] - w[:, 2].min(); L_ = w[:, 1]; bn = np.linspace(L_.min(), L_.max(), 15); env = np.array([z[abs(L_ - y) < .016].min() for y in bn]); z = z - .6 * np.interp(L_, bn, env) * np.clip(1 - z / .13, 0, 1); z -= z.min(); w[:, 2] = -.0223 + z                      # less toe spring
        out[q] = w; print("shoe", sg, "yaw", round(float(np.degrees(t)), 1), "scale", round(float(sc_), 4), "size", np.ptp(w, 0).round(3), "fitted", np.ptp(b, 0).round(3))
    new.data.vertices.foreach_set("co", out.ravel()); kd = KDTree(len(Bf)); [kd.insert(p, i) for i, p in enumerate(Bf)]; kd.balance(); G = {}
    for i, p in enumerate(out):
        for g in old.data.vertices[kd.find(p)[1]].groups: G.setdefault(old.vertex_groups[g.group].name, []).append((i, g.weight))
    for n, L in G.items():
        g = new.vertex_groups.new(name=n); [g.add([i], w, "REPLACE") for i, w in L]
    b = bmesh.new(); b.from_mesh(old.data); l = b.loops.layers.uv.active; bmesh.ops.delete(b, geom=[f for f in b.faces if not all(q[l].uv.x < .19 and .22 < q[l].uv.y < .78 for q in f.loops)], context="FACES"); b.to_mesh(old.data); b.free(); print("sock faces", len(old.data.polygons))
    new.data.materials.clear(); new.data.materials.append(old.data.materials[0]); old.name = "socks"; new.name = "sneakers"; new.data.uv_layers[0].name = "UVMap"; O.remove(raw)
    s = new.modifiers.new("s", "SUBSURF"); s.levels = 1; only(new); print("sneaker faces", len(new.data.polygons)); new.modifiers.remove(s)
sneakers()
e = O["high-poly"]; b = bmesh.new(); b.from_mesh(e.data); l = b.loops.layers.uv.active                        # the clear cornea shell maps to the blank corner of the eye texture: drop it
bmesh.ops.delete(b, geom=[f for f in b.faces if all(q[l].uv.x > .82 and q[l].uv.y < .18 for q in f.loops)], context="FACES"); b.to_mesh(e.data); b.free(); print("eye faces", len(e.data.polygons))
bot = [O["mindfront_male_trousers_1"], O["sneakers"], O["socks"]]
for i, o in enumerate(bot): attr(o, 20 + i)
attr(hu, 0)
def pack(o, margin, boost=None):
    edit(o, lambda: bpy.ops.uv.select_all(action="SELECT"), lambda: bpy.ops.uv.average_islands_scale())
    if boost: boost(o)
    edit(o, lambda: bpy.ops.uv.select_all(action="SELECT"), lambda: bpy.ops.uv.pack_islands(margin=margin, rotate=False, shape_method="CONCAVE"))
def scale(f):
    def g(o):
        part = [a.value for a in o.data.attributes["part"].data]; u = o.data.uv_layers[0].data
        for p in o.data.polygons:
            k = f(p, part[p.index])
            for li in p.loop_indices: u[li].uv *= k
    return g
top = join(top, "top"); pack(top, .003, scale(lambda p, a: {4: 1.3, 5: 1.5, 9: 1.3, 14: 1.4, 15: 1.4, 16: 1.6, 7: .9, 8: .9}.get(a, 1)))
bot = join(bot, "bottom"); pack(bot, .003, scale(lambda p, a: {21: 1.45, 22: .8}.get(a, 1))); pack(hu, .004, scale(lambda p, a: 1.75 if abs(p.center.x) < .2 else 1))
def dump(o, name):
    me = o.data; me.calc_loop_triangles(); n = len(me.loop_triangles); t = np.empty(n * 3, np.int32); me.loop_triangles.foreach_get("loops", t); L = len(me.loops); vi = np.empty(L, np.int32); me.loops.foreach_get("vertex_index", vi); P = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", P); uv = np.empty(L * 2, np.float32); me.uv_layers[0].data.foreach_get("uv", uv); nn = np.empty(L * 3, np.float32); me.corner_normals.foreach_get("vector", nn); f = np.empty(n, np.int32); me.loop_triangles.foreach_get("polygon_index", f)
    at = me.attributes; p = np.empty(len(me.polygons), np.int32); at["part"].data.foreach_get("value", p); lx = np.empty((2, L), np.float32); [at[n].data.foreach_get("value", lx[k]) for k, n in enumerate(("lx", "ly"))]; mi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("material_index", mi)
    ex = {}
    if "dh" in at: d = np.empty(len(me.vertices) * 3, np.float32); at["dh"].data.foreach_get("vector", d); ex["band"] = d.reshape(-1, 3)[vi]
    np.savez(os.path.join(W, "maps", name + ".npz"), tri=t.reshape(-1, 3), pos=P.reshape(-1, 3)[vi], uv=uv.reshape(-1, 2), nor=nn.reshape(-1, 3), part=p[f], lx=lx.T, mat=mi[f], **ex); print("dump", name, n, "tris", "mats", [m.name for m in me.materials])
band = np.load(os.path.join(W, "hoodie_band.npy")); a = top.data.attributes.new("dh", "FLOAT_VECTOR", "POINT"); d = np.full((len(top.data.vertices), 3), 9., np.float32); d[:len(band)] = band; a.data.foreach_set("vector", d.ravel())
br = O["eyebrow012"]; attr(br, 30); dump(br, "brow"); dump(top, "top_hi"); dump(bot, "bottom"); dump(hu, "skin")
# coarse hoodie inside the joined mesh: un-subdivide only part 1
bpy.ops.object.select_all(action="DESELECT"); lo = top.copy(); lo.data = top.data.copy(); lo.name = "top_lo"; sc.collection.objects.link(lo)
def coarsen(o):
    """exact inverse of one SUBSURF level: keep every second grid vertex, dissolve the rest; corner UVs stay untouched"""
    b = bmesh.new(); b.from_mesh(o.data); b.verts.ensure_lookup_table(); keep_ = {b.verts[0]}; st = [b.verts[0]]
    while st:
        v = st.pop()
        for e in v.link_edges:
            m_ = e.other_vert(v); far = [x for x in m_.link_edges if x is not e and not set(x.link_faces) & set(e.link_faces)]
            if m_.is_boundary: far = [x for x in m_.link_edges if x is not e and x.is_boundary] if e.is_boundary else []
            for x in far:
                q = x.other_vert(m_)
                if q not in keep_: keep_.add(q); st.append(q)
    cen = [v for v in b.verts if v not in keep_ and not any(e.other_vert(v) in keep_ for e in v.link_edges)]; print("coarsen", len(b.verts), "keep", len(keep_), "centres", len(cen), "expected", len(b.faces) // 4)
    assert len(cen) == len(b.faces) // 4
    bmesh.ops.dissolve_verts(b, verts=cen); bmesh.ops.dissolve_verts(b, verts=[v for v in b.verts if v not in keep_]); print("face sizes", {n: sum(len(f.verts) == n for f in b.faces) for n in {len(f.verts) for f in b.faces}}); b.to_mesh(o.data); b.free()
def sep(o, pred, name):
    n = o.copy(); n.data = o.data.copy(); n.name = name; sc.collection.objects.link(n)
    for x, inv in ((o, False), (n, True)):
        b = bmesh.new(); b.from_mesh(x.data); l = b.faces.layers.int["part"]; bmesh.ops.delete(b, geom=[f for f in b.faces if pred(f[l]) != inv], context="FACES"); b.to_mesh(x.data); b.free()
    return n
hd = sep(lo, lambda a: a == 1, "h_lo"); coarsen(hd); print("hoodie lo", len(hd.data.polygons))
bg = sep(lo, lambda a: a in (10, 11, 12), "b_lo"); m = bg.modifiers.new("u", "DECIMATE"); m.ratio = .42; only(bg); bpy.ops.object.modifier_apply(modifier="u"); only(lo, hd, bg); bpy.ops.object.join(); lo.data.polygons.foreach_set("use_smooth", [True] * len(lo.data.polygons)); dump(lo, "top_lo")
save("build.blend")
