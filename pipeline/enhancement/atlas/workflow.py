"""Atlas reconstruction workflow over curated campus video frames.

    plan  -> writes data/processed/atlas/plans/<plan>.json with every request it would
             send and a cost estimate. Free, offline, no API key needed.
    run   -> executes a plan step by step ONLY with --approve, inside the budget caps.
    resume-> same as run for a plan that was interrupted (same idempotency keys, so
             nothing is submitted twice).

Steps (each optional except pose):
  pose      images2PosedRGBD   cameras + linear depth for up to 64 frames of one group
  generate  atlasGenerate      extra views between captured cameras (returnDepth) to fill
                               coverage gaps. These are generated, not observed; they are
                               flagged in metadata and off by default.
  splats    posedImages2Splats draft (≤32 frames, 500 credits) or refined (5,000 credits)
  mesh      splats2Mesh        textured GLB + collider boxes from the splats

Ground truth stays OSM + DEM: Atlas output is in its own arbitrary frame and scale. Splats
are copied to frontend/public/campus/splats/<group>/ for future renderers; the mesh is
copied to data/reconstructions/<group>/atlas_mesh.glb and enters campus.json only through
`python main.py align --group <group>` with surveyed / OSM control points.
"""
from __future__ import annotations

import math
import shutil
from pathlib import Path

import numpy as np

from common import (CAMPUS_DIR, PIPELINE_DIR, PROCESSED_DIR, PROJECT_DIR, RECON_DIR, log, now_iso,
                    read_json, write_json)
from enhancement.atlas.client import ATLAS_DIR, AtlasClient, AtlasError, BillingBlocked

CFG_PATH = PIPELINE_DIR / "config" / "atlas.json"
PLANS = ATLAS_DIR / "plans"
LEDGER = ATLAS_DIR / "ledger.json"
STEP_ORDER = ["pose", "generate", "splats", "mesh"]


def load_cfg() -> dict:
    return read_json(CFG_PATH)


# ------------------------------------------------------------------ costs
def step_cost(step: dict, cfg: dict) -> float | None:
    rc = cfg["rate_card_credits"]
    t = step["task"]
    if t == "posedImages2Splats":
        return rc["posedImages2Splats_refined" if step["refine"] else "posedImages2Splats_draft"]
    if t == "atlasGenerate":
        per = rc.get("atlasGenerate_per_target_frame")
        return None if per is None else per * step["targets"]
    return rc.get(t)


def estimate(plan: dict, cfg: dict) -> dict:
    known, unknown = 0.0, []
    for s in plan["steps"]:
        c = step_cost(s, cfg)
        if c is None:
            unknown.append(s["task"])
        else:
            known += c
    return {"known_credits": known, "known_usd": round(known / cfg["credits_per_usd"], 3),
            "unknown_price_tasks": unknown,
            "note": "Prices from public docs/config; confirm against the Atlas rate card."}


def month_spend_usd(cfg) -> float:
    if not LEDGER.exists():
        return 0.0
    month = now_iso()[:7]
    return sum(e.get("est_usd") or 0 for e in read_json(LEDGER)["entries"] if e["at"].startswith(month))


def _ledger(entry: dict):
    led = read_json(LEDGER) if LEDGER.exists() else {"entries": []}
    led["entries"].append(entry)
    write_json(LEDGER, led)


# ------------------------------------------------------------------ plan
def _pick(frames: list[str], n: int) -> list[str]:
    if len(frames) <= n:
        return frames
    idx = np.linspace(0, len(frames) - 1, n).round().astype(int)
    return [frames[i] for i in sorted(set(idx))]


