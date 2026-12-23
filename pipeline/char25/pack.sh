#!/bin/bash
# out/*.gltf -> published GLBs. pack.sh [fast] : fast keeps PNG-free WebP textures for quick checks in work/, default = KTX2 for release
D="$(cd "$(dirname "$0")" && pwd)"; R="$D/../.."; W="$R/experiments/nextgen/work/char25"; O="$R/frontend/public/campus/production/characters/v25"; G="$R/experiments/nextgen/tools/gltfpack/gltfpack.exe"; F="-cc -ce ext -kn -km -ke -ac -af 30 -at 16 -ar 14"
if [ "$1" = fast ]; then "$G" -i "$(cygpath -w "$W/out/student.gltf")" -o "$(cygpath -w "$W/out/fast.glb")" $F -tw -tq 9
else "$G" -i "$(cygpath -w "$W/out/student.gltf")" -o "$(cygpath -w "$O/student_male_01.glb")" $F -tc -tq color 9 -tq normal 10 -tq attrib 7 -tj 12 & "$G" -i "$(cygpath -w "$W/out/locomotion.gltf")" -o "$(cygpath -w "$O/locomotion_25.glb")" $F & wait; fi
