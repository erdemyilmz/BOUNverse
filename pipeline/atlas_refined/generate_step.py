"""atlasGenerate: inferred viewpoints where the one-directional walk has no genuine coverage.

The walk looks forward (NW -> SE) only, so reverse-direction and side views are missing. Two requests (one per
zone), each with 11 observed context frames (inline-depth limit) and 16 target cameras at real camera positions,
turned by 180 deg (reverse) or +-90 deg (sides) about the vertical, with returnDepth. Every generated frame is
INFERRED, not photographic evidence: it is tagged in metadata, checked against the observed-only splat before use,
and its depth is rescaled to the COLMAP-scaled world like the observed frames.
"""
from __future__ import annotations

import numpy as np
from scipy.spatial.transform import Rotation

from common import log, read_json, write_json
from atlas_refined import atlas_ops, geometry as g, splat_step
from atlas_refined.select import OUT, t_of

ZONES = {"passage_court": (444.0, 500.0), "guney_meydan": (385.0, 444.0)}
TURNS = [180, 180, 90, 180, -90, 180, 90, 180, -90, 180, 180, 90, 180, -90, 180, 180]


def targets(names: list[str]) -> list[dict]:
    idx = np.linspace(0, len(names) - 1, len(TURNS)).round().astype(int)
    out = []
    for k, i in enumerate(idx):
        cam = g.camera(names[i])
        q = Rotation.from_quat(cam["extrinsics"]["quaternion"])
        # level the pitch a little for reverse views (the walk camera tilts up)
        R = Rotation.from_euler("y", TURNS[k], degrees=True) * q
        cam = {"extrinsics": {**cam["extrinsics"], "quaternion": R.as_quat().tolist()},
               "intrinsics": cam["intrinsics"], "_from": names[i], "_turn_deg": TURNS[k]}
        out.append(cam)
    return out


def run(submit_only=False) -> dict:
    tr = read_json(OUT / "selection.json")["train"]
    res = {}
    for zone, (a, b) in ZONES.items():
        names = [n for n in tr if a <= t_of(n) < b]
        ctx = [names[i] for i in np.linspace(0, len(names) - 1, 11).round().astype(int)]
        tg = targets(names)
        body = {"contextFrames": [{k: v for k, v in splat_step.frame_entry(n).items() if k != "maskAsset"} for n in ctx],
                "targetCameras": [{"extrinsics": t["extrinsics"], "intrinsics": t["intrinsics"]} for t in tg],
                "prompt": splat_step.PROMPT, "enhancePrompt": False, "returnDepth": True}
        op = atlas_ops.run(f"generate_{zone}", "atlasGenerate", body, "atlasGenerate",
                           f"INFERRED reverse/side views for {zone} ({len(tg)} targets, 11 observed context frames)",
                           len(tg), submit_only=submit_only)
        meta = {"zone": zone, "context": ctx, "targets": [{"from": t["_from"], "turn_deg": t["_turn_deg"]} for t in tg]}
        write_json(atlas_ops.OPS / f"generate_{zone}" / "meta.json", meta)
        if op:
            frames = op["response"]["frames"]
            for f in frames:
                atlas_ops.download(f["imageAsset"], ".png")
                dep = f.get("depth") or {}
                if dep.get("depthAsset"):
                    atlas_ops.download(dep["depthAsset"], ".exr")
                if dep.get("logDepthAsset"):
                    atlas_ops.download(dep["logDepthAsset"], ".png")
            res[zone] = frames
            log.info("generated %d inferred frames for %s", len(frames), zone)
    return res
