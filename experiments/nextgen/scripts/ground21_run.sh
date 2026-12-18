#!/bin/sh
# Step 21A ground regeneration against the live 20B support (dev server 127.0.0.1:5173 must be running)
set -e
cd "$(dirname "$0")"
PY=../../../pipeline/.venv/Scripts/python.exe
node support_query.mjs - ../work/v21/support/meta.json
PYTHONPATH=../../../pipeline $PY -X utf8 ground21.py pieces
node support_query.mjs ../work/v21/support/points.json ../work/v21/support/heights.json
PYTHONPATH=../../../pipeline $PY -X utf8 ground21.py build
echo GROUND21 DONE
