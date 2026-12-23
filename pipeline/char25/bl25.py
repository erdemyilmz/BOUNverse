"""Shared Blender helpers for the v25 character build. Run every stage through run25.sh (isolated Blender profile with MPFB)."""
import bpy, os, math, glob
from mathutils import Vector
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W = os.path.join(REPO, "experiments", "nextgen", "work", "char25")
DL = os.path.join(W, "dl")
def dl(pack, kind, name, ext="mhclo"):
    r = glob.glob(os.path.join(DL, pack, "x", kind, name, "*." + ext)); assert r, (pack, kind, name); return r[0]
def clear():
    bpy.ops.wm.read_homefile(use_empty=True)
    import addon_utils
    addon_utils.enable("bl_ext.user_default.mpfb")
def save(name): bpy.ops.wm.save_as_mainfile(filepath=os.path.join(W, name))
def load(name): bpy.ops.wm.open_mainfile(filepath=os.path.join(W, name))
def world(strength=.5):
    w = bpy.data.worlds.get("prev") or bpy.data.worlds.new("prev"); bpy.context.scene.world = w; w.use_nodes = True
    n = w.node_tree.nodes; bg = n["Background"]
    env = glob.glob(os.path.join(REPO, "frontend/public/campus/production/lighting/**/*.hdr"), recursive=True)
    if env and not any(x.type == "TEX_ENVIRONMENT" for x in n):
        t = n.new("ShaderNodeTexEnvironment"); t.image = bpy.data.images.load(env[0]); w.node_tree.links.new(t.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = strength
def light(name, loc, target, energy, size):
    d = bpy.data.lights.new(name, "AREA"); d.energy = energy; d.size = size
    o = bpy.data.objects.new(name, d); bpy.context.scene.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
def shots(prefix, views, res=(700, 1100), samples=24, engine="BLENDER_EEVEE_NEXT", bg=(.45, .47, .5)):
    """views: {name: (camera xyz, target xyz, lens mm)}; Blender axes, character faces -Y."""
    s = bpy.context.scene; s.render.engine = engine; s.render.resolution_x, s.render.resolution_y = res
    s.view_settings.view_transform = "AgX"; s.render.film_transparent = False
    if engine.startswith("BLENDER_EEVEE"): s.eevee.taa_render_samples = samples; s.eevee.use_raytracing = False
    world(.35)
    if "key25" not in bpy.data.objects:
        light("key25", (-2.2, -3, 3.2), (0, 0, 1.2), 160, 1.5); light("rim25", (2.5, 2.5, 2.8), (0, 0, 1.2), 120, 1.2)
    if "bg25" not in bpy.data.objects:
        me = bpy.data.meshes.new("bg25"); me.from_pydata([(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)], [], [(0, 1, 2, 3)])
        g = bpy.data.objects.new("bg25", me); s.collection.objects.link(g); m = bpy.data.materials.new("bg25"); m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*bg, 1); me.materials.append(m)
    c = bpy.data.objects.get("cam25")
    if not c: c = bpy.data.objects.new("cam25", bpy.data.cameras.new("cam25")); s.collection.objects.link(c)
    s.camera = c; c.data.sensor_width = 36; c.data.sensor_fit = "HORIZONTAL"; c.data.clip_start = .01
    os.makedirs(os.path.join(W, "prev"), exist_ok=True)
    for n, (p, t, lens) in views.items():
        c.location = p; c.rotation_euler = (Vector(t) - Vector(p)).to_track_quat("-Z", "Y").to_euler(); c.data.lens = lens
        s.render.filepath = os.path.join(W, "prev", f"{prefix}_{n}.png"); bpy.ops.render.render(write_still=True)
BODY = {"front": ((0, -5, 1.1), (0, 0, .9), 70), "side": ((5, 0, 1.1), (0, 0, .9), 70), "back": ((0, 5, 1.1), (0, 0, .9), 70)}
