#!/usr/bin/env bash
# Zero-API-cost photographic reconstruction of the pilot zone, end to end (~75 min on an RTX 4080 Laptop at the
# default settings; ~10 min with the small validation settings below).
# usage: reconstruct.sh NAME
#   env FRAMES=train|train+dense (default train+dense)   STATIC_STEPS (15000)   FINAL_STEPS (30000)
#       EXTRA_REG=<registration name>  add frames from other videos registered with register_extra (multi-view)
#       EVAL=heldout,extraval,route,designed,sweep,geom (default: all)
# Steps: 0 disk estimate -> 1 masked dataset -> 2 people/vehicle masks (CPU, resumable, shared cache)
#        -> 3 static model with sky+people ignored -> 4 clean plates (own folder per NAME)
#        -> 5 transparent-sky dataset with plates [-> 5b multi-video dataset] -> 6 final model
#        -> 7 floater removal -> 8 evaluation. Package with: python -m local_reconstruction.package
# Regenerable intermediates (the _raw/_tm datasets and the static model's PLY) are removed as soon as they are used.
set -euo pipefail
N=${1:?name}
FRAMES=${FRAMES:-train+dense}; STATIC_STEPS=${STATIC_STEPS:-15000}; FINAL_STEPS=${FINAL_STEPS:-30000}
EVAL=${EVAL:-heldout,extraval,route,designed,sweep,geom}
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$HERE/../.."; LR="$ROOT/data/local_reconstruction"
PY="$ROOT/pipeline/.venv/Scripts/python.exe"; MPY="$LR/tools/venv_masks/Scripts/python.exe"
export PYTHONIOENCODING=utf8
cd "$ROOT/pipeline"
T0=$(date +%s)
# 0 disk estimate: ~1.7 MB per 1280x720 PNG per dataset copy (3 copies at peak), ~0.25 KB per splat in the
#   transient PLY (3 M splats at 30k steps -> ~0.7 GB), ~45 B per splat in the SPZ, plates ~0.9 MB per frame
NF=$([ "$FRAMES" = "train" ] && echo 144 || echo 269)
"$PY" - "$NF" "$LR" <<'PYEOF'
import shutil, sys
nf, lr = int(sys.argv[1]), sys.argv[2]
need = nf * (3 * 1.7 + 0.9) / 1024 + 0.75 + 0.15 * 3
free = shutil.disk_usage(lr).free / 2**30
print(f"disk estimate: peak {need:.1f} GB needed, {free:.1f} GB free")
if free < need + 1.0:
    sys.exit("not enough free disk (keep >= 1 GB headroom); free space first")
PYEOF
"$PY" -m local_reconstruction.dataset "${N}_raw" --frames "$FRAMES"
"$MPY" "$HERE/person_masks.py" "$LR/datasets/${N}_raw/images" "$LR/masks_transient"
"$PY" -m local_reconstruction.dataset "${N}_tm" --frames "$FRAMES" --ignore-dir "$LR/masks_transient"
"$HERE/train.sh" "${N}_tm" "${N}_static" "$STATIC_STEPS"
rm -rf "$LR/datasets/${N}_tm"
"$PY" -m local_reconstruction.plates "$LR/experiments/${N}_static/${N}_static.spz" "${N}_raw" "$LR/plates_${N}"
rm -rf "$LR/datasets/${N}_raw"
"$PY" -m local_reconstruction.dataset "${N}_alpha_cp" --frames "$FRAMES" --alpha-sky --ignore-dir "$LR/masks_transient" --plate-dir "$LR/plates_${N}"
DS="${N}_alpha_cp"; FREG=""
if [ -n "${EXTRA_REG:-}" ]; then
  "$PY" -m local_reconstruction.extra_dataset "${N}_mv" "${N}_alpha_cp" "$EXTRA_REG" --normalise "$LR/experiments/${N}_static/${N}_static.spz"
  DS="${N}_mv"; FREG="--reg=$EXTRA_REG"
fi
"$HERE/train.sh" "$DS" "${N}_final" "$FINAL_STEPS"
"$PY" -m local_reconstruction.floaters "$LR/experiments/${N}_final/${N}_final.spz" "$LR/experiments/${N}_final/${N}_final_clean.spz" $FREG > "$LR/experiments/${N}_final/floaters.json"
"$PY" -m local_reconstruction.evaluate "${N}=$LR/experiments/${N}_final/${N}_final_clean.spz" --only="$EVAL"
echo "{\"name\": \"$N\", \"frames\": \"$FRAMES\", \"static_steps\": $STATIC_STEPS, \"final_steps\": $FINAL_STEPS, \"extra_reg\": \"${EXTRA_REG:-}\", \"wall_s\": $(( $(date +%s) - T0 ))}" > "$LR/experiments/${N}_final/reconstruct.json"
cat "$LR/experiments/${N}_final/reconstruct.json"
