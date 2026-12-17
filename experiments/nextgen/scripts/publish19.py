"""Publish Step 19A to frontend/public/campus/production/ (schema bounverse.production.v1, 19A fields additive).
Everything goes to new v19 paths; 16A/17A/18A files stay; the 18A manifest is saved as manifest.v18.json.
  lawn/v19/                      bounverse.lawn.v1: 5 photographic layers + control maps + lawn.json + lawn_reference.js
  library/<category>/v19/        18A trees with corrected foliage materials (same ids, geometry/wind unchanged),
                                 new weeping_a/b/small and cedar_a/b/c
  buildings/v19/ + lightmaps/v19 seven buildings that replace white placeholders, with lightmaps; lightmaps/v19/lightmaps.json
                                 = the 18A entries + the new ones
  details/v19/                   guney_setts (granite-sett half of the lawn-to-Hamlin footpath)
  licenses19.json, LICENSES.md (appended)
usage: publish19.py [nobuildings]"""
import datetime
import json
import shutil
import sys

from common_ng import NG, CAMPUS
import publish16 as P16
import publish17 as P17

PUB = CAMPUS / "production"; L19 = NG / "work/v19/library"; BK = NG / "work/bake19"
sha = P16.sha; cp = P16.cp
NEWB = {"BSC-014": ("bldg-osm-way-162852683", "Theodorus Hall"), "BSC-010": ("bldg-osm-way-162852688", "John Freely Hall"),
        "BSC-022": ("bldg-osm-way-167449861", "Institute of Social Sciences"), "BSC-037": ("bldg-osm-way-162852658", "Institute of Data Science and Artificial Intelligence"),
        "BSC-064": ("bldg-osm-way-746783197", "service building (unnamed)"), "BSC-066": ("bldg-osm-way-746788644", "service building (unnamed)"),
        "BSC-008": ("bldg-gis-yapi-108", "Guney Meydan security kiosk")}
NEW_TREES = {"weeping19_a": "weeping_a", "weeping19_b": "weeping_b", "weeping19_small": "weeping_small",
             "cedar19_a": "cedar_a", "cedar19_b": "cedar_b", "cedar19_c": "cedar_c"}


def lawn(man):
    src = NG / "work/v19/lawn"; L = json.load(open(src / "lawn.json"))
    files = {}
    for f in sorted((src / "layers").iterdir()):
        files[f"layers/{f.name}"] = cp(f, f"lawn/v19/layers/{f.name}")
    for c in ("control_a.png", "control_b.png"):
        files[c] = cp(src / c, f"lawn/v19/{c}")
    files["lawn_reference.js"] = cp(NG / "work/v19/lawn/lawn_reference.js", "lawn/v19/lawn_reference.js")
    L["files"] = files
    L["runtime"] = {"applies_to": "the campus terrain material inside the zone (world XZ mapping; outside the zone or where control_b.R = 0 the existing terrain look stays)",
                    "sampling": "each layer at its tile_m, two scales (1 and 3.7x rotated, mix 0.28), per-cell random offset (stochastic no-tile); height-blend by ORH.B + 1.6 x weight, window 0.35",
                    "albedo": "sRGB; ORH: R ambient occlusion, G roughness, B height (linear)", "normal": "OpenGL, tangent space = world XZ (x east, z south)",
                    "macro": "multiply albedo by 1 + (control_b.G - 0.5); hue from control_b.B (yellower above 0.5, cooler below)",
                    "beyond_grass_geometry": "designed to read as grass with no blade geometry: keep it at all distances; the veg_* grass patches sit on top near the camera",
                    "reference_shader": "lawn_reference.js (three.js onBeforeCompile patch used by the QA renderer frontend/public/campus/atlas_pilot/render.html, lawnPatch)"}
    (PUB / "lawn/v19/lawn.json").write_text(json.dumps(L, indent=1), encoding="utf-8")
    man["lawn"] = {"schema": "bounverse.lawn.v1", "url": "production/lawn/v19/lawn.json", "sha256": sha(PUB / "lawn/v19/lawn.json")}


