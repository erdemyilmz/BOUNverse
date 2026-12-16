"""Publish Step 17A to frontend/public/campus/production/ (manifest schema stays bounverse.production.v1 so the app's
validator accepts it; Step 17A fields are additive). 16A files are kept; the 16A manifest is saved as manifest.v16.json.
  buildings/v17/<B>_lod{0,1}.glb  realism pass + lightmap layout on TEXCOORD_2 (7 buildings, 3 of them new)
  ground/v17/guney_ground_lod{0,1}.glb
  lightmaps/v17/<stem>.hdr        indirect-only irradiance (sky + bounce, no direct sun), linear RGBE, intensity 1
  lightmaps/v17/lightmaps.json    bounverse.indirect.v1 contract (one entry per asset/LOD/material)
  library/tree_stonepine, tree_plane  new trees"""
import copy
import datetime
import hashlib
import json
import shutil

import numpy as np

from common_ng import NG, CAMPUS
from glb_io import Doc, rewrite
import publish16 as P16
from realism17 import bpos

PUB = CAMPUS / "production"; BK = NG / "work/bake17"
OLD = {"BSC-021": "Hamlin Hall", "BSC-018": "Washburn Hall", "BSC-057": "Albert Long Hall", "BSC-050": "Anderson Hall"}
NEW = {"BSC-053": ("bldg-osm-way-162852672", [], "Van Millingen Hall (Rectorate)"),
       "BSC-041": ("bldg-osm-way-162852671", ["bldg-osm-way-350966143"], "Henrietta Washburn Hall and Dodge Hall (Student Activities Building)"),
       "BSC-048": ("bldg-osm-way-162852660", [], "Infirmary (Revir)")}
sha = P16.sha


def runtime_glb(src, dst):
    """Materials used both by lightmapped primitives (TEXCOORD_2) and by runtime-lit detail primitives are split: the
    detail copy is renamed '<name>_rt', so material-name lightmap binding never meets a mesh without uv2."""
    doc = Doc(src); prims = doc.prims(); mats = doc.j["materials"]
    lm = {p["material"] for p in prims if p.get("uv2") is not None}
    extra, clone = [], {}
    for p in prims:
        if p.get("uv2") is None and p["material"] in lm:
            if p["material"] not in clone:
                m = copy.deepcopy(mats[p["material"]]); m["name"] = m["name"] + "_rt"; extra.append(m); clone[p["material"]] = len(mats) + len(extra) - 1
            p["material"] = clone[p["material"]]
    root = doc.root()
    rx = (root or {}).get("extras") or {}
    dst.parent.mkdir(parents=True, exist_ok=True)
    rewrite(doc, prims, dst, extra_materials=extra, root_extras={**rx, "lightmap": {"texCoord": 2, "contract": "production/lightmaps/v17/lightmaps.json"}})
    names = sorted({mats[m]["name"] for m in lm})
    return names, sum(len(p["idx"]) for p in prims)


