"""Step 21A compressed runtime variants (masters untouched): vegetation library (trees, shrubs, hedge, climber card set)
wind-packed as 18A/19A + gltfpack meshopt + KTX2; garden meshes (garden, banks, court fence, Washburn climber) meshopt +
KTX2. Output: work/v21/compressed/** + compression21.json."""
import json
import compress18 as C
import windpack18

NG = C.NG; V = NG / "work/v21"; OUT = V / "compressed"
COMMON = ["-cc", "-vtf", "-kn", "-km", "-ke", "-kv", "-vp", "16", "-tc", "-tu", "normal,attrib", "-tq", "9"]


def main():
    rows = []
    for src in sorted(V.glob("library/*/*_lod[01].glb")):
        d = OUT / "library" / src.parent.name; d.mkdir(parents=True, exist_ok=True)
        packed = d / (src.stem + "_windpacked.glb"); windpack18.pack(src, packed)
        full = d / (src.stem + "_meshopt_ktx2.glb"); C.run([C.GP, "-i", packed, "-o", full] + COMMON)
        j, _ = windpack18.read(full)
        ok = all("COLOR_1" in p["attributes"] and "TEXCOORD_1" in p["attributes"] for m in j["meshes"] for p in m["primitives"]) and \
            any("windPivots" in (n.get("extras") or {}) for n in j["nodes"])
        ext = sorted({k for m in j.get("materials", []) for k in (m.get("extensions") or {})})
        packed.unlink()
        rows.append({"file": f"library/{src.parent.name}/{src.name}", "master_bytes": src.stat().st_size, "compressed_bytes": full.stat().st_size, "wind_preserved": ok, "material_extensions": ext})
        print(rows[-1], flush=True)
    for src in sorted((V / "garden").glob("*.glb")):
        if "_qa" in src.stem or src.stem.startswith("hardscape") or src.stem.startswith("plants"): continue
        d = OUT / "garden"; d.mkdir(parents=True, exist_ok=True); full = d / (src.stem + "_meshopt_ktx2.glb")
        C.run([C.GP, "-i", src, "-o", full] + COMMON)
        mo = d / (src.stem + "_meshopt.glb"); C.run([C.GP, "-i", src, "-o", mo] + COMMON[:8])
        j, _ = windpack18.read(full); ext = sorted({k for m in j.get("materials", []) for k in (m.get("extensions") or {})})
        rows.append({"file": f"garden/{src.name}", "master_bytes": src.stat().st_size, "compressed_bytes": full.stat().st_size, "meshopt_only_bytes": mo.stat().st_size, "material_extensions": ext,
                     "note": "photo textures: the KTX2 file can be larger on disk than the JPEG master but is ~4-6x smaller in GPU memory; the meshopt-only file keeps the JPEGs"})
        print(rows[-1], flush=True)
    (OUT / "compression21.json").write_text(json.dumps({"files": rows, "total_master": sum(r["master_bytes"] for r in rows), "total_compressed": sum(r["compressed_bytes"] for r in rows)}, indent=1))


if __name__ == "__main__":
    main()
