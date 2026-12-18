"""Publish Step 21A to frontend/public/campus/production/ (schema bounverse.production.v1, 21A fields additive).
New v21 paths only; earlier files stay; the 20A manifest is saved as manifest.v20.json (rollback = copy it back).
  ground/v21/           paving LOD0/LOD1 regenerated on Codex's 20B support (exact engine heights), blue court surface
  buildings/v21/        Theodorus Hall (BSC-014) with its five street-side gables
  lightmaps/v21/        lightmaps for both (same bake set-up as 18A-20A) + lightmaps.json (20A entries with these replaced)
  library/v21/          Step 21A vegetation: 9 trees (4 structures), 7 shrub / hedge / climber forms, LOD0/LOD1, wind v1
  garden/v21/           Anderson garden (seating, cheek walls, railing), Anderson planted banks, court fence + hoops, Washburn climber
  landscape/v21/landscape21.json   placements + hides + meshes (bounverse.landscape.v1), observed / estimated / inferred
  compressed/v21/       meshopt+KTX2 variants of all of the above, KTX2 lightmaps; compressed.json = 20A index + 21A entries
  licenses21.json, LICENSES.md (appended)"""
import copy, datetime, json, shutil
from pathlib import Path
from common_ng import NG, CAMPUS
import publish16 as P16
import publish17 as P17
from publish20 import run, ktx_lightmap, GP

PUB = CAMPUS / "production"; BK = NG / "work/bake21"; V = NG / "work/v21"; W = NG.parent.parent
sha = P16.sha; cp = P16.cp
LM_ENTRY = {"uvChannel": 2, "encoding": "rgbe", "intensity": 1.0, "indirectOnly": True, "includesAO": True, "includesSkyBounce": True}
GPARGS = ["-cc", "-vtf", "-kn", "-km", "-ke", "-kv", "-vp", "16", "-tc", "-tu", "normal,attrib", "-tq", "9"]


def fentry(rel):
    p = PUB / rel
    return {"url": f"production/{rel}", "bytes": p.stat().st_size, "sha256": sha(p)}


def lightmapped(stem, asset_id, rel_glb, contract, cidx, comp, key):
    """runtime GLB + lightmap + KTX2 lightmap + meshopt/KTX2 variant for one baked LOD."""
    dst = PUB / rel_glb
    mats, tri = P17.runtime_glb(BK / f"{stem}_lm.glb", dst)
    f = dict(fentry(rel_glb), triangles=tri)
    lod = stem.rsplit("_", 1)[1]
    lm = cp(BK / f"{stem}_lightmap.hdr", f"lightmaps/v21/{stem}.hdr")
    contract["entries"] = [x for x in contract["entries"] if not (x["assetId"] == asset_id and x["lod"] == lod)]
    for m in mats:
        contract["entries"].append({"assetId": asset_id, "lod": lod, "material": m, "geometrySha256": f["sha256"], "url": lm["url"], "sha256": lm["sha256"], **LM_ENTRY})
    k = PUB / f"compressed/v21/lightmaps/{stem}.ktx2"; ktx_lightmap(BK / f"{stem}_lightmap.hdr", k)
    cidx["lightmaps"][stem] = {**fentry(f"compressed/v21/lightmaps/{stem}.ktx2"), "master": lm["url"], "masterSha256": lm["sha256"], "encoding": "ktx2-rgba16f",
                               "vkFormat": "R16G16B16A16_SFLOAT", "supercompression": "zstd 19", "colorSpace": "linear", "rows": "row 0 = top (as the .hdr master); flipY false"}
    cg = PUB / f"compressed/v21/{key}/{dst.name}"; cg.parent.mkdir(parents=True, exist_ok=True)
    run([GP, "-i", dst, "-o", cg] + GPARGS)
    comp[stem] = {**fentry(f"compressed/v21/{key}/{dst.name}"), "master": f["url"], "masterSha256": f["sha256"],
                  "encoding": "meshopt (EXT_meshopt_compression) + KTX2 (KHR_texture_basisu)", "uv2": "kept (float TEXCOORD_2) for the lightmap"}
    return f, lm


