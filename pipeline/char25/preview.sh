#!/bin/bash
# stand-in GLB: retarget -> Blender export -> gltfpack
D="$(cd "$(dirname "$0")" && pwd)"; R="$D/../.."; W="$R/experiments/nextgen/work/char25"; O="$R/frontend/public/campus/production/characters/v25/preview"; mkdir -p "$O"
bash "$D/run25.sh" preview25.py | grep -iE "error|Finished"
"$R/experiments/nextgen/tools/gltfpack/gltfpack.exe" -i "$(cygpath -w "$W/preview.glb")" -o "$(cygpath -w "$O/student_male_01_preview.glb")" -cc -ce ext -kn -km -ke -ac -af 30 -at 16 -ar 14
