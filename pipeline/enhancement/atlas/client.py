"""Minimal, dependency-light client for the World Labs Atlas Developer API (v2).

Implements what the docs (docs.atlas.worldlabs.ai, read 2026-12-13) require:
* auth header `WLT-Api-Key` from env WLT_API_KEY; base URL from WLT_API_BASE_URL or config
* asset upload: POST /assets -> :createUploadUrl -> PUT bytes -> :completeUpload,
  cached locally by file SHA-256 so a frame is uploaded once per project
* task submission POST /tasks:<task> with a stable Idempotency-Key; transport errors,
  429 (Retry-After), 500/503/504 are retried with the SAME key; 402 stops immediately
* operation polling: POST /operations/{id}:wait, then GET with capped exponential
  backoff + jitter; `done` is the only terminal signal; failed operations raise with
  their ErrorInfo reason (THROTTLED, EXECUTION_FAILED, CONTENT_POLICY, ...)
* downloads via :createReadUrl into a local content cache keyed by assetId
"""
from __future__ import annotations

import hashlib
import mimetypes
import os
import random
import time
from pathlib import Path

import requests

from common import PROCESSED_DIR, log, read_json, write_json

ATLAS_DIR = PROCESSED_DIR / "atlas"
ASSET_CACHE = ATLAS_DIR / "uploaded_assets.json"
DOWNLOAD_DIR = ATLAS_DIR / "downloads"


class AtlasError(RuntimeError):
    def __init__(self, msg, status=None, code=None, body=None):
        super().__init__(msg)
        self.status, self.code, self.body = status, code, body


class BillingBlocked(AtlasError):
    """402: out of credits / spend limit. Never retried automatically."""


