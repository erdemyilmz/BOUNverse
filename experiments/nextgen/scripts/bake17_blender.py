"""Runs inside Blender (blender -b --factory-startup --python bake17_blender.py -- job.json).
Bakes, per target, two Cycles DIFFUSE passes without albedo into the target's lightmap UVs:
  sky   = DIRECT light from the sun-free sky only (sun lamp hidden): occluded skylight
  bounce= INDIRECT light with sun lamp + sky: every interreflection (building <-> building <-> ground)
Direct sunlight is never baked; the app keeps it real-time. Output: <out>/<name>_{sky,bounce}.npy (float32, H x W x 3,
row 0 = top, values = irradiance / pi as Cycles reports it)."""
import json
import math
import sys
import time

import bpy
import numpy as np

job = json.load(open(sys.argv[sys.argv.index("--") + 1]))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
pr = bpy.context.preferences.addons["cycles"].preferences
pr.compute_device_type = "OPTIX"; pr.get_devices()
for d in pr.devices:
    d.use = d.type == "OPTIX"
sc.cycles.device = "GPU"
cy = sc.cycles
cy.max_bounces = 8; cy.diffuse_bounces = 6; cy.glossy_bounces = 2; cy.transmission_bounces = 0; cy.volume_bounces = 0
cy.transparent_max_bounces = 8; cy.caustics_reflective = False; cy.caustics_refractive = False
cy.sample_clamp_indirect = 8.0
cy.use_light_tree = True


def b(v):                      # campus local (three, Y up) -> Blender (Z up)
    v = np.asarray(v, np.float64)
    return np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1)


def material(name, rough=.9, glass=False):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    bs = nt.nodes["Principled BSDF"]; bs.inputs["Roughness"].default_value = rough
    if glass:
        bs.inputs["Base Color"].default_value = (.02, .02, .025, 1); bs.inputs["Roughness"].default_value = .05
    else:
        at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "albedo"; at.attribute_type = "GEOMETRY"
        nt.links.new(at.outputs["Color"], bs.inputs["Base Color"])
    return m


def mesh_obj(name, P, I, N=None, UV=None, ALB=None, mat=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(b(P).tolist(), [], I.tolist())
    if UV is not None:
        uvl = me.uv_layers.new(name="lm")
        uv = UV[I.reshape(-1)].copy(); uv[:, 1] = 1 - uv[:, 1]
        uvl.data.foreach_set("uv", uv.reshape(-1))
    if ALB is not None:
        ca = me.color_attributes.new("albedo", "FLOAT_COLOR", "POINT")
        ca.data.foreach_set("color", np.concatenate([ALB, np.ones((len(ALB), 1))], 1).astype(np.float32).reshape(-1))
    if N is not None and np.abs(N).sum() > 0:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.normals_split_custom_set_from_vertices(b(N).tolist())
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    return ob


t0 = time.time()
targets = {}
for t in job["targets"]:
    z = np.load(t["npz"])
    ob = mesh_obj(t["name"], z["P"], z["I"], z["N"], z["UV"], z["ALB"], material(t["name"] + "_m"))
    targets[t["name"]] = (ob, t)
    t["_extra"] = []
    if len(z["GP"]):
        t["_extra"].append(mesh_obj(t["name"] + "_glass", z["GP"], z["GI"], mat=material(t["name"] + "_glass_m", glass=True)))
    if "SP" in z.files and len(z["SP"]):         # small parts borrowing a surface's lightmap: occlude and bounce, not baked
        t["_extra"].append(mesh_obj(t["name"] + "_small", z["SP"], z["SI"], ALB=z["SALB"], mat=material(t["name"] + "_small_m")))
for o in job.get("glb_occluders", []):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=o["path"])
    for ob in set(bpy.data.objects) - before:
        if ob.parent is None:
            ob.location = ob.location + __import__("mathutils").Vector(b(o["position"]).tolist())
print(f"scene built in {time.time()-t0:.0f} s, {len(bpy.data.objects)} objects", flush=True)

# world: sun-free sky in Blender's equirect convention
w = bpy.data.worlds.new("sky"); sc.world = w; w.use_nodes = True; nt = w.node_tree
env = nt.nodes.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(job["sky"])
bg = nt.nodes["Background"]; bg.inputs["Strength"].default_value = job["env_strength"]
nt.links.new(env.outputs["Color"], bg.inputs["Color"])
w.cycles.sampling_method = "MANUAL"; w.cycles.sample_map_resolution = 1024
# sun lamp (real-time in the app; used here only as the source of bounced light)
ld = bpy.data.lights.new("sun", "SUN"); ld.energy = job["sun_strength"]; ld.color = job["sun_color"]; ld.angle = math.radians(.53)
sun = bpy.data.objects.new("sun", ld); sc.collection.objects.link(sun)
d = np.array(job["sun_dir_blender"], float); d /= np.linalg.norm(d)
sun.rotation_mode = "QUATERNION"
sun.rotation_quaternion = __import__("mathutils").Vector((0, 0, 1)).rotation_difference(__import__("mathutils").Vector(d.tolist()))

