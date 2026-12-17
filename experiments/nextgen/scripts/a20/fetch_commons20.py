"""Step 20A: download legally reusable Wikimedia Commons photos of the South Campus historic buildings (2000 px versions)
with licence, author and source page into data/references/commons20/ (provenance in commons20.json)."""
import json, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
OUT = Path(__file__).resolve().parents[4] / "data/references/commons20"; OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "bounverse-research/1.0 (campus reconstruction; non-commercial)"}
def get(u):
    for k in range(6):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or k == 5: raise
            time.sleep(10 * 2 ** k)
def api(**kw):
    kw["format"] = "json"; return json.loads(get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(kw)))
def strip(s): return re.sub("<[^>]+>", "", s or "").strip()
FILES = sys.argv[1:]
rec = json.load(open(OUT / "commons20.json", encoding="utf-8")) if (OUT / "commons20.json").exists() else {}
for t in FILES:
    d = api(action="query", titles=t, prop="imageinfo", iiprop="url|size|extmetadata", iiurlwidth=1920)
    p = next(iter(d["query"]["pages"].values()))
    if "imageinfo" not in p: print("missing", t); continue
    ii = p["imageinfo"][0]; m = ii["extmetadata"]
    lic = strip(m.get("LicenseShortName", {}).get("value"))
    if not re.search(r"public domain|cc0|cc[- ]by|pd", lic, re.I): print("skip licence", t, lic); continue
    name = re.sub(r"[^\w.-]+", "_", t[5:]); f = OUT / name
    if not f.exists():
        f.write_bytes(get(ii.get("thumburl") or ii["url"]))
    rec[name] = {"title": t, "page": ii["descriptionurl"], "license": lic, "license_url": strip(m.get("LicenseUrl", {}).get("value")),
                 "author": strip(m.get("Artist", {}).get("value")), "date": strip(m.get("DateTimeOriginal", {}).get("value")),
                 "description": strip(m.get("ImageDescription", {}).get("value"))[:300], "size": [ii["width"], ii["height"]], "use": "architectural reference only (not used as texture unless noted)"}
    json.dump(rec, open(OUT / "commons20.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False); time.sleep(8)
    print(name, "|", lic, "|", rec[name]["author"][:40], "|", rec[name]["date"][:30])
json.dump(rec, open(OUT / "commons20.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
