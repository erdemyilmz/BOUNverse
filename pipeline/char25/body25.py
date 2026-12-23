"""Stage 1: original young adult male on the CC0 MakeHuman base mesh (MPFB), game_engine skeleton, garments fitted. -> body.blend"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bl25 import *
clear()
from bl_ext.user_default.mpfb.services.humanservice import HumanService as H
from bl_ext.user_default.mpfb.services.targetservice import TargetService as T
from bl_ext.user_default.mpfb.services.locationservice import LocationService as L
HEIGHT = 1.78
def make(h):
    return H.create_human(macro_detail_dict={"gender": 1.0, "age": .46, "muscle": .53, "weight": .47, "proportions": .62, "height": h,
        "cupsize": .5, "firmness": .5, "race": {"caucasian": .86, "asian": .09, "african": .05}}, detailed_helpers=True)
def bodyh(o):
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg).to_mesh(); z = [v.co.z for v in e.vertices]; return max(z) - min(z)
lo, hi = .3, .8
for _ in range(7):
    m = (lo + hi) / 2; o = make(m); h = bodyh(o); bpy.data.objects.remove(o)
    if h < HEIGHT: lo = m
    else: hi = m
o = make(m); o.name = "Human"
FACE = {  # an invented face: slightly long oval, gentle nose bridge hump, strong brows, soft jaw; no reference person
 "nose/nose-hump-incr": .34, "nose/nose-scale-vert-incr": .18, "nose/nose-point-width-incr": .16, "nose/nose-width2-incr": .15, "nose/nose-point-down": .14, "nose/nose-scale-depth-incr": .12,
 "head/head-oval": .35, "head/head-scale-horiz-decr": .12, "head/head-fat-decr": .10, "chin/chin-width-decr": .12, "chin/chin-bones-incr": .15, "chin/chin-height-incr": .10,
 "mouth/mouth-lowerlip-volume-incr": .18, "mouth/mouth-upperlip-volume-incr": .06, "mouth/mouth-scale-horiz-incr": .06, "mouth/mouth-angles-up": .14,
 "eyebrows/eyebrows-trans-down": .18, "eyebrows/eyebrows-trans-forward": .12, "forehead/forehead-temple-incr": .1,
 "cheek/l-cheek-bones-incr": .16, "cheek/r-cheek-bones-incr": .13, "cheek/l-cheek-volume-decr": .10, "cheek/r-cheek-volume-decr": .12,
 "eyes/l-eye-scale-decr": .08, "eyes/r-eye-scale-decr": .05, "eyes/l-eye-bag-incr": .16, "eyes/r-eye-bag-incr": .13, "eyes/l-eye-eyefold-down": .15, "eyes/r-eye-eyefold-down": .10,
 "eyes/l-eye-height2-decr": .12, "eyes/r-eye-height2-decr": .08, "ears/l-ear-wing-incr": .1, "ears/r-ear-wing-incr": .06,
 "asym/asym-nose-1-l": .2, "asym/asym-mouth-1-r": .2, "asym/asym-jaw-1-l": .15, "asym/asym-brown-1-r": .2, "asym/asym-eye-1-l": .15, "neck/neck-scale-horiz-incr": .1}
root = L.get_mpfb_data("targets")
for k, v in FACE.items():
    p = os.path.join(root, k + ".target.gz")
    if os.path.exists(p): T.load_target(o, p, weight=v, name=os.path.basename(k))
    else: print("missing target", k)
rig = H.add_builtin_rig(o, "game_engine"); rig.name = "Rig"
SYS = "makehuman_system_assets"
for pack, kind, name, typ in [("pants02", "clothes", "mindfront_male_trousers_1", "Clothes"), ("shoes02", "clothes", "punkduck_tennis_shoes", "Clothes"), (SYS, "clothes", "male_casualsuit02", "Clothes"),
        (SYS, "eyes", "high-poly", "Eyes"), (SYS, "eyelashes", "eyelashes01", "Eyelashes"), (SYS, "eyebrows", "eyebrow012", "Eyebrows"), (SYS, "teeth", "teeth_base", "Teeth"), (SYS, "hair", "short02", "Hair")]:
    c = H.add_mhclo_asset(dl(pack, kind, name), o, asset_type=typ, subdiv_levels=0, material_type="MAKESKIN"); c.name = name
    print(name, len(c.data.vertices), len(c.data.polygons), [m.name for m in c.modifiers])
H.set_character_skin(dl(SYS, "skins", "young_caucasian_male", "mhmat"), o, skin_type="MAKESKIN")
print("height", bodyh(o), "macro", m)
for b in rig.data.bones: print("BONE", b.name, b.parent and b.parent.name, [round(x, 3) for x in b.head_local], [round(x, 3) for x in b.tail_local])
save("body.blend")
shots("body", {**BODY, "face": ((-.25, -1.1, 1.66), (0, -.02, 1.65), 75)}, res=(520, 860))