def trees(man):
    fol = json.load(open(L19 / "foliage19.json")); t19 = json.load(open(L19 / "trees19.json"))
    lib = {e["id"]: e for e in man["library"]}
    n = 0
    for rel, info in fol.items():                                # corrected 18A files (same ids)
        cat, fname = rel.split("/"); aid, lod = fname[:-9], fname[-8:-4]
        if aid not in lib or "19_" in aid:
            continue
        e = lib[aid]; f = cp(L19 / rel, f"library/{cat}/v19/{fname}")
        e.setdefault("step19", {"replaces_18A": {k: dict(v) for k, v in e["lods"].items()},
                                "change": "foliage material only: leaf RGB dilated into transparent texels (no light fringes at any mip), colour graded to the registered photographs, rim translucency eroded, diffuse transmission <= 0.28, KHR_materials_specular 0.3; geometry, _WIND/_BRANCH and pivots unchanged"})
        e["lods"][lod] = {**f, "triangles": e["lods"][lod].get("triangles")}
        n += 1
    for k, mid in NEW_TREES.items():
        v = t19[k]; cat = v["category"]
        lods = {lk: dict(cp(L19 / lv["file"], f"library/{cat}/v19/{mid}_{lk}.glb"), triangles=lv["triangles"]) for lk, lv in v["lods"].items()}
        weeping = cat == "tree_weeping"
        lib[mid] = {"id": mid, "category": cat,
                    "description": f"{v['species']}, {v['height_m']:.1f} m, crown {v['crown_diameter_m']:.1f} m, variant '{v['variant']}' (Step 19A)",
                    "height_m": v["height_m"], "crown_diameter_m": v["crown_diameter_m"], "trunk_base_radius_m": v["trunk_base_radius_m"],
                    "license": "CC0-1.0", "license_url": "https://polyhaven.com/license",
                    "authors": {"Poly Haven": "bark textures", "ambientCG": "leaf photographs (LeafSet024)" if weeping else "-", "Rob Tuytel / Poly Haven": "pine twig maps (needle clusters)" if not weeping else "-"},
                    "source_page": "https://polyhaven.com/a/chinese_hackberry_bark" if weeping else "https://polyhaven.com/a/pine_bark",
                    "pivot": "trunk base, +Y up, metres", "alpha": v["alpha"], "wind": v["wind"], "lods": lods,
                    "derived_from": ["bark: Poly Haven chinese_hackberry_bark (CC0)" if weeping else "bark: Poly Haven pine_bark (CC0)",
                                     "foliage: ambientCG LeafSet024 (CC0)" if weeping else "foliage: Poly Haven pine_tree_01 twig maps (CC0)"],
                    "scale_from_source": 1.0, "source_files_sha256": None,
                    "evidence": ("habit from the registered frames and the university photo geopoi/19/134: grafted weeping trees with a dense mound-shaped curtain, trunk visible below ~1.5 m; species not identified"
                                 if weeping else "the five campus.json 'tree_conifer_cedar' trees by Hamlin Hall (drawn as cypresses until 18A); tiered, flat-topped crown read from frame r06 and Commons photos; Atlas vs Lebanon cedar not distinguished"),
                    "step19": {"new": True}}
    man["library"] = sorted(lib.values(), key=lambda e: (e["category"], e["id"]))
    man["vegetation_mapping_v19"] = {"weeping_tree": {"normal": "weeping_a", "small": "weeping_small", "heights_m": {"normal": 6.5, "small": 3.5}, "replaces": "island_tree_02_mature"},
                                     "tree_conifer_cedar": {"ids": ["cedar_a", "cedar_b", "cedar_c"], "pick": "stableSeed % 3", "height_m": "16 x (0.9 + seed % 21 / 100)", "replaces": "cypress_procedural/b/c for these 5 trees"}}
    return n


