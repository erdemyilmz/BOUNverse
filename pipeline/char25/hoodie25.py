"""Stage 2: hoodie. The CC0 MakeHuman long-sleeve top gives topology and UVs; it is loosened, lengthened and cloth-simulated over the body and jeans,
then a hood, rib bands, pocket and cords are modelled. rig.blend -> hoodie.blend (objects hoodie_sim = dense drape, Human, jeans)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bl25 import *
import bmesh, numpy as np, time
from mathutils import noise
load("rig.blend"); s = bpy.context.scene; rig = bpy.data.objects["Rig"]; hu = bpy.data.objects["Human"]; jeans = bpy.data.objects["mindfront_male_trousers_1"]
TAG, BEND, LOOSE = (os.environ.get("H25", "hoodie,9,.75").split(",") + [0])[:3]; BEND, LOOSE = float(BEND), float(LOOSE)
FR = int(sys.argv[sys.argv.index("--") + 1]) if len(sys.argv) > sys.argv.index("--") + 1 else 45
def only(o): bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
only(hu)                                                                                             # freeze the body shape and drop helper geometry
if hu.data.shape_keys:
    bpy.ops.object.shape_key_add(from_mix=True); k = hu.data.shape_keys.key_blocks
    for x in list(k)[:-1]: hu.shape_key_remove(x)
    hu.shape_key_remove(hu.data.shape_keys.key_blocks[0])
print([m.name for m in hu.modifiers])
for m in [m for m in hu.modifiers if m.type == "MASK"]:      # MPFB also masks the skin under clothes; the drape needs the whole body
    if m.name == "Hide helpers": bpy.ops.object.modifier_apply(modifier=m.name)
    else: hu.modifiers.remove(m)
top = bpy.data.objects["male_casualsuit02"]; bm = bmesh.new(); bm.from_mesh(top.data); seen = set(); parts = []
for f in bm.faces:
    if f in seen: continue
    st = [f]; seen.add(f); c = []
    while st:
        g = st.pop(); c.append(g)
        for e in g.edges:
            for h in e.link_faces:
                if h not in seen: seen.add(h); st.append(h)
    parts.append(c)
bmesh.ops.delete(bm, geom=min(parts, key=lambda c: max(v.co.z for g in c for v in g.verts)), context="FACES"); bm.verts.ensure_lookup_table()
B = {b.name: (np.array(b.head_local), np.array(b.tail_local)) for b in rig.data.bones}
def arm(p):          # distance along and foot point on the arm polyline shoulder-elbow-wrist
    sd = "l" if p[0] > 0 else "r"; a, e, w = B["upperarm_" + sd][0], B["lowerarm_" + sd][0], B["hand_" + sd][0]; L1 = np.linalg.norm(e - a); L2 = np.linalg.norm(w - e)
    def seg(a, b): t = np.clip(np.dot(p - a, b - a) / np.dot(b - a, b - a), 0, 1.12); q = a + t * (b - a); return np.linalg.norm(p - q), t, q
    d1, t1, q1 = seg(a, e); d2, t2, q2 = seg(e, w); return (d1, min(t1, 1) * L1, q1, L1 + L2) if d1 < d2 else (d2, L1 + t2 * L2, q2, L1 + L2)
dl_ = bm.verts.layers.deform.active; gi = {g.name: g.index for g in top.vertex_groups}
aw = lambda v: min(1, sum(v[dl_].get(gi[n], 0) for n in gi if n.startswith(("upperarm", "lowerarm", "hand"))))
hem0 = min(v.co.z for v in bm.verts); info = {}
for v in bm.verts:
    p = np.array(v.co); w = aw(v); d, along, q, LL = arm(p); n = np.array(v.normal); t = np.clip((p[2] - hem0) / (1.36 - hem0), 0, 1)
    tor = p.copy(); c = np.array([0, .02, p[2]]); r = p - c; tor = c + r * np.array([1 + LOOSE * (.09 * (1 - t ** 1.5)), 1 + LOOSE * (.16 * (1 - t ** 1.5)), 1]); tor[2] = hem0 - .08 + (p[2] - hem0) * (1 + .08 / (1.36 - hem0)) if p[2] < 1.36 else p[2]
    r = p - q; f = along / LL; loose = .002 + LOOSE * .024 * np.clip(f / .3, 0, 1) - .010 * (f > .97); am = q + r * (1 + loose / max(d, .03))
    v.co = Vector(tor * (1 - w) + am * w); info[v.index] = (w, f, p[2])
from mathutils.bvhtree import BVHTree
bvh = BVHTree.FromPolygons([v.co for v in hu.data.vertices], [p.vertices for p in hu.data.polygons]); st_ = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
def seat_w(co):        # 1 on the shoulders, fading over chest, back and upper arm: where a heavy sweatshirt rests on the body
    f = arm(np.array(co)); f = f[1] / f[3]; return float(st_((co.z - 1.26) / .16) * (st_(1.25 - f / .4) if abs(co.x) > .17 else 1))
for v in bm.verts:
    w = seat_w(v.co); loc, nrm_, _, _ = bvh.find_nearest(v.co)
    if w > 0 and loc: v.co = v.co.lerp(loc + nrm_ * .008, w)
me = bpy.data.meshes.new("hoodie_sim"); bm.to_mesh(me); bm.free(); h = bpy.data.objects.new("hoodie_sim", me); s.collection.objects.link(h)
for g in top.vertex_groups: h.vertex_groups.new(name=g.name)
only(h); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.pack_islands(margin=.008, rotate=False); bpy.ops.object.mode_set(mode="OBJECT")
sub = h.modifiers.new("sub", "SUBSURF"); sub.levels = 2; bpy.ops.object.modifier_apply(modifier="sub")
bm = bmesh.new(); bm.from_mesh(h.data); bd = [e for e in bm.edges if e.is_boundary]; bv = {v for e in bd for v in e.verts}
neck = [v for v in bv if v.co.z > 1.38 and abs(v.co.x) < .2]; hem = [v for v in bv if v.co.z < 1.0 and abs(v.co.x) < .3]; cuff = [v for v in bv if abs(v.co.x) > .4]; bm.verts.ensure_lookup_table(); print("rings", len(neck), len(hem), len(cuff))
from mathutils.kdtree import KDTree
def kd(vs):
    k = KDTree(len(vs)); [k.insert(v.co, v.index) for v in vs]; k.balance(); return k
kn, kh, kc = kd(neck), kd(hem), kd(cuff); pin, shr = {}, {}; band = {}
bm.normal_update()
for v in bm.verts:
    dn, dh, dc = kn.find(v.co)[2], kh.find(v.co)[2], kc.find(v.co)[2]; pin[v.index] = max(0, 1 - dn / .035); band[v.index] = (dn, dh, dc)
    if dc < .05: pin[v.index] = max(pin[v.index], .35 * (1 - dc / .05) + .15)
    pin[v.index] = max(pin[v.index], .22 * seat_w(v.co) ** 2)
    shr[v.index] = max(np.clip((.060 - dh) / .012, 0, 1) * .75, np.clip((.060 - dc) / .012, 0, 1) * .8)
gp = h.vertex_groups.new(name="pin"); gs = h.vertex_groups.new(name="shrink")
for i, w in pin.items():
    if w > 0: gp.add([i], float(w), "REPLACE")
for i, w in shr.items():
    if w > 0: gs.add([i], float(w), "REPLACE")
np.save(os.path.join(W, "hoodie_band.npy"), np.array([band[i] for i in range(len(band))]))
def coll(o, t, fr):
    m = o.modifiers.new("coll", "COLLISION"); o.collision.thickness_outer = t; o.collision.cloth_friction = fr; o.collision.damping = .5
for o in (hu, jeans):
    for m in list(o.modifiers):
        if m.type == "ARMATURE": m.show_viewport = False
coll(hu, .004, 8); coll(jeans, .003, 10)
c = h.modifiers.new("cloth", "CLOTH"); q = c.settings; q.quality = 6; q.mass = .32; q.tension_stiffness = q.compression_stiffness = 40; q.shear_stiffness = 8; q.bending_stiffness = BEND; q.bending_damping = 1; q.tension_damping = q.compression_damping = 8; q.air_damping = 1.5
q.vertex_group_mass = "pin"; q.pin_stiffness = 1; q.vertex_group_shrink = "shrink"; q.shrink_min = 0; q.shrink_max = .32
k = c.collision_settings; k.collision_quality = 2; k.distance_min = .003; k.use_self_collision = False; k.self_distance_min = .0025
c.point_cache.frame_start = 1; c.point_cache.frame_end = FR; t0 = time.time()
for f in range(1, FR + 1): s.frame_set(f)
print("sim", len(h.data.vertices), "verts", round(time.time() - t0, 1), "s")
only(h); bpy.ops.object.modifier_apply(modifier="cloth"); BN = np.load(os.path.join(W, "hoodie_band.npy")) if False else np.array([band[i] for i in range(len(band))])
bm = bmesh.new(); bm.from_mesh(h.data); bm.verts.ensure_lookup_table(); bw = {i: float(np.clip((.066 - min(BN[i, 1], BN[i, 2])) / .012, 0, 1)) for i in range(len(BN)) if min(BN[i, 1], BN[i, 2]) < .066}       # ribbed hem and cuffs are flat bands
for it in range(60):
    new = {i: sum((e.other_vert(bm.verts[i]).co for e in (([x for x in bm.verts[i].link_edges if x.is_boundary]) or bm.verts[i].link_edges)), Vector()) / len([x for x in bm.verts[i].link_edges if x.is_boundary] or bm.verts[i].link_edges) for i in bw}
    for i, p in new.items(): bm.verts[i].co = bm.verts[i].co.lerp(p, .5 * bw[i])
bm.to_mesh(h.data); bm.free(); h.data.polygons.foreach_set("use_smooth", [True] * len(h.data.polygons)); h.data.materials.clear()
m = bpy.data.materials.new("hoodie"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.27, .28, .3, 1); m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .9; h.data.materials.append(m)
bpy.data.objects.remove(top); save(TAG + ".blend")
sm = h.modifiers.new("s", "SUBSURF"); sm.levels = sm.render_levels = 1
shots(TAG, {"front": ((-.6, -2.6, 1.35), (0, 0, 1.18), 60), "side": ((2.6, -.4, 1.35), (0, 0, 1.18), 60), "back": ((.6, 2.6, 1.35), (0, 0, 1.18), 60)}, res=(700, 640))
