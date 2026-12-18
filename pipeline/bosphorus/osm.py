"""Step 22A: OpenStreetMap data for the distant Bosphorus environment (ODbL, (c) OpenStreetMap contributors).

One Overpass request per layer over the sightline extent (data/bosphorus/viewshed.json), each saved as received
in its own file under data/raw/osm/bosphorus22/ with a metadata sidecar (query, endpoint, time, element count,
licence).  Layers: coastline, landcover, buildings, bridges + landmarks.
usage: python -m bosphorus.osm S W N E"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import sys
import time
import urllib.parse
import urllib.request

from common import DATA_DIR

RAW = DATA_DIR / "raw/osm/bosphorus22"
EPS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
if os.environ.get("OSM_EPS"):                       # e.g. a second worker on other public mirrors
    EPS = os.environ["OSM_EPS"].split(",")
EP = EPS[0]
UA = "bounverse-research/1.0 (educational)"
LAYERS = {
    "coastline": 'way["natural"="coastline"];',
    "landcover": ('nwr["landuse"~"^(forest|residential|commercial|retail|industrial|cemetery|grass|meadow|recreation_ground|'
                  'military|construction|allotments|farmland|orchard)$"];nwr["natural"~"^(wood|scrub|grassland|heath|beach|'
                  'bare_rock|water)$"];nwr["leisure"~"^(park|garden|golf_course|pitch|nature_reserve)$"];'),
    "buildings": 'way["building"];relation["building"];',
    "landmarks": ('way["man_made"="bridge"];way["bridge"="yes"]["highway"~"^(motorway|trunk|primary)$"];'
                  'nwr["man_made"~"^(tower|lighthouse|pier|breakwater|communications_tower)$"];'
                  'nwr["historic"~"^(castle|fort|city_gate|tower|monument)$"];nwr["building"="mosque"];'
                  'nwr["amenity"="place_of_worship"]["religion"="muslim"]["building"];nwr["tourism"="attraction"];'
                  'nwr["place"~"^(suburb|neighbourhood|quarter|village)$"];'),
    "roads": 'way["highway"~"^(motorway|trunk|primary)$"];',
}


def fetch(name, bbox, suffix=""):
    s, w, n, e = bbox
    q = f'[out:json][timeout:300][maxsize:1073741824][bbox:{s},{w},{n},{e}];({LAYERS[name]});out body geom qt;'
    RAW.mkdir(parents=True, exist_ok=True)
    dst = RAW / f"{name}{suffix}.json"
    if dst.exists():
        print("have", dst.name); return
    global EP
    for attempt in range(16):
        EP = EPS[attempt % len(EPS)]
        try:
            req = urllib.request.Request(EP, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=420) as r:
                body = r.read()
            js = json.loads(body)
            if js.get("remark", "").lower().startswith(("runtime error", "error")):
                raise RuntimeError(js["remark"][:200])
            break
        except Exception as ex:  # network / 429 / 504: back off and retry
            print(name, "retry", attempt, ex); time.sleep(min(120, 15 * (attempt + 1)))
    else:
        raise SystemExit(f"{name}: failed")
    dst.write_bytes(body)
    meta = {"query": q, "endpoint": EP, "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "osm_base_timestamp": js.get("osm3s", {}).get("timestamp_osm_base"), "element_count": len(js.get("elements", [])),
            "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(), "license": "ODbL-1.0",
            "attribution": "© OpenStreetMap contributors"}
    json.dump(meta, open(RAW / f"{name}{suffix}.meta.json", "w"), indent=1)
    print(name, meta["element_count"], "elements", round(len(body) / 1e6, 1), "MB")


if __name__ == "__main__":
    bbox = [float(v) for v in sys.argv[1:5]]
    for k in (sys.argv[5:] or LAYERS):
        if k == "buildings_fine":      # 0.01 deg tiles within 7 km of the campus that touch its viewshed, nearest first
            import numpy as np
            from bosphorus.osmgeo import F
            g = np.load(RAW.parents[2] / "bosphorus/grid.npz"); vis = g["vis"]
            T = []
            for la in np.arange(41.020, 41.150, 0.01):
                for lo in np.arange(28.985, 29.130, 0.01):
                    x, z = (float(v) for v in F.lonlat_to_xz(lo + 0.005, la + 0.005))
                    d = ((x - 150) ** 2 + (z - 80) ** 2) ** 0.5
                    i = int(round((z - float(g["z0"])) / 20)); j = int(round((x - float(g["x0"])) / 20))
                    if d > 7000 or not (0 <= i < vis.shape[0] and 0 <= j < vis.shape[1]):
                        continue
                    if vis[max(0, i - 30):i + 31, max(0, j - 30):j + 31].any():
                        T.append((d, [round(la, 3), round(lo, 3), round(la + 0.01, 3), round(lo + 0.01, 3)]))
            T.sort()
            print(len(T), "fine tiles")
            for d, b in T:
                fetch("buildings", b, f"_t{int(round(b[0] * 1000))}_{int(round(b[1] * 1000))}")
            continue
        if k == "buildings":           # shore corridor only (the far hills are terrain + land cover), in 0.04 deg tiles
            S, Wl, N, E = 41.025, 29.005, 41.205, 29.125
            T = []
            for la in [S + 0.04 * j for j in range(int(round((N - S) / 0.04)) + 1) if S + 0.04 * j < N]:
                for lo in [Wl + 0.04 * j for j in range(int(round((E - Wl) / 0.04)) + 1) if Wl + 0.04 * j < E]:
                    T.append([round(la, 4), round(lo, 4), round(min(la + 0.04, N), 4), round(min(lo + 0.04, E), 4)])
            order = list(range(len(T)))
            if os.environ.get("OSM_ORDER") == "near":     # tiles nearest the campus first
                order.sort(key=lambda i: (T[i][0] + 0.02 - 41.084) ** 2 + ((T[i][1] + 0.02 - 29.051) * 0.75) ** 2)
            for i in order:
                fetch(k, T[i], f"_{i:02d}")
        else:
            fetch(k, bbox)
