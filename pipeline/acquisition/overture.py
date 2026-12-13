"""Optional: Overture Maps buildings (CDLA-Permissive-2.0 / ODbL for OSM-derived rows).

Overture's building theme merges OSM with ML-derived footprints (Microsoft, Google,
Esri) and sometimes carries `height` / `num_floors` where OSM lacks them. We only use
it to *fill missing heights* of OSM buildings by footprint overlap; OSM stays the
geometric source of truth. Each value taken from Overture keeps its upstream
`sources` in metadata.

Requires `duckdb` (with spatial + httpfs extensions, downloaded on first use).
Set config overture.release to a current release id from
https://docs.overturemaps.org/release-calendar/ ; old releases are removed from S3.
"""
from __future__ import annotations

import json

from common import RAW_DIR, log, now_iso, write_json

OVERTURE_DIR = RAW_DIR / "overture"


def fetch_buildings(bbox, cfg: dict, refresh: bool = False) -> list[dict] | None:
    oc = cfg.get("overture", {})
    if not oc.get("enabled"):
        log.info("Overture disabled in config; skipping")
        return None
    s, w, n, e = bbox
    out = OVERTURE_DIR / f"buildings_{oc['release']}.json"
    if out.exists() and not refresh:
        return json.loads(out.read_text(encoding="utf-8"))["features"]
    try:
        import duckdb
    except ImportError:
        log.warning("duckdb not installed; cannot query Overture")
        return None
    con = duckdb.connect()
    for stmt in ("INSTALL spatial", "LOAD spatial", "INSTALL httpfs", "LOAD httpfs",
                 "SET s3_region='us-west-2'"):
        con.execute(stmt)
    src = f"{oc['s3_base']}/{oc['release']}/theme=buildings/type=building/*"
    sql = f"""
        SELECT id, names.primary AS name, height, num_floors, roof_shape,
               to_json(sources) AS sources, ST_AsGeoJSON(geometry) AS geom
        FROM read_parquet('{src}', hive_partitioning=1)
        WHERE bbox.xmin > {w} AND bbox.xmax < {e} AND bbox.ymin > {s} AND bbox.ymax < {n}
    """
    log.info("Querying Overture buildings release %s (may take a few minutes)", oc["release"])
    try:
        rows = con.execute(sql).fetchall()
    except Exception as ex:  # network / release removed
        log.warning("Overture query failed: %s", ex)
        return None
    feats = [{"id": r[0], "name": r[1], "height": r[2], "num_floors": r[3],
              "roof_shape": r[4], "sources": json.loads(r[5]) if r[5] else None,
              "geometry": json.loads(r[6])} for r in rows]
    write_json(out, {"retrieved_at": now_iso(), "release": oc["release"],
                     "license": "CDLA-Permissive-2.0 (and ODbL for OSM-derived features)",
                     "attribution": "© Overture Maps Foundation; © OpenStreetMap contributors",
                     "features": feats}, indent=None)
    return feats