def _undistorted_frames(g: dict) -> tuple[list[str], bool]:
    """Prefer COLMAP image_undistorter output (pinhole) when the group was reconstructed densely."""
    from common import RECON_DIR
    und = RECON_DIR / g["id"] / "dense" / "images"
    if und.is_dir():
        files = sorted(str(p) for p in und.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
        if files:
            return files, True
    return list(g["frames"]), False


def make_plan(group_id: str | None, n_frames: int | None = None, splat_mode: str | None = None,
              mesh: bool | None = None, generate_views: int | None = None,
              start_s: float | None = None, end_s: float | None = None) -> dict:
    cfg = load_cfg()
    d = cfg["defaults"]
    from reconstruction.runner import _load_group
    g = _load_group(group_id)          # candidate groups and --video time segments
    n = min(n_frames or d["pose_frames"], 64)
    mode = splat_mode or d["splat_mode"]
    if mode == "draft":
        n = min(n, 32)
    frames, undistorted = _undistorted_frames(g)
    if start_s is not None or end_s is not None:
        import re
        def _t(f):
            m = re.search(r"_t(\d{8})", Path(f).name)
            return int(m.group(1)) / 1000 if m else None
        lo, hi = start_s if start_s is not None else -1, end_s if end_s is not None else 1e9
        frames = [f for f in frames if _t(f) is not None and lo <= _t(f) <= hi]
        if len(frames) < 2:
            raise SystemExit("time window keeps fewer than 2 frames")
    frames = _pick(frames, n)
    gv = d["generate_views"] if generate_views is None else generate_views
    steps = [{"name": "pose", "task": "images2PosedRGBD", "frames": frames,
              "params": {"targetResolution": d["target_resolution"], "refinePoses": d["refine_poses"]}}]
    if gv:
        steps.append({"name": "generate", "task": "atlasGenerate", "targets": gv,
                      "params": {"returnDepth": True}})
    steps.append({"name": "splats", "task": "posedImages2Splats", "refine": mode == "refined",
                  "params": {}})
    if d["mesh"] if mesh is None else mesh:
        steps.append({"name": "mesh", "task": "splats2Mesh",
                      "params": {"textureMode": "image_texture", "textureSize": d["mesh_texture_size"],
                                 "targetFaces": d["mesh_target_faces"],
                                 "colliderBoxes": {"targetBoxes": d["mesh_collider_boxes"]}}})
    pid = f"atlas-{g['id']}-{now_iso()[:19].replace(':', '').replace('-', '')}"
    if not undistorted:
        log.warning("Frames are not undistorted. Atlas expects pinhole images: run "
                    "`python main.py reconstruct --group %s --dense` (writes dense/images) first "
                    "for wide-angle footage.", g["id"])
    plan = {"id": pid, "group": g["id"], "footage": g.get("footage"), "undistorted": undistorted,
            "created_at": now_iso(),
            "steps": steps, "state": {}, "purge": d["purge_content_on_completion"]}
    plan["estimate"] = estimate(plan, cfg)
    PLANS.mkdir(parents=True, exist_ok=True)
    write_json(PLANS / f"{pid}.json", plan)
    log.info("Plan %s: %d frames from %s; steps %s; known cost %.2f USD; unknown-price tasks %s",
             pid, len(frames), g["id"], [s["name"] for s in steps], plan["estimate"]["known_usd"],
             plan["estimate"]["unknown_price_tasks"])
    log.info("Nothing was submitted. To execute: python main.py atlas run --plan %s --approve", pid)
    return plan


# ------------------------------------------------------------------ camera helpers
def _slerp(q0, q1, t):
    q0, q1 = np.asarray(q0, float), np.asarray(q1, float)
    dot = float(np.dot(q0, q1))
    if dot < 0:
        q1, dot = -q1, -dot
    if dot > 0.9995:
        q = q0 + t * (q1 - q0)
        return (q / np.linalg.norm(q)).tolist()
    th = math.acos(dot)
    return ((math.sin((1 - t) * th) * q0 + math.sin(t * th) * q1) / math.sin(th)).tolist()


def interpolated_cameras(posed: list[dict], n: int) -> list[dict]:
    """n cameras placed midway between consecutive captured cameras (largest gaps first)."""
    cams = [f["camera"] for f in posed]
    gaps = []
    for i in range(len(cams) - 1):
        p0 = np.array(cams[i]["extrinsics"]["position"])
        p1 = np.array(cams[i + 1]["extrinsics"]["position"])
        gaps.append((float(np.linalg.norm(p1 - p0)), i))
    out = []
    for _, i in sorted(gaps, reverse=True)[:n]:
        a, b = cams[i], cams[i + 1]
        ex = dict(a["extrinsics"])
        ex["position"] = ((np.array(a["extrinsics"]["position"]) + np.array(b["extrinsics"]["position"])) / 2).tolist()
        ex["quaternion"] = _slerp(a["extrinsics"]["quaternion"], b["extrinsics"]["quaternion"], 0.5)
        out.append({"extrinsics": ex, "intrinsics": a["intrinsics"]})
    return out


def _posed(frame: dict) -> dict:
    return {"imageAsset": {"assetId": frame["imageAsset"]["assetId"]},
            "camera": frame["camera"],
            "depth": {"depthAsset": {"assetId": frame["depth"]["depthAsset"]["assetId"]}}}


# ------------------------------------------------------------------ run
def run_plan(plan_id: str, approve: bool, allow_unknown_cost: bool = False) -> int:
    cfg = load_cfg()
    path = PLANS / f"{plan_id}.json"
    plan = read_json(path)
    plan["estimate"] = estimate(plan, cfg)
    est = plan["estimate"]
    print(f"Plan {plan_id}: steps {[s['name'] for s in plan['steps']]}; known cost "
          f"{est['known_usd']:.2f} USD; tasks without a configured price: {est['unknown_price_tasks']}")
    if not approve:
        print("Dry run only. Add --approve to submit these paid Atlas requests.")
        return 0
    if est["unknown_price_tasks"] and not allow_unknown_cost:
        print("Refusing: some task prices are unknown. Fill config/atlas.json rate_card_credits from the "
              "Atlas rate card, or pass --allow-unknown-cost to accept them.")
        return 2
    if est["known_usd"] > cfg["max_usd_per_plan"]:
        print(f"Refusing: {est['known_usd']:.2f} USD exceeds max_usd_per_plan {cfg['max_usd_per_plan']}")
        return 2
    spent = month_spend_usd(cfg)
    if spent + est["known_usd"] > cfg["max_usd_per_month"]:
        print(f"Refusing: month-to-date {spent:.2f} + {est['known_usd']:.2f} USD > max_usd_per_month "
              f"{cfg['max_usd_per_month']}")
        return 2
    cl = AtlasClient(cfg)
    cl.health()
    out_dir = ATLAS_DIR / plan_id
    out_dir.mkdir(parents=True, exist_ok=True)
    posed, splat_asset = None, None
    try:
        for step in plan["steps"]:
            st = plan["state"].setdefault(step["name"], {})
            if st.get("status") == "done":
                resp = read_json(out_dir / f"{step['name']}_operation.json")["response"]
            else:
                body = _build_body(step, cl, plan, posed, splat_asset)
                if plan.get("purge"):
                    body["purgeContentOnOperationCompletion"] = True
                st["idempotencyKey"] = st.get("idempotencyKey") or f"{plan_id}-{step['name']}"[:128]
                if not st.get("operationId"):
                    write_json(out_dir / f"{step['name']}_request.json", body)
                    op = cl.submit(step["task"], body, st["idempotencyKey"])
                    st["operationId"] = op["id"]
                    st["submittedAt"] = now_iso()
                    c = step_cost(step, cfg)
                    _ledger({"at": now_iso(), "plan": plan_id, "step": step["name"], "task": step["task"],
                             "operationId": op["id"], "est_credits": c,
                             "est_usd": None if c is None else c / cfg["credits_per_usd"]})
                    write_json(path, plan)
                log.info("Waiting for %s (%s)", step["task"], st["operationId"])
                op = cl.wait(st["operationId"])
                write_json(out_dir / f"{step['name']}_operation.json", op)
                st["status"] = "done"
                write_json(path, plan)
                resp = op["response"]
            posed, splat_asset = _collect(step, resp, cl, plan, out_dir, posed, splat_asset)
    except BillingBlocked as e:
        log.error("%s", e)
        write_json(path, plan)
        return 3
    except AtlasError as e:
        log.error("Atlas step failed: %s", e)
        for s in plan["state"].values():
            if s.get("status") != "done" and s.get("operationId"):
                s["status"] = "failed"
                s["error"] = str(e)
                s.pop("operationId", None)  # a terminal failure needs a NEW task on retry
                s["idempotencyKey"] = None
        write_json(path, plan)
        return 1
    plan["finished_at"] = now_iso()
    write_json(path, plan)
    _register(plan, out_dir)
    return 0


def _build_body(step, cl: AtlasClient, plan, posed, splat_asset) -> dict:
    if step["task"] == "images2PosedRGBD":
        ids = [cl.upload_file(PROJECT_DIR / f) for f in step["frames"]]
        return {"frames": [{"imageAsset": {"assetId": a}} for a in ids], **step["params"]}
    if step["task"] == "atlasGenerate":
        return {"contextFrames": [_posed(f) for f in posed if not f.get("_generated")][:16],
                "targetCameras": interpolated_cameras([f for f in posed if not f.get("_generated")],
                                                      step["targets"]),
                **step["params"]}
    if step["task"] == "posedImages2Splats":
        frames = [_posed(f) for f in posed]
        if not step["refine"]:
            frames = frames[:32]
        # `refine` is documented in the posedImages2Splats guide (draft = refine:false) even
        # though the OpenAPI excerpt does not list it; a 422 here means the field changed.
        return {"posedFrames": frames, "refine": step["refine"]}
    if step["task"] == "splats2Mesh":
        return {"splatAsset": {"assetId": splat_asset}, **step["params"]}
    raise ValueError(step["task"])


def _collect(step, resp, cl, plan, out_dir, posed, splat_asset):
    if step["task"] == "images2PosedRGBD":
        posed = resp["frames"]
        for i, f in enumerate(posed):
            f["_source"] = step["frames"][i]
            cl.download_asset(f["depth"]["depthAsset"]["assetId"], ".exr")
        write_json(out_dir / "posed_frames.json", posed)
    elif step["task"] == "atlasGenerate":
        gen = resp.get("frames", [])
        for f in gen:
            f["_generated"] = True
        posed = posed + gen
        write_json(out_dir / "posed_frames.json", posed)
    elif step["task"] == "posedImages2Splats":
        if resp.get("refinedSplats"):
            best = max(resp["refinedSplats"].items(), key=lambda kv: int(kv[0]))[1]
        else:
            best = resp["draftSplat"]
        splat_asset = best["assetId"]
        p = cl.download_asset(splat_asset, ".spz")
        dst = CAMPUS_DIR / "splats" / plan["group"]
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dst / f"{plan['id']}.spz")
    elif step["task"] == "splats2Mesh":
        m = cl.download_asset(resp["mesh"]["assetId"], ".glb")
        ws = RECON_DIR / plan["group"]
        ws.mkdir(parents=True, exist_ok=True)
        shutil.copy2(m, ws / "atlas_mesh.glb")
        if resp.get("colliderBoxes"):
            shutil.copy2(cl.download_asset(resp["colliderBoxes"]["assetId"], ".glb"),
                         ws / "atlas_colliders.glb")
    return posed, splat_asset


