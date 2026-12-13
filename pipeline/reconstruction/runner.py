"""`reconstruct` command: modular photographic reconstruction of one candidate group.

Backends (each optional, skipped with a clear message when the tool is missing):
  colmap  - SfM (feature_extractor + sequential/exhaustive matcher + mapper), optional
            dense MVS (image_undistorter + patch_match_stereo + stereo_fusion) and
            Poisson / Delaunay meshing.
  splat   - 3D Gaussian Splatting via Nerfstudio `splatfacto`, trained on the COLMAP
            result and exported as .ply into frontend/public/campus/splats/.

Workspace: data/reconstructions/<group>/{images,sparse,dense,colmap.db,assessment.json}
Aerial and ground groups are reconstructed separately (groups are already split by footage).
A reconstruction is only placed in campus.json after `align` produced a verified
similarity transform (see reconstruction/align.py).
"""
from __future__ import annotations

import shutil
import struct

import numpy as np
import subprocess
from pathlib import Path

from common import CAMPUS_DIR, PROCESSED_DIR, PROJECT_DIR, RECON_DIR, log, now_iso, read_json, write_json
from reconstruction.hardware import detect


def _resolve(cmd):
    """COLMAP.bat mangles quoted paths containing spaces; call bin/colmap.exe directly instead."""
    import os
    cmd = list(map(str, cmd))
    env = None
    if cmd and cmd[0].lower().endswith("colmap.bat"):
        root = Path(cmd[0]).parent
        exe = root / "bin" / "colmap.exe"
        if exe.exists():
            env = dict(os.environ)
            env["PATH"] = str(root / "bin") + os.pathsep + env.get("PATH", "")
            env["QT_PLUGIN_PATH"] = str(root / "plugins")
            cmd[0] = str(exe)
    return cmd, env


def _run(cmd, log_path: Path) -> bool:
    cmd, env = _resolve(cmd)
    log.info("$ %s", " ".join(map(str, cmd)))
    with open(log_path, "a", encoding="utf-8") as lf:
        lf.write("\n$ " + " ".join(map(str, cmd)) + "\n")
        p = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env)
    if p.returncode != 0:
        log.error("command failed (%d), see %s", p.returncode, log_path)
    return p.returncode == 0


SEGMENTS = PROCESSED_DIR / "video" / "segments.json"


def segment_group(video: str, start: float, end: float, fps: float) -> dict:
    """Dense frame extraction for one continuous clip (SfM wants more overlap than the
    curated 1 fps set). Blurry frames (< 0.4 x clip median sharpness) are dropped.
    The group is stored in data/processed/video/segments.json."""
    import cv2
    from common import FRAMES_DIR, VIDEOS_DIR, rel_to_project
    from video_processing import analysis as A
    src = next(p for p in VIDEOS_DIR.iterdir() if video in p.name and p.suffix.lower() != ".md")
    gid = f"seg_{video}_{int(start)}-{int(end)}s"
    out = FRAMES_DIR / video / "segments" / gid
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    cap = cv2.VideoCapture(str(src))
    vfps = cap.get(cv2.CAP_PROP_FPS)
    step = max(1, int(round(vfps / fps)))
    cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
    idx0 = int(cap.get(cv2.CAP_PROP_POS_FRAMES))
    items, i = [], idx0
    while i <= end * vfps:
        ok = cap.grab()
        if not ok:
            break
        if (i - idx0) % step == 0:
            ok, f = cap.retrieve()
            g = cv2.cvtColor(A.resize_width(f, 640), cv2.COLOR_BGR2GRAY)
            items.append((i / vfps, f, A.sharpness(g)))
        i += 1
    med = float(np.median([x[2] for x in items]))
    frames = []
    for t, f, sh in items:
        if sh < 0.4 * med:
            continue
        p = out / f"{video}_t{int(t * 1000):08d}.jpg"
        cv2.imwrite(str(p), f, [cv2.IMWRITE_JPEG_QUALITY, 95])
        frames.append(rel_to_project(p))
    g = {"id": gid, "footage": ["ground"], "videos": [video], "frames": frames,
         "segment": {"start_s": start, "end_s": end, "fps": fps, "dropped_blur": len(items) - len(frames)},
         "assessment": "manual segment"}
    segs = read_json(SEGMENTS) if SEGMENTS.exists() else {"groups": []}
    segs["groups"] = [x for x in segs["groups"] if x["id"] != gid] + [g]
    write_json(SEGMENTS, segs)
    log.info("Segment group %s: %d frames (%d blurry dropped)", gid, len(frames), len(items) - len(frames))
    return g


