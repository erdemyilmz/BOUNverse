"""Publish the Step 18A compressed runtime variants to frontend/public/campus/production/compressed/v18/ (masters stay
where publish18.py put them). Writes compressed/v18/compressed.json, which maps each master URL to its runtime variant.
  trees      meshopt (EXT_meshopt_compression) + KTX2 (KHR_texture_basisu) GLBs, textures shared per species,
             wind in the packed layout (COLOR_1, TEXCOORD_1 float, node extras windPivots)
  ground_veg, decals  same GLBs, images switched to the KTX2 atlases (UASTC + zstd)
  lightmaps  R16G16B16A16_SFLOAT KTX2 + zstd: bit-exact to the RGBE masters (RGBE has <= 8 mantissa bits, half has 10)"""
import json, shutil
from pathlib import Path
from common_ng import NG, CAMPUS
import publish16 as P16
import windpack18 as W

PUB = CAMPUS / "production"; C = NG / "work/v18/compressed"; DST = "compressed/v18"
TREE_IDS = __import__("publish18").TREE_IDS


def ktx_variant(src, dst):
    j, b = W.read(src)
    for im in j["images"]:
        im["uri"] = im["uri"].rsplit(".", 1)[0] + ".ktx2"; im["mimeType"] = "image/ktx2"
    for t in j["textures"]:
        t["extensions"] = {"KHR_texture_basisu": {"source": t.pop("source")}}
    for k in ("extensionsUsed", "extensionsRequired"):
        j[k] = sorted(set(j.get(k, [])) | {"KHR_texture_basisu"})
    j["buffers"][0].pop("uri", None)
    dst.parent.mkdir(parents=True, exist_ok=True); W.write(dst, j, b)


def main():
    man = json.load(open(PUB / "manifest.json", encoding="utf-8")); rep = json.load(open(C / "compression18.json"))
    out = {"schema": "bounverse.compressed.v1", "step": "18A", "requires": ["MeshoptDecoder", "KTX2Loader (basis transcoder)"], "assets": {}, "lightmaps": {}}
    tj = json.load(open(NG / "work/v18/library/trees.json"))
    for k, v in tj.items():
        cat = v["category"]; mid = TREE_IDS[k]
        for lk in v["lods"]:
            f = P16.cp(C / "trees" / cat / f"{k}_{lk}_shared.glb", f"{DST}/library/{cat}/{mid}_{lk}.glb")
            out["assets"].setdefault(mid, {})[lk] = f
        for t in (C / "trees" / cat / "textures").iterdir():
            P16.cp(t, f"{DST}/library/{cat}/textures/{t.name}")
    gv = json.load(open(NG / "work/v18/library/ground_veg/ground_veg.json"))
    for t in (C / "ground_veg/textures").iterdir():
        P16.cp(t, f"{DST}/library/ground_veg/textures/{t.name}")
    for k, v in gv.items():
        for lk, lv in v["lods"].items():
            d = PUB / f"{DST}/library/ground_veg/{k}_{lk}.glb"; ktx_variant(NG / "work/v18/library" / lv["file"], d)
            out["assets"].setdefault(f"veg_{k}", {})[lk] = {"url": f"production/{DST}/library/ground_veg/{k}_{lk}.glb", "bytes": d.stat().st_size, "sha256": P16.sha(d)}
    for t in (C / "decals/textures").iterdir():
        P16.cp(t, f"{DST}/decals/textures/{t.name}")
    for lod in (0, 1):
        d = PUB / f"{DST}/decals/guney_decals_lod{lod}.glb"; ktx_variant(NG / f"work/v18/decals/guney_decals_lod{lod}.glb", d)
        out["assets"].setdefault("guney-decals", {})[f"lod{lod}"] = {"url": f"production/{DST}/decals/guney_decals_lod{lod}.glb", "bytes": d.stat().st_size, "sha256": P16.sha(d)}
    lm = json.load(open(PUB / "lightmaps/v18/lightmaps.json"))
    for e in lm["entries"]:
        stem = e["url"].split("/")[-1][:-4]
        if stem in out["lightmaps"]:
            continue
        f = P16.cp(C / "lightmaps" / f"{stem}_lightmap_rgba16f.ktx2", f"{DST}/lightmaps/{stem}.ktx2")
        out["lightmaps"][stem] = {**f, "master": e["url"], "masterSha256": e["sha256"], "encoding": "ktx2-rgba16f", "vkFormat": "R16G16B16A16_SFLOAT", "supercompression": "zstd 19",
                                  "colorSpace": "linear", "rows": "row 0 = top (same orientation as the .hdr master); set flipY false as for the HDR"}
    out["measurements"] = rep.get("summary"); out["details"] = "experiments/nextgen/work/v18/compressed/compression18.json (published copy: compressed/v18/compression18.json)"
    shutil.copy2(C / "compression18.json", PUB / f"{DST}/compression18.json")
    (PUB / f"{DST}/compressed.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    man["compression"]["step18"] = {"index": f"production/{DST}/compressed.json", "trees": "meshopt + KTX2 (ETC1S colour, UASTC normal/ORM), shared textures per species; wind packed (see manifest.wind.packed)",
                                    "atlases": "UASTC + zstd KTX2 (PSNR >= 30 dB normals, >= 35 dB colour after transcoding)", "lightmaps": "R16G16B16A16_SFLOAT KTX2 + zstd, bit-exact to the RGBE masters, -24 % bytes",
                                    "rejected": "8-bit RGBM/PNG lightmaps (-42 % bytes, p99 relative luminance error 0.4 %) need a fixed range assumption (8) and would clip a brighter future bake; not published",
                                    "not_available": "UASTC-HDR / BC6H lightmaps need a Basis Universal HDR encoder that KTX-Software 4.4.2 does not ship"}
    (PUB / "manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
    tot = sum(p.stat().st_size for p in (PUB / DST).rglob("*") if p.is_file())
    print("compressed v18:", round(tot / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
