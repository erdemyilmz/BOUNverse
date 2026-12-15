"""Hold-out validation of the terrain correction: rebuild the terrain with every other 10 s block of the walk's
photographic ground samples removed, then measure the rebuilt terrain at the removed samples (and the reverse).
Restores config/terrain_corrections.json and reruns `process` with all samples at the end."""
import json
import shutil
import subprocess
import sys

import numpy as np

from common import DATA_DIR, PIPELINE_DIR, read_json, write_json
from atlas_refined import terrain_check as TC

CFG = PIPELINE_DIR / "config" / "terrain_corrections.json"
SAMPLES = DATA_DIR / "atlas_refined" / "terrain" / "ground_samples_gis.json"
TMP = DATA_DIR / "atlas_refined" / "terrain" / "holdout"


def run_process():
    r = subprocess.run([sys.executable, "main.py", "run", "--stages", "process"], cwd=PIPELINE_DIR, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-2000:])


def main(block=10.0):
    TMP.mkdir(parents=True, exist_ok=True)
    g = read_json(SAMPLES)
    S, T = np.array(g["samples"]), np.array(g["walk_time_s"])
    nc = g["samples_colmap"]
    fold = (np.floor((T - 385) / block).astype(int) % 2)
    backup = CFG.read_text(encoding="utf-8")
    res = {"block_s": block, "folds": []}
    try:
        for k in (0, 1):
            train = fold != k
            test = (~train) & (np.arange(len(S)) < nc)       # score only on COLMAP walker ground
            f = TMP / f"train_fold{k}.json"
            write_json(f, {**{kk: v for kk, v in g.items() if kk not in ("samples", "walk_time_s")},
                           "samples": S[train].tolist(), "walk_time_s": T[train].tolist()})
            cfg = json.loads(backup)
            cfg["ground_samples_override"] = {kk: str(f.relative_to(DATA_DIR.parent)).replace("\\", "/") for kk in cfg["ground_samples_override"]}
            CFG.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
            run_process()
            hf = TC.after()
            x, y, z = S[test].T
            r = y - hf.sample(x, z)
            b = y - TC.before().sample(x, z)
            sq = T[test] < 445
            res["folds"].append({"fold": k, "test_samples": int(test.sum()),
                                 "photo_minus_corrected_m_p5_50_95": np.percentile(r, [5, 50, 95]).round(2).tolist(),
                                 "rmse_corrected_m": round(float(np.sqrt(np.mean(r ** 2))), 2),
                                 "rmse_before_m": round(float(np.sqrt(np.mean(b ** 2))), 2),
                                 "square_rmse_corrected_m": round(float(np.sqrt(np.mean(r[sq] ** 2))), 2),
                                 "square_rmse_before_m": round(float(np.sqrt(np.mean(b[sq] ** 2))), 2),
                                 "passage_rmse_corrected_m": round(float(np.sqrt(np.mean(r[~sq] ** 2))), 2),
                                 "passage_rmse_before_m": round(float(np.sqrt(np.mean(b[~sq] ** 2))), 2)})
    finally:
        CFG.write_text(backup, encoding="utf-8")
        run_process()
    write_json(DATA_DIR / "atlas_refined" / "terrain" / "holdout_validation.json", res)
    return res


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
