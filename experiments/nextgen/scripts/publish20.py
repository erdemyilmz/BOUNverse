"""Publish Step 20A to frontend/public/campus/production/ (schema bounverse.production.v1, 20A fields additive).
New v20 paths only; earlier files stay; the 19A manifest is saved as manifest.v19.json.
  buildings/v20/        Anderson Hall (BSC-050, rebuilt) and Washburn Hall (BSC-018, corner tower added), LOD0/LOD1
  lightmaps/v20/        their lightmaps (same bake set-up as 18A/19A) + lightmaps.json (19A entries with these two replaced)
  compressed/v20/       KTX2 rgba16f lightmaps for both, meshopt+KTX2 building variants; compressed.json = 19A index with
                        the two lightmap entries replaced
  materials/v20/        the Step 20A architectural material library (CC0 scans re-toned; material.json each)
  licenses20.json, LICENSES.md (appended)"""
import datetime, json, shutil, subprocess, tempfile
from pathlib import Path
import cv2, numpy as np
from common_ng import NG, CAMPUS
import publish16 as P16
import publish17 as P17

PUB = CAMPUS / "production"; BK = NG / "work/bake20"; W = NG.parent.parent
sha = P16.sha; cp = P16.cp
KTX = NG / "tools/ktx/bin/ktx.exe"; GP = NG / "tools/gltfpack/gltfpack.exe"
B20 = {"BSC-050": {"assetId": "arch-BSC-050", "spec": "data/architecture/BSC-050/v20/spec20.json", "builder": "pipeline/architecture/anderson20.py",
                   "change": "rebuilt from photographs (two-storey arched loggias, shaped gables, rusticated window surrounds, hooded third-floor arches, tripartite bay windows, arched entrances); footprint, position, base and height unchanged (height confirmed by two photographs)",
                   "evidence": "observed (owner's night photograph; Commons December 2016 daytime photograph; 1922 Robert College photograph) / inferred where stated in spec20.json"},
       "BSC-018": {"assetId": "arch-BSC-018", "spec": "data/architecture/BSC-018/v20/spec20.json", "builder": "pipeline/architecture/washburn20.py",
                   "change": "corner tower added on the GIS footprint's east-corner projection (1922 and 2019 photographs); the rest of the 14 December model unchanged",
                   "evidence": "observed (tower presence, position, style) / estimated (height 22.0 m +-1.5) / inferred (storeys)"}}


def run(args):
    p = subprocess.run([str(a) for a in args], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr[-2000:])


def ktx_lightmap(src, dst):
    E = cv2.imread(str(src), cv2.IMREAD_UNCHANGED)[..., ::-1]
    raw = Path(tempfile.mkdtemp()) / "lm.raw"
    raw.write_bytes(np.concatenate([E, np.ones_like(E[..., :1])], 2).astype(np.float16).tobytes())
    dst.parent.mkdir(parents=True, exist_ok=True)
    run([KTX, "create", "--raw", "--width", E.shape[1], "--height", E.shape[0], "--format", "R16G16B16A16_SFLOAT", "--assign-tf", "linear", "--zstd", "19", raw, dst])
    shutil.rmtree(raw.parent)