def buildings(man, contract):
    camp = json.loads((CAMPUS / "campus.json").read_text(encoding="utf-8"))
    for b, (aid, name) in NEWB.items():
        lods, lmf = {}, {}
        for lod in (0, 1):
            dst = PUB / f"buildings/v19/{b}_lod{lod}.glb"
            mats, tri = P17.runtime_glb(BK / f"{b}_lod{lod}_lm.glb", dst)
            f = {"url": f"production/buildings/v19/{b}_lod{lod}.glb", "bytes": dst.stat().st_size, "sha256": sha(dst), "triangles": tri}
            lods[f"lod{lod}"] = f
            lm = cp(BK / f"{b}_lod{lod}_lightmap.hdr", f"lightmaps/v19/{b}_lod{lod}.hdr"); lmf[f"lod{lod}"] = lm
            for m in mats:
                contract["entries"].append({"assetId": aid, "lod": f"lod{lod}", "material": m, "geometrySha256": f["sha256"], "url": lm["url"], "sha256": lm["sha256"],
                                            "uvChannel": 2, "encoding": "rgbe", "intensity": 1.0, "indirectOnly": True, "includesAO": True, "includesSkyBounce": True})
        a = next((x for x in camp["assets"] if x["id"] == aid), None)
        meta = json.load(open(NG.parent.parent / f"data/architecture/{b}/metadata.json", encoding="utf-8"))
        spec = json.load(open(NG.parent.parent / f"pipeline/config/architecture/{b}.json", encoding="utf-8"))
        man["buildings"] = [e for e in man["buildings"] if e["assetId"] != aid]
        man["buildings"].append({"assetId": aid, "name": name, "registryId": b, "replaces": aid, "alsoReplaces": [],
                                 # the app requires the placeholder's exact transform; the builder's own origin differs by <= 2 cm (base-height rounding)
                                 "position": a["position"], "rotation": [0, 0, 0], "scale": [1, 1, 1],
                                 "colliderUrl": f"models/architecture/{b}_collider.glb",
                                 "collider_note": "footprint prism from the architecture pipeline; the placeholder collider of the same footprint can stay",
                                 "lods": lods, "evidence": spec["_doc"], "observed_vs_inferred": {"materials": spec["materials"], "blocks": [{k: x.get(k) for k in ("id", "status", "source")} for x in spec["blocks"]]},
                                 "placeholder_position": a["position"] if a else None, "sources": meta.get("sources", spec.get("sources", [])),
                                 "step19": {"lightmap_files": lmf, "spec": f"pipeline/config/architecture/{b}.json"}})


def details(man):
    m = json.load(open(NG / "work/v19/details/setts.json"))
    f = cp(NG / "work/v19/details/guney_setts_lod0.glb", "details/v19/guney_setts_lod0.glb")
    man["details"] = {"guney-setts": {**m, "lods": {"lod0": f}, "render": "opaque overlay on the v18 ground, polygonOffset factor -2 / units -8 like the decals, receive shadows; not collidable",
                                      "position": [0, 0, 0]}}
    cl = {}
    for f in sorted((NG / "work/v19/details/chainlink").iterdir()):
        cl[f.name] = cp(f, f"details/v19/chainlink/{f.name}")
    man["details"]["chainlink-material"] = {"files": cl, "spec": "production/details/v19/chainlink/chainlink.json",
                                            "use": "material for the court fence panels drawn by the app (infrastructure, Codex); evidence in chainlink.json"}


