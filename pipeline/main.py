"""BOUNverse geographic-to-3D pipeline entry point.

Usage (from the pipeline/ directory, with the venv active):
  python main.py run                       # baseline: acquire -> process -> generate -> export -> validate
  python main.py run --stages generate,export,validate
  python main.py acquire --refresh         # re-download OSM (DEM tiles are immutable)
  python main.py video                     # process videos placed in data/videos/
  python main.py hardware                  # report GPU / tools for reconstruction
  python main.py reconstruct [--group ID] [--method colmap|splat] [--dense]
  python main.py align --group ID          # georeference with data/processed/control_points/<ID>.json
  python main.py enhance                   # list optional AI providers
  python main.py atlas plan [--group ID] [--frames 32] [--splat-mode draft|refined] [--generate-views N]
  python main.py atlas run --plan PLAN_ID --approve [--allow-unknown-cost]   (PAID, World Labs Atlas)
  python main.py atlas status | health
Every stage reads its inputs from disk, so any stage can be rerun alone.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import ensure_dirs, load_config, load_env, log, setup_logging  # noqa: E402

BASELINE = ["acquire", "process", "generate", "export", "validate"]


def stage(name: str, cfg: dict, args) -> object:
    t0 = time.time()
    log.info("=== stage %s ===", name)
    if name == "acquire":
        from geospatial.scene import acquire
        res = acquire(cfg, refresh=getattr(args, "refresh", False))
    elif name == "process":
        from geospatial.scene import process
        res = process(cfg)
    elif name == "generate":
        from generation.builder import generate
        res = generate(cfg)
    elif name == "export":
        from exporters.campus_export import export
        res = export(cfg)
    elif name == "validate":
        from exporters.validate import validate
        res = validate(cfg)
        if not res:
            log.error("Validation failed - see data/processed/validation_report.json")
    elif name == "video":
        from video_processing.pipeline import run_all
        res = run_all(cfg_path=getattr(args, "video_config", None))
    else:
        raise SystemExit(f"unknown stage {name}")
    log.info("=== stage %s done in %.1fs ===", name, time.time() - t0)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["run", *BASELINE, "video", "hardware", "reconstruct",
                                        "align", "measure", "integrate", "registry", "mapillary", "keys", "enhance", "atlas", "architecture"])
    ap.add_argument("action", nargs="?", help="atlas: plan | run | resume | status | health")
    ap.add_argument("--config", help="region config JSON (default config/south_campus.json)")
    ap.add_argument("--stages", help="comma separated stages for `run`")
    ap.add_argument("--refresh", action="store_true", help="ignore cached OSM responses")
    ap.add_argument("--video-config", help="video config JSON (default config/videos.json)")
    ap.add_argument("--group", help="reconstruction candidate group id")
    ap.add_argument("--method", default="colmap", choices=["colmap", "splat"])
    ap.add_argument("--dense", action="store_true", help="run COLMAP multi-view stereo + meshing")
    ap.add_argument("--provider", help="enhancement provider name")
    ap.add_argument("--image", action="append", help="input image(s) for enhancement")
    ap.add_argument("--prompt", help="text prompt for enhancement providers")
    ap.add_argument("--plan", help="atlas plan id")
    ap.add_argument("--video", help="reconstruct: build a segment group from this video id")
    ap.add_argument("--start", type=float, help="segment start (s)")
    ap.add_argument("--end", type=float, help="segment end (s)")
    ap.add_argument("--fps", type=float, default=3.0, help="segment extraction rate")
    ap.add_argument("--frames", type=int, help="atlas: frames to pose (<=64; <=32 for draft splats)")
    ap.add_argument("--splat-mode", choices=["draft", "refined"])
    ap.add_argument("--generate-views", type=int, help="atlas: extra atlasGenerate views (0 = off)")
    ap.add_argument("--no-mesh", action="store_true", help="atlas: skip splats2Mesh")
    ap.add_argument("--approve", action="store_true", help="atlas: allow paid submissions for --plan")
    ap.add_argument("--allow-unknown-cost", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    setup_logging(args.verbose)
    load_env()
    ensure_dirs()
    cfg = load_config(args.config)

    if args.command == "run":
        stages = args.stages.split(",") if args.stages else BASELINE
        for s in stages:
            res = stage(s.strip(), cfg, args)
            if s.strip() == "validate" and res is False:
                return 1
        return 0
    if args.command in BASELINE or args.command == "video":
        res = stage(args.command, cfg, args)
        return 1 if res is False else 0
    if args.command == "hardware":
        from reconstruction.hardware import detect, print_report
        print_report(detect())
        return 0
    if args.command == "reconstruct":
        from reconstruction.runner import reconstruct, segment_group
        gid = args.group
        if args.video:
            gid = segment_group(args.video, args.start, args.end, args.fps)["id"]
        return reconstruct(gid, args.method, args.dense)
    if args.command == "registry":
        from registry.build import build
        return build(args.refresh)
    if args.command == "architecture":   # python main.py architecture BSC-057 (hybrid building reconstruction)
        from architecture.build import build as build_arch
        for bsc in (args.action or "").split(","):
            build_arch(bsc.strip())
        return 0
    if args.command == "integrate":
        from reconstruction.integrate import integrate
        return integrate(args.group)
    if args.command == "keys":
        from credentials import check_all
        r = check_all()
        return 0 if all(r[k].get("ok", True) for k in ("atlas", "mapillary", "opentopography")) else 1
    if args.command == "mapillary":
        from acquisition.mapillary import fetch
        fetch(cfg, args.refresh)
        return 0
    if args.command == "measure":
        from reconstruction.measure import measure_group
        out = measure_group(args.group)
        return 0 if out.get("registration_accepted") else 1
    if args.command == "align":
        from reconstruction.align import align_group
        return align_group(args.group)
    if args.command == "atlas":
        from enhancement.atlas import workflow as W
        act = args.action or "status"
        if act == "plan":
            W.make_plan(args.group, args.frames, args.splat_mode, False if args.no_mesh else None,
                        args.generate_views, args.start, args.end)
            return 0
        if act in ("run", "resume"):
            if not args.plan:
                raise SystemExit("--plan is required")
            return W.run_plan(args.plan, args.approve, args.allow_unknown_cost)
        if act == "health":
            from enhancement.atlas.client import AtlasClient
            print(AtlasClient(W.load_cfg(), require_key=False).health())
            return 0
        return W.status()
    if args.command == "enhance":
        from enhancement.runner import enhance
        return enhance(args.provider, args.image or [], args.prompt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