class OperationFailed(AtlasError):
    pass


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class AtlasClient:
    def __init__(self, cfg: dict, require_key: bool = True, session: requests.Session | None = None):
        self.cfg = cfg
        self.base = (os.environ.get("WLT_API_BASE_URL") or cfg["base_url"]).rstrip("/")
        self.key = os.environ.get("WLT_API_KEY")
        if require_key and not self.key:
            raise AtlasError("WLT_API_KEY is not set (put it in pipeline/.env; never in code or chat)")
        self.s = session or requests.Session()
        self.retries = cfg.get("retries", {"max_attempts": 6, "base_delay_s": 2.0})

    # ------------------------------------------------------------------ http
    def _headers(self, extra=None):
        h = {"WLT-Api-Key": self.key} if self.key else {}
        if extra:
            h.update(extra)
        return h

    def _request(self, method, path, *, json_body=None, idem=None, timeout=90, auth=True):
        url = f"{self.base}{path}"
        hdr = self._headers({"Content-Type": "application/json"} if json_body is not None else None) \
            if auth else {}
        if idem:
            hdr["Idempotency-Key"] = idem
        attempts = self.retries["max_attempts"]
        for i in range(attempts):
            try:
                r = self.s.request(method, url, json=json_body, headers=hdr, timeout=timeout)
            except requests.RequestException as e:
                if i == attempts - 1:
                    raise AtlasError(f"{method} {path}: {e}") from e
                self._sleep(i, None)
                continue
            if r.status_code < 300:
                return r.json() if r.content else {}
            body = self._safe_json(r)
            code = body.get("code") if isinstance(body, dict) else None
            if r.status_code == 402:
                raise BillingBlocked(f"402 {code}: add credits or raise the spend limit in Atlas settings, "
                                     f"then rerun the same plan (same idempotency keys)", 402, code, body)
            if r.status_code in (429, 500, 503, 504) and i < attempts - 1:
                log.warning("Atlas %s %s -> %d %s; retrying", method, path, r.status_code, code or "")
                self._sleep(i, r.headers.get("Retry-After"))
                continue
            raise AtlasError(f"{method} {path} -> HTTP {r.status_code} {code or ''}: {str(body)[:500]}",
                             r.status_code, code, body)
        raise AtlasError(f"{method} {path}: retries exhausted")

    @staticmethod
    def _safe_json(r):
        try:
            return r.json()
        except ValueError:
            return {"detail": r.text[:500]}

    def _sleep(self, attempt, retry_after):
        if retry_after:
            try:
                time.sleep(float(retry_after) + random.uniform(0, 1))
                return
            except ValueError:
                pass
        base = self.retries["base_delay_s"]
        time.sleep(min(60.0, base * 2 ** attempt) * random.uniform(0.7, 1.3))

    # ---------------------------------------------------------------- health
    def health(self) -> dict:
        return self._request("GET", "/health", auth=False)

    # ---------------------------------------------------------------- assets
    def upload_file(self, path: Path) -> str:
        """Upload a local file once; returns its assetId (cached by SHA-256)."""
        path = Path(path)
        digest = _sha256(path)
        cache = read_json(ASSET_CACHE) if ASSET_CACHE.exists() else {}
        hit = cache.get(digest)
        if hit:
            try:
                rec = self._request("GET", f"/assets/{hit['assetId']}")
                if rec.get("state", "READY") == "READY":
                    return hit["assetId"]
            except AtlasError as e:
                if e.status != 404:
                    raise
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        rec = self._request("POST", "/assets", json_body={"asset": {"displayName": path.name}},
                            idem=f"asset-{digest[:40]}")
        aid = rec["id"]
        up = self._request("POST", f"/assets/{aid}:createUploadUrl",
                           json_body={"contentType": ctype, "contentLength": path.stat().st_size})
        with open(path, "rb") as f:
            r = requests.request(up.get("method", "PUT"), up["uploadUrl"], data=f,
                                 headers=up.get("headers", {}), timeout=600)
        if r.status_code >= 300:
            raise AtlasError(f"upload of {path.name} failed: HTTP {r.status_code}")
        self._request("POST", f"/assets/{aid}:completeUpload", json_body={})
        cache[digest] = {"assetId": aid, "file": path.name, "bytes": path.stat().st_size}
        ATLAS_DIR.mkdir(parents=True, exist_ok=True)
        write_json(ASSET_CACHE, cache)
        return aid

    def download_asset(self, asset_id: str, suffix: str = "") -> Path:
        DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
        existing = list(DOWNLOAD_DIR.glob(f"{asset_id}.*")) + list(DOWNLOAD_DIR.glob(asset_id))
        if existing:
            return existing[0]
        ru = self._request("POST", f"/assets/{asset_id}:createReadUrl")
        r = requests.get(ru["readUrl"], timeout=600)
        r.raise_for_status()
        if not suffix:
            ct = r.headers.get("Content-Type", "").split(";")[0]
            suffix = {"image/png": ".png", "image/jpeg": ".jpg", "image/x-exr": ".exr",
                      "model/gltf-binary": ".glb"}.get(ct, mimetypes.guess_extension(ct) or ".bin")
        out = DOWNLOAD_DIR / f"{asset_id}{suffix}"
        out.write_bytes(r.content)
        return out

    # ------------------------------------------------------------ operations
    def submit(self, task: str, body: dict, idem: str) -> dict:
        return self._request("POST", f"/tasks:{task}", json_body=body, idem=idem)

    def get_operation(self, op_id: str) -> dict:
        return self._request("GET", f"/operations/{op_id}")

    def wait(self, op_id: str) -> dict:
        pc = self.cfg.get("polling", {})
        deadline = time.time() + pc.get("timeout_s", 3600)
        interval = 5.0
        while True:
            try:
                op = self._request("POST", f"/operations/{op_id}:wait",
                                   json_body={"timeoutSecs": pc.get("wait_secs", 30)}, timeout=90)
            except AtlasError as e:
                if e.status != 404:  # a brief 404 right after submission is documented
                    raise
                op = {"done": False}
            if op.get("done"):
                if op.get("error"):
                    err = op["error"]
                    reason = next((d.get("reason") for d in err.get("details", []) if "reason" in d), None)
                    raise OperationFailed(f"operation {op_id} failed: {reason or err.get('code')} "
                                          f"{err.get('message', '')}", code=reason, body=err)
                return op
            if time.time() > deadline:
                raise AtlasError(f"operation {op_id} still running after timeout; rerun `atlas resume`")
            time.sleep(interval * random.uniform(0.8, 1.2))
            interval = min(interval * 2, pc.get("max_poll_interval_s", 60))

    def cancel(self, op_id: str) -> dict:
        return self._request("POST", f"/operations/{op_id}:cancel", json_body={})
