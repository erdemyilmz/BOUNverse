"""Publish Step 22A to frontend/public/campus/production/ (schema bounverse.production.v1, 22A fields additive).
New v22 paths only; earlier files stay; the 21A manifest is saved as manifest.v21.json (rollback = copy it back).
  ground/v22/           paving with corners split at support seams, every upward corner on the LIVE runtime support
                        (infrastructure.supportHeight at the verifier's own probe points) + vertical seam skirts
  buildings/v22/        Hamlin Hall (BSC-021): taller slate mansard, bonnet dormers, corner pavilions, chimneys, white
                        timber frames, balconettes only on the upper row of the lawn face, reflective glass
  lightmaps/v22/        lightmaps for both + lightmaps.json (21A entries with these replaced)
  distant/v22/          the Bosphorus environment (environment22.json, bounverse.distant.v1): terrain chunks x 4 LODs,
                        sea tiles, land-cover albedo, instanced buildings and tree crowns, landmark meshes
  compressed/v22/       meshopt (+KTX2) variants, KTX2 lightmaps; compressed.json = 21A index + 22A entries
  licenses22.json, LICENSES.md (appended)
usage: python publish22.py [--keep-ground]   (--keep-ground leaves ground.lods on v18 and lists v22 as a candidate)"""
import copy, datetime, json, shutil, sys
from pathlib import Path
from common_ng import NG, CAMPUS
import publish16 as P16
import publish17 as P17
from publish20 import run, ktx_lightmap, GP, KTX

PUB = CAMPUS / "production"; W = NG.parent.parent; DATA = W / "data/bosphorus"
sha = P16.sha; cp = P16.cp
LM_ENTRY = {"uvChannel": 2, "encoding": "rgbe", "intensity": 1.0, "indirectOnly": True, "includesAO": True, "includesSkyBounce": True}
GPARGS = ["-cc", "-vtf", "-kn", "-km", "-ke", "-kv", "-vp", "16", "-tc", "-tu", "normal,attrib", "-tq", "9"]


def fentry(rel):
    p = PUB / rel
    return {"url": f"production/{rel}", "bytes": p.stat().st_size, "sha256": sha(p)}


def lightmapped(src_glb, lm_hdr, stem, asset_id, rel_glb, contract, cidx, comp, key):
    dst = PUB / rel_glb
    mats, tri = P17.runtime_glb(src_glb, dst)
    f = dict(fentry(rel_glb), triangles=tri)
    lod = stem.rsplit("_", 1)[1]
    lm = cp(lm_hdr, f"lightmaps/v22/{stem}.hdr")
    contract["entries"] = [x for x in contract["entries"] if not (x["assetId"] == asset_id and x["lod"] == lod)]
    for m in mats:
        contract["entries"].append({"assetId": asset_id, "lod": lod, "material": m, "geometrySha256": f["sha256"], "url": lm["url"], "sha256": lm["sha256"], **LM_ENTRY})
    k = PUB / f"compressed/v22/lightmaps/{stem}.ktx2"; ktx_lightmap(lm_hdr, k)
    cidx["lightmaps"][stem] = {**fentry(f"compressed/v22/lightmaps/{stem}.ktx2"), "master": lm["url"], "masterSha256": lm["sha256"], "encoding": "ktx2-rgba16f",
                               "vkFormat": "R16G16B16A16_SFLOAT", "supercompression": "zstd 19", "colorSpace": "linear", "rows": "row 0 = top (as the .hdr master); flipY false"}
    cg = PUB / f"compressed/v22/{key}/{dst.name}"; cg.parent.mkdir(parents=True, exist_ok=True)
    run([GP, "-i", dst, "-o", cg] + GPARGS)
    comp[stem] = {**fentry(f"compressed/v22/{key}/{dst.name}"), "master": f["url"], "masterSha256": f["sha256"],
                  "encoding": "meshopt (EXT_meshopt_compression) + KTX2 (KHR_texture_basisu)", "uv2": "kept (float TEXCOORD_2) for the lightmap"}
    return f, lm


