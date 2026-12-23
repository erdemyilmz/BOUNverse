"""Writes characters/v25/manifest.json from the retarget output plus (when present) the measured build report. python manifest25.py [preliminary|final]"""
import json, sys, pathlib, hashlib, datetime
R = pathlib.Path(__file__).resolve().parents[2]; W = R / "experiments/nextgen/work/char25"; O = R / "frontend/public/campus/production/characters/v25"; st = sys.argv[1]
A = json.load(open(W / "anims.json")); rig = json.load(open(W / "rig.json")); final = st == "final"; rep = json.load(open(W / "build_report.json")) if final else None
f = lambda p: {"url": p, "bytes": (O / p).stat().st_size, "sha256": hashlib.sha256((O / p).read_bytes()).hexdigest()}
FADE = {"idle": .25, "walk": .2, "jog": .2, "sprint": .18, "walk_back": .22, "strafe_left": .2, "strafe_right": .2, "idle_shift": .35, "look_around": .35, "jump_start": .08, "jump_rise": .06, "fall_loop": .18, "land": .06, "turn_left_90": .12, "turn_right_90": .12, "turn_left_180": .12, "turn_right_180": .12}
RANGE = {"walk": [.7, 2.1], "jog": [2.1, 3.9], "sprint": [3.9, 6.5], "walk_back": [.4, 1.3], "strafe_left": [.35, 1.1], "strafe_right": [.35, 1.1]}
clips = []
for c in A["clips"]:
    n = c["name"]; d = {"name": n, "duration_s": round((c["frames"] - 1) / c["fps"], 4), "loop": c["loop"], "fade_in_s": FADE[n], "source": c["source"], "foot_contacts_s": c["contacts"]}
    if n in RANGE: d |= {"authored_speed_mps": c["speed_mps"], "stride_length_m": c["stride_m"], "direction_local": {"walk_back": [0, 0, -1], "strafe_left": [1, 0, 0], "strafe_right": [-1, 0, 0]}.get(n, [0, 0, 1]), "recommended_speed_range_mps": RANGE[n], "phase0": "left foot strike", "residual_slide_mps": {"left": c["slide"]["l"][0], "right": c["slide"]["r"][0]}}
    if "yaw_degrees" in c: d |= {"yaw_degrees": c["yaw_degrees"], "yaw_curve_deg_30fps": c["yaw_curve_deg"], "yaw_sign": "positive = counter-clockwise seen from above = +rotation.y"}
    if "takeoff_time" in c: d["takeoff_time_s"] = c["takeoff_time"]
    clips.append(d)
lod = [0, 9, 25]
M = {"schema": "bounverse.character.v25", "version": "25A", "status": st, "generated": datetime.date.today().isoformat(), "id": "student_male_01",
 "stability": "Skeleton (bone names, hierarchy, rest pose), clip names, node names, axes and scale are frozen as of the preliminary contract. " + ("Final." if final else "Meshes, textures, materials, file sizes, clip durations and speeds may still change; read durations and speeds from this file."),
 "units": "metres", "axes": {"up": "+Y", "forward": "+Z", "character_left": "+X"}, "origin": "ground, between the feet; soles touch y=0 in every grounded clip",
 "height_m": {"barefoot": 1.78, "with_shoes_and_hair": 1.82}, "suggested_capsule": {"radius_m": .3, "total_height_m": 1.8},
 "files": {"character": f("student_male_01.glb") if final else {"url": "student_male_01.glb", "pending": True}, **({"animations_only": f("locomotion_25.glb")} if final else {"stand_in": f("preview/student_male_01_preview.glb")})},
 "requires": {"gltf_extensions": rep["extensions"] if final else ["EXT_meshopt_compression", "KHR_mesh_quantization"], "decoders": ["MeshoptDecoder"] + (["KTX2Loader"] if final else []), "three_revision_tested": "0.182.0"},
 "skeleton": {"root": "Root", "motion_bone": "pelvis", "bone_count": len(rig["bones"]), "bones": [{"name": b["name"], "parent": b["parent"]} for b in rig["bones"]], "attachments": {"backpack": "backpack", "right_hand": "socket_hand_r", "left_hand": "socket_hand_l"}, "max_influences_per_vertex": 4},
 "lods": [{"node_suffix": f"_lod{i}", "min_distance_m": lod[i], **({"triangles": rep["lod_triangles"][i], "draw_calls": rep["lod_draws"][i]} if final else {})} for i in range(3)],
 "clips": clips,
 "blending": {"locomotion": "1D blend by ground speed between idle, walk, jog and sprint; share one normalised phase between walk, jog and sprint (all start at left foot strike)", "time_scale": "ground speed / blended authored_speed_mps, clamp 0.7..1.35", "root_motion": "none; the controller owns position, height and yaw", "jump": "jump_start -> (takeoff_time_s) jump_rise -> fall_loop -> land"},
 "credits": ["Jeans: 'M_Trousers_01' by Mindfront, CC BY 4.0 (makehumancommunity.org), modified", "Sneakers: 'Running shoes' by punkduck, CC BY 3.0 (makehumancommunity.org), modified", "Socks: from 'Tennis shoes' by punkduck, CC BY 3.0 (makehumancommunity.org), modified", "Motion: The 100STYLE Dataset - Ian Mason, CC BY 4.0, retargeted", "Motion: CMU Graphics Lab Motion Capture Database (mocap.cs.cmu.edu), created with funding from NSF EIA-0196217", "Body, skin and eyes: MakeHuman community assets, CC0"]}
if final: M |= {"budgets": rep["budgets"], "materials": rep["materials"]}
(O / "manifest.json").write_text(json.dumps(M, indent=1), encoding="utf-8"); print("manifest", st, len(clips), "clips")
