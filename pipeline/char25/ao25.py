"""Stage 5b: ambient occlusion baked into the final atlases (Cycles). build.blend -> maps/ao_<atlas>.png"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bl25 import *
load("build.blend"); sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = 48; O = bpy.data.objects
pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "OPTIX"; pr.get_devices(); [setattr(d, "use", d.type == "OPTIX") for d in pr.devices]; sc.cycles.device = "GPU"
O["top"].hide_render = True; sc.world = sc.world or bpy.data.worlds.new("w"); sc.world.light_settings.distance = .25; sc.render.bake.margin = 6
for o in sc.objects:
    if o.name in ("hair",): o.hide_render = True
for n in ("top_lo", "bottom", "skin"):
    o = O[n]; im = bpy.data.images.new("ao_" + n, 1024, 1024)
    for i, m in enumerate(o.data.materials):
        m = o.data.materials[i] = m.copy(); nt = m.node_tree; t = nt.nodes.new("ShaderNodeTexImage"); t.image = im; nt.nodes.active = t
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.bake(type="AO"); im.filepath_raw = os.path.join(W, "maps", f"ao_{n}.png"); im.file_format = "PNG"; im.save(); print("baked", n)
