"""Step 22A fallback for building footprints: Overture Maps 'buildings' theme (release 2026-11-18.0), read with
DuckDB straight from the public S3 bucket (anonymous, no account, no cost).  Overture buildings are OSM (ODbL) plus
open ML footprints (Microsoft / Google, CDLA-Permissive / ODbL).  Used because the public Overpass servers were
answering 502 / 504 for every building query during this step.
Writes data/raw/overture/bosphorus22/buildings.json in the same Overpass-like shape osmgeo reads
(elements with 'type': 'way', 'geometry': [{lat, lon}...], 'tags': {...}).
usage: python -m bosphorus.overture [S W N E]"""
from __future__ import annotations

import json
import sys

import duckdb

from common import DATA_DIR

REL = "2026-11-18.0"
OUT = DATA_DIR / "raw/overture/bosphorus22"


def main():
    s, w, n, e = [float(v) for v in sys.argv[1:5]] if len(sys.argv) > 4 else (41.020, 28.985, 41.150, 29.130)
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial; SET s3_region='us-west-2';")
    q = f"""
      SELECT id, height, num_floors, roof_shape, roof_color, facade_color, class, subtype,
             sources[1].dataset AS src, ST_AsGeoJSON(geometry) AS g
      FROM read_parquet('s3://overturemaps-us-west-2/release/{REL}/theme=buildings/type=building/*', hive_partitioning=1)
      WHERE bbox.xmin < {e} AND bbox.xmax > {w} AND bbox.ymin < {n} AND bbox.ymax > {s}"""
    rows = con.execute(q).fetchall()
    els = []
    for i, (oid, h, nf, rs, rc, fc, cl, sub, src, g) in enumerate(rows):
        gj = json.loads(g)
        rings = gj["coordinates"] if gj["type"] == "Polygon" else gj["coordinates"][0]
        geom = [{"lat": la, "lon": lo} for lo, la in rings[0]]
        tags = {"building": cl or "yes", "source:overture": src or ""}
        if h is not None:
            tags["height"] = str(round(h, 1))
        if nf is not None:
            tags["building:levels"] = str(nf)
        if rs:
            tags["roof:shape"] = rs
        if rc:
            tags["roof:colour"] = rc
        if fc:
            tags["building:colour"] = fc
        els.append({"type": "way", "id": 10_000_000_000 + i, "overture_id": oid, "geometry": geom, "tags": tags})
    meta = {"source": f"Overture Maps Foundation, buildings theme, release {REL}", "bbox": [s, w, n, e], "count": len(els),
            "licence": "ODbL-1.0 (OSM-derived) / CDLA-Permissive-2.0 (ML footprints); attribution: © OpenStreetMap contributors, Overture Maps Foundation",
            "by_source": {}}
    for el in els:
        k = el["tags"]["source:overture"]; meta["by_source"][k] = meta["by_source"].get(k, 0) + 1
    json.dump({"elements": els}, open(OUT / "buildings.json", "w"))
    json.dump(meta, open(OUT / "buildings.meta.json", "w"), indent=1)
    print(meta["count"], meta["by_source"])


if __name__ == "__main__":
    main()
