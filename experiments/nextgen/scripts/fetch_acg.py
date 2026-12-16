"""Download CC0 ambientCG assets (official download endpoint) into library/src/acg_<id>/ with provenance
(licence CC0 1.0, https://docs.ambientcg.com/license/). Zip extracted; sha256 of the archive recorded."""
import hashlib, io, json, sys, urllib.request, zipfile
from common_ng import NG
SRC = NG / "library/src"; UA = {"User-Agent": "campus-asset-pipeline/1.0"}


def fetch(aid, res="2K-PNG"):
    d = SRC / f"acg_{aid}"; d.mkdir(parents=True, exist_ok=True)
    url = f"https://ambientcg.com/get?file={aid}_{res}.zip"
    data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()
    z = zipfile.ZipFile(io.BytesIO(data)); names = []
    for n in z.namelist():
        if n.endswith("/") or ".." in n or n.startswith("/"):
            continue
        (d / n.split("/")[-1]).write_bytes(z.read(n)); names.append(n.split("/")[-1])
    rec = {"id": aid, "source_page": f"https://ambientcg.com/view?id={aid}", "download": url, "license": "CC0-1.0",
           "license_url": "https://docs.ambientcg.com/license/", "authors": {"ambientCG (Lennart Demes)": "all"},
           "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "files": names}
    (d / "provenance.json").write_text(json.dumps(rec, indent=1))
    print(aid, len(data) // 1024, "KB", names)


if __name__ == "__main__":
    res = "2K-PNG"
    for a in sys.argv[1:]:
        if a.startswith("--res="):
            res = a[6:]; continue
        try:
            fetch(a, res)
        except Exception as e:   # noqa: BLE001
            print("FAILED", a, e)