def _load_group(group_id: str | None) -> dict:
    cpath = PROCESSED_DIR / "video" / "candidates.json"
    groups = (read_json(cpath)["groups"] if cpath.exists() else []) + \
        (read_json(SEGMENTS)["groups"] if SEGMENTS.exists() else [])
    if not groups:
        raise SystemExit("No reconstruction candidate groups; run `python main.py video` first")
    if group_id is None:
        log.info("No --group given; using largest group %s", groups[0]["id"])
        return groups[0]
    for g in groups:
        if g["id"] == group_id:
            return g
    raise SystemExit(f"group {group_id} not found; available: {[g['id'] for g in groups]}")


def sparse_stats(sparse_model: Path) -> dict:
    """Read COLMAP binary model counts (images.bin / points3D.bin headers)."""
    out = {}
    for name in ("cameras", "images", "points3D"):
        p = sparse_model / f"{name}.bin"
        if p.exists():
            with open(p, "rb") as f:
                out[name] = struct.unpack("<Q", f.read(8))[0]
    return out


def run_colmap(group: dict, ws: Path, colmap: str, dense: bool, gpu: bool) -> dict:
    img_dir = ws / "images"
    if img_dir.exists():
        shutil.rmtree(img_dir)
    img_dir.mkdir(parents=True)
    for f in group["frames"]:
        shutil.copy2(PROJECT_DIR / f, img_dir / Path(f).name)
    db, sparse, logf = ws / "colmap.db", ws / "sparse", ws / "colmap.log"
    db.unlink(missing_ok=True)
    sparse.mkdir(exist_ok=True)
    use_gpu = "1" if gpu else "0"
    ok = _run([colmap, "feature_extractor", "--database_path", db, "--image_path", img_dir,
               "--ImageReader.single_camera", "1" if len(group["videos"]) == 1 else "0",
               "--ImageReader.camera_model", "OPENCV",
               "--FeatureExtraction.use_gpu", use_gpu, "--FeatureExtraction.max_image_size", "1920"], logf)
    multi_video = len(group["videos"]) > 1
    matcher = "exhaustive_matcher" if multi_video or len(group["frames"]) < 250 else "sequential_matcher"
    mcmd = [colmap, matcher, "--database_path", db, "--FeatureMatching.use_gpu", use_gpu]
    if matcher == "sequential_matcher":
        mcmd += ["--SequentialMatching.overlap", "15"]
    ok = ok and _run(mcmd, logf)
    # Single continuous videos: incremental mapper. On the wide-angle quad walk, global_mapper
    # registered every frame but scattered pieces of the path (see trajectory_continuity).
    inc = [colmap, "mapper", "--database_path", db, "--image_path", img_dir, "--output_path", sparse]
    glob = [colmap, "global_mapper", "--database_path", db, "--image_path", img_dir, "--output_path", sparse]
    first, second = (glob, inc) if multi_video else (inc, glob)
    ok = ok and (_run(first, logf) or _run(second, logf))
    models = sorted([p for p in sparse.iterdir() if p.is_dir()],
                    key=lambda p: sparse_stats(p).get("images", 0), reverse=True) if sparse.exists() else []
    stats = sparse_stats(models[0]) if models else {}
    reg = stats.get("images", 0)
    res = {"sparse_ok": bool(ok and models), "models": len(models), "best_model": str(models[0]) if models else None,
           "registered_images": reg, "input_images": len(group["frames"]),
           "registration_ratio": round(reg / max(len(group["frames"]), 1), 3), "points3D": stats.get("points3D", 0)}
    if res["sparse_ok"] and dense and gpu:
        dd = ws / "dense"
        ok = _run([colmap, "image_undistorter", "--image_path", img_dir, "--input_path", models[0],
                   "--output_path", dd, "--output_type", "COLMAP"], logf)
        ok = ok and _run([colmap, "patch_match_stereo", "--workspace_path", dd], logf)
        ok = ok and _run([colmap, "stereo_fusion", "--workspace_path", dd, "--output_path", dd / "fused.ply"], logf)
        ok = ok and _run([colmap, "poisson_mesher", "--input_path", dd / "fused.ply",
                          "--output_path", dd / "meshed-poisson.ply"], logf)
        res["dense_ok"] = ok
        res["dense_outputs"] = [str(p) for p in dd.glob("*.ply")]
    return res


