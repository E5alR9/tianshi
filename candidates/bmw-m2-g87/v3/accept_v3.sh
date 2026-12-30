#!/usr/bin/env bash
# Regenerate BMW M2 G87 v3 near/far bins and rerun the full suspension+steer sweep.
# Usage: bash accept_v3.sh [output_dir]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
OUT="${1:-$ROOT/accept-out}"
BLENDER="${BLENDER:-/home/box/.local/bin/blender}"
mkdir -p "$OUT"
"$BLENDER" -b -t 6 --python-exit-code 1 --python "$ROOT/tools/m2_v3.py" -- "$OUT"
"$BLENDER" -b -t 6 --python-exit-code 1 --python "$ROOT/tools/qa_and_export.py" -- "$OUT"
"$BLENDER" -b -t 6 --python-exit-code 1 --python "$ROOT/full_sweep.py" -- "$OUT" "$OUT/full_sweep.json"
python3 - "$OUT" << 'PY'
import json, sys
from pathlib import Path
out = Path(sys.argv[1])
sweep = json.loads((out / 'full_sweep.json').read_text())
bad = 0
for lod in sweep:
    for s in lod['samples']:
        print(f"{lod['lod']} g{s['group']} poses={s['poses']} clip={s['clipPoses']} deepest={s['deepestPenetrationM']} minClear={s['minClearanceM']}")
        bad += s['clipPoses']
qa = json.loads((out / 'binary-qa.json').read_text())
for lod, x in qa.items():
    print(lod, 'verts', x['vertices'], 'tris', x['triangles'], 'role12', 12 in x['roles'], 'badgeo', x['zero_normals'] + x['degenerate_tris'])
    if x['vertices'] > 65535 or 12 in x['roles'] or x['zero_normals'] or x['degenerate_tris']:
        bad += 1
print('ACCEPT', 'PASS' if bad == 0 else 'FAIL', 'clips_or_flags', bad)
sys.exit(0 if bad == 0 else 1)
PY