def main():
    camp = json.loads((CAMPUS / "campus.json").read_text(encoding="utf-8"))
    man = json.loads((PUB / "manifest.json").read_text(encoding="utf-8"))
    if man.get("step") != "17A":
        shutil.copy2(PUB / "manifest.json", PUB / "manifest.v16.json")
    entries = []
    sky = json.load(open(BK / "sky.json"))

    def lightmap(stem, aid, lod, mats, glbsha):
        src = BK / f"{stem}_lightmap.hdr"; rel = f"lightmaps/v17/{stem}.hdr"
        f = P16.cp(src, rel)
        for m in mats:
            entries.append({"assetId": aid, "lod": f"lod{lod}", "material": m, "geometrySha256": glbsha, "url": f["url"], "sha256": f["sha256"],
                            "uvChannel": 2, "encoding": "rgbe", "intensity": 1.0, "indirectOnly": True, "includesAO": True, "includesSkyBounce": True})
        return f

    blds = []
    for b in list(OLD) + list(NEW):
        lods, lmf = {}, {}
        aid = f"arch-{b}" if b in OLD else NEW[b][0]
        for lod in (0, 1):
            dst = PUB / f"buildings/v17/{b}_lod{lod}.glb"
            mats, tri = runtime_glb(BK / f"{b}_lod{lod}_lm.glb", dst)
            f = {"url": f"production/buildings/v17/{b}_lod{lod}.glb", "bytes": dst.stat().st_size, "sha256": sha(dst), "triangles": tri}
            lods[f"lod{lod}"] = f
            lmf[f"lod{lod}"] = lightmap(f"{b}_lod{lod}", aid, lod, mats, f["sha256"])
        if b in OLD:
            old = next(e for e in man["buildings"] if e["assetId"] == aid)
            e = {**old, "lods": lods}
            e["step17"] = {"realism": "simplified window interiors (inferred), per-window glass roughness, per-facade stone offsets, weathering in COLOR_0, roof weathering",
                           "lightmap_files": lmf, "previous_lods_16A": old["lods"]}
        else:
            a = next(x for x in camp["assets"] if x["id"] == NEW[b][0])
            meta = json.load(open(NG.parent.parent / f"data/architecture/{b}/metadata.json", encoding="utf-8"))
            e = {"assetId": aid, "name": NEW[b][2], "registryId": b, "replaces": aid, "alsoReplaces": NEW[b][1],
                 "position": bpos(b), "rotation": [0, 0, 0], "scale": [1, 1, 1],
                 "colliderUrl": f"models/architecture/{b}_collider.glb",
                 "collider_note": "new collider from the architecture pipeline (footprint prism to the eaves); the campus placeholder collider of the same footprint can stay or be swapped",
                 "lods": lods, "evidence": "inferred massing on the GIS footprint; facade materials and window style read from photographs (see sources); no photographic texture",
                 "placeholder_position": a["position"], "sources": meta.get("sources", []),
                 "step17": {"lightmap_files": lmf, "spec": f"pipeline/config/architecture/{b}.json"}}
            if b == "BSC-041":
                e["step17"]["dodge_hall"] = "Dodge Hall (BSC-074, OSM way 350966143) lies entirely inside this footprint and is the 'dodge_hall' block of this model; its placeholder is enclosed by the new walls"
        blds.append(e)
    man["buildings"] = blds
    # ground
    g = man["ground"]; glods, glm = {}, {}
    for lod in (0, 1):
        dst = PUB / f"ground/v17/guney_ground_lod{lod}.glb"
        mats, tri = runtime_glb(BK / f"guney_ground_lod{lod}_lm.glb", dst)
        glods[f"lod{lod}"] = {"url": f"production/ground/v17/guney_ground_lod{lod}.glb", "bytes": dst.stat().st_size, "sha256": sha(dst)}
        glm[f"lod{lod}"] = lightmap(f"guney_ground_lod{lod}", g["assetId"], lod, mats, glods[f"lod{lod}"]["sha256"])
    g["step17"] = {"previous_lods_16A": g["lods"], "lightmap_files": glm, "albedo": "paving calibrated to weathered-paving albedo (concrete .26, setts .19, court .24, stairs .27 linear), darker wall-foot strips"}
    g["lods"] = glods
    # library (adds the trees)
    lib = json.load(open(NG / "work/library/library.json"))
    man["library"] = []
    for k, v in sorted(lib.items(), key=lambda kv: (kv[1]["category"], kv[0])):
        lods = {lk: dict(P16.cp(NG / "work/library" / lv["file"], f"library/{lv['file']}"), triangles=lv["triangles"]) for lk, lv in v["lods"].items()}
        e = {kk: v[kk] for kk in ("id", "category", "description", "height_m", "crown_diameter_m", "license", "license_url", "authors", "source_page", "pivot", "alpha", "wind") if kk in v}
        e.update({"lods": lods, "derived_from": v.get("derived_from"), "scale_from_source": v.get("scale_from_source", 1.0), "source_files_sha256": v.get("files_sha256")})
        man["library"].append(e)
    # lightmap contract
    contract = {"schema": "bounverse.indirect.v1", "lightingProfile": "production-daylight-v1", "entries": entries,
                "bake": {"renderer": "Blender 4.5 LTS Cycles (OptiX, local GPU)", "passes": "DIFFUSE DIRECT from the sky with the sun disk removed + DIFFUSE INDIRECT (sky and sun bounces); the direct sun term is never baked",
                         "sky": "daylight.hdr with the sun disk (61 px around the peak) replaced by the surrounding sky, rotated 0.35 rad as the app does; strength 0.95",
                         "sun": {"strength": 3.0, "colour": "0xfff6ee", "direction_three": sky["sun_dir_three"], "angle_deg": 0.53},
                         "samples": {"sky": 512, "bounce": 1024}, "bounces": {"max": 8, "diffuse": 6, "glossy": 2},
                         "units": "texel = irradiance E in three.js units (lightMapIntensity 1 reproduces the app's sky diffuse: Lambert x E). Validated: a sun of strength 1 bakes E = 1 on a facing surface",
                         "validity": "texels whose bake rays start inside other parts of the same model are detected (back-face hits) and refilled from visible texels of the same chart",
                         "occluders": "terrain, all production buildings, campus building models within 230 m, the Guney hardscape; vegetation is not baked (dynamic, shadowed at runtime)"},
                "runtime": {"replace": "diffuse sky irradiance (IBL diffuse, hemisphere, ambient) on lightmapped materials; keep the real-time sun, its shadows and IBL specular",
                            "ao": "includesAO: the bake already holds the occlusion, so the GLB's TEXCOORD_1 aoMap must not darken it again",
                            "materials_rt": "materials ending in _rt (frames, railings, small ornaments) and glass carry no lightmap and stay lit by the app's sky"}}
    (PUB / "lightmaps/v17").mkdir(parents=True, exist_ok=True)
    (PUB / "lightmaps/v17/lightmaps.json").write_text(json.dumps(contract, indent=1), encoding="utf-8")
    man["lightmaps"] = "production/lightmaps/v17/lightmaps.json"
    man["step"] = "17A"; man["generated"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    man["frame"]["buildings"] = "GLB vertices are relative to `position`; for the three new buildings `assetId` is the campus placeholder they replace (hide it, and also `alsoReplaces`)"
    man["compression"]["lightmaps"] = "Radiance RGBE (.hdr), linear float; LOD0 2048 px, LOD1 1024 px; KTX2/BC6H would cut the size ~4x but needs an external encoder"
    man["materials"]["step17"] = {"glass": "base colour = simplified interior atlas (inferred, 16 rooms), roughness map with smudges, faint normal; one interior cell per window",
                                  "vertex_colour": "masonry COLOR_0 now also carries weathering (wall-foot damp, ledge grime, per-facade tone, mottling)",
                                  "rt_suffix": "<name>_rt = runtime-lit copy of a lightmapped material, used by parts too small to lightmap"}
    man["not_included"]["pine_tree_01, fir_tree_01 (Poly Haven)"] = "too heavy; replaced by the procedural stone pine (tree_stonepine) built from pine_sapling_small needle cards"
    (PUB / "manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
    lic = (PUB / "LICENSES.md").read_text(encoding="utf-8").split("\n## Step 17A")[0]
    lic += "\n## Step 17A\n\n" + "\n".join([
        "- trees stonepine_a/b/c, plane_a/b: procedural; needle cards rendered from Poly Haven pine_sapling_small (CC0, https://polyhaven.com/a/pine_sapling_small), leaf cards from tree_small_02 (CC0); bark textures pine_bark and bark_platanus (CC0, https://polyhaven.com/a/pine_bark, https://polyhaven.com/a/bark_platanus)",
        "- plaster texture of the new Rectorate and Infirmary models: Poly Haven white_plaster_rough_02 (CC0, https://polyhaven.com/a/white_plaster_rough_02)",
        "- window interiors: procedural (no source imagery)",
        "- reference photographs used only to read colours and styles (not used as textures, not redistributed): Wikimedia Commons 'South Campus Rectorate Building .jpg' and 'Boğaziçi University South Campus Detail.jpg' (Ks2754, CC BY-SA 4.0); Boğaziçi University GIS POI photos geopoi/51/77, 73/126, 167/167",
        "- lightmaps: baked from the app's daylight.hdr (sun removed) and the models above"]) + "\n"
    (PUB / "LICENSES.md").write_text(lic, encoding="utf-8")
    tot = sum(p.stat().st_size for p in PUB.rglob("*") if p.is_file())
    print("published", round(tot / 1e6, 1), "MB;", len(blds), "buildings,", len(entries), "lightmap entries,", len(man["library"]), "library assets")


if __name__ == "__main__":
    main()
