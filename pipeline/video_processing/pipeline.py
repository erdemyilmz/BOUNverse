"""`video` stage: local videos -> curated frames + reconstruction candidate groups.

Input : data/videos/<file containing the video id>.<ext>   (user-supplied, never downloaded)
Output: data/frames/<video>/<shot>/*.jpg                    kept frames only
        data/processed/video/<video>/frames.json             every sampled frame + decision
        data/processed/video/<video>/shots.json              shot boundaries + aerial/ground label
        data/processed/video/candidates.json                 overlap groups for SfM
        data/processed/video/landmark_matches.json           only if reference images exist
        data/processed/video/summary.json
Nothing here invents camera poses or identifications: labels carry scores, and landmark
matches are "candidate" until a person confirms them.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import cv2
import numpy as np

from common import (FRAMES_DIR, PIPELINE_DIR, PROCESSED_DIR, PROJECT_DIR, VIDEOS_DIR, file_sha256,
                    log, now_iso, read_json, rel_to_project, write_json)
from video_processing import analysis as A

VIDEO_CFG = PIPELINE_DIR / "config" / "videos.json"
OUT = PROCESSED_DIR / "video"


def discover(vcfg: dict) -> list[dict]:
    VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
    files = [p for p in VIDEOS_DIR.iterdir() if p.suffix.lower() in vcfg["extensions"]]
    found, used = [], set()
    for v in vcfg["videos"]:
        match = [p for p in files if v["id"] in p.name]
        if match:
            found.append({**v, "path": match[0]})
            used.add(match[0])
        else:
            log.warning("Video %s not found in %s (expected a file name containing the id)",
                        v["id"], rel_to_project(VIDEOS_DIR))
    for p in files:
        if p not in used:
            found.append({"id": p.stem, "source_url": None, "permission": "unspecified",
                          "footage_override": None, "path": p})
    return found


def _sample(path: Path, vcfg: dict):
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"cannot open {path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    step = max(1, int(round(fps / vcfg["sampling"]["fps"])))
    info = {"fps": fps, "frames": n, "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)), "duration_s": n / fps if fps else None,
            "sample_step": step}
    idx = 0
    while True:
        ok = cap.grab()
        if not ok:
            break
        if idx % step == 0:
            ok, frame = cap.retrieve()
            if ok:
                yield info, idx, idx / fps, frame
        idx += 1
    cap.release()


def process_video(v: dict, vcfg: dict) -> dict:
    vid = v["id"]
    out_dir = OUT / vid
    frame_dir = FRAMES_DIR / vid
    shutil.rmtree(frame_dir, ignore_errors=True)
    frame_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    sc, bl, dd = vcfg["scenes"], vcfg["blur"], vcfg["dedupe"]
    records, shots = [], []
    prev_hist = prev_hash = None
    shot = -1
    info = None
    pending: list[tuple] = []   # frames of the current shot: (record, temp jpeg path)
    tmp_dir = frame_dir / "_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    def flush_shot():
        if not pending:
            return
        sharp = np.array([r["sharpness"] for r, _ in pending])
        med = float(np.median(sharp))
        thresh = max(bl["abs_min_laplacian_var"], bl["relative_to_shot_median"] * med)
        last_hash, last_t, kept = None, -1e9, 0
        feats = []
        for r, tmp in pending:
            feats.append(r["view"])
            reason = None
            if r["faces"] > vcfg["people"]["max_face_fraction"]:
                reason = "rejected_people"
            elif r["sharpness"] < thresh:
                reason = "rejected_blur"
            elif last_hash is not None and A.hamming(r["dhash"], last_hash) < dd["min_hash_distance"] \
                    and r["t"] - last_t < dd["max_gap_s"]:
                reason = "rejected_near_duplicate"
            elif kept >= dd["max_frames_per_shot"]:
                reason = "rejected_shot_cap"
            if reason:
                r["decision"] = reason
                tmp.unlink(missing_ok=True)
                continue
            p = frame_dir / f"shot{r['shot']:03d}" / f"{vid}_s{r['shot']:03d}_t{int(r['t'] * 1000):08d}.jpg"
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp.replace(p)
            r["decision"] = "kept"
            r["file"] = rel_to_project(p)
            last_hash, last_t = r["dhash"], r["t"]
            kept += 1
        s = shots[-1]
        s["sharpness_median"] = round(med, 1)
        s["kept"] = kept
        s["aerial_score"] = round(A.aerial_score(feats), 3)
        pending.clear()

    for info, idx, t, frame in _sample(v["path"], vcfg):
        small = A.resize_width(frame, vcfg["sampling"]["analysis_width"])
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        hist = A.hsv_hist(small)
        dh = A.dhash(gray)
        # A cut needs a colour-distribution change; a structure (hash) jump alone is
        # common with motion blur, so it only counts together with a moderate colour change.
        corr = 0.0 if prev_hist is None else A.hist_corr(hist, prev_hist)
        cut = prev_hist is None or corr < sc["hist_correlation_min"] \
            or (A.hamming(dh, prev_hash) > sc["hash_jump"] and corr < sc["hash_jump_max_corr"])
        if cut and (not shots or t - shots[-1]["start_s"] >= sc["min_shot_s"]):
            flush_shot()
            shot += 1
            shots.append({"shot": shot, "start_s": round(t, 3)})
        shots[-1]["end_s"] = round(t, 3)
        rec = {"frame": idx, "t": round(t, 3), "shot": shot, "sharpness": round(A.sharpness(gray), 1),
               "faces": round(A.face_fraction(small), 4),
               "dhash": dh, "view": A.view_features(small)}
        records.append(rec)
        tmp = tmp_dir / f"{idx:08d}.jpg"
        big = A.resize_width(frame, vcfg["sampling"]["save_max_side"])
        cv2.imwrite(str(tmp), big, [cv2.IMWRITE_JPEG_QUALITY, vcfg["sampling"]["jpeg_quality"]])
        pending.append((rec, tmp))
        prev_hist, prev_hash = hist, dh
    flush_shot()
    shutil.rmtree(tmp_dir, ignore_errors=True)

    ccfg = vcfg["classification"]
    for s in shots:
        key = f"{vid}:{s['shot']}"
        if v.get("footage_override"):
            s["footage"], s["footage_source"] = v["footage_override"], "override:video"
        elif key in ccfg["shot_overrides"]:
            s["footage"], s["footage_source"] = ccfg["shot_overrides"][key], "override:shot"
        else:
            a = s["aerial_score"]
            s["footage"] = "aerial" if a >= ccfg["aerial_threshold"] else \
                "ground" if a <= ccfg["ground_threshold"] else "uncertain"
            s["footage_source"] = "heuristic"
    for r in records:
        r["dhash"] = f"{r['dhash']:016x}"
    write_json(out_dir / "frames.json", {"video": vid, "info": info, "frames": records}, indent=None)
    write_json(out_dir / "shots.json", {"video": vid, "shots": shots})
    kept = sum(r["decision"] == "kept" for r in records)
    log.info("%s: %d sampled, %d kept, %d shots", vid, len(records), kept, len(shots))
    return {"id": vid, "file": rel_to_project(v["path"]), "sha256": file_sha256(v["path"]),
            "source_url": v.get("source_url"), "permission": v.get("permission"), "info": info,
            "sampled": len(records), "kept": kept, "shots": len(shots),
            "rejected": {k: sum(r["decision"] == k for r in records)
                         for k in ("rejected_people", "rejected_blur", "rejected_near_duplicate", "rejected_shot_cap")},
            "footage": {k: sum(s["footage"] == k for s in shots) for k in ("aerial", "ground", "uncertain")}}


def overlap_groups(vcfg: dict, videos: list[str]) -> dict:
    """Connect kept frames that share geometrically verified ORB matches; connected
    components become reconstruction candidates, separated by footage class."""
    oc = vcfg["overlap"]
    m = A.OrbMatcher(oc["orb_features"], oc["ratio"])
    frames = []
    for vid in videos:
        shots = {s["shot"]: s for s in read_json(OUT / vid / "shots.json")["shots"]}
        for r in read_json(OUT / vid / "frames.json")["frames"]:
            if r["decision"] == "kept":
                frames.append({"video": vid, "shot": r["shot"], "t": r["t"], "file": r["file"],
                               "footage": shots[r["shot"]]["footage"]})
    log.info("Overlap analysis on %d kept frames", len(frames))
    feats, globals_ = [], []
    for f in frames:
        img = cv2.imread(str(PROJECT_DIR / f["file"]))
        g = cv2.cvtColor(A.resize_width(img, 960), cv2.COLOR_BGR2GRAY)
        feats.append(m.detect(g))
        globals_.append(cv2.resize(g, (32, 18)).astype(np.float32).ravel())
    G = np.array(globals_) if globals_ else np.zeros((0, 576))
    if len(G):
        G = (G - G.mean(1, keepdims=True)) / (G.std(1, keepdims=True) + 1e-6)
    edges = {}
    n = len(frames)
    for i in range(n):
        cand = set()
        for j in range(i + 1, min(n, i + 1 + oc["neighbors_in_shot"])):
            if frames[j]["video"] == frames[i]["video"] and frames[j]["shot"] == frames[i]["shot"]:
                cand.add(j)
        if n > 1:
            sims = G @ G[i] / G.shape[1]
            order = [j for j in np.argsort(-sims) if j != i and
                     (frames[j]["video"], frames[j]["shot"]) != (frames[i]["video"], frames[i]["shot"])]
            cand.update(int(j) for j in order[:oc["cross_shot_topk"]])
        for j in cand:
            a, b = min(i, j), max(i, j)
            if (a, b) in edges:
                continue
            k = m.inliers(feats[a], feats[b])
            if k >= oc["min_inliers"]:
                edges[(a, b)] = k
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for (a, b) in edges:
        if frames[a]["footage"] == frames[b]["footage"] or "uncertain" in (frames[a]["footage"], frames[b]["footage"]):
            parent[find(a)] = find(b)
    comps: dict[int, list[int]] = {}
    for i in range(n):
        comps.setdefault(find(i), []).append(i)
    groups = []
    for k, idxs in enumerate(sorted(comps.values(), key=len, reverse=True)):
        if len(idxs) < vcfg["candidates"]["min_frames"]:
            continue
        foot = sorted({frames[i]["footage"] for i in idxs})
        inl = [v for (a, b), v in edges.items() if a in idxs and b in idxs]
        groups.append({
            "id": f"group{k:03d}_{'-'.join(foot)}",
            "footage": foot,
            "frames": [frames[i]["file"] for i in sorted(idxs, key=lambda i: (frames[i]["video"], frames[i]["t"]))],
            "videos": sorted({frames[i]["video"] for i in idxs}),
            "edges": len(inl), "median_inliers": float(np.median(inl)) if inl else 0,
            "assessment": ("promising" if len(idxs) >= 40 and len(inl) >= len(idxs) else
                           "weak" if len(idxs) >= 15 else "insufficient"),
        })
    return {"generated_at": now_iso(), "frames_considered": n, "verified_pairs": len(edges),
            "groups": groups,
            "note": "Overlap = ORB matches verified by fundamental-matrix RANSAC. 'promising' "
                    "groups are worth a COLMAP run; this is not a reconstruction result."}


def landmark_matches(vcfg: dict, videos: list[str]) -> dict | None:
    ref_root = PROJECT_DIR / vcfg["landmarks"]["reference_dir"]
    if not ref_root.exists() or not any(ref_root.iterdir()):
        return None
    m = A.OrbMatcher(3000, 0.75)
    refs = {}
    for d in ref_root.iterdir():
        if d.is_dir():
            refs[d.name] = [m.detect(cv2.cvtColor(A.resize_width(cv2.imread(str(p)), 960), cv2.COLOR_BGR2GRAY))
                            for p in d.glob("*.*") if p.suffix.lower() in (".jpg", ".jpeg", ".png")]
    out = []
    for vid in videos:
        frames = [r for r in read_json(OUT / vid / "frames.json")["frames"] if r["decision"] == "kept"]
        by_shot: dict[int, list] = {}
        for r in frames:
            by_shot.setdefault(r["shot"], []).append(r)
        for shot, rs in by_shot.items():
            step = max(1, len(rs) // vcfg["landmarks"]["max_frames_tested_per_shot"])
            for r in rs[::step]:
                g = cv2.cvtColor(A.resize_width(cv2.imread(str(PROJECT_DIR / r["file"])), 960), cv2.COLOR_BGR2GRAY)
                f = m.detect(g)
                for lm, feats in refs.items():
                    best = max((m.inliers(f, rf) for rf in feats), default=0)
                    if best >= vcfg["landmarks"]["min_inliers"]:
                        out.append({"frame": r["file"], "landmark": lm, "inliers": best,
                                    "status": "candidate_needs_human_confirmation"})
    return {"generated_at": now_iso(), "reference_dir": vcfg["landmarks"]["reference_dir"],
            "matches": out}


def run_all(cfg_path=None) -> dict:
    vcfg = read_json(Path(cfg_path) if cfg_path else VIDEO_CFG)
    vids = discover(vcfg)
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {"generated_at": now_iso(), "videos_dir": rel_to_project(VIDEOS_DIR),
               "expected": [v["id"] for v in vcfg["videos"]], "processed": []}
    for v in vids:
        summary["processed"].append(process_video(v, vcfg))
    ids = [p["id"] for p in summary["processed"]]
    summary["missing"] = [e for e in summary["expected"] if e not in ids]
    if ids:
        cands = overlap_groups(vcfg, ids)
        write_json(OUT / "candidates.json", cands)
        summary["candidate_groups"] = [{k: g[k] for k in ("id", "footage", "videos", "assessment")} |
                                       {"frames": len(g["frames"])} for g in cands["groups"]]
        lm = landmark_matches(vcfg, ids)
        if lm is not None:
            write_json(OUT / "landmark_matches.json", lm)
            summary["landmark_candidates"] = len(lm["matches"])
    else:
        log.warning("No videos found. Place files in %s (see config/videos.json)", VIDEOS_DIR)
    write_json(OUT / "summary.json", summary)
    return summary
