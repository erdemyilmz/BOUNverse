"""Step 23A: extra OpenStreetMap layers for the waterfront (ODbL, (c) OpenStreetMap contributors).
Saved as received under data/raw/osm/bosphorus23/ with metadata sidecars, same convention as bosphorus.osm.
Layers: waterfront (piers, quays, ferry terminals, marinas, breakwaters), ferry (route=ferry), coastroads
(primary..tertiary roads; the shore road Bebek-Sariyer / Uskudar-Beykoz), heritage (yali / kosk / historic buildings).
usage: python -m bosphorus23.osm23"""
from __future__ import annotations
import sys
import bosphorus.osm as O
from common import DATA_DIR

O.RAW = DATA_DIR / "raw/osm/bosphorus23"
O.LAYERS.update({
    "waterfront": ('nwr["man_made"~"^(pier|quay|breakwater|groyne|jetty)$"];nwr["amenity"="ferry_terminal"];'
                   'nwr["leisure"="marina"];nwr["waterway"="dock"];'),
    "ferry": 'relation["route"="ferry"];way["route"="ferry"];',
    "coastroads": 'way["highway"~"^(primary|secondary|tertiary|trunk)$"];',
    "heritage": ('nwr["building"]["name"~"[Yy]al[ıi]|[Kk][öo][şs]k|[Kk]asr|[Ss]aray"];nwr["building"]["historic"];'
                 'nwr["building"]["heritage"];'),
})
BBOX = (41.02, 28.98, 41.21, 29.13)
if __name__ == "__main__":
    for k in (sys.argv[1:] or ["waterfront", "ferry", "heritage", "coastroads"]):
        O.fetch(k, BBOX)
