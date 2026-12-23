#!/bin/bash
# full character rebuild from the fetched sources: build.sh [from-stage]   stages: body hoodie details hair assemble ao tex final pack
D="$(cd "$(dirname "$0")" && pwd)"; cd "$D"; PY="$D/../.venv/Scripts/python"; go=; from="${1:-body}"; q() { grep -E "rror|line [0-9]|UNW|LOD|cards|^\["; true; }
for s in body hoodie details hair assemble ao tex final pack; do [ "$s" = "$from" ] && go=1; [ -z "$go" ] && continue; echo "== $s"
case $s in
 body) bash run25.sh body25.py | q; bash run25.sh rigdump25.py | q; "$PY" anim25.py | tail -1;;
 hoodie) H25=hoodie,11,1.45 bash run25.sh hoodie25.py 36 | q;; details) bash run25.sh details25.py | q;; hair) "$PY" -I hairtex25.py; bash run25.sh hair25.py | q;;
 assemble) bash run25.sh assemble25.py | q;; ao) bash run25.sh ao25.py | q;; tex) for a in top bottom skin small; do "$PY" -I tex25.py $a & done; wait;;
 final) bash run25.sh final25.py | q;; pack) bash pack.sh;; esac; done