def main():
    man = json.loads((PUB / "manifest.json").read_text(encoding="utf-8"))
    if man.get("step") == "19A":
        shutil.copy2(PUB / "manifest.json", PUB / "manifest.v19.json")
    contract = json.loads((PUB / "lightmaps/v19/lightmaps.json").read_text(encoding="utf-8"))
    cidx = json.loads((PUB / "compressed/v19/compressed.json").read_text(encoding="utf-8"))
    comp_b = {}
    for b, info in B20.items():
        e = next(x for x in man["buildings"] if x["assetId"] == info["assetId"])
        old = {k: dict(v) for k, v in e["lods"].items()}
        contract["entries"] = [x for x in contract["entries"] if x["assetId"] != info["assetId"]]
        lods, lmf = {}, {}
        for lod in (0, 1):
            dst = PUB / f"buildings/v20/{b}_lod{lod}.glb"
            mats, tri = P17.runtime_glb(BK / f"{b}_lod{lod}_lm.glb", dst)
            f = {"url": f"production/buildings/v20/{b}_lod{lod}.glb", "bytes": dst.stat().st_size, "sha256": sha(dst), "triangles": tri}
            lods[f"lod{lod}"] = f
            lm = cp(BK / f"{b}_lod{lod}_lightmap.hdr", f"lightmaps/v20/{b}_lod{lod}.hdr"); lmf[f"lod{lod}"] = lm
            for m in mats:
                contract["entries"].append({"assetId": info["assetId"], "lod": f"lod{lod}", "material": m, "geometrySha256": f["sha256"], "url": lm["url"], "sha256": lm["sha256"],
                                            "uvChannel": 2, "encoding": "rgbe", "intensity": 1.0, "indirectOnly": True, "includesAO": True, "includesSkyBounce": True})
            k = PUB / f"compressed/v20/lightmaps/{b}_lod{lod}.ktx2"; ktx_lightmap(BK / f"{b}_lod{lod}_lightmap.hdr", k)
            cidx["lightmaps"][f"{b}_lod{lod}"] = {"url": f"production/compressed/v20/lightmaps/{b}_lod{lod}.ktx2", "bytes": k.stat().st_size, "sha256": sha(k),
                                                 "master": lm["url"], "masterSha256": lm["sha256"], "encoding": "ktx2-rgba16f", "vkFormat": "R16G16B16A16_SFLOAT",
                                                 "supercompression": "zstd 19", "colorSpace": "linear", "rows": "row 0 = top (same orientation as the .hdr master); set flipY false as for the HDR"}
            cg = PUB / f"compressed/v20/buildings/{b}_lod{lod}.glb"; cg.parent.mkdir(parents=True, exist_ok=True)
            run([GP, "-i", dst, "-o", cg, "-cc", "-vtf", "-kn", "-km", "-ke", "-kv", "-vp", "16", "-tc", "-tu", "normal,attrib", "-tq", "9"])
            comp_b[f"{b}_lod{lod}"] = {"url": f"production/compressed/v20/buildings/{b}_lod{lod}.glb", "bytes": cg.stat().st_size, "sha256": sha(cg),
                                      "master": f["url"], "masterSha256": f["sha256"], "encoding": "meshopt (EXT_meshopt_compression) + KTX2 (KHR_texture_basisu)",
                                      "uv2": "kept (float TEXCOORD_2, -vtf) for the lightmap"}
        e["lods"] = lods
        e["step20"] = {"change": info["change"], "evidence": info["evidence"], "spec": info["spec"], "builder": info["builder"],
                       "lightmap_files": lmf, "replaces_lods": old, "collider": "unchanged: footprint, base and height unchanged; facade relief (bays +0.45 m, tower +0.42 m) is visual only"}
        e["evidence"] = info["evidence"]
    contract["step20"] = "19A entries, with Anderson Hall and Washburn Hall replaced by their Step 20A models (same bake set-up as 18A)"
    (PUB / "lightmaps/v20").mkdir(parents=True, exist_ok=True)
    (PUB / "lightmaps/v20/lightmaps.json").write_text(json.dumps(contract, indent=1), encoding="utf-8")
    man["lightmaps"] = "production/lightmaps/v20/lightmaps.json"
    cidx["step"] = "20A"; cidx["note20"] = "lightmaps BSC-050_lod0/1 and BSC-018_lod0/1 point to the Step 20A bakes; everything else as 19A"
    cidx["buildings20"] = comp_b
    (PUB / "compressed/v20").mkdir(parents=True, exist_ok=True)
    (PUB / "compressed/v20/compressed.json").write_text(json.dumps(cidx, indent=1), encoding="utf-8")
    man["compression"]["step18"]["index"] = "production/compressed/v20/compressed.json"
    man["compression"]["step20"] = {"index": "production/compressed/v20/compressed.json",
                                    "buildings": "meshopt + KTX2 variants of the two Step 20A buildings under compressed/v20/buildings (listed in compressed.json 'buildings20', keyed by master url + sha256; optional)"}
    # material library
    mats = {}
    for d in sorted((W / "data/architecture/materials").glob("a20_*")):
        for f in d.iterdir():
            mats.setdefault(d.name, {})[f.name] = cp(f, f"materials/v20/{d.name}/{f.name}")
    man["materials20"] = {"library": mats, "note": "Step 20A architectural material library: CC0 Poly Haven scans re-toned to colours sampled from campus photographs; tile size and colour evidence in each material.json. Components: pipeline/architecture/components20.py"}
    man["step"] = "20A"; man["generated"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    (PUB / "manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
    prov = json.loads((W / "data/references/commons20/commons20.json").read_text(encoding="utf-8"))
    lic = {"step": "20A", "items": [
        {"asset": "materials/v20 and the two buildings' textures", "sources": [{"id": f"Poly Haven {i}", "url": f"https://polyhaven.com/a/{i}", "license": "CC0-1.0"} for i in
                                                                             ("old_stone_wall", "castle_wall_slates", "sandstone_blocks_08", "beige_wall_001", "clay_roof_tiles_02", "roof_slates_02", "wood_peeling_paint_weathered", "rusty_painted_metal")]},
        {"asset": "buildings/v20 (reference photographs, not used as textures)", "sources": [{"id": "owner's night photograph of Anderson Hall (data/references/anderson20)", "license": "owner-supplied, project use"}] +
         [{"id": p.get("title"), "url": p.get("page"), "license": p.get("license"), "author": p.get("author")} for p in (prov if isinstance(prov, list) else prov.get("files", []))]},
        {"asset": "footprints", "sources": [{"id": "university GIS ykr_yapi / OpenStreetMap", "license": "ODbL-1.0 for OSM (attribution: OpenStreetMap contributors)"}]}]}
    (PUB / "licenses20.json").write_text(json.dumps(lic, indent=1, ensure_ascii=False), encoding="utf-8")
    md = (PUB / "LICENSES.md").read_text(encoding="utf-8").split("\n## Step 20A")[0]
    md += ("\n## Step 20A\n- materials/v20 and buildings/v20 textures: Poly Haven old_stone_wall, castle_wall_slates, sandstone_blocks_08, beige_wall_001, clay_roof_tiles_02, roof_slates_02, wood_peeling_paint_weathered, rusty_painted_metal (CC0, https://polyhaven.com/a/<id>)\n"
           "- buildings/v20: photographs used only as visual reference (owner's night photograph; Wikimedia Commons photographs listed in licenses20.json with author and licence; 1922 Robert College photographs, public domain)\n")
    (PUB / "LICENSES.md").write_text(md, encoding="utf-8")
    print("published 20A:", ", ".join(B20))


if __name__ == "__main__":
    main()
