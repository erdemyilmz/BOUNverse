"""Shared paths, config loading, logging and small IO helpers."""
from __future__ import annotations

import hashlib
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PIPELINE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = PIPELINE_DIR.parent
DATA_DIR = PROJECT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
VIDEOS_DIR = DATA_DIR / "videos"
FRAMES_DIR = DATA_DIR / "frames"
PROCESSED_DIR = DATA_DIR / "processed"
RECON_DIR = DATA_DIR / "reconstructions"
CAMPUS_DIR = PROJECT_DIR / "frontend" / "public" / "campus"
CONTRACT_SCHEMA = PROJECT_DIR / "contracts" / "campus.schema.json"
DEFAULT_CONFIG = PIPELINE_DIR / "config" / "south_campus.json"

log = logging.getLogger("bounverse")


def setup_logging(verbose: bool = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def load_config(path: str | Path | None = None) -> dict:
    p = Path(path) if path else DEFAULT_CONFIG
    with open(p, encoding="utf-8") as f:
        cfg = json.load(f)
    cfg["_path"] = str(p)
    return cfg


def load_env() -> None:
    """Load pipeline/.env if python-dotenv is installed (optional)."""
    try:
        from dotenv import load_dotenv
        load_dotenv(PIPELINE_DIR / ".env")
    except ImportError:
        pass


def ensure_dirs() -> None:
    for d in (RAW_DIR, VIDEOS_DIR, FRAMES_DIR, PROCESSED_DIR, RECON_DIR, CAMPUS_DIR):
        d.mkdir(parents=True, exist_ok=True)


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(path: Path, obj: Any, indent: int | None = 2) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=indent)
    os.replace(tmp, path)


def read_json(path: Path) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def rel_to_project(p: Path) -> str:
    try:
        return Path(p).resolve().relative_to(PROJECT_DIR).as_posix()
    except ValueError:
        return str(p)
