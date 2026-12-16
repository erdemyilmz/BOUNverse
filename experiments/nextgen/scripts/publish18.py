"""Publish Step 18A to frontend/public/campus/production/ (schema stays bounverse.production.v1; 18A fields are
additive). Everything goes to new v18 paths; the 16A/17A files are left untouched and the 17A manifest is saved as
manifest.v17.json.
  ground/v18/guney_ground_lod{0,1}.glb       support-conformed visual ground (+ curbs, skirts), lightmap UVs on TEXCOORD_2
  lightmaps/v18/*.hdr + lightmaps.json       rebake with production-daylight-v1 numbers (buildings keep their v17 GLBs)
  lighting/v18/sky_sunfree.hdr + lighting.json
  library/<category>/v18/*.glb               trees (same ids as 17A where the app already refers to them) + new variants
  library/ground_veg/v18/*.glb + textures/   grass / ground-vegetation library (shared atlas, GPU instancing)
  decals/v18/guney_decals_lod{0,1}.glb + textures/
  licenses18.json, LICENSES.md (appended)"""
import datetime
import json
import shutil

from common_ng import NG, CAMPUS
import publish16 as P16
import publish17 as P17

PUB = CAMPUS / "production"; BK = NG / "work/bake18"; LIB = NG / "work/v18/library"
sha = P16.sha; cp = P16.cp

# 18A trees -> manifest ids. The app refers to stonepine_a/b/c, plane_a/b and cypress_procedural by id, so the new
# models take those ids (drop-in); other variants are new ids.
TREE_IDS = {"stonepine18_a": "stonepine_a", "stonepine18_b": "stonepine_b", "stonepine18_c": "stonepine_c", "stonepine18_young": "stonepine_young",
            "plane18_a": "plane_a", "plane18_b": "plane_b", "plane18_old": "plane_old", "plane18_young": "plane_young",
            "cypress18_a": "cypress_procedural", "cypress18_b": "cypress_b", "cypress18_c": "cypress_c",
            "broadleaf18_a": "broadleaf_a", "broadleaf18_b": "broadleaf_b", "broadleaf18_young": "broadleaf_young"}
BARK = {"tree_stonepine": "pine_bark", "tree_plane": "bark_platanus", "tree_cypress": "metasequoia_bark", "tree_broadleaf": "chinese_hackberry_bark"}
LEAF = {"tree_stonepine": "Poly Haven pine_tree_01 twig maps (https://polyhaven.com/a/pine_tree_01)",
        "tree_plane": "ambientCG LeafSet027 (https://ambientcg.com/view?id=LeafSet027), recoloured to summer green",
        "tree_cypress": "ambientCG LeafSet019 (https://ambientcg.com/view?id=LeafSet019)",
        "tree_broadleaf": "ambientCG LeafSet024 (https://ambientcg.com/view?id=LeafSet024)"}
VEG_CAT = {"lawn_short": "grass", "grass_long": "grass", "grass_dry": "grass", "clover": "grass", "weed_dandelion": "weed", "weed_lanceolate": "weed",
           "shrub_low": "shrub_low", "ground_cover": "ground_cover", "litter_plane": "litter", "litter_mixed": "litter", "litter_needles": "litter"}


def copy_with_textures(src_glb, rel_glb, tex_dir_src, rel_tex_dir, done):
    f = cp(src_glb, rel_glb)
    if rel_tex_dir not in done:
        for t in sorted(tex_dir_src.iterdir()):
            if t.suffix in (".png", ".json"):
                cp(t, f"{rel_tex_dir}/{t.name}")
        done.add(rel_tex_dir)
    return f


