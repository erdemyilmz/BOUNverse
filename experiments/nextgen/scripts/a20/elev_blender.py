"""Blender (-b --factory-startup --python elev_blender.py -- <glb> <out.png> <view> <yaw_deg> [<u_dir x> <u_dir z>]): orthographic
elevation of an architecture GLB in its own local frame. view: front (looking along -N of the facade) or side."""
import bpy, sys, math
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
glb, out, view = a[0], a[1], a[2]
nx, nz = float(a[3]), float(a[4])          # facade outward normal (x, z) in glTF frame
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
mn = Vector((1e9,) * 3); mx = Vector((-1e9,) * 3)
for o in objs:
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c); mn = Vector(map(min, mn, w)); mx = Vector(map(max, mx, w))
ctr = (mn + mx) / 2
# glTF (x, y, z) -> Blender (x, -z, y)
n = Vector((nx, -nz, 0)).normalized()
if view == "side":
    n = Vector((n.y, -n.x, 0))
cam = bpy.data.cameras.new("c"); cam.type = "ORTHO"; cam.ortho_scale = 48
co = bpy.data.objects.new("c", cam); bpy.context.scene.collection.objects.link(co)
co.location = ctr + n * 120; co.location.z = 11.0 + mn.z * 0 + (mn.z + 12.0) - mn.z  # centre at 12 m above base
co.location.z = 12.0
d = -n; co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
sc = bpy.context.scene; sc.camera = co
sc.render.engine = "BLENDER_EEVEE_NEXT"; sc.render.resolution_x = 2400; sc.render.resolution_y = 1500
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.85, 0.88, 0.92, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.9
sun = bpy.data.lights.new("s", "SUN"); sun.energy = 3.5; so = bpy.data.objects.new("s", sun); sc.collection.objects.link(so)
so.rotation_euler = (Vector((n.x * .6 - n.y * .5, n.y * .6 + n.x * .5, 0.75))).to_track_quat("Z", "Y").to_euler()
sc.view_settings.view_transform = "Standard"
sc.render.filepath = out; bpy.ops.render.render(write_still=True)
