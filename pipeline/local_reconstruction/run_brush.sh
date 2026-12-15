#!/usr/bin/env bash
# usage: run_brush.sh DATASET EXPERIMENT [brush options...]
# Trains Brush (local, free) on data/local_reconstruction/datasets/DATASET and writes PLYs, log, GPU trace and timing to
# data/local_reconstruction/experiments/EXPERIMENT/.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
BRUSH="$ROOT/data/local_reconstruction/tools/brush_v0.3.0/brush_app.exe"
DS="$ROOT/data/local_reconstruction/datasets/$1"; EXP="$ROOT/data/local_reconstruction/experiments/$2"; shift 2
mkdir -p "$EXP"
echo "$@" > "$EXP/args.txt"
nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu,power.draw --format=csv,noheader,nounits -lms 1000 > "$EXP/gpu_trace.csv" &
SMI=$!
t0=$(date +%s)
"$BRUSH" "$(cygpath -w "$DS")" --export-path "$(cygpath -w "$EXP")" "$@" > "$EXP/brush.log" 2>&1 || echo "brush exit $?" >> "$EXP/brush.log"
t1=$(date +%s)
kill $SMI || true
echo "{\"wall_s\": $((t1-t0))}" > "$EXP/timing.json"
tail -3 "$EXP/brush.log"; ls "$EXP"