for name, (ob, t) in targets.items():
    res = t["res"]
    for other, (o2, t2) in targets.items():
        hide = other != name and t2.get("group") == t.get("group")        # other LODs of the same asset
        o2.hide_render = hide
        for x in t2["_extra"]:
            x.hide_render = hide
    img = bpy.data.images.new(name + "_lm", res, res, float_buffer=True, alpha=False)
    m = ob.active_material; tn = m.node_tree.nodes.new("ShaderNodeTexImage"); tn.image = img; m.node_tree.nodes.active = tn
    bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bk = sc.render.bake; bk.use_pass_color = False; bk.margin = 8; bk.margin_type = "EXTEND"; bk.target = "IMAGE_TEXTURES"
    for passname, filt, sun_on, spp in (("sky", {"DIRECT"}, False, job["spp_sky"]), ("bounce", {"INDIRECT"}, True, job["spp_bounce"])):
        sun.hide_render = not sun_on
        cy.samples = spp
        t1 = time.time()
        bpy.ops.object.bake(type="DIFFUSE", pass_filter=filt, use_clear=True)
        a = np.empty(res * res * 4, np.float32); img.pixels.foreach_get(a)
        a = a.reshape(res, res, 4)[::-1, :, :3]
        np.save(f'{job["out"]}/{name}_{passname}.npy', a)
        print(f"{name} {passname}: {spp} spp, {time.time()-t1:.0f} s, mean {a.mean():.4f}", flush=True)
    # validity: texels that see the INSIDE of geometry (wall continuing under a quoin, faces buried in other faces)
    # are marked by baking light emitted from back faces only; post17 discards them and fills from visible texels
    inside = bpy.data.materials.get("_inside")
    if inside is None:
        inside = bpy.data.materials.new("_inside"); inside.use_nodes = True; nt2 = inside.node_tree; nt2.nodes.clear()
        geo = nt2.nodes.new("ShaderNodeNewGeometry"); em = nt2.nodes.new("ShaderNodeEmission"); df = nt2.nodes.new("ShaderNodeBsdfDiffuse")
        df.inputs["Color"].default_value = (0, 0, 0, 1); mx = nt2.nodes.new("ShaderNodeMixShader"); o = nt2.nodes.new("ShaderNodeOutputMaterial")
        nt2.links.new(geo.outputs["Backfacing"], mx.inputs[0]); nt2.links.new(df.outputs[0], mx.inputs[1]); nt2.links.new(em.outputs[0], mx.inputs[2])
        nt2.links.new(mx.outputs[0], o.inputs[0])
        inside.cycles.emission_sampling = "FRONT_BACK"
    inside_t = inside.copy(); itn = inside_t.node_tree.nodes.new("ShaderNodeTexImage"); itn.image = img; inside_t.node_tree.nodes.active = itn
    [n for n in inside_t.node_tree.nodes if n.type == "BSDF_DIFFUSE"][0].inputs["Color"].default_value = (1, 1, 1, 1)
    black = bpy.data.materials.get("_black")
    if black is None:
        black = bpy.data.materials.new("_black"); black.use_nodes = True; black.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0, 0, 0, 1)
    own = {ob.name} | {x.name for x in t["_extra"]}          # geometry with known winding: the target and its own parts
    saved = {}
    for o2 in bpy.data.objects:
        if o2.type == "MESH":
            saved[o2.name] = [s.material for s in o2.material_slots]
            for s in o2.material_slots:
                s.link = "OBJECT"; s.material = inside_t if o2 is ob else (inside if o2.name in own else black)
    bg.inputs["Strength"].default_value = 0.0; sun.hide_render = True; cy.samples = 64; t1 = time.time()
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT"}, use_clear=True)
    a = np.empty(res * res * 4, np.float32); img.pixels.foreach_get(a)
    np.save(f'{job["out"]}/{name}_inside.npy', a.reshape(res, res, 4)[::-1, :, 0])
    for o2 in bpy.data.objects:
        if o2.name in saved:
            for s, mm in zip(o2.material_slots, saved[o2.name]):
                s.material = mm; s.link = "DATA"
    bg.inputs["Strength"].default_value = job["env_strength"]
    print(f"{name} validity: {time.time()-t1:.0f} s", flush=True)
    if job.get("ao_distance"):                    # short-range contact occlusion (micro detail the lightmap texels cannot hold)
        sc.world.light_settings.distance = job["ao_distance"]; cy.samples = job.get("spp_ao", 256); t1 = time.time()
        bpy.ops.object.bake(type="AO", use_clear=True)
        a = np.empty(res * res * 4, np.float32); img.pixels.foreach_get(a)
        np.save(f'{job["out"]}/{name}_ao.npy', a.reshape(res, res, 4)[::-1, :, 0])
        print(f"{name} ao {job['ao_distance']} m: {time.time()-t1:.0f} s", flush=True)
print("done", flush=True)