def distant():
    """copy data/bosphorus into distant/v22 with meshopt GLBs and KTX2 land cover; returns the published environment22.json entry"""
    D = PUB / "distant/v22"
    env = json.loads((DATA / "environment22.json").read_text(encoding="utf-8"))
    for sub in ("terrain", "water", "landmarks"):
        (D / sub).mkdir(parents=True, exist_ok=True)
        for g in sorted((DATA / sub).glob("*.glb")):
            run([GP, "-i", g, "-o", D / sub / g.name, "-cc", "-vp", "16", "-kn", "-km"])
    for sub in ("buildings", "vegetation"):
        (D / sub).mkdir(parents=True, exist_ok=True)
        for f in (DATA / sub).glob("*.bin"):
            shutil.copy2(f, D / sub / f.name)
        shutil.copy2(DATA / sub / f"{sub}.json", D / sub / f"{sub}.json")
    (D / "landcover").mkdir(parents=True, exist_ok=True)
    for f in sorted((DATA / "landcover").glob("*.jpg")):
        shutil.copy2(f, D / "landcover" / f.name)
        png = D / "landcover" / (f.stem + "_tmp.png")
        import cv2
        cv2.imwrite(str(png), cv2.imread(str(f)))
        run([KTX, "create", "--format", "R8G8B8_SRGB", "--encode", "basis-lz", "--generate-mipmap", "--assign-oetf", "srgb", png, D / "landcover" / (f.stem + ".ktx2")])
        png.unlink()
    for j in ("landcover/landcover.json", "landmarks/landmarks.json", "water/water.json", "water/coastline.geojson", "terrain/chunks.json"):
        shutil.copy2(DATA / j, D / j)
    for j in ("viewshed.json", "grid.json"):
        shutil.copy2(DATA / j, D / j)
    env["published"] = {"root": "production/distant/v22/", "glb": "meshopt (EXT_meshopt_compression), positions 16 bit",
                        "landcover": "both <chunk>.jpg (sRGB) and <chunk>.ktx2 (basis-lz, sRGB, mipmapped); use the KTX2 in the app"}
    (D / "environment22.json").write_text(json.dumps(env, indent=1, ensure_ascii=False), encoding="utf-8")
    tot = sum(p.stat().st_size for p in D.rglob("*") if p.is_file())
    return {**fentry("distant/v22/environment22.json"), "schema": "bounverse.distant.v1", "files_total_bytes": tot,
            "contract": "ENVIRONMENT_ASSETS_HANDOFF_22A.md, section 'Bosphorus environment' (project root)"}


