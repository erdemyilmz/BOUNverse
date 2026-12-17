"""Step 19A compressed index. The app maps compressed variants by library id onto the master sha256, so after 19A
re-pointed the tree ids to corrected v19 masters it would still draw the v18 compressed (uncorrected) files. This writes
production/compressed/v19/compressed.json: v18 entries kept for everything 19A did not change, tree ids (old and new)
pointing to the v19 meshopt+KTX2 files (compress19.py), and makes manifest.compression.step18.index use it."""
import hashlib, json, shutil
from pathlib import Path
NG = Path(__file__).resolve().parents[1]; PROD = NG.parents[1] / "frontend/public/campus/production"
C19 = NG / "work/v19/compressed/trees"

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

man = json.load(open(PROD / "manifest.json", encoding="utf-8"))
idx = json.load(open(PROD / "compressed/v18/compressed.json"))
n = 0
for a in man["library"]:
    if a.get("category", "").startswith("tree_") or a["id"] in idx["assets"] and "/v19/" in a["lods"]["lod0"]["url"]:
        ent = {}
        for lod in ("lod0", "lod1"):
            master = Path(a["lods"][lod]["url"]); cat = master.parent.parent.name
            src = C19 / cat / (master.stem + "_meshopt_ktx2.glb")
            if not src.exists(): src = C19 / cat / (master.stem.replace("weeping_", "weeping19_").replace("cedar_", "cedar19_") + "_meshopt_ktx2.glb")
            if not src.exists(): break
            rel = f"production/compressed/v19/library/{cat}/{master.stem}.glb"; dst = PROD.parent / rel
            dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, dst)
            ent[lod] = {"url": rel, "bytes": dst.stat().st_size, "sha256": sha(dst), "master": a["lods"][lod]["url"], "masterSha256": a["lods"][lod]["sha256"]}
        else:
            idx["assets"][a["id"]] = ent; n += 1
idx["step"] = "19A"; idx["note19"] = "tree ids point to compressed copies of the v19 corrected masters; other entries unchanged from v18"
out = PROD / "compressed/v19/compressed.json"; out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(idx, indent=1))
man["compression"]["step18"]["index"] = "production/compressed/v19/compressed.json"
man["compression"]["step19"] = {"index": "production/compressed/v19/compressed.json", "trees": "same method as step18 (meshopt + KTX2, packed wind) applied to the v19 corrected tree masters; report experiments/nextgen/work/v19/compressed/compression19.json"}
json.dump(man, open(PROD / "manifest.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("tree entries", n)
