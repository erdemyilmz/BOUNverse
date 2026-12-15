"""Publish Step 16A production assets to frontend/public/campus/production/ with manifest v1 (bounverse.production.v1)."""
import datetime
import hashlib
import json
import shutil

from common_ng import NG, CAMPUS, asset

PUB = CAMPUS / "production"
NAMES = {"BSC-021": "Hamlin Hall", "BSC-018": "Washburn Hall", "BSC-057": "Albert Long Hall", "BSC-050": "Anderson Hall"}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def cp(src, rel):
    dst = PUB / rel; dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, dst)
    return {"url": f"production/{rel}", "bytes": dst.stat().st_size, "sha256": sha(dst)}


def main():
    camp = json.loads((CAMPUS / "campus.json").read_text(encoding="utf-8"))
    man = {"schema": "bounverse.production.v1", "generated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
           "frame": {"units": "metres", "axes": "campus local: X east, Y up, Z south", "origin": camp["origin"],
                     "buildings": "GLB vertices are relative to `position` (same convention and position as campus.json arch-* assets)",
                     "ground": "GLB vertices are absolute campus-local coordinates (position [0,0,0])",
                     "library": "GLB origin = ground contact point, Y up, metres; place with your own transform"},
           "compression": {"meshes": "KHR_mesh_quantization (int8 normals, uint16 TEXCOORD_1, uint8 COLOR_0); required extension, supported by three.js GLTFLoader",
                           "textures": "JPEG (colour, normal, ORM), PNG only for alpha cards. KTX2/Basis not produced here (needs an external encoder binary); the textures are power-of-two and can be transcoded without changes"},
           "lod": {"lod0": "use below ~70 m camera distance", "lod1": "beyond ~70 m (buildings) / ~35 m (library props)"},
           "materials": {"naming": "authored material name + '_photo' for masonry (e.g. ham_stone_photo, ham_trim_photo); glass/frame/iron/recess/roof keep the authored names, so architectural-materials.ts classifies them unchanged",
                         "vertex_colour": "masonry primitives carry COLOR_0 = photographed, de-lit albedo / 0.55 (linear). GLTFLoader enables vertexColors automatically; keep it on.",
                         "ao": "masonry occlusionTexture uses TEXCOORD_1 (baked geometric AO, building + terrain). three.js maps it to aoMap channel 1 automatically.",
                         "photo_atlas": "these assets already contain the photographic information; the runtime photo-atlas blend (photo-surfaces.ts) should be skipped for them to avoid double application",
                         "lighting": "calibrated under the app's lighting (AgX, daylight.hdr env 0.95, sun 3); trim albedo anchored at linear 0.42"},
           "buildings": [], "ground": None, "library": []}
    for b in ("BSC-021", "BSC-018", "BSC-057", "BSC-050"):
        meta = json.load(open(NG / f"work/prod/{b}/meta.json"))
        a = asset(f"arch-{b}")
        lods = {k: dict(cp(NG / f"work/prod/{b}/{v['file']}", f"buildings/{v['file']}"), triangles=v["triangles"]) for k, v in meta["lods"].items()}
        man["buildings"].append({
            "assetId": f"arch-{b}", "name": NAMES[b], "replaces": f"arch-{b}", "position": a["position"], "rotation": a.get("rotation", [0, 0, 0]),
            "scale": a.get("scale", [1, 1, 1]), "colliderUrl": a.get("colliderUrl") or f"models/architecture/{b}_collider.glb",
            "collider_note": "geometry surfaces are the authored model's (masonry only subdivided in-plane), so the existing collider stays valid",
            "lods": lods, "evidence": meta.get("observation", "observed"), "observed_share_by_part": meta["observed_share_by_part"],
            "calibrated_albedo_medians_linear": meta["calibrated_albedo_medians_linear"],
            "inferred": "unobserved masonry: photographed part median colour (or a default limestone/rubble colour where the building was never filmed); stone texture: Hamlin's photo-derived rubble tile; window/door layout from the GIS architectural model, not from photographs"})
    g = json.load(open(NG / "work/prod/ground/meta.json"))
    man["ground"] = {"assetId": "guney-ground", "position": [0, 0, 0], "zone_xz": g["zone_xz"],
                     "lods": {k: cp(NG / f"work/prod/ground/{v['file']}", f"ground/{v['file']}") for k, v in g["lods"].items()},
                     "surfaces": g["surfaces"], "replaces_stair_assets": g["stairs"],
                     "render": "draped 3 cm above the corrected terrain; render after the terrain with polygonOffset (factor -1, units -4) and receiveShadow; it does not replace the terrain mesh or its colliders",
                     "replaces": "the experimental photogrammetric ground (campus/nextgen/groundpg_photo.glb, ground_photo.glb)"}
    lib = json.load(open(NG / "work/library/library.json"))
    for k, v in sorted(lib.items(), key=lambda kv: (kv[1]["category"], kv[0])):
        lods = {lk: dict(cp(NG / "work/library" / lv["file"], f"library/{lv['file']}"), triangles=lv["triangles"]) for lk, lv in v["lods"].items()}
        e = {kk: v[kk] for kk in ("id", "category", "description", "height_m", "license", "license_url", "authors", "source_page") if kk in v}
        e.update({"lods": lods, "derived_from": v.get("derived_from"), "scale_from_source": v.get("scale_from_source", 1.0), "source_files_sha256": v.get("files_sha256")})
        man["library"].append(e)
    man["textures_cc0"] = []
    for t in ("cobblestone_floor_08", "concrete_pavement", "granite_tile_04", "concrete_floor_02"):
        p = json.load(open(NG / f"library/src/tex_{t}/provenance.json"))
        man["textures_cc0"].append({k: p[k] for k in ("id", "name", "source_page", "license", "authors", "real_size_m")})
    man["not_included"] = {"pine_tree_01, fir_tree_01 (Poly Haven)": "needles modelled as 7-17 million solid triangles; no browser-weight reduction preserves them. Keep the app's ez-tree umbrella pine / conifer for stone pines.",
                           "metal railings": "the architectural models already carry separate iron railings (BSC-021_iron); the court fence and stair railing are contract structures rendered by the app",
                           "ktx2": "see compression.textures"}
    (PUB / "manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
    # human-readable licences
    lines = ["# Production environment assets: licences and provenance", "",
             "Buildings and ground: generated by the BOUNverse pipeline (Step 16A) from the GIS architectural models, the project's own video frames and the CC0 materials below.", "",
             "## CC0 sources (Poly Haven, https://polyhaven.com/license)", ""]
    for e in man["library"]:
        auth = ", ".join(e.get("authors") or {}) if isinstance(e.get("authors"), dict) else str(e.get("authors"))
        lines.append(f"- {e['id']} ({e['description']}): {e['source_page']}, {e['license']}, authors: {auth}" + (f"; derived from {', '.join(e['derived_from'])}" if e.get("derived_from") else ""))
    for t in man["textures_cc0"]:
        auth = ", ".join(t.get("authors") or {}) if isinstance(t.get("authors"), dict) else str(t.get("authors"))
        lines.append(f"- texture {t['id']}: {t['source_page']}, {t['license']}, authors: {auth}")
    (PUB / "LICENSES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    tot = sum(p.stat().st_size for p in PUB.rglob("*") if p.is_file())
    print("published", round(tot / 1e6, 1), "MB", len(man["buildings"]), "buildings", len(man["library"]), "library assets")


if __name__ == "__main__":
    main()
