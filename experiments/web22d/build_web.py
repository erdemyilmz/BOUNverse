"""Step 22D: build the web distribution of the campus assets from the local production build, without touching it.

  web_assets/v22d/web/campus/...   default web profile: same relative paths as frontend/public/campus, so the app's
                                   'production/...' URLs and manifests keep working; files replaced by optimized copies
                                   and every manifest / lightmap-contract / compression-index hash rewritten to match
  web_assets/v22d/web/mount.json   {"/campus/": "campus"}  (what to serve at /campus/)
  web_assets/v22d/packages.json    every file with its package (core / stream / bosphorus), bytes, sha256,
                                   master path, rights class; plus 'hq' = the untouched local masters
The local masters (frontend/public/campus) are only read.
usage: python build_web.py <netlog state.json> [...more state.json]"""
import hashlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
import numpy as np, cv2
sys.path.insert(0, str(Path(__file__).parent)); from glbshare import share
from lm_trim import encode as lm_encode
LM_BITS = int(os.environ.get("LM_BITS", "5"))
SHARE = os.environ.get("SHARE", "1") == "1"

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "frontend/public/campus"
OUT = ROOT / "web_assets/v22d"; WEB = OUT / "web/campus"
TOOLS = ROOT / "experiments/nextgen/tools"
GP = TOOLS / "gltfpack/gltfpack.exe"; KTX = TOOLS / "ktx/bin/ktx.exe"
# buildings: meshopt geometry + KTX2 textures; float UVs (TEXCOORD_2 carries the lightmap UVs)
# textures: base colour -> KTX2 ETC1S (smaller than the JPEG and stays compressed on the GPU); normal / ORM maps keep their
# JPEGs (ETC1S damages normals, UASTC triples the download: measured on Hamlin, see REPORT22D.md)
G_BUILD = ["-cc", "-vtf", "-kn", "-km", "-ke", "-kv", "-vp", "16", "-tc", "color", "-tq", "9"]
# ground / anything in absolute world coordinates or checked against physics: float positions
G_FLOATPOS = ["-cc", "-vtf", "-vpf", "-kn", "-km", "-ke", "-kv", "-tc", "color", "-tq", "9"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(a):
    r = subprocess.run([str(x) for x in a], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"{a[0]}: {r.stderr[-1500:]}")


def rights(rel):
    """redistribution class of a served file (see RIGHTS22D.md)"""
    r = rel.replace("\\", "/")
    video = ("BSC-021", "BSC-018_", "BSC-057")          # photo-projected walls / de-lit vertex albedo from the walk-through videos
    if "reconstructions/seg_" in r or "splats/" in r or "atlas_pilot" in r or "local_pilot" in r or "local_multiview" in r or r.startswith("nextgen/"):
        return "held:video-derived"
    if ("buildings/" in r or "models/architecture/" in r) and any(v in r for v in video) and "collider" not in r:
        return "held:video-derived"
    if "lightmaps/" in r:
        return "derived:own-bake"
    if "distant/" in r:
        return "open:attribution"
    return "open"


def ktx_lightmap(src, dst):
    E = cv2.imread(str(src), cv2.IMREAD_UNCHANGED)[..., ::-1]
    raw = Path(tempfile.mkdtemp()) / "lm.raw"
    raw.write_bytes(np.concatenate([E, np.ones_like(E[..., :1])], 2).astype(np.float16).tobytes())
    dst.parent.mkdir(parents=True, exist_ok=True)
    run([KTX, "create", "--raw", "--width", E.shape[1], "--height", E.shape[0], "--format", "R16G16B16A16_SFLOAT", "--assign-tf", "linear", "--zstd", "19", raw, dst])
    shutil.rmtree(raw.parent)


def walk_lods(o, acc, skip=("replaces_lods", "replaced", "rollback21", "rollback22", "step21_candidate", "vegetation_mapping_v19", "not_included")):
    """live file references only: history blocks (step17..step22 notes, replaced LODs, rollbacks) are skipped"""
    if isinstance(o, dict):
        for k, v in o.items():
            if k in skip or (k.startswith("step") and k[4:6].isdigit()):
                continue
            if k == "url" and isinstance(v, str) and v.startswith("production/"):
                acc.add(v)
            else:
                walk_lods(v, acc, skip)
    elif isinstance(o, list):
        for v in o:
            walk_lods(v, acc, skip)


def main():
    nets = [json.load(open(p))["net"] for p in sys.argv[1:]]
    fetched = sorted({r["url"][len("/campus/"):] for n in nets for r in n if r["url"].startswith("/campus/") and (SRC / r["url"][len("/campus/"):]).is_file()})
    cold = set()
    for n in nets[:1]:
        pass
    man = json.loads((SRC / "production/manifest.json").read_text(encoding="utf-8"))
    refs = set(); walk_lods(man, refs)
    walk_lods(man["ground"].get("step22", {}).get("lods", {}), refs)          # the paving candidate Codex may switch to
    cx = json.loads((SRC / "production/compressed/v22/compressed.json").read_text(encoding="utf-8")); walk_lods(cx.get("assets", {}), refs)
    files = sorted(set(fetched) | {u for u in refs if (SRC / u).is_file()})
    files = [f for f in files if not f.startswith("production/distant/")]
    distant = sorted(str(p.relative_to(SRC)).replace("\\", "/") for p in (SRC / "production/distant/v22").rglob("*") if p.is_file() and not p.name.endswith(".jpg"))
    if WEB.exists():
        shutil.rmtree(WEB)
    WEB.mkdir(parents=True)
    newsha = {}            # old sha256 -> new file entry (for manifest rewriting)
    log = []
    contract = json.loads((SRC / "production/lightmaps/v22/lightmaps.json").read_text(encoding="utf-8"))
    cidx = json.loads((SRC / "production/compressed/v22/compressed.json").read_text(encoding="utf-8"))
    lm_masters = {e["url"] for e in contract["entries"]}
    fetched_masters = {v["master"] for v in cidx["lightmaps"].values() if v["url"] in fetched}
    files = sorted(set(files) | {u for u in lm_masters if (SRC / u).is_file()})
    for rel in files + distant:
        src = SRC / rel; dst = WEB / rel; dst.parent.mkdir(parents=True, exist_ok=True)
        old = sha(src); how = "copy"
        # only files the app reads through the production store (meshopt + KTX2 decoders, integrity by manifest hash).
        # Legacy campus models, the paving (hash-keyed legacy grading), garden meshes and colliders stay byte-identical.
        if rel.endswith(".glb") and rel.startswith("production/buildings/"):
            run([GP, "-i", src, "-o", dst] + G_BUILD); how = "gltfpack meshopt + KTX2 colour"
        elif rel.endswith(".hdr") and rel in lm_masters:
            # default profile: every lightmap as KTX2 RGBA16F (the app's accepted encoding) with the half-float mantissa
            # rounded to LM_BITS bits (max relative error 2^-(LM_BITS+1)); the .hdr master stays in the hq profile
            k = f"{Path(rel).parent.name}_{Path(rel).stem}"; kp = f"production/compressed/v22d/lightmaps/{k}.ktx2"
            E = cv2.imread(str(src), cv2.IMREAD_UNCHANGED)[..., ::-1].astype(np.float32); (WEB / kp).parent.mkdir(parents=True, exist_ok=True)
            lm_encode(E, LM_BITS, WEB / kp)
            for kk in [x for x, v in cidx["lightmaps"].items() if v["master"] == rel]:
                cidx["lightmaps"].pop(kk)
            cidx["lightmaps"][k] = {"url": kp, "bytes": (WEB / kp).stat().st_size, "sha256": sha(WEB / kp), "master": rel, "masterSha256": old,
                                    "encoding": "ktx2-rgba16f", "vkFormat": "R16G16B16A16_SFLOAT", "supercompression": "zstd 19", "colorSpace": "linear",
                                    "precision": f"half-float mantissa rounded to {LM_BITS} bits (max relative error {2 ** -(LM_BITS + 1):.4f})", "rows": "row 0 = top (as the .hdr master); flipY false"}
            log.append({"file": kp, "package": "core" if rel in fetched or rel in fetched_masters else "stream", "how": f"ktx2 rgba16f zstd, mantissa {LM_BITS} bits", "bytes": (WEB / kp).stat().st_size, "master": rel, "master_bytes": src.stat().st_size, "rights": "derived:own-bake"})
            dst.unlink(missing_ok=True)
            log.append({"file": rel, "package": "hq", "how": "lossless master, hq profile only", "bytes": 0, "master_bytes": src.stat().st_size, "rights": "derived:own-bake"})
            continue
        elif "/lightmaps/" in rel and rel.startswith("production/compressed/") and rel.endswith(".ktx2"):
            continue                                    # superseded by the v22d lightmap encodes above
        else:
            shutil.copy2(src, dst)
        if SHARE and rel.endswith(".glb") and any(rel.startswith(x) for x in ("production/buildings/", "production/library/", "production/compressed/", "production/decals/")):
            saved, moved = share(dst, WEB / "production/shared/tex"); how += f" + {len(moved)} textures to shared/tex"
        nb = dst.stat().st_size; ns = sha(dst)
        newsha[old] = {"bytes": nb, "sha256": ns}
        pkg = "bosphorus" if rel.startswith("production/distant/") else ("core" if rel in fetched else "stream")
        log.append({"file": rel, "package": pkg, "how": how, "bytes": nb, "sha256": ns, "master_bytes": src.stat().st_size, "master_sha256": old, "rights": rights(rel)})
    # rewrite every file entry whose sha changed
    def fix(o):
        if isinstance(o, dict):
            if isinstance(o.get("sha256"), str) and o["sha256"] in newsha and isinstance(o.get("bytes"), int):
                o["bytes"], o["sha256"] = newsha[o["sha256"]]["bytes"], newsha[o["sha256"]]["sha256"]
            for v in o.values():
                fix(v)
        elif isinstance(o, list):
            for v in o:
                fix(v)
    fix(man)
    for e in contract["entries"]:
        if e["geometrySha256"] in newsha:
            e["geometrySha256"] = newsha[e["geometrySha256"]]["sha256"]
    fix(cidx)
    # compressed variants of library assets name their master by sha: keep the master link to the (possibly re-hashed) master
    for a in cidx["assets"].values():
        for v in a.values():
            if v.get("masterSha256") in newsha:
                v["masterSha256"] = newsha[v["masterSha256"]]["sha256"]
    for lm in cidx["lightmaps"].values():
        pass                                        # lightmap masters (.hdr) keep their own sha: the contract names them
    man["web"] = {"profile": "default", "step": "22D", "packages": "web_assets/v22d/packages.json",
                  "note": "web distribution of the 22A production build: optimized copies, same relative URLs; masters stay in frontend/public/campus (the 'hq' profile)"}
    (WEB / "production/lightmaps/v22").mkdir(parents=True, exist_ok=True)
    (WEB / "production/lightmaps/v22/lightmaps.json").write_text(json.dumps(contract, indent=1), encoding="utf-8")
    (WEB / "production/compressed/v22").mkdir(parents=True, exist_ok=True)
    (WEB / "production/compressed/v22/compressed.json").write_text(json.dumps(cidx, indent=1), encoding="utf-8")
    (WEB / "production/manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
    (WEB / "production/distant/v22/LICENSE-ODbL.txt").write_text(
        "The database files in this folder (buildings/*.bin, vegetation/*.bin, water/*, terrain/*, landmarks/*, landcover/*, *.json)\n"
        "are derived from OpenStreetMap and Overture Maps data and are made available under the Open Database License 1.0:\n"
        "https://opendatacommons.org/licenses/odbl/1-0/\n\n"
        "(c) OpenStreetMap contributors (https://www.openstreetmap.org/copyright)\n"
        "Building data (c) OpenStreetMap contributors, Microsoft; via Overture Maps Foundation (https://overturemaps.org)\n"
        "Contains modified Copernicus DEM GLO-30 data: produced using Copernicus WorldDEM-30 (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA.\n",
        encoding="utf-8")
    (OUT / "web/mount.json").write_text(json.dumps({"mount": {"/campus/": "campus"}}, indent=1))
    for f in sorted((WEB / "production/shared/tex").glob("*")) if (WEB / "production/shared/tex").exists() else []:
        log.append({"file": str(f.relative_to(WEB)).replace("\\", "/"), "package": "shared", "how": "content-addressed texture (sha256 = file name)", "bytes": f.stat().st_size, "sha256": f.stem, "rights": "see the GLBs that use it"})
    (OUT / "packages.json").write_text(json.dumps({"schema": "bounverse.web-packages.v1", "step": "22D", "files": log}, indent=1), encoding="utf-8")
    tot = {}
    for x in log:
        tot.setdefault(x["package"], [0, 0, 0]); tot[x["package"]][0] += 1; tot[x["package"]][1] += x["bytes"]; tot[x["package"]][2] += x.get("master_bytes", 0)
    print({k: (v[0], round(v[1] / 1e6, 1), round(v[2] / 1e6, 1)) for k, v in tot.items()})


if __name__ == "__main__":
    main()
