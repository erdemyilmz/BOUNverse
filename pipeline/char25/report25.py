"""Measures the shipped GLBs -> build_report.json for manifest25.py final"""
import json, struct, pathlib
R = pathlib.Path(__file__).resolve().parents[2]; W = R / "experiments/nextgen/work/char25"; O = R / "frontend/public/campus/production/characters/v25"; b = (O / "student_male_01.glb").read_bytes(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n])
T = json.load(open(W / "out/tris.json")); rt = json.load(open(R / "experiments/nextgen/eval25/runtime_checks.json")); tex = []; off = 20 + n + 8
for i in j["images"]:
    v = j["bufferViews"][i["bufferView"]]; k = b[off + v.get("byteOffset", 0):][:48]; w, h = struct.unpack("<II", k[20:28]); tex.append({"name": i.get("name", "").replace(".png", ""), "size": [w, h], "download_bytes": v["byteLength"], "gpu_bytes_bc7_with_mips": int(w * h * 4 / 3)})
tb = sum(t["download_bytes"] for t in tex); gl = len(b)
r = {"extensions": j["extensionsRequired"], "lod_triangles": [sum(x) for x in T], "lod_draws": [5, 5, 5], "materials": [{"name": m["name"], "alpha_mode": m.get("alphaMode", "OPAQUE"), "double_sided": m.get("doubleSided", False)} for m in j["materials"]],
 "budgets": {"character_glb_bytes": gl, "textures_download_bytes": tb, "geometry_and_animation_bytes": gl - tb, "animation_library_glb_bytes": (O / "locomotion_25.glb").stat().st_size, "gpu_texture_bytes_estimate": sum(t["gpu_bytes_bc7_with_mips"] for t in tex), "triangles_by_part": [dict(zip(("top", "bottom", "skin", "eyes", "hair"), x)) for x in T], "cpu_ms_per_character_mixer_update": rt["cpuMsPerCharacterUpdate"], "textures": tex}}
json.dump(r, open(W / "build_report.json", "w"), indent=1); print(json.dumps({k: v for k, v in r["budgets"].items() if k != "textures"}, indent=0)); [print(t) for t in tex]; print(r["extensions"], "nodes", [x.get("name") for x in j["nodes"] if "lod" in x.get("name", "")][:16])