def main():
    man = json.loads((PUB / "manifest.json").read_text(encoding="utf-8"))
    if man.get("step") == "18A":
        shutil.copy2(PUB / "manifest.json", PUB / "manifest.v18.json")
    lawn(man); n = trees(man); details(man)
    contract = json.loads((PUB / "lightmaps/v18/lightmaps.json").read_text(encoding="utf-8"))
    if "nobuildings" not in sys.argv:
        buildings(man, contract)
        contract["step19"] = "18A entries unchanged; entries for the seven Step 19A buildings added (same bake set-up as 18A)"
        (PUB / "lightmaps/v19").mkdir(parents=True, exist_ok=True)
        (PUB / "lightmaps/v19/lightmaps.json").write_text(json.dumps(contract, indent=1), encoding="utf-8")
        man["lightmaps"] = "production/lightmaps/v19/lightmaps.json"
    man["step"] = "19A"; man["generated"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    man["frame"]["buildings"] = "GLB vertices are relative to `position`; for new buildings `assetId` is the campus placeholder they replace (hide it, and also `alsoReplaces`)"
    (PUB / "manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
    lic = {"step": "19A", "items": [
        {"asset": "lawn/v19 layers", "sources": [{"id": "ambientCG Grass005, Grass001, Grass003, Ground037", "url": "https://ambientcg.com/", "license": "CC0-1.0"},
                                                 {"id": "Poly Haven park_dirt", "url": "https://polyhaven.com/a/park_dirt", "license": "CC0-1.0"}]},
        {"asset": "library v19 trees", "sources": [{"id": "Poly Haven pine_bark, chinese_hackberry_bark, bark_platanus, metasequoia_bark", "license": "CC0-1.0"},
                                                    {"id": "ambientCG LeafSet019/024/027, Poly Haven pine_tree_01 twig maps", "license": "CC0-1.0"}]},
        {"asset": "buildings/v19", "sources": [{"id": "OpenStreetMap footprints", "license": "ODbL-1.0 (attribution: OpenStreetMap contributors)"},
                                               {"id": "university GIS POI photo geopoi/54/49", "use": "reference only, not used as texture"},
                                               {"id": "Wikimedia Commons Theodorus Hall photograph", "license": "CC BY-SA 4.0", "use": "reference only"},
                                               {"id": "material grain: data/architecture/materials (and_stone -> thd_stone recolour, Poly Haven white_plaster_rough_02)", "license": "see each material.json"}]},
        {"asset": "details/v19 setts", "sources": [{"id": "v18 ground cobblestone texture set", "license": "CC0-1.0"}]},
        {"asset": "details/v19 chainlink", "sources": [{"id": "ambientCG Fence003", "url": "https://ambientcg.com/view?id=Fence003", "license": "CC0-1.0"}]}]}
    (PUB / "licenses19.json").write_text(json.dumps(lic, indent=1), encoding="utf-8")
    md = (PUB / "LICENSES.md").read_text(encoding="utf-8").split("\n## Step 19A")[0]
    md += ("\n## Step 19A\n- lawn/v19: ambientCG Grass005, Grass001, Grass003, Ground037 (CC0, https://ambientcg.com/view?id=<id>); Poly Haven park_dirt (CC0, https://polyhaven.com/a/park_dirt)\n"
           "- library/*/v19: as 18A (Poly Haven bark sets, ambientCG LeafSet019/024/027, Poly Haven pine_tree_01 twig maps; all CC0)\n"
           "- buildings/v19: footprints OpenStreetMap (ODbL); photographs used only as visual reference (university GIS POI photo geopoi/54/49; Wikimedia Commons Theodorus Hall, CC BY-SA 4.0); textures from data/architecture/materials\n"
           "- details/v19: v18 ground cobblestone set (CC0); chain-link material from ambientCG Fence003 (CC0, https://ambientcg.com/view?id=Fence003)\n")
    (PUB / "LICENSES.md").write_text(md, encoding="utf-8")
    print("published 19A:", n, "corrected tree files,", len(NEW_TREES), "new trees", "" if "nobuildings" in sys.argv else f", {len(NEWB)} buildings")


if __name__ == "__main__":
    main()
