#!/bin/bash
# run25.sh <stage.py> [args]: headless Blender 4.5 with the isolated char25 profile (MPFB 2.0.18 installed there, user profile untouched)
D="$(cd "$(dirname "$0")" && pwd)"; W="$D/../../experiments/nextgen/work/char25"
export BLENDER_USER_RESOURCES="$(cygpath -w "$W/blender_user")"; S="$D/$1"; shift
"/c/Program Files/Blender Foundation/Blender 4.5/blender.exe" -b --python-exit-code 1 --python "$(cygpath -w "$S")" -- "$@" 2>&1 | grep -vE "^\[|^Fra:|^Saved|Time:|^$|mpfb\.|^Blender (4|quit)"
exit ${PIPESTATUS[0]}