def main():
    man = json.loads((PUB / "manifest.json").read_text(encoding="utf-8"))
    if man.get("step") == "20A":
        shutil.copy2(PUB / "manifest.json", PUB / "manifest.v20.json")
    contract = json.loads((PUB / "lightmaps/v20/lightmaps.json").read_text(encoding="utf-8"))
    cidx = json.loads((PUB / "compressed/v20/compressed.json").read_text(encoding="utf-8"))
    comp = {}
    # ground
    g = man["ground"]; old = copy.deepcopy(g["lods"]); lods, lmf = {}, {}
    for lod in (0, 1):
        lods[f"lod{lod}"], lmf[f"lod{lod}"] = lightmapped(f"guney_ground_lod{lod}", g["assetId"], f"ground/v21/guney_ground_lod{lod}.glb", contract, cidx, comp, "ground")
    g["lods"] = lods
    gm = json.load(open(V / "ground/meta.json"))
    g["step21"] = {"change": "regenerated on Codex's Step 20B support export: every vertex inside a support region takes the engine's own height (checked: max deviation 0.0 m on 20794 LOD0 vertices); court surface re-toned to the blue acrylic seen in the 2019 Commons photograph and the r10 frame",
                   "support": "work/v21/support (support20.json, 20B)", "meta": {k: v for k, v in gm.items() if k in ("validation", "support_check")} or None,
                   "lightmap_files": lmf, "replaces_lods": old, "builder": "experiments/nextgen/scripts/ground21.py"}
    # Theodorus
    b = next(x for x in man["buildings"] if x.get("registryId") == "BSC-014"); old = copy.deepcopy(b["lods"]); lods, lmf = {}, {}
    for lod in (0, 1):
        lods[f"lod{lod}"], lmf[f"lod{lod}"] = lightmapped(f"BSC-014_lod{lod}", b["assetId"], f"buildings/v21/BSC-014_lod{lod}.glb", contract, cidx, comp, "buildings")
    b["lods"] = lods
    b["step21"] = {"change": "five stone gables (two large over projecting bays, one over the entrance, three small dormer gables) added on the street facade; rest of the 19A model unchanged",
                   "evidence": "observed: presence and order (1922 Robert College photograph, public domain; university POI photo geopoi/54/49); estimated: positions and sizes (+-0.7 m); inferred: gable windows",
                   "spec": "data/architecture/BSC-014/v21/spec21.json", "builder": "pipeline/architecture/theodorus21.py", "lightmap_files": lmf, "replaces_lods": old,
                   "collider": "unchanged (the gables are above the eave)"}
    contract["step21"] = "20A entries, with the paving (guney-ground) and Theodorus Hall replaced by their Step 21A bakes"
    (PUB / "lightmaps/v21").mkdir(parents=True, exist_ok=True)
    (PUB / "lightmaps/v21/lightmaps.json").write_text(json.dumps(contract, indent=1), encoding="utf-8")
    man["lightmaps"] = "production/lightmaps/v21/lightmaps.json"
    # vegetation library
    lib = {}
    meta = {**json.load(open(V / "library/trees21.json")), **json.load(open(V / "library/shrubs21.json"))}
    for k, v in meta.items():
        e = copy.deepcopy(v); e["lods"] = {}
        for lk, lv in v["lods"].items():
            src = V / "library" / lv["file"]; rel = f"library/v21/{lv['file']}"
            f = cp(src, rel); c = V / "compressed/library" / lv["file"].replace(".glb", "_meshopt_ktx2.glb")
            cf = cp(c, f"compressed/v21/library/{lv['file'].replace('.glb', '_meshopt_ktx2.glb')}")
            e["lods"][lk] = {**f, "triangles": lv.get("triangles"), "compressed": {**cf, "encoding": "wind-packed (COLOR_1 = _WIND, TEXCOORD_1 = _BRANCH, node.extras.windPivots, as 18A) + meshopt + KTX2"}}
        lib[k] = e
    # garden meshes
    gfiles = {"anderson-garden": ["anderson_garden.glb"], "anderson-banks": ["anderson_banks_lod0.glb", "anderson_banks_lod1.glb"],
              "court-fence": ["court_fence.glb"], "washburn-climber": ["washburn_climber_lod0.glb", "washburn_climber_lod1.glb"]}
    garden = {}
    for gid, files in gfiles.items():
        garden[gid] = {}
        for i, fn in enumerate(files):
            f = cp(V / "garden" / fn, f"garden/v21/{fn}")
            ck = cp(V / "compressed/garden" / fn.replace(".glb", "_meshopt_ktx2.glb"), f"compressed/v21/garden/{fn.replace('.glb', '_meshopt_ktx2.glb')}")
            cm = cp(V / "compressed/garden" / fn.replace(".glb", "_meshopt.glb"), f"compressed/v21/garden/{fn.replace('.glb', '_meshopt.glb')}")
            garden[gid][f"lod{i}"] = {**f, "compressed": {"meshopt_ktx2": ck, "meshopt": cm}}
    cp(V / "garden/washburn_climber.json", "garden/v21/washburn_climber.json")
    # landscape placements
    L = json.load(open(V / "landscape21.json", encoding="utf-8"))
    for k in [k for k in L if k.startswith("qa_")]: L.pop(k)
    for k, a in L["assets"].items():
        L["assets"][k] = {"library": f"production/library/v21 entry '{k}' (manifest landscape21.library)", "native_height_m": a["native_height_m"]}
    L["assets_note"] = "assets not listed here (cedar_*, stonepine_*, veg_*) are existing manifest library ids (18A / 19A); scale = height_m / native height"
    for m in L["meshes"]:
        m.pop("qa_url", None); m["lods"] = garden[m["id"]]
    (PUB / "landscape/v21").mkdir(parents=True, exist_ok=True)
    (PUB / "landscape/v21/landscape21.json").write_text(json.dumps(L, indent=1, ensure_ascii=False), encoding="utf-8")
    man["landscape21"] = {"placements": fentry("landscape/v21/landscape21.json"), "schema": "bounverse.landscape.v1", "library": lib,
                          "contract": "ENVIRONMENT_ASSETS_HANDOFF_21A.md (project root)",
                          "note": "Step 21A landscape: placements with status observed / estimated / inferred and evidence; hides for 18A/19A items they replace; garden meshes are visual only (no colliders, they sit on the existing walkable support)"}
    cidx["step"] = "21A"; cidx["note21"] = "lightmaps guney_ground_lod0/1 and BSC-014_lod0/1 point to the Step 21A bakes; buildings21/ground21 and the landscape files are listed under 'step21'"
    cidx["step21"] = {"lightmapped": comp, "index": "compressed/v21: library/, garden/, ground/, buildings/, lightmaps/",
                      "study": json.load(open(V / "compressed/compression21.json"))}
    (PUB / "compressed/v21").mkdir(parents=True, exist_ok=True)
    (PUB / "compressed/v21/compressed.json").write_text(json.dumps(cidx, indent=1), encoding="utf-8")
    man["compression"]["step18"]["index"] = "production/compressed/v21/compressed.json"
    man["compression"]["step21"] = {"index": "production/compressed/v21/compressed.json", "note": "optional meshopt + KTX2 variants of every 21A file, keyed by master url + sha256"}
    man["step"] = "21A"; man["generated"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    man["rollback21"] = {"manifest": "production/manifest.v20.json", "note": "copy manifest.v20.json over manifest.json to return to Step 20A; every 20A file is still in place"}
    (PUB / "manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
    lic = {"step": "21A", "items": [
        {"asset": "library/v21 foliage", "sources": [{"id": "ambientCG LeafSet022", "url": "https://ambientcg.com/view?id=LeafSet022", "license": "CC0-1.0"},
                                                     {"id": "ambientCG LeafSet016", "url": "https://ambientcg.com/view?id=LeafSet016", "license": "CC0-1.0"}]},
        {"asset": "library/v21 bark", "sources": [{"id": f"Poly Haven {i}", "url": f"https://polyhaven.com/a/{i}", "license": "CC0-1.0"} for i in ("bark_platanus", "chinese_hackberry_bark")]},
        {"asset": "garden/v21, ground/v21", "sources": [{"id": "Poly Haven castle_wall_slates, sandstone_blocks_08, rusty_painted_metal (via materials/v20), concrete_floor_02, cobblestone_floor_08, concrete_pavement", "license": "CC0-1.0"},
                                                       {"id": "ambientCG grass / ground scans (19A lawn layers)", "license": "CC0-1.0"}]},
        {"asset": "buildings/v21 BSC-014", "sources": [{"id": "Robert College photograph 'Theodorus Hall', 1922 (Commons)", "license": "public domain"}, {"id": "university GIS POI photo geopoi/54/49", "license": "reference only, not used as texture"}]},
        {"asset": "evidence photographs (reference only, never used as textures)", "sources": [
            {"id": "owner's night photograph of Anderson Hall", "license": "owner-supplied, project use"},
            {"id": "Wikimedia Commons 'Boğaziçi Üniversitesi gece' and 'Boğaziçi University South Campus Washburn Hall' and others listed in licenses20.json", "license": "CC BY-SA (see each file page)"},
            {"id": "Robert College of Constantinople, Catalogue 1922 (archive.org, text only)", "license": "public domain"},
            {"id": "project walk-through video frames (refs19)", "license": "project use"}]}]}
    (PUB / "licenses21.json").write_text(json.dumps(lic, indent=1, ensure_ascii=False), encoding="utf-8")
    md = (PUB / "LICENSES.md").read_text(encoding="utf-8").split("\n## Step 21A")[0]
    md += ("\n## Step 21A\n- library/v21 foliage: ambientCG LeafSet022, LeafSet016 (CC0); bark: Poly Haven bark_platanus, chinese_hackberry_bark (CC0)\n"
           "- garden/v21, ground/v21: Poly Haven and ambientCG scans as 18A-20A (CC0)\n"
           "- placements and buildings/v21: photographs used only as reference (listed in licenses21.json); 1922 Robert College photograph and catalogue (public domain)\n")
    (PUB / "LICENSES.md").write_text(md, encoding="utf-8")
    print("published 21A")


if __name__ == "__main__":
    main()