def main():
    man = json.loads((PUB / "manifest.json").read_text(encoding="utf-8"))
    if man.get("step") == "17A":
        shutil.copy2(PUB / "manifest.json", PUB / "manifest.v17.json")
    lm17 = json.load(open(PUB / "lightmaps/v17/lightmaps.json"))
    sky = json.load(open(BK / "sky.json"))
    entries = []

    def lightmap(stem, aid, lod, mats, glbsha):
        f = cp(BK / f"{stem}_lightmap.hdr", f"lightmaps/v18/{stem}.hdr")
        for m in mats:
            entries.append({"assetId": aid, "lod": f"lod{lod}", "material": m, "geometrySha256": glbsha, "url": f["url"], "sha256": f["sha256"],
                            "uvChannel": 2, "encoding": "rgbe", "intensity": 1.0, "indirectOnly": True, "includesAO": True, "includesSkyBounce": True})
        return f

    # buildings: geometry unchanged (v17 GLBs); new lightmaps
    for b in man["buildings"]:
        stem_b = b["lods"]["lod0"]["url"].split("/")[-1].replace("_lod0.glb", "")
        files = {}
        for lod in (0, 1):
            mats = sorted({e["material"] for e in lm17["entries"] if e["assetId"] == b["assetId"] and e["lod"] == f"lod{lod}"})
            files[f"lod{lod}"] = lightmap(f"{stem_b}_lod{lod}", b["assetId"], lod, mats, b["lods"][f"lod{lod}"]["sha256"])
        b["step18"] = {"lightmap_files": files, "geometry": "unchanged since 17A (same GLB, same sha256)"}
    # ground
    g = man["ground"]; glods, glm = {}, {}
    gm = json.load(open(NG / "work/v18/ground/meta.json"))
    for lod in (0, 1):
        dst = PUB / f"ground/v18/guney_ground_lod{lod}.glb"
        mats, tri = P17.runtime_glb(BK / f"guney_ground_lod{lod}_lm.glb", dst)
        glods[f"lod{lod}"] = {"url": f"production/ground/v18/guney_ground_lod{lod}.glb", "bytes": dst.stat().st_size, "sha256": sha(dst), "triangles": tri}
        glm[f"lod{lod}"] = lightmap(f"guney_ground_lod{lod}", g["assetId"], lod, mats, glods[f"lod{lod}"]["sha256"])
    g["step18"] = {"previous_lods_17A": g["lods"], "lightmap_files": glm, "supportConformed": "bounverse.runtime-support-reference.v1",
                   "lift_m": gm["lift_m"], "validation": gm["validation"],
                   "method": "every paving vertex takes the height of the runtime support function that owns it (coverage order, padding and profiles as frontend/src/infrastructure.ts), queried from the running app; +0.015 m lift. Vertical curb faces where neighbouring floors differ by > 1 cm, skirts into the terrain at open edges. Staircase ramps are not paved over: the existing stair visuals stay and no stair geometry is made from collision ramps.",
                   "runtime": "skip conformGround for this file (vertices already sit on the support), or treat |delta| <= 0.02 m as conformed; collision is unchanged"}
    g["supportConformed"] = "bounverse.runtime-support-reference.v1"
    g["lods"] = glods
    # library: keep non-tree 17A entries, replace/add trees, add ground vegetation
    trees = json.load(open(LIB / "trees.json")); veg = json.load(open(LIB / "ground_veg/ground_veg.json"))
    keep = [e for e in man["library"] if e["id"] not in set(TREE_IDS.values()) and not e["id"].startswith("veg_")]
    prev = {e["id"]: e for e in man["library"]}
    new = []
    for k, v in trees.items():
        mid = TREE_IDS[k]; cat = v["category"]
        lods = {lk: dict(cp(LIB / lv["file"], f"library/{cat}/v18/{mid}_{lk}.glb"), triangles=lv["triangles"]) for lk, lv in v["lods"].items()}
        e = {"id": mid, "category": cat, "description": f"{v['species']}, {v['height_m']:.0f} m, crown {v['crown_diameter_m']:.0f} m, variant '{v['variant']}' (Step 18A: space-colonisation branching, photographic foliage clusters)",
             "height_m": v["height_m"], "crown_diameter_m": v["crown_diameter_m"], "trunk_base_radius_m": v["trunk_base_radius_m"],
             "license": "CC0-1.0", "license_url": "https://polyhaven.com/license", "authors": {"Poly Haven": "bark textures", "ambientCG": "leaf photographs" if cat != "tree_stonepine" else "-", "Rob Tuytel / Poly Haven": "pine twig maps" if cat == "tree_stonepine" else "-"},
             "source_page": f"https://polyhaven.com/a/{BARK[cat]}", "pivot": "trunk base, +Y up, metres", "alpha": v["alpha"], "wind": v["wind"],
             "lods": lods, "derived_from": [f"bark: Poly Haven {BARK[cat]} (CC0)", f"foliage: {LEAF[cat]} (CC0)"], "scale_from_source": 1.0, "source_files_sha256": None,
             "step18": {"replaces_17A": prev.get(mid, {}).get("lods"), "materials": "bark: diffuse + GL normal + ARM; foliage: RGBA atlas + GL normal + ORM + KHR_materials_diffuse_transmission (translucency map)"}}
        new.append(e)
    done = set()
    for k, v in veg.items():
        cat = VEG_CAT[k]
        lods = {lk: dict(copy_with_textures(LIB / lv["file"], f"library/ground_veg/v18/{k}_{lk}.glb", LIB / "ground_veg/textures", "library/ground_veg/v18/textures", done),
                         triangles=lv["triangles"]) for lk, lv in v["lods"].items()}
        e = {"id": f"veg_{k}", "category": cat, "description": v["description"], "height_m": v["height_m"], "footprint_m": v["footprint_m"],
             "license": "CC0-1.0", "license_url": "https://docs.ambientcg.com/license/", "authors": {"ambientCG": "photographed plant sprites (Foliage001-007, LeafSet020/024/026/027/030/012/028, PineNeedles001)"},
             "source_page": "https://ambientcg.com/", "pivot": "patch centre on the ground, +Y up", "alpha": "MASK 0.4, double-sided", "wind": v["wind"],
             "lods": lods, "textures": [f"production/library/ground_veg/v18/{t}" for t in v["textures"]], "instancing": "GPU instancing; random yaw, scale 0.8-1.2; see ENVIRONMENT_ASSETS_HANDOFF_18A.md for densities",
             "derived_from": None, "scale_from_source": 1.0, "source_files_sha256": None}
        new.append(e)
    man["library"] = sorted(keep + new, key=lambda e: (e["category"], e["id"]))
    # decals
    dm = json.load(open(NG / "work/v18/decals/decals.json"))
    dl = {}
    for lod in (0, 1):
        dl[f"lod{lod}"] = copy_with_textures(NG / f"work/v18/decals/guney_decals_lod{lod}.glb", f"decals/v18/guney_decals_lod{lod}.glb", NG / "work/v18/decals/textures", "decals/v18/textures", done)
    man["decals"] = {"assetId": "guney-decals", "position": [0, 0, 0], "lods": dl, "counts": dm["counts"], "collidable": False,
                     "render": "alpha-blended overlays on the v18 ground: polygonOffset factor -2 / units -8, depthWrite false, receive shadows, draw after the ground; strips (wall_dirt, wall_moss, grass_edge) repeat in U every 2 m",
                     "kinds": "soil rings / tree pits at registered tree positions, needle mats under umbrella pines, leaf litter under planes and broadleaf trees, wall-foot dirt (all production walls, traced from their own geometry) and moss (north-facing walls), grass-paving transitions (only where the runtime lawn mask is green), cracks and damp stains on concrete/asphalt; no exposed roots (no evidence)"}
    # lighting
    (PUB / "lighting/v18").mkdir(parents=True, exist_ok=True)
    lsky = cp(BK / "sky_sunfree_three.hdr", "lighting/v18/sky_sunfree.hdr")
    lighting = {"schema": "bounverse.lighting-reference.v1", "profile": "production-daylight-v1",
                "app_values": {"toneMapping": "Neutral", "exposure": 1.0, "environmentIntensity": 1.15, "environmentRotationY": .35,
                               "sun": {"intensity": 2.8, "colour": "#fff3df", "direction_three": sky["sun_dir_three"]}, "hemisphere": {"intensity": .8, "sky": "#e6ebed", "ground": "#a49b84"}},
                "sky_sunfree": {**lsky, "orientation": "three.js equirect, same as environment/sky/daylight.hdr (apply the app's 0.35 rad rotation)",
                                "method": sky["method"], "capped_texels": sky["capped_texels"], "cap": sky["cap"], "peak": sky["peak"]},
                "irradiance_up": {"daylight_full": sky["E_up_full"], "sunfree": sky["E_up_sunfree"],
                                  "sunfree_x_1.15": [round(x * 1.15, 3) for x in sky["E_up_sunfree"]],
                                  "note": "linear RGB, three.js units, horizontal upward-facing surface, environment only"},
                "baked": "environment (sun-free, x1.15) as the sky term; sun 2.8 #fff3df only as the source of bounced light. Not baked: hemisphere light (the lightmap replaces all diffuse ambient on lightmapped materials, hemisphere included; on unbaked materials the hemisphere stays as the app sets it)"}
    (PUB / "lighting/v18/lighting.json").write_text(json.dumps(lighting, indent=1), encoding="utf-8")
    man["lighting"] = "production/lighting/v18/lighting.json"
    contract = {"schema": "bounverse.indirect.v1", "lightingProfile": "production-daylight-v1", "entries": entries,
                "bake": {**lm17["bake"], "sky": "environment/sky/daylight.hdr made sun-free exactly as the app's makeSunless does (cone pi/15 around the analysed sun, cap max(1, 0.08 peak)), rotated 0.35 rad; strength 1.15",
                         "sun": {"strength": 2.8, "colour": "0xfff3df", "direction_three": sky["sun_dir_three"], "angle_deg": 0.53},
                         "ground": "v18 support-conformed ground (production/ground/v18)", "hemisphere": "not baked (see production/lighting/v18/lighting.json)"},
                "runtime": lm17["runtime"]}
    (PUB / "lightmaps/v18").mkdir(parents=True, exist_ok=True)
    (PUB / "lightmaps/v18/lightmaps.json").write_text(json.dumps(contract, indent=1), encoding="utf-8")
    man["lightmaps"] = "production/lightmaps/v18/lightmaps.json"
    man["step"] = "18A"; man["generated"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    man["wind"] = {"schema": "bounverse.wind.v1", "spec": "ENVIRONMENT_ASSETS_HANDOFF_18A.md section A",
                   "attributes": {"_WIND": "VEC4 u8 normalised: x trunk weight (h/H)^1.5, y branch weight (0 at the branch base .. 1 at its tip), z flutter, w phase",
                                  "_BRANCH": "VEC4 float: xyz pivot of the primary branch this vertex belongs to (model space, metres), w stiffness (trunk 0.85, branches 0.25-0.65)"},
                   "packed": "compressed runtime files (production/compressed/v18) carry the same data as COLOR_1 (= _WIND) and TEXCOORD_1 float (pivot index, stiffness) with node.extras.windPivots, because gltfpack drops custom attributes"}
    (PUB / "manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
    # licences
    lic = (PUB / "LICENSES.md").read_text(encoding="utf-8").split("\n## Step 18A")[0]
    lines = ["- trees (library/tree_*/v18): procedural branching; bark textures Poly Haven pine_bark, bark_platanus, metasequoia_bark, chinese_hackberry_bark (CC0, https://polyhaven.com/a/<name>); "
             "foliage clusters composed from ambientCG LeafSet019, LeafSet024, LeafSet027 (CC0, https://ambientcg.com/view?id=<id>) and Poly Haven pine_tree_01 twig maps (CC0, https://polyhaven.com/a/pine_tree_01)",
             "- ground vegetation (library/ground_veg/v18): ambientCG Foliage001-007, LeafSet012/020/024/026/027/028/030, PineNeedles001 (CC0)",
             "- decals (decals/v18): Poly Haven park_dirt, mud_forest, dry_decay_leaves, forest_leaves_02, cracked_concrete, forest_floor, leafy_grass (CC0); ambientCG Moss002, PineNeedles001, LeafSet027 (CC0)",
             "- ground v18: textures as 16A/17A (Poly Haven, CC0); heights from the app's own support functions",
             "- lightmaps v18 and lighting/v18/sky_sunfree.hdr: derived from environment/sky/daylight.hdr (see environment/sources.json for its licence) and the models above"]
    lic += "\n## Step 18A\n\n" + "\n".join(lines) + "\n"
    (PUB / "LICENSES.md").write_text(lic, encoding="utf-8")
    srcs = {}
    for prov in sorted((NG / "library/src").glob("*/provenance.json")):
        try:
            srcs[prov.parent.name] = json.load(open(prov, encoding="utf-8"))
        except Exception:
            pass
    (PUB / "licenses18.json").write_text(json.dumps({"step": "18A", "license_all": "CC0-1.0", "sources": srcs}, indent=1, ensure_ascii=False), encoding="utf-8")
    tot = sum(p.stat().st_size for p in PUB.rglob("*") if p.is_file())
    v18 = sum(p.stat().st_size for p in PUB.rglob("*") if p.is_file() and "/v18/" in p.as_posix())
    print("published", round(tot / 1e6, 1), "MB total,", round(v18 / 1e6, 1), "MB new in v18;", len(entries), "lightmap entries,", len(man["library"]), "library assets")


if __name__ == "__main__":
    main()
