"""Bring frames from other campus videos into the calibrated COLMAP model of the pilot (TM 385-500 s).
The pilot's colmap.db and sparse model are only read: work happens on a copy in
data/local_reconstruction/extra/colmap/<name>/.

  1. copy colmap.db once; extract SIFT for new frame dirs (one OPENCV camera per dir, transient objects masked);
  2. match new<->new sequentially within each dir (+ across adjacent dirs of the same video), new<->every 2nd TM frame;
  3a. mode "register": image_registrator (only frames that see TM points), or
  3b. mode "extend":   incremental mapper started from the calibrated model with --Mapper.fix_existing_frames 1,
      so TM poses never move, and frames that only see each other (reverse views of surfaces TM never saw)
      are chained in through their own video;
  4. write sparse_txt and registration.json.
Registered cameras share the pilot's COLMAP frame, hence W via atlas_refined.geometry.colmap_to_W.

usage: python -m local_reconstruction.register_extra NAME DIR[,DIR...] [register|extend]
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys

from common import DATA_DIR, PIPELINE_DIR, write_json
from atlas_refined import geometry as g

BIN = PIPELINE_DIR / "tools/colmap/bin"
COLMAP = str(BIN / "colmap.exe")          # called directly: COLMAP.bat breaks on paths with spaces
os.environ["PATH"] = str(BIN) + os.pathsep + os.environ["PATH"]
os.environ["QT_PLUGIN_PATH"] = str(PIPELINE_DIR / "tools/colmap/plugins")
EX = DATA_DIR / "local_reconstruction/extra"


def run(cmd, log):
    with open(log, "a", encoding="utf-8") as f:
        f.write("\n$ " + " ".join(map(str, cmd)) + "\n")
        f.flush()
        r = subprocess.run([str(c) for c in cmd], stdout=f, stderr=subprocess.STDOUT)
    if r.returncode:
        raise RuntimeError(f"{cmd[1]} failed, see {log}")


def db_images(db):
    with sqlite3.connect(db) as c:
        return {r[0] for r in c.execute("select name from images")}


def add_frames(ws, d, log):
    db = ws / "database.db"
    imgs = sorted((EX / "frames" / d).glob("*.jpg"))
    names = [f"{d}/{p.name}" for p in imgs]
    if set(names) <= db_images(db):
        return names
    lst = ws / f"list_{d}.txt"
    lst.write_text("\n".join(names) + "\n")
    mask_root = ws / "masks"
    for p in imgs:                         # COLMAP mask naming: <mask_path>/<image name>.png, 0 = ignore
        m = EX / "masks_transient" / d / (p.stem + ".png")
        if m.exists():
            (mask_root / d).mkdir(parents=True, exist_ok=True)
            shutil.copy2(m, mask_root / d / (p.name + ".png"))
    run([COLMAP, "feature_extractor", "--database_path", db, "--image_path", EX / "frames", "--image_list_path", lst,
         "--ImageReader.single_camera", "1", "--ImageReader.camera_model", "OPENCV",
         "--ImageReader.mask_path", mask_root, "--FeatureExtraction.use_gpu", "1",
         "--FeatureExtraction.max_image_size", "1920"], log)
    return names


def main(name: str, dirs: list[str], mode: str = "register", seq_overlap: int = 10, existing_step: int = 2,
         video_of=lambda d: d.rstrip("0123456789")):
    ws = EX / "colmap" / name
    ws.mkdir(parents=True, exist_ok=True)
    log = ws / "colmap.log"
    db = ws / "database.db"
    src = g.views().ws
    if not db.exists():
        shutil.copy2(src / "colmap.db", db)
    per = {d: add_frames(ws, d, log) for d in dirs}
    existing = g.views().names[::existing_step]
    pairs = []
    for d in dirs:
        seq = per[d]
        pairs += [(a, b) for i, a in enumerate(seq) for b in seq[i + 1:i + 1 + seq_overlap]]
        pairs += [(a, b) for a in seq[::(1 if mode == "register" else 2)] for b in existing]
    for i, a in enumerate(dirs):           # different segments of the same video see the same places
        for b in dirs[i + 1:]:
            if video_of(a) == video_of(b):
                pairs += [(x, y) for x in per[a][::3] for y in per[b][::3]]
    (ws / "pairs.txt").write_text("\n".join(f"{a} {b}" for a, b in pairs) + "\n")
    run([COLMAP, "matches_importer", "--database_path", db, "--match_list_path", ws / "pairs.txt",
         "--match_type", "pairs", "--FeatureMatching.use_gpu", "1"], log)
    out = ws / f"sparse_{mode}"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir()
    if mode == "register":
        run([COLMAP, "image_registrator", "--database_path", db, "--input_path", src / "sparse/0",
             "--output_path", out], log)
    else:
        run([COLMAP, "mapper", "--database_path", db, "--image_path", EX / "frames", "--input_path", src / "sparse/0",
             "--output_path", out, "--Mapper.fix_existing_frames", "1", "--Mapper.abs_pose_min_num_inliers", "25",
             "--Mapper.multiple_models", "0"], log)
    txt = ws / "sparse_txt"
    if txt.exists():
        shutil.rmtree(txt)
    txt.mkdir()
    run([COLMAP, "model_converter", "--input_path", out, "--output_path", txt, "--output_type", "TXT"], log)
    lines = [l for l in (txt / "images.txt").read_text().splitlines() if l and l[0] != "#"]
    reg = [l.split()[9] for l in lines[0::2]]
    res = {"name": name, "mode": mode, "dirs": dirs, "new_frames": sum(map(len, per.values())), "pairs": len(pairs),
           "registered_new": {d: sum(1 for r in reg if r.startswith(d + "/")) for d in dirs},
           "frames_per_dir": {d: len(per[d]) for d in dirs}, "registered_total": len(reg)}
    write_json(ws / f"registration_{mode}.json", res)
    return res


if __name__ == "__main__":
    print(main(sys.argv[1], sys.argv[2].split(","), sys.argv[3] if len(sys.argv) > 3 else "register"))
