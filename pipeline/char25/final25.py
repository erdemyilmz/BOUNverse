"""Stage 7: final materials, three LODs on one skeleton, all clips. build.blend + tex/ -> out/student.gltf and out/locomotion.gltf"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from export25 import *
load("build.blend"); s = bpy.context.scene; s.render.fps = 30; O = bpy.data.objects; rig = O["Rig"]; T = os.path.join(W, "tex"); OUT = os.path.join(W, "out"); os.makedirs(OUT, exist_ok=True); rng = np.random.default_rng(5)
def material(n, col, nor=None, orm=None, rough=.5, mask=False, two=False):
    m = bpy.data.materials.new("student_" + n); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = 0; m.use_backface_culling = not two
    def tex(f, data): t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(os.path.join(T, f + ".png"), check_existing=True); t.image.colorspace_settings.name = "Non-Color" if data else "sRGB"; return t
    c = tex(col, False); nt.links.new(c.outputs[0], b.inputs["Base Color"])
    if mask: g = nt.nodes.new("ShaderNodeMath"); g.operation = "GREATER_THAN"; g.inputs[1].default_value = .38; nt.links.new(c.outputs[1], g.inputs[0]); nt.links.new(g.outputs[0], b.inputs["Alpha"])
    if nor: k = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(tex(nor, True).outputs[0], k.inputs["Color"]); nt.links.new(k.outputs[0], b.inputs["Normal"])
    if orm: q = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(tex(orm, True).outputs[0], q.inputs[0]); nt.links.new(q.outputs[1], b.inputs["Roughness"]); nt.links.new(q.outputs[2], b.inputs["Metallic"])
    return m
MT = {n: material(n, n + "_basecolor", n + "_normal", n + "_orm", two=n == "top") for n in ("top", "bottom", "skin")}; MT["eyes"] = material("eyes", "eyes_basecolor", rough=.09); MT["hair"] = material("hair", "hair_atlas", rough=.68, mask=True, two=True)
def only(*o): bpy.ops.object.select_all(action="DESELECT"); [x.select_set(True) for x in o]; bpy.context.view_layer.objects.active = o[0]
bones = {b.name for b in rig.data.bones}
def clean(o, m):
    [o.modifiers.remove(x) for x in list(o.modifiers)]; [o.data.attributes.remove(o.data.attributes[n]) for n in ("part", "lx", "ly", "dh") if n in o.data.attributes]
    for g in [g for g in o.vertex_groups if g.name not in bones]: o.vertex_groups.remove(g)
    o.data.materials.clear(); o.data.materials.append(m); o.data.polygons.foreach_set("material_index", [0] * len(o.data.polygons)); o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); return o
P = {"top": clean(O["top_lo"], MT["top"]), "bottom": clean(O["bottom"], MT["bottom"]), "skin": clean(O["skin"], MT["skin"]), "eyes": clean(O["high-poly"], MT["eyes"])}
hair, brow, lash = O["hair"], O["eyebrow012"], O["eyelashes01"]
def remap(o, f):
    u = o.data.uv_layers[0]; a = np.empty(len(o.data.loops) * 2, np.float32); u.data.foreach_get("uv", a); a = a.reshape(-1, 2); a[:] = f(a); u.data.foreach_set("uv", a.ravel()); u.name = "UVMap"
remap(hair, lambda a: a * [.75, 1]); remap(brow, lambda a: a * [.25, .25] + [.75, .75]); remap(lash, lambda a: a * [.25, .25] + [.75, .25])
CN = [(520, 3), (430, 4), (230, 4), (60, 4)]
HV = np.array([list(v.co) for v in hair.data.vertices]); HN = np.array([list(n.vector) for n in hair.data.corner_normals]); lv = np.array([l.vertex_index for l in hair.data.loops]); VN = np.zeros_like(HV); VN[lv] = HN; VU = np.zeros((len(HV), 2)); VU[lv] = [tuple(l.uv) for l in hair.data.uv_layers[0].data]
def cards(frac, widen, rows, name):
    V, N, U, F = [], [], [], []; b = 0
    for (n, seg), fr in zip(CN, frac):
        for _ in range(n):
            i = np.arange(b, b + 2 * (seg + 1)).reshape(-1, 2); b += 2 * (seg + 1)
            if rng.random() > fr: continue
            i = i[np.round(np.linspace(0, seg, rows if rows else seg + 1)).astype(int)]; k = len(V); c = HV[i].mean(1, keepdims=True); V += list((c + (HV[i] - c) * widen).reshape(-1, 3)); N += list(VN[i].reshape(-1, 3)); U += list(VU[i].reshape(-1, 2)); F += [(k + 2 * r, k + 2 * r + 1, k + 2 * r + 3, k + 2 * r + 2) for r in range(len(i) - 1)]
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], F); l = me.uv_layers.new(name="UVMap"); vi = [x.vertex_index for x in me.loops]; l.data.foreach_set("uv", np.array(U)[vi].ravel()); me.polygons.foreach_set("use_smooth", [True] * len(F)); me.normals_split_custom_set_from_vertices([tuple(n) for n in N]); o = bpy.data.objects.new(name, me); s.collection.objects.link(o); o.vertex_groups.new(name="head").add(list(range(len(V))), 1, "REPLACE"); return o
def dup(o, n): c = o.copy(); c.data = o.data.copy(); c.name = n; s.collection.objects.link(c); return c
LOD = [dict(top=1, bottom=1, skin=1, eyes=1), dict(top=.32, bottom=.58, skin=.32, eyes=.30), dict(top=.098, bottom=.22, skin=.10, eyes=.12)]; HC = [((1, 1, 1, 1), 1, 0), ((.55, .65, .55, .3), 1.35, 3), ((.24, .24, .16, 0), 2.1, 3)]; made = []; rep = []
for i, L in enumerate(LOD):
    objs = []
    for n, r in L.items():
        o = dup(P[n], f"student_lod{i}_{n}")
        if r < 1: m = o.modifiers.new("d", "DECIMATE"); m.ratio = r; m.use_collapse_triangulate = True; only(o); bpy.ops.object.modifier_apply(modifier="d")
        objs.append(o)
    h = cards(*HC[i], f"student_lod{i}_hair"); ex = [dup(lash, "l")] if i < 2 else []
    for o in ex + [h]: clean(o, MT["hair"])
    only(h, *ex); len(ex) and bpy.ops.object.join(); objs.append(h); tri = []
    for o in objs:
        only(o); bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4); bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False); un = sum(not v.groups for v in o.data.vertices)
        if un: print("UNWEIGHTED", o.name, un)
        md = o.modifiers.new("Armature", "ARMATURE"); md.object = rig; o.parent = rig; o.hide_render = False; o.data.calc_loop_triangles(); tri.append(len(o.data.loop_triangles))
    made += objs; rep.append(tri); print("LOD", i, dict(zip([o.name.split("_")[-1] for o in objs], tri)), "total", sum(tri))
acts, D = actions(rig); tracks(rig, acts); K = dict(export_format="GLTF_SEPARATE", use_selection=True, export_animation_mode="NLA_TRACKS", export_def_bones=False, export_optimize_animation_size=True, export_yup=True, export_skins=True, export_morph=False, export_force_sampling=True, export_frame_step=1, export_keep_originals=True, export_influence_nb=4)
only(rig, *made); bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "student.gltf"), **K); only(rig); bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "locomotion.gltf"), **K); json.dump(rep, open(os.path.join(OUT, "tris.json"), "w"))
p = os.path.join(OUT, "student.gltf"); g = json.load(open(p))
for m in g["materials"]:
    r = m["pbrMetallicRoughness"].get("metallicRoughnessTexture")
    if r: m["occlusionTexture"] = {"index": r["index"], "strength": .85}
    if m["name"].endswith("hair"): m["alphaMode"] = "MASK"; m["alphaCutoff"] = .38
json.dump(g, open(p, "w")); print("materials", [(m["name"], m.get("alphaMode"), m.get("doubleSided")) for m in g["materials"]], "images", [i["uri"][-40:] for i in g["images"]], "anims", len(g["animations"]), "skins", len(g["skins"]), "joints", {len(k["joints"]) for k in g["skins"]})
save("final.blend")
