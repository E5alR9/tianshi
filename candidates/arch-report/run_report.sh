#!/usr/bin/env bash
# Reproduce the arch measurement report data (measurement only, no geometry is changed).
# Usage: bash run_report.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
PY=/usr/bin/python3
BLENDER="${BLENDER:-/home/box/.local/bin/blender}"
cd "$ROOT"
# 1. faithful M2 analysis mesh = v2 (b1f5975) + v3 continuous bumpers (26bd255)
$PY tools/build_faithful.py /workspace/tianshi/bmw-m2/work /workspace/tianshi/bmw-m2/git-wt/candidates/bmw-m2-g87/v3 faithful
"$BLENDER" -b -t 6 --python-exit-code 1 --python /workspace/tianshi/bmw-m2/git-wt/candidates/bmw-m2-g87/v3/tools/qa_and_export.py -- "$ROOT/faithful" > faithful/export.log 2>&1
# 2. static arch profile and dynamic envelope (1 mm compression steps, both steer directions)
$PY tools/arch_sweep.py profile data/profile.json
$PY tools/arch_sweep.py envelope data/envelope.json
# 3. ORBIT Z: end-wall static interference vs arch-zone capacity
$PY tools/orbit_split.py data/orbit_split.json
# 4. caliper/knuckle vs body
$PY tools/caliper_body.py data/caliper_body.json
# 5. tables and drawings
$PY tools/make_tables.py
$PY tools/render_envelope.py renders
echo REPORT_DATA_DONE
