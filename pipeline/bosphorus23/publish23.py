"""Step 23A: publish the distant environment v23 next to v22 (v22 stays as the rollback).

frontend/public/campus/production/distant/v23/
  environment23.json        index (schema bounverse.distant.v2): which v22 layers are reused, which v23 layers replace them
  buildings/chunks/*.glb    meshopt, 14-bit positions; textures moved to ../../tex/<sha256>.ktx2|jpg (shared, content-addressed)
  tex/                      shared facade / roof textures
  bridges/*.glb, bridges23.json
  canopy/*.glb, canopy23.json
  vegetation/crowns_*.bin, vegetation.json   (22A layout, reshaped / recoloured)
  waterfront/*.glb, waterfront23.json
The terrain, landcover, water tiles, landmarks (except bridges), grid and viewshed are not copied: environment23.json points
at ../v22/ for them.
usage: python -m bosphorus23.publish23"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

from common import DATA_DIR

ROOT = DATA_DIR.parent
SRC = DATA_DIR / "bosphorus/v23"
PUB = ROOT / "frontend/public/campus/production/distant/v23"
V22 = ROOT / "frontend/public/campus/production/distant/v22"
GP = ROOT / "experiments/nextgen/tools/gltfpack/gltfpack.exe"
KTX = ROOT / "experiments/nextgen/tools/ktx"
sys.path.insert(0, str(ROOT / "experiments/web22d"))
from glbshare import share  # noqa: E402


def pack(src: Path, dst: Path, textures: bool = False):
    dst.parent.mkdir(parents=True, exist_ok=True)
    args = [str(GP), "-i", str(src), "-o", str(dst), "-cc", "-kn", "-km", "-ke", "-vp", "14", "-noq" if False else "-vpi"]
    args = [a for a in args if a != "-vpi"]
    if textures: args += ["-tc", "-tq", "8"]
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0 or not dst.exists():
        raise RuntimeError(f"gltfpack {src.name}: {r.stderr[-400:]}")
    return dst.stat().st_size


def main():
    if PUB.exists(): shutil.rmtree(PUB)
    PUB.mkdir(parents=True)
    sizes = {}
    # buildings: pack with KTX2 (basis) textures when gltfpack can, else keep JPEG; then share textures
    b = json.load(open(SRC / "buildings/buildings23.json"))
    tex_mode = "jpg"     # 13 small shared JPEGs (~0.6 MB in all); KTX2 per chunk would re-encode them 300 times
    for ch in b["chunks"]:
        for k, L in ch["lods"].items():
            s = SRC / "buildings" / L["file"]; d = PUB / "buildings" / L["file"]
            try:
                L["bytes_raw"] = L.get("bytes"); L["bytes"] = pack(s, d, textures=tex_mode == "ktx2")
            except RuntimeError as e:
                if tex_mode == "ktx2":
                    print("KTX2 failed, JPEG textures:", str(e)[:200]); tex_mode = "jpg"; L["bytes"] = pack(s, d)
                else: raise
            share(d, PUB / "tex"); L["bytes"] = d.stat().st_size
    b["textures"] = f"shared, content-addressed ../../tex/<sha256>.{tex_mode} (immutable)"
    b["published"] = {"glb": "meshopt (EXT_meshopt_compression), positions 14 bit", "textures": tex_mode}
    json.dump(b, open(PUB / "buildings/buildings23.json", "w"), indent=1)
    sizes["buildings"] = sum(p.stat().st_size for p in (PUB / "buildings").rglob("*.glb"))
    sizes["tex"] = sum(p.stat().st_size for p in (PUB / "tex").rglob("*"))
    for layer, idx in (("bridges", "bridges23.json"), ("canopy", "canopy23.json"), ("waterfront", "waterfront23.json")):
        J = json.load(open(SRC / layer / idx))
        for f in sorted((SRC / layer).glob("*.glb")):
            pack(f, PUB / layer / f.name)
        def fix(o):
            if isinstance(o, dict):
                if "file" in o and str(o["file"]).endswith(".glb") and (PUB / layer / o["file"]).exists(): o["bytes"] = (PUB / layer / o["file"]).stat().st_size
                for v in o.values(): fix(v)
            elif isinstance(o, list):
                for v in o: fix(v)
        fix(J)
        J["published"] = {"glb": "meshopt (EXT_meshopt_compression), positions 14 bit"}
        json.dump(J, open(PUB / layer / idx, "w"), indent=1)
        sizes[layer] = sum(p.stat().st_size for p in (PUB / layer).glob("*.glb"))
    (PUB / "vegetation").mkdir()
    for f in (SRC / "vegetation").iterdir(): shutil.copy2(f, PUB / "vegetation" / f.name)
    sizes["vegetation"] = sum(p.stat().st_size for p in (PUB / "vegetation").glob("*.bin"))
    env22 = json.load(open(V22 / "environment22.json"))
    env = {
        "schema": "bounverse.distant.v2", "step": "23A",
        "frame": env22["frame"], "streaming": env22["streaming"],
        "rollback": "production/distant/v22/environment22.json (unchanged; switch the manifest entry back to it)",
        "reuse_from_v22": {k: "../v22/" for k in ("terrain", "landcover", "water", "landmarks", "grid.json", "viewshed.json")},
        "terrain": env22["terrain"], "landcover": env22["landcover"], "viewshed": env22["viewshed"],
        "water": dict(env22["water"], look23={"color_linear_hex": "#14303d", "roughness": 0.22, "note": "darker, bluer Bosphorus water than 22A (#1e3a48 / 0.14); apply to the campus sea mesh too so the two seas match"}),
        "landmarks": dict(env22["landmarks"], hide_when_v23=["bridge_15july", "bridge_fsm", "bridge_yss"], note="v23 bridges replace the three 22A bridge meshes; keep every other landmark"),
        "replaced_by_v23": {
            "buildings": {"url": "buildings/buildings23.json", "replaces": "v22 buildings/*.bin instanced boxes"},
            "bridges": {"url": "bridges/bridges23.json", "replaces": "v22 landmarks bridge_*.glb"},
            "vegetation": {"url": "vegetation/vegetation.json", "replaces": "v22 vegetation (same layout; reshaped / recoloured)"},
        },
        "added_in_v23": {
            "canopy": {"url": "canopy/canopy23.json", "note": "continuous canopy shells; hide within ~120 m of the camera"},
            "waterfront": {"url": "waterfront/waterfront23.json"},
            "maritime": {"url": "../../maritime/v23/manifest.json", "routes": "../../maritime/v23/routes.json"},
        },
        "bytes": sizes, "bytes_total": sum(sizes.values()),
        "rights": "all v23 distant assets are generated locally from OSM / Overture (ODbL) and Copernicus GLO-30 data plus procedural textures (CC0, made here); no photo- or video-derived pixels",
    }
    json.dump(env, open(PUB / "environment23.json", "w"), indent=1)
    print(json.dumps(sizes), round(env["bytes_total"] / 1e6, 1), "MB", tex_mode)


if __name__ == "__main__":
    main()
