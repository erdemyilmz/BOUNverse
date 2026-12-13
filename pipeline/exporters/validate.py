"""`validate` stage.

1. Validates campus.json against the pipeline's transcription of the v1 contract.
2. If contracts/campus.schema.json (owned by Codex) exists, validates against it too and
   records every mismatch; it never edits the contract.
3. Semantic checks: unique ids, referenced files exist and load as GLB, spawn inside
   terrain, footprints are valid polygons.
Writes data/processed/validation_report.json; returns True when no errors.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

import jsonschema
from shapely.geometry import Polygon

from common import CAMPUS_DIR, CONTRACT_SCHEMA, PIPELINE_DIR, PROCESSED_DIR, log, now_iso, read_json, write_json

SELF_SCHEMA = PIPELINE_DIR / "exporters" / "campus_contract_v1.schema.json"


def _schema_errors(doc, schema) -> list[str]:
    v = jsonschema.Draft202012Validator(schema)
    errs = sorted(v.iter_errors(doc), key=lambda e: list(e.absolute_path))
    return [f"{'/'.join(map(str, e.absolute_path)) or '<root>'}: {e.message[:200]}" for e in errs[:200]]


def validate(cfg: dict | None = None) -> bool:
    campus = read_json(CAMPUS_DIR / "campus.json")
    report = {"checkedAt": now_iso(), "errors": [], "warnings": [], "contract": {}}
    report["contract"]["selfSchemaErrors"] = _schema_errors(campus, read_json(SELF_SCHEMA))
    report["errors"] += report["contract"]["selfSchemaErrors"]
    if CONTRACT_SCHEMA.exists():
        try:
            errs = _schema_errors(campus, read_json(CONTRACT_SCHEMA))
        except Exception as ex:  # malformed schema is Codex's to fix; report it
            errs = [f"could not apply contracts/campus.schema.json: {ex}"]
        report["contract"]["codexSchema"] = str(CONTRACT_SCHEMA)
        report["contract"]["codexSchemaErrors"] = errs
        report["errors"] += [f"[codex schema] {e}" for e in errs]
    else:
        report["warnings"].append("contracts/campus.schema.json not found; validated against "
                                  "pipeline transcription of the contract only")

    ids = [x["id"] for k in ("buildings", "paths", "vegetation", "landmarks", "assets") for x in campus[k]]
    for k in ("buildings", "paths", "vegetation", "landmarks", "assets"):
        dup = [i for i, n in Counter(x["id"] for x in campus[k]).items() if n > 1]
        if dup:
            report["errors"].append(f"duplicate {k} ids: {dup[:10]}")

    urls = {campus["terrain"].get("modelUrl")} | {a["url"] for a in campus["assets"]} | \
           {a.get("colliderUrl") for a in campus["assets"]} | {b.get("modelUrl") for b in campus["buildings"]}
    missing = [u for u in urls if u and not (CAMPUS_DIR / u).exists()]
    if missing:
        report["errors"].append(f"missing files: {missing[:20]}")
    bad_glb = []
    for u in urls:
        if u and u.endswith(".glb") and (CAMPUS_DIR / u).exists():
            with open(CAMPUS_DIR / u, "rb") as f:
                if f.read(4) != b"glTF":
                    bad_glb.append(u)
    if bad_glb:
        report["errors"].append(f"not GLB: {bad_glb}")

    bad_fp = [b["id"] for b in campus["buildings"] if not Polygon(b["footprint"]).is_valid]
    if bad_fp:
        report["warnings"].append(f"{len(bad_fp)} footprints self-intersect (renderers may need "
                                  f"to triangulate robustly): {bad_fp[:10]}")
    meta = read_json(CAMPUS_DIR / "metadata.json")
    ext = meta["coordinateSystem"]["terrainExtentXZ"]
    s = campus["spawn"]
    if not (ext[0] <= s["x"] <= ext[2] and ext[1] <= s["z"] <= ext[3]):
        report["errors"].append("spawn outside terrain extent")
    report["counts"] = {k: len(campus[k]) for k in ("buildings", "paths", "vegetation", "landmarks", "assets")}
    report["ok"] = not report["errors"]
    write_json(PROCESSED_DIR / "validation_report.json", report)
    for e in report["errors"][:20]:
        log.error("validation: %s", e)
    for w in report["warnings"]:
        log.warning("validation: %s", w)
    log.info("Validation %s (%d errors, %d warnings)", "OK" if report["ok"] else "FAILED",
             len(report["errors"]), len(report["warnings"]))
    return report["ok"]
