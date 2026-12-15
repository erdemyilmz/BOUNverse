#!/usr/bin/env bash
# usage: train.sh DATASET EXPERIMENT STEPS [brush options]  -> trains, converts the final PLY to EXPERIMENT.spz, removes the PLY
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$HERE/../.."
DS=$1; EXP=$2; S=$3; shift 3
"$HERE/run_brush.sh" "$DS" "$EXP" --total-steps "$S" --export-every "$S" --eval-every 1000000 --max-resolution 1280 "$@"
E_DIR="$ROOT/data/local_reconstruction/experiments/$EXP"
cd "$ROOT/pipeline" && .venv/Scripts/python.exe -m local_reconstruction.convert "$E_DIR/export_$S.ply" "$E_DIR/$EXP.spz" > "$E_DIR/convert.json"
rm -f "$E_DIR/export_$S.ply"
cat "$E_DIR/convert.json"
