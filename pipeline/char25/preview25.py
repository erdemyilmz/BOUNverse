"""Preliminary stand-in for integration: fitted CC0/CC BY garments on the final skeleton with the final clip names. -> preview glb"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from export25 import *
load("rig.blend"); s = bpy.context.scene; s.render.fps = 30; rig = bpy.data.objects["Rig"]; h = bpy.data.objects["Human"]
bpy.context.view_layer.objects.active = h
if h.data.shape_keys:
    bpy.ops.object.shape_key_add(from_mix=True); k = h.data.shape_keys.key_blocks
    for x in list(k)[:-1]: h.shape_key_remove(x)
    h.shape_key_remove(h.data.shape_keys.key_blocks[0])
for m in [m for m in h.modifiers if m.type == "MASK"]: bpy.ops.object.modifier_apply(modifier=m.name)
for o in [o for o in bpy.data.objects if o.type == "MESH"]:
    if o.name in ("bg25",): bpy.data.objects.remove(o); continue
    o.data.materials.clear(); m = bpy.data.materials.new("stand_in_" + o.name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*{"Human": (.55, .36, .27), "mindfront_male_trousers_1": (.05, .09, .18), "male_casualsuit02": (.17, .22, .19), "short02": (.03, .02, .012)}.get(o.name, (.6, .6, .6)), 1); b.inputs["Roughness"].default_value = .8; o.data.materials.append(m)
acts, D = actions(rig); tracks(rig, acts)
bpy.ops.object.select_all(action="DESELECT")
for o in bpy.data.objects:
    if o.type in ("MESH", "ARMATURE"): o.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.join(W, "preview.glb"), use_selection=True, export_animation_mode="NLA_TRACKS", export_def_bones=False, export_optimize_animation_size=True, export_yup=True, export_skins=True, export_morph=False, export_texcoords=False, export_force_sampling=True, export_frame_step=1)
