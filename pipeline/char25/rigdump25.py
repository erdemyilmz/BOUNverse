"""Adds the backpack bone and hand sockets to the skeleton and dumps the rest pose for the retargeter. body.blend -> rig.blend, rig.json"""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bl25 import *
load("body.blend"); rig = bpy.data.objects["Rig"]; bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT"); eb = rig.data.edit_bones
def add(n, p, h, t):
    b = eb.get(n) or eb.new(n); b.parent = eb[p]; b.head = h; b.tail = t; b.roll = 0; b.use_deform = True
add("backpack", "spine_03", (0, .11, 1.40), (0, .11, 1.20))           # hangs from the shoulder straps
for s in "lr":
    h, m = eb["hand_" + s], eb["middle_01_" + s]
    add("socket_hand_" + s, "hand_" + s, h.head.lerp(m.head, .85), h.head.lerp(m.head, .85) + (m.head - h.head).normalized() * .05)
bpy.ops.object.mode_set(mode="OBJECT")
o = bpy.data.objects["Human"]; dg = bpy.context.evaluated_depsgraph_get(); e = bpy.data.objects["punkduck_tennis_shoes"].evaluated_get(dg)
S = [e.matrix_world @ v.co for v in e.data.vertices]; L = [p for p in S if p.x > 0 and p.z < .03]
json.dump({"bones": [{"name": b.name, "parent": b.parent.name if b.parent else None, "head": list(b.head_local), "tail": list(b.tail_local), "m": [list(r) for r in b.matrix_local.to_3x3()]} for b in rig.data.bones],
  "sole": {"zmin": min(p.z for p in S), "heel_y": max(p.y for p in L), "toe_y": min(p.y for p in L), "x0": min(p.x for p in L), "x1": max(p.x for p in L)}}, open(os.path.join(W, "rig.json"), "w"))
print(json.load(open(os.path.join(W, "rig.json")))["sole"]); save("rig.blend")
