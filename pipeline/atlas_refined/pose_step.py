"""Step 1: images2PosedRGBD on the training frames in consecutive chunks (<= 64 frames each).

Atlas only estimates cameras and dense linear depth here; the COLMAP poses (310-frame bundle adjustment) stay
the reference. Each chunk is aligned to COLMAP afterwards (depth.py) and its depth rescaled per frame."""
from __future__ import annotations

from common import log, read_json, write_json
from atlas_refined import atlas_ops
from atlas_refined.select import OUT


def chunks(n_chunk: int = 48) -> list[list[str]]:
    tr = read_json(OUT / "selection.json")["train"]
    k = -(-len(tr) // n_chunk)
    size = -(-len(tr) // k)
    return [tr[i:i + size] for i in range(0, len(tr), size)]


def run(submit_only=False):
    res = {}
    for ci, names in enumerate(chunks()):
        name = f"pose_c{ci}_{names[0][13:22]}_{names[-1][13:22]}"
        body = {"frames": [{"imageAsset": {"assetId": atlas_ops.upload(OUT / "frames" / n.replace('.jpg', '.png'))}}
                           for n in names],
                "targetResolution": [1280, 720], "refinePoses": True}
        op = atlas_ops.run(name, "images2PosedRGBD", body, "images2PosedRGBD",
                           f"cameras + dense depth for training frames {names[0]}..{names[-1]}", len(names),
                           submit_only=submit_only)
        res[name] = names
        if op:
            fr = op["response"]["frames"]
            for n, f in zip(names, fr):
                f["_source"] = n
                atlas_ops.download(f["depth"]["depthAsset"], ".exr")
                if f["depth"].get("confidenceAsset"):
                    atlas_ops.download(f["depth"]["confidenceAsset"], ".png")
            write_json(atlas_ops.OPS / name / "posed_frames.json", fr)
            log.info("%s: %d frames, poseRefinementAccepted=%s", name, len(fr),
                     op["response"].get("poseRefinementAccepted"))
    write_json(OUT / "pose_chunks.json", res)
    return res
