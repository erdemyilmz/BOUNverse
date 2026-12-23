"""Motion check: contact sheet of clips on a given .blend. run25.sh filmstrip25.py <blend> <prefix> clip,clip [side|front|back34]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from export25 import *
a = sys.argv[sys.argv.index("--") + 1:]; load(a[0]); s = bpy.context.scene; s.render.fps = 30; rig = bpy.data.objects["Rig"]; acts, D = actions(rig, a[2].split(","))
for o in bpy.data.objects:
    if o.name == "male_casualsuit02": o.hide_render = False
view = {"side": (4.2, 0, 1.0), "front": (0, -4.2, 1.1), "back34": (2.2, 3.6, 1.5)}[a[3] if len(a) > 3 else "side"]
for act in acts:
    rig.animation_data.action = act; n = int(act.frame_range[1]); k = 8
    for i in range(k): s.frame_set(round(i * n / k)); shots(f"{a[1]}_{act.name}", {f"{i}": (view, (0, 0, .92), 72)}, res=(300, 400), samples=6)
