"""Atlas requests of the refined pilot, cached and resumable.

Each operation is keyed by a stable name; its request, operation id and response are stored under
data/atlas_refined/ops/<name>/ so a rerun never submits the same work twice (same Idempotency-Key too).
"""
from __future__ import annotations

import json
from pathlib import Path

from common import DATA_DIR, load_env, log, read_json, write_json
from enhancement.atlas.client import AtlasClient
from enhancement.atlas.workflow import load_cfg
from atlas_refined import spend

OPS = DATA_DIR / "atlas_refined" / "ops"
_client = None


def client() -> AtlasClient:
    global _client
    if _client is None:
        load_env()
        _client = AtlasClient(load_cfg())
    return _client


def upload(path: Path) -> str:
    return client().upload_file(Path(path))


def run(name: str, task: str, body: dict, kind: str, purpose: str, n_frames: int | None = None,
        submit_only: bool = False) -> dict | None:
    d = OPS / name
    d.mkdir(parents=True, exist_ok=True)
    if (d / "operation.json").exists():
        return read_json(d / "operation.json")
    st = read_json(d / "state.json") if (d / "state.json").exists() else {}
    cl = client()
    if not st.get("operationId"):
        spend.guard(kind)
        write_json(d / "request.json", body)
        op = cl.submit(task, body, f"bounverse-pilot-{name}"[:128])
        st = {"operationId": op["id"], "task": task, "kind": kind}
        write_json(d / "state.json", st)
        spend.record(kind, op["id"], purpose, n_frames)
        log.info("submitted %s %s -> %s", task, name, op["id"])
    if submit_only:
        return None
    try:
        op = cl.wait(st["operationId"])
    except Exception as e:  # failed operations are free per the docs
        if "failed" in str(e):
            spend.mark(st["operationId"], "failed_free")
            write_json(d / "error.json", {"error": str(e)})
        raise
    write_json(d / "operation.json", op)
    spend.mark(st["operationId"], "succeeded")
    return op


def download(asset: dict, suffix: str) -> Path:
    return client().download_asset(asset["assetId"], suffix)