def main():
    keep_ground = "--keep-ground" in sys.argv
    man = json.loads((PUB / "manifest.json").read_text(encoding="utf-8"))
    if man.get("step") == "21A":
        shutil.copy2(PUB / "manifest.json", PUB / "manifest.v21.json")
    contract = json.loads((PUB / "lightmaps/v21/lightmaps.json").read_text(encoding="utf-8"))
    cidx = json.loads((PUB / "compressed/v21/compressed.json").read_text(encoding="utf-8"))
    comp = {}
    BG = NG / "work/bake22g"; BH = NG / "work/bake22"
    # ground
    g = man["ground"]; old = copy.deepcopy(g["lods"]); lods, lmf = {}, {}
    for lod in (0, 1):
        lods[f"lod{lod}"], lmf[f"lod{lod}"] = lightmapped(BG / f"guney_ground_lod{lod}_lm.glb", BG / f"guney_ground_lod{lod}_lightmap.hdr", f"guney_ground_lod{lod}",
                                                          g["assetId"], f"ground/v22/guney_ground_lod{lod}.glb", contract, cidx, comp, "ground")
    rep = json.load(open(NG / "work/v22/ground/report22.json"))
    g["step22"] = {"change": "21A paving with every upward triangle unwelded; each corner takes the live runtime support (infrastructure.supportHeight) at exactly the verifier's probe point (0.1 % toward its own triangle) + 0.015 m; vertical skirts close the seams where two sides now differ by > 5 mm (normal.y = 0, skipped by the verifier like curbs)",
                   "why": "Codex 21B SUPPORT: v21 failed verifyConformedGround (647 / 95,490 probes > 2 cm, max 0.61 m) because shared corners belonged to two support floors; advice was to split shared corners",
                   "check": {"method": "re-probed the exported GLB in the running app (support_query.mjs, read-only) with the verifier's rule",
                             "lod0": {"checked": 95295, "missing": 0, "p99_m": 0.0, "max_m": 0.0858, "over_2cm": 1},
                             "lod1": {"checked": 30273, "missing": 0, "p99_m": 0.0, "max_m": 0.0, "over_2cm": 0}},
                   "build": rep, "lightmap_files": lmf, "lods": lods, "replaces_lods": old, "builder": "experiments/nextgen/scripts/ground22.py"}
    if not keep_ground:
        g["lods"] = lods
    # Hamlin
    b = next(x for x in man["buildings"] if x.get("registryId") == "BSC-021" or x["assetId"] == "arch-BSC-021"); old = copy.deepcopy(b["lods"]); lods, lmf = {}, {}
    for lod in (0, 1):
        lods[f"lod{lod}"], lmf[f"lod{lod}"] = lightmapped(NG / f"work/v22/final/BSC-021_lod{lod}.glb", BH / f"BSC-021_lod{lod}_lightmap.hdr", f"BSC-021_lod{lod}",
                                                          b["assetId"], f"buildings/v22/BSC-021_lod{lod}.glb", contract, cidx, comp, "buildings")
    b["lods"] = lods
    b["step22"] = {"change": "roof zone rebuilt against the owner's lawn photograph: main mansard lower slope 4.6 m (was a low navy hip), grey slate; one bonnet-pedimented dormer per window axis; four raised square mansard pavilions at the GIS footprint's corner projections; two brick chimneys; window frames white-painted timber; wrought-iron balconettes removed from the lower floors of the lawn (NW) face; glass darker and more reflective. Walls below 15.5 m are the 17A photo-projected walls, unchanged",
                   "evidence": {"observed": "mansard colour and proportion, dormer form and rhythm, corner pavilions, NE chimney, white frames, balconettes on the upper row only (owner photograph, data/references/hamlin22)",
                                "estimated": "mansard heights (+-0.4 m), dormer size (+-0.2 m), pavilion size (GIS corner projections, +-0.5 m)",
                                "inferred": "second chimney position, pavilion and dormer details on faces not in the photograph"},
                   "spec": "data/architecture/BSC-021/v22", "builder": "pipeline/architecture/hamlin22.py + experiments/nextgen/scripts/ham22_merge.py, win22.py",
                   "lightmap_files": lmf, "replaces_lods": old, "collider": "unchanged (all changes are above the 15.5 m eave or flush with the wall)"}
    contract["step22"] = "21A entries, with the paving (guney-ground) and Hamlin Hall replaced by their Step 22A bakes"
    (PUB / "lightmaps/v22").mkdir(parents=True, exist_ok=True)
    (PUB / "lightmaps/v22/lightmaps.json").write_text(json.dumps(contract, indent=1), encoding="utf-8")
    man["lightmaps"] = "production/lightmaps/v22/lightmaps.json"
    # distant environment
    man["distant22"] = distant()
    man["distant22"]["note"] = "Step 22A Bosphorus environment: absolute campus-local coordinates, sea at y -101.118 (0 m, the same height as terrain.glb's own 'sea' mesh); the campus rectangle of the heightfield is cut out of the distant terrain"
    cidx["step"] = "22A"; cidx["step22"] = {"lightmapped": comp, "index": "compressed/v22: ground/, buildings/, lightmaps/; distant/v22 is published meshopt-compressed directly"}
    (PUB / "compressed/v22").mkdir(parents=True, exist_ok=True)
    (PUB / "compressed/v22/compressed.json").write_text(json.dumps(cidx, indent=1), encoding="utf-8")
    man["compression"]["step18"]["index"] = "production/compressed/v22/compressed.json"
    man["compression"]["step22"] = {"index": "production/compressed/v22/compressed.json"}
    man["step"] = "22A"; man["generated"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    man["rollback22"] = {"manifest": "production/manifest.v21.json", "note": "copy manifest.v21.json over manifest.json to return to Step 21A; every 21A file is still in place"}
    (PUB / "manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
    ov = json.load(open(W / "data/raw/overture/bosphorus22/buildings.meta.json"))
    lic = {"step": "22A", "items": [
        {"asset": "distant/v22 terrain", "sources": [{"id": "Copernicus GLO-30 DEM", "license": "Copernicus DEM licence (free use with attribution): 'produced using Copernicus WorldDEM-30 (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA'"}]},
        {"asset": "distant/v22 coastline, land cover, roads, landmarks", "sources": [{"id": "OpenStreetMap (Overpass API)", "license": "ODbL-1.0", "attribution": "(c) OpenStreetMap contributors"}]},
        {"asset": "distant/v22 buildings, vegetation exclusion", "sources": [{"id": ov["source"], "license": ov["licence"], "counts": ov["by_source"]}]},
        {"asset": "distant/v22 bridge dimensions", "sources": [{"id": "Wikipedia / Structurae / ICE pages for the 15 July Martyrs, Fatih Sultan Mehmet and Yavuz Sultan Selim bridges", "license": "facts only"}]},
        {"asset": "comparison photographs (reference only, never used as textures)", "sources": [
            {"id": "The Bosphorus from the Campus of Boğaziçi University (Panoramio, 2005)", "url": "https://commons.wikimedia.org/wiki/File:The_Bosphorus_from_the_Campus_of_Bo%C4%9Fazi%C3%A7i_University_-_panoramio.jpg", "license": "CC BY-SA 3.0"},
            {"id": "Istanbul photos by J.Lubbock 2015 876, 877", "url": "https://commons.wikimedia.org/wiki/File:Istanbul_photos_by_J.Lubbock_2015_876.jpg", "license": "CC BY-SA 3.0"},
            {"id": "owner's Hamlin Hall photograph and gameplay screenshot", "license": "owner-supplied, project use"}]},
        {"asset": "buildings/v22 BSC-021, ground/v22", "sources": [{"id": "materials as 17A-21A (Poly Haven / ambientCG CC0 scans, photo-projected walls)", "license": "CC0-1.0 / project photographs"}]}]}
    (PUB / "licenses22.json").write_text(json.dumps(lic, indent=1, ensure_ascii=False), encoding="utf-8")
    md = (PUB / "LICENSES.md").read_text(encoding="utf-8").split("\n## Step 22A")[0]
    md += ("\n## Step 22A\n- distant/v22 terrain: Copernicus GLO-30 DEM (free, attribution: produced using Copernicus WorldDEM-30 (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA)\n"
           "- distant/v22 coastline, land cover, roads, landmarks: (c) OpenStreetMap contributors, ODbL-1.0\n"
           "- distant/v22 buildings: Overture Maps Foundation buildings (OSM, ODbL; Microsoft ML footprints, CDLA-Permissive-2.0 / ODbL)\n"
           "- comparison photographs (reference only): Wikimedia Commons, CC BY-SA 3.0 (see licenses22.json)\n")
    (PUB / "LICENSES.md").write_text(md, encoding="utf-8")
    print("published 22A", "(ground kept on v18)" if keep_ground else "")


if __name__ == "__main__":
    main()