def run_splat(ws: Path, tools: dict) -> dict:
    if not tools.get("ns-train"):
        return {"splat_ok": False, "reason": "nerfstudio (ns-train) not installed"}
    logf = ws / "nerfstudio.log"
    ns_dir = ws / "ns"
    ok = _run([tools["ns-process-data"] or "ns-process-data", "images", "--data", ws / "images",
               "--output-dir", ns_dir, "--skip-colmap", "--colmap-model-path", ws / "sparse" / "0"], logf)
    ok = ok and _run([tools["ns-train"], "splatfacto", "--data", ns_dir, "--output-dir", ws / "ns_out",
                      "--viewer.quit-on-train-completion", "True"], logf)
    cfgs = sorted((ws / "ns_out").rglob("config.yml"))
    if ok and cfgs:
        out = CAMPUS_DIR / "splats" / ws.name
        out.mkdir(parents=True, exist_ok=True)
        ok = _run([tools["ns-export"] or "ns-export", "gaussian-splat", "--load-config", cfgs[-1],
                   "--output-dir", out], logf)
        return {"splat_ok": ok, "output": str(out),
                "note": "Splat is in reconstruction coordinates until `align` succeeds; "
                        "the engine has no splat renderer yet (contracts/INTEGRATION.md)."}
    return {"splat_ok": False, "reason": "nerfstudio failed, see nerfstudio.log"}


def trajectory_continuity(model: Path) -> dict:
    """For video frames (names sort in time order): fraction of camera jumps far above the median step.

    A high registration ratio can hide a broken model in which pieces of one continuous walk are
    placed far apart (seen with global_mapper on wide-angle footage)."""
    import numpy as np
    from reconstruction.measure import qvec2rot, read_images_bin
    imgs = sorted(read_images_bin(model / "images.bin").values(), key=lambda i: i["name"])
    if len(imgs) < 10:
        return {}
    c = np.array([-qvec2rot(i["q"]).T @ i["t"] for i in imgs])
    d = np.linalg.norm(np.diff(c, axis=0), axis=1)
    med = float(np.median(d)) or 1e-9
    jumps = int((d > 8 * med).sum())
    return {"median_step": med, "jumps_over_8x_median": jumps, "jump_fraction": round(jumps / len(d), 4)}


def assess(res: dict) -> str:
    r = res.get("registration_ratio", 0)
    if not res.get("sparse_ok"):
        return "failed: SfM produced no model - footage lacks overlap/parallax for this group"
    if res.get("continuity", {}).get("jump_fraction", 0) > 0.02:
        return "broken: cameras of a continuous video jump apart; model is fragmented, do not align"
    if r < 0.3 or res.get("points3D", 0) < 2000:
        return "weak: few registered images; use frames as architectural reference only"
    if r < 0.7:
        return "partial: usable for local detail, not for a full scene"
    return "good: candidate for dense reconstruction / splatting and georeferencing"


def reconstruct(group_id: str | None, method: str, dense: bool) -> int:
    hw = detect()
    tools = hw["tools"]
    group = _load_group(group_id)
    ws = RECON_DIR / group["id"]
    ws.mkdir(parents=True, exist_ok=True)
    report = {"group": group["id"], "footage": group["footage"], "started_at": now_iso(), "hardware": hw}
    if not tools["colmap"]:
        report["result"] = "skipped: COLMAP not installed"
        write_json(ws / "assessment.json", report)
        log.error("COLMAP is required for reconstruction. See `python main.py hardware`.")
        return 2
    res = run_colmap(group, ws, tools["colmap"], dense, gpu=bool(hw["gpu"]))
    if res.get("best_model"):
        try:
            res["continuity"] = trajectory_continuity(Path(res["best_model"]))
        except Exception as e:  # noqa: BLE001 - diagnostics only
            log.warning("continuity check failed: %s", e)
    report["colmap"] = res
    report["assessment"] = assess(res)
    if method == "splat" and res.get("sparse_ok"):
        report["splat"] = run_splat(ws, tools)
    report["finished_at"] = now_iso()
    write_json(ws / "assessment.json", report)
    log.info("Reconstruction %s: %s", group["id"], report["assessment"])
    return 0 if res.get("sparse_ok") else 1
