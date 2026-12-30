#!/usr/bin/env bash
set -euo pipefail
REPO="/workspace/tianshi/bmw-e92"
DIR="$REPO/candidates/bmw-e92-m3/m7-creases"
nice -n 19 blender -b -t 1 --factory-startup --python-exit-code 1 --python "$DIR/build_m7.py" -- --output "$REPO/local-m7"
python3 "$DIR/verify_m7.py" "$REPO/local-m7"
