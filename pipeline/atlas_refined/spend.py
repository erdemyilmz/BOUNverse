"""Spending log and budget guard for the refined Atlas pilot (iteration authorised 2026-12-14: ~$10-20).

Every submitted Atlas request is appended to data/atlas_refined/spending_log.json before waiting on it.
Known prices (docs.atlas.worldlabs.ai/posed-images-to-splats, read 2026-12-14): refined posedImages2Splats
5,000 credits ($5), draft 500 credits ($0.50), failed runs free, 1,000 credits per USD (Billing page).
images2PosedRGBD, atlasGenerate and splats2Mesh have no public price (the rate card is only shown in the
signed-in Atlas settings), so they are logged as unknown and counted with a conservative placeholder.
"""
from __future__ import annotations

from common import DATA_DIR, now_iso, read_json, write_json

LOG = DATA_DIR / "atlas_refined" / "spending_log.json"
HARD_CAP_USD = 20.0
KNOWN_USD = {"posedImages2Splats:refined": 5.0, "posedImages2Splats:draft": 0.5}
# placeholder used only for the budget guard until the rate card is read (deliberately pessimistic)
PLACEHOLDER_USD = {"images2PosedRGBD": 0.5, "atlasGenerate": 1.0, "splats2Mesh": 0.5}


def _load():
    if LOG.exists():
        return read_json(LOG)
    return {"iteration": "refined Atlas pilot 2026-12-14", "authorised_usd": "about 10-20; ask Erdem before exceeding 20",
            "hard_cap_usd": HARD_CAP_USD, "price_sources": __doc__, "entries": []}


def committed_usd() -> tuple[float, float]:
    """(known USD, placeholder USD for unknown-price tasks) of submitted, not-failed requests."""
    k = u = 0.0
    for e in _load()["entries"]:
        if e.get("status") == "failed_free":
            continue
        if e.get("usd_known") is not None:
            k += e["usd_known"]
        else:
            u += e.get("usd_placeholder") or 0
    return k, u


def guard(kind: str) -> None:
    k, u = committed_usd()
    add = KNOWN_USD.get(kind, PLACEHOLDER_USD.get(kind.split(":")[0], 1.0))
    if k + u + add > HARD_CAP_USD:
        raise SystemExit(f"Budget guard: {k:.2f} known + {u:.2f} placeholder + {add:.2f} > {HARD_CAP_USD} USD. "
                         "Ask Erdem before spending more.")


def record(kind: str, operation_id: str, purpose: str, n_frames: int | None = None) -> None:
    d = _load()
    d["entries"].append({"at": now_iso(), "task": kind, "operationId": operation_id, "purpose": purpose,
                         "frames": n_frames, "usd_known": KNOWN_USD.get(kind),
                         "usd_placeholder": None if kind in KNOWN_USD else PLACEHOLDER_USD.get(kind.split(":")[0], 1.0),
                         "status": "submitted"})
    write_json(LOG, d)


def mark(operation_id: str, status: str) -> None:
    d = _load()
    for e in d["entries"]:
        if e["operationId"] == operation_id:
            e["status"] = status
            e["finished_at"] = now_iso()
    write_json(LOG, d)
