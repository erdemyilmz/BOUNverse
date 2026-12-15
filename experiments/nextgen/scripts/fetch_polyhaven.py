"""Download CC0 models from Poly Haven (official API, https://api.polyhaven.com) at 1k/2k glTF resolution into
library/src/<id>/ and record provenance (authors, licence, URLs, sha256) in library/src/<id>/provenance.json."""
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

from common_ng import NG

SRC = NG / "library/src"
UA = {"User-Agent": "campus-asset-pipeline/1.0"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()


def fetch(aid, res="1k"):
    d = SRC / aid; d.mkdir(parents=True, exist_ok=True)
    info = json.loads(get(f"https://api.polyhaven.com/info/{aid}"))
    files = json.loads(get(f"https://api.polyhaven.com/files/{aid}"))
    gl = files["gltf"].get(res) or files["gltf"][sorted(files["gltf"])[0]]
    g = gl["gltf"]
    rec = {"id": aid, "name": info.get("name"), "source_page": f"https://polyhaven.com/a/{aid}", "license": "CC0-1.0",
           "license_url": "https://polyhaven.com/license", "authors": info.get("authors"), "resolution": res, "files": []}
    data = get(g["url"]); (d / Path(g["url"]).name).write_bytes(data)
    rec["files"].append({"url": g["url"], "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)})
    for rel, inc in g.get("include", {}).items():
        p = d / rel; p.parent.mkdir(parents=True, exist_ok=True)
        data = get(inc["url"]); p.write_bytes(data)
        rec["files"].append({"url": inc["url"], "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)})
    (d / "provenance.json").write_text(json.dumps(rec, indent=1))
    print(aid, len(rec["files"]), "files", sum(f["bytes"] for f in rec["files"]) // 1024, "KB")


if __name__ == "__main__":
    res = "1k"
    for a in sys.argv[1:]:
        if a.startswith("--res="):
            res = a[6:]; continue
        try:
            fetch(a, res)
        except Exception as e:      # noqa: BLE001
            print("FAILED", a, e)


def fetch_texture(aid, res="2k", maps=("Diffuse", "nor_gl", "arm")):
    """CC0 texture set (jpg) into library/src/tex_<id>/ with provenance."""
    d = SRC / f"tex_{aid}"; d.mkdir(parents=True, exist_ok=True)
    info = json.loads(get(f"https://api.polyhaven.com/info/{aid}"))
    files = json.loads(get(f"https://api.polyhaven.com/files/{aid}"))
    rec = {"id": aid, "name": info.get("name"), "type": "texture", "source_page": f"https://polyhaven.com/a/{aid}",
           "license": "CC0-1.0", "license_url": "https://polyhaven.com/license", "authors": info.get("authors"),
           "real_size_m": [x / 1000 for x in info.get("dimensions", [])], "resolution": res, "files": []}
    for m in maps:
        f = files[m][res]["jpg"]; data = get(f["url"]); (d / f"{m}.jpg").write_bytes(data)
        rec["files"].append({"map": m, "url": f["url"], "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)})
    (d / "provenance.json").write_text(json.dumps(rec, indent=1))
    print("texture", aid, rec["real_size_m"])
