"""Proves the 2026-12-14 terrain/footprint changes are reversible: with terrain_corrections.json disabled and the
Hamlin/Washburn footprint release removed, `process` reproduces the snapshot's terrain exactly. Configs are restored
and `process` is rerun afterwards (callers then rerun generate/export as usual)."""
import json
import subprocess
import sys

import numpy as np

from common import DATA_DIR, PIPELINE_DIR, write_json

SNAP = DATA_DIR / "snapshots/20261214T1030_before_terrain_collider_alignment/processed"
TC = PIPELINE_DIR / "config/terrain_corrections.json"
RI = PIPELINE_DIR / "config/registry_integration.json"


def run():
    a, b = TC.read_text(encoding="utf-8"), RI.read_text(encoding="utf-8")
    res = {}
    try:
        t = json.loads(a); t["enabled"] = False
        r = json.loads(b); r.pop("release_protection_for_official_footprint", None)
        r["adopt_official_footprint_for"] = [x for x in r["adopt_official_footprint_for"] if x not in ("BSC-021", "BSC-018")]
        TC.write_text(json.dumps(t, ensure_ascii=False, indent=1), encoding="utf-8")
        RI.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
        subprocess.run([sys.executable, "main.py", "run", "--stages", "process"], cwd=PIPELINE_DIR, check=True, capture_output=True)
        for f in ("terrain_detail.npz", "heightfield.npz"):
            x, y = np.load(DATA_DIR / "processed" / f), np.load(SNAP / f)
            res[f] = {"max_abs_diff_m": float(np.abs(x["y"] - y["y"]).max())}
        sc, sn = json.loads((DATA_DIR / "processed/scene.json").read_text(encoding="utf-8")), json.loads((SNAP / "scene.json").read_text(encoding="utf-8"))
        fp = {b_["id"]: b_["footprint"] for b_ in sc["buildings"]}
        res["footprints_identical"] = all(fp.get(b_["id"]) == b_["footprint"] for b_ in sn["buildings"])
    finally:
        TC.write_text(a, encoding="utf-8")
        RI.write_text(b, encoding="utf-8")
        subprocess.run([sys.executable, "main.py", "run", "--stages", "process"], cwd=PIPELINE_DIR, check=True, capture_output=True)
    write_json(DATA_DIR / "atlas_refined/terrain/reversibility_check.json", res)
    return res


if __name__ == "__main__":
    print(run())
