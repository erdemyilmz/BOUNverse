"""Step 19A compressed runtime variants of the v19 tree files (as compress18.py trees: windpack18 + gltfpack meshopt +
KTX2/UASTC normals, wind data verified). Masters untouched. Output: work/v19/compressed/trees/<category>/<file>_meshopt_ktx2.glb
+ compression19.json."""
import json
from pathlib import Path
import compress18 as C
import windpack18

NG = C.NG; L19 = NG / "work/v19/library"; OUT = NG / "work/v19/compressed"


def main():
    rows = []
    for src in sorted(L19.glob("tree_*/*_lod[01].glb")):
        d = OUT / "trees" / src.parent.name; d.mkdir(parents=True, exist_ok=True)
        packed = d / (src.stem + "_windpacked.glb"); windpack18.pack(src, packed)
        full = d / (src.stem + "_meshopt_ktx2.glb")
        C.run([C.GP, "-i", packed, "-o", full, "-cc", "-vtf", "-kn", "-km", "-ke", "-kv", "-vp", "16", "-tc", "-tu", "normal,attrib", "-tq", "9"])
        j, _ = windpack18.read(full)
        ok = all("COLOR_1" in p["attributes"] and "TEXCOORD_1" in p["attributes"] for m in j["meshes"] for p in m["primitives"]) and \
            any("windPivots" in (n.get("extras") or {}) for n in j["nodes"])
        ext = sorted({k for m in j.get("materials", []) for k in (m.get("extensions") or {})})
        packed.unlink()
        rows.append({"file": f"{src.parent.name}/{src.name}", "master_bytes": src.stat().st_size, "meshopt_ktx2_bytes": full.stat().st_size, "wind_preserved": ok, "material_extensions": ext})
        print(rows[-1], flush=True)
    (OUT / "compression19.json").write_text(json.dumps({"trees": rows, "total_master": sum(r["master_bytes"] for r in rows), "total_compressed": sum(r["meshopt_ktx2_bytes"] for r in rows)}, indent=1))


if __name__ == "__main__":
    main()
