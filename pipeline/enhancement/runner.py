"""`enhance` command: run one optional AI provider and register its output as estimated/AI content."""
from __future__ import annotations

from dataclasses import asdict

from common import PROCESSED_DIR, log, now_iso, read_json, rel_to_project, write_json
from enhancement.providers.base import ProviderUnavailable

PROVIDERS = {
    "http_texture": ("enhancement.providers.http_texture", "HttpTextureProvider"),
}


def available() -> dict:
    out = {}
    for name, (mod, cls) in PROVIDERS.items():
        try:
            getattr(__import__(mod, fromlist=[cls]), cls)()
            out[name] = "configured"
        except ProviderUnavailable as e:
            out[name] = f"unavailable: {e}"
    return out


def enhance(provider: str | None, images: list[str], prompt: str | None) -> int:
    if not provider:
        for k, v in available().items():
            print(f"{k:14s} {v}")
        import os
        print(f"{'atlas':14s} {'WLT_API_KEY set' if os.environ.get('WLT_API_KEY') else 'unavailable: WLT_API_KEY not set'}"
              " (use `main.py atlas plan|run|status`)")
        return 0
    mod, cls = PROVIDERS[provider]
    try:
        p = getattr(__import__(mod, fromlist=[cls]), cls)()
    except ProviderUnavailable as e:
        log.error("%s", e)
        return 2
    job = f"{provider}-{now_iso().replace(':', '').replace('+', '_')}"
    out_dir = PROCESSED_DIR / "enhancement" / job
    raise SystemExit("texture providers are called per building from code; for World Labs use "
                     "`python main.py atlas ...` (Atlas Developer API)")
    reg_path = PROCESSED_DIR / "enhancement_assets.json"
    reg = read_json(reg_path) if reg_path.exists() else {"campusAssets": [], "metadata": {}, "jobs": []}
    d = asdict(res)
    d["files"] = [rel_to_project(f) for f in res.files]
    d["job"] = job
    d["placedInCampus"] = False
    d["reviewRequired"] = True
    reg["jobs"].append(d)
    write_json(reg_path, reg)
    log.info("Enhancement job %s stored in %s (not placed in campus.json; review first)",
             job, rel_to_project(out_dir))
    return 0
