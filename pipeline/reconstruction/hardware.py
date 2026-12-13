"""Inspect hardware and optional reconstruction tools before choosing expensive methods."""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
from pathlib import Path


def _run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def which(name: str, env: str | None = None) -> str | None:
    if env and os.environ.get(env):
        return os.environ[env] if os.path.exists(os.environ[env]) else None
    return shutil.which(name)


def _bundled_colmap() -> str | None:
    """COLMAP unpacked by the pipeline into pipeline/tools/colmap (official release zip)."""
    p = Path(__file__).resolve().parents[1] / "tools" / "colmap" / "COLMAP.bat"
    return str(p) if p.exists() else None


def detect() -> dict:
    gpu = _run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version",
                "--format=csv,noheader"])
    ram_gb = None
    try:
        import ctypes

        class MS(ctypes.Structure):
            _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                        ("avail", ctypes.c_ulonglong), ("a", ctypes.c_ulonglong), ("b", ctypes.c_ulonglong),
                        ("c", ctypes.c_ulonglong), ("d", ctypes.c_ulonglong), ("e", ctypes.c_ulonglong)]
        if platform.system() == "Windows":
            m = MS(); m.l = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            ram_gb = round(m.total / 2**30, 1)
    except Exception:
        pass
    tools = {
        "ffmpeg": which("ffmpeg"), "ffprobe": which("ffprobe"),
        "colmap": which("colmap", "COLMAP_BIN") or which("COLMAP.bat") or _bundled_colmap(),
        "glomap": which("glomap"),
        "ns-train": which("ns-train", "NS_TRAIN_BIN"), "ns-process-data": which("ns-process-data"),
        "ns-export": which("ns-export"),
        "openMVS_DensifyPointCloud": which("DensifyPointCloud"),
    }
    cuda = None
    try:
        import torch  # optional, not in requirements
        cuda = {"available": torch.cuda.is_available(), "torch": torch.__version__,
                "cuda": torch.version.cuda}
    except Exception:
        pass
    gpu_mem = None
    if gpu:
        try:
            gpu_mem = int(gpu.split(",")[1].strip().split()[0])
        except (IndexError, ValueError):
            pass
    rec = {
        "colmap_sparse": bool(tools["colmap"]),
        "colmap_dense": bool(tools["colmap"]) and bool(gpu),
        "gaussian_splatting": bool(tools["ns-train"]) and bool(gpu_mem and gpu_mem >= 8000),
    }
    return {"os": platform.platform(), "cpu_count": os.cpu_count(), "ram_gb": ram_gb,
            "gpu": gpu or None, "gpu_mem_mib": gpu_mem, "torch_in_pipeline_env": cuda,
            "tools": tools, "capable": rec}


def print_report(r: dict) -> None:
    import json
    print(json.dumps(r, indent=2))
    if not r["tools"]["colmap"]:
        print("\nCOLMAP not found: install a CUDA build from https://github.com/colmap/colmap/releases "
              "and put it on PATH or set COLMAP_BIN in pipeline/.env")
    if not r["tools"]["ns-train"]:
        print("Nerfstudio not found: optional, needed for Gaussian Splatting (splatfacto). "
              "Install in a separate CUDA Python env: pip install nerfstudio; set NS_TRAIN_BIN.")