def _register(plan, out_dir):
    reg_path = PROCESSED_DIR / "enhancement_assets.json"
    reg = read_json(reg_path) if reg_path.exists() else {"campusAssets": [], "metadata": {}, "jobs": []}
    gen = any(s["name"] == "generate" for s in plan["steps"])
    reg["jobs"] = [j for j in reg["jobs"] if j.get("job") != plan["id"]] + [{
        "job": plan["id"], "provider": "worldlabs-atlas", "group": plan["group"],
        "tasks": [s["task"] for s in plan["steps"]], "outputs": str(out_dir.relative_to(PROJECT_DIR)),
        "status": "ai_reconstructed" if not gen else "ai_reconstructed_with_generated_views",
        "placedInCampus": False, "reviewRequired": True,
        "notes": "Atlas geometry is estimated (not measured) and in an arbitrary frame; place only via "
                 "`main.py align` with control points. Generated views, if any, may invent unseen areas."}]
    write_json(reg_path, reg)


def status() -> int:
    for p in sorted(PLANS.glob("*.json")) if PLANS.exists() else []:
        pl = read_json(p)
        print(pl["id"], pl["estimate"]["known_usd"], "USD known;",
              {k: v.get("status", "pending") for k, v in pl["state"].items()} or "not started")
    print(f"Month-to-date estimated Atlas spend: {month_spend_usd(load_cfg()):.2f} USD")
    return 0
