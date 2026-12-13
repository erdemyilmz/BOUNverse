"""Offline tests for the Atlas client and cost guard (no network, no credits)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enhancement.atlas import client as C  # noqa: E402
from enhancement.atlas import workflow as W  # noqa: E402

CFG = {"base_url": "https://example.invalid/api/v2", "retries": {"max_attempts": 4, "base_delay_s": 0.0},
       "polling": {"wait_secs": 1, "max_poll_interval_s": 0, "timeout_s": 5}}


class Resp:
    def __init__(self, status, body=None, headers=None):
        self.status_code, self._b, self.headers = status, body or {}, headers or {}
        self.content = b"x"
        self.text = str(body)

    def json(self):
        return self._b


class FakeSession:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []

    def request(self, method, url, json=None, headers=None, timeout=None):
        self.calls.append((method, url, dict(headers or {}), json))
        return self.responses.pop(0)


@pytest.fixture(autouse=True)
def key(monkeypatch):
    monkeypatch.setenv("WLT_API_KEY", "test-key")
    monkeypatch.setattr(C.time, "sleep", lambda s: None)


def test_submit_retries_with_same_idempotency_key():
    s = FakeSession([Resp(503, {"code": "X"}, {"Retry-After": "0"}), Resp(504), Resp(201, {"id": "op_1"})])
    cl = C.AtlasClient(CFG, session=s)
    assert cl.submit("images2PosedRGBD", {"frames": []}, "k1")["id"] == "op_1"
    keys = {c[2]["Idempotency-Key"] for c in s.calls}
    assert keys == {"k1"} and len(s.calls) == 3
    assert all(c[2]["WLT-Api-Key"] == "test-key" for c in s.calls)
    assert s.calls[0][1].endswith("/tasks:images2PosedRGBD")


def test_402_is_not_retried():
    s = FakeSession([Resp(402, {"code": "SPEND_LIMIT_EXCEEDED"})])
    with pytest.raises(C.BillingBlocked):
        C.AtlasClient(CFG, session=s).submit("posedImages2Splats", {}, "k")
    assert len(s.calls) == 1


def test_wait_handles_404_then_done_and_failure():
    s = FakeSession([Resp(404), Resp(200, {"done": False}), Resp(200, {"done": True, "response": {"a": 1}})])
    assert C.AtlasClient(CFG, session=s).wait("op_1")["response"] == {"a": 1}
    s = FakeSession([Resp(200, {"done": True, "error": {"code": 8, "details": [{"reason": "THROTTLED"}]}})])
    with pytest.raises(C.OperationFailed) as e:
        C.AtlasClient(CFG, session=s).wait("op_2")
    assert e.value.code == "THROTTLED"


def test_missing_key_refused(monkeypatch):
    monkeypatch.delenv("WLT_API_KEY")
    with pytest.raises(C.AtlasError):
        C.AtlasClient(CFG)


def test_cost_estimate_and_approval_gate(tmp_path, monkeypatch):
    cfg = W.load_cfg()
    plan = {"id": "p1", "group": "g", "footage": ["aerial"], "state": {}, "steps": [
        {"name": "pose", "task": "images2PosedRGBD", "frames": ["a.jpg"], "params": {}},
        {"name": "splats", "task": "posedImages2Splats", "refine": False, "params": {}}]}
    est = W.estimate(plan, cfg)
    assert est["known_credits"] == 500 and "images2PosedRGBD" in est["unknown_price_tasks"]
    monkeypatch.setattr(W, "PLANS", tmp_path)
    monkeypatch.setattr(W, "LEDGER", tmp_path / "ledger.json")
    W.write_json(tmp_path / "p1.json", plan)
    called = []
    monkeypatch.setattr(W, "AtlasClient", lambda *a, **k: called.append(1))
    assert W.run_plan("p1", approve=False) == 0          # dry run
    assert W.run_plan("p1", approve=True) == 2           # unknown prices block
    assert not called                                    # nothing was ever contacted


def test_interpolated_cameras_midpoint():
    cam = lambda x: {"extrinsics": {"position": [x, 0, 0], "quaternion": [0, 0, 0, 1], "coordinateSystem": "rub"},
                     "intrinsics": {"width": 1280, "height": 720, "fx": 900, "fy": 900, "cx": 640, "cy": 360}}
    out = W.interpolated_cameras([{"camera": cam(0)}, {"camera": cam(2)}, {"camera": cam(10)}], 1)
    assert out[0]["extrinsics"]["position"] == [6.0, 0.0, 0.0]


def test_opentopography_validate_detects_decimetres_and_gaps():
    import numpy as np
    from acquisition.dem import DemRaster
    from acquisition.opentopography import validate
    yy, xx = np.mgrid[0:100, 0:100]
    ref = DemRaster((20 + yy + xx).astype(np.float32), 41.1, 29.0, 0.001, 0.001)
    dm = DemRaster(((20 + yy + xx) * 10.0 - 30).astype(np.float32), 41.1, 29.0, 0.001, 0.001)
    bbox = (41.03, 29.01, 41.09, 29.09)
    v = validate(dm, ref, bbox)
    assert v["accepted"] and v["value_scale"] == 0.1 and abs(v["median_diff_m"] + 3) < 0.5
    holes = dm.data.copy()
    holes[:, :50] = -32768
    assert not validate(DemRaster(holes, 41.1, 29.0, 0.001, 0.001), ref, bbox)["accepted"]
