"""Bakes anims.json onto the rig as actions; shared by the preview exporter and the final build."""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bl25 import *
import numpy as np
def actions(rig, names=None):
    D = json.load(open(os.path.join(W, "anims.json"))); bones = D["bones"]; rig.animation_data_create(); out = []
    for pb in rig.pose.bones: pb.rotation_mode = "QUATERNION"
    p = bones.index("pelvis"); M = np.array(rig.data.bones["pelvis"].matrix_local.to_3x3())
    for c in D["clips"]:
        if names and c["name"] not in names: continue
        old = bpy.data.actions.get(c["name"]);
        if old: bpy.data.actions.remove(old)
        a = bpy.data.actions.new(c["name"]); a.use_fake_user = True; rig.animation_data.action = a
        q = np.array(c["q"]); n = len(q); fr = np.arange(n) * bpy.context.scene.render.fps / c["fps"]; loc = np.array(c["root"]) @ M
        def curve(path, i, v, g):
            f = a.fcurves.new(path, index=i, action_group=g); f.keyframe_points.add(n); f.keyframe_points.foreach_set("co", np.stack([fr, v], 1).ravel()); f.keyframe_points.foreach_set("interpolation", [1] * n); f.update()
        for b, nm in enumerate(bones):
            if nm not in rig.pose.bones: continue
            for i in range(4): curve(f'pose.bones["{nm}"].rotation_quaternion', i, q[:, b, i], nm)
            if b == p:
                for i in range(3): curve(f'pose.bones["{nm}"].location', i, loc[:, i], nm)
        out.append(a)
    return out, D
def tracks(rig, acts):
    ad = rig.animation_data; ad.action = None
    for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)
    for a in acts: t = ad.nla_tracks.new(); t.name = a.name; s = t.strips.new(a.name, 0, a); t.mute = True
