"""Step 22A: assemble data/bosphorus/environment22.json (bounverse.distant.v1) from the built layers.
usage: python -m bosphorus.manifest"""
from __future__ import annotations

import json

from common import DATA_DIR

OUT = DATA_DIR / "bosphorus"


def load(p):
    f = OUT / p
    return json.load(open(f, encoding="utf-8")) if f.exists() else None


def main():
    terrain = load("terrain/chunks.json")
    lc = load("landcover/landcover.json") or {}
    for c in terrain["chunks"]:
        if c["id"] in lc.get("chunks", {}):
            c["albedo"] = lc["chunks"][c["id"]]
    man = {"schema": "bounverse.distant.v1", "step": "22A",
           "frame": "campus-local metres: X east, Y up, Z south; absolute positions (node transform identity)",
           "streaming": {"lod_distance_m": [2500, 5000, 9000, 1e9],
                         "lod_rule": "chunk LOD k is the first threshold the horizontal distance camera -> chunk centre is below"},
           "terrain": terrain, "water": load("water/water.json"), "buildings": load("buildings/buildings.json"),
           "landmarks": load("landmarks/landmarks.json"), "vegetation": load("vegetation/vegetation.json"),
           "landcover": {k: v for k, v in lc.items() if k != "chunks"}, "viewshed": load("viewshed.json")}
    json.dump(man, open(OUT / "environment22.json", "w"), indent=1)
    print("environment22.json:", len(terrain["chunks"]), "chunks")


if __name__ == "__main__":
    main()
