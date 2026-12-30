#!/usr/bin/env bash
# Rebuild BMW M2 G87 v5 from v2/v3 sources and rerun acceptance.
# Usage: bash accept_v5.sh [output_dir]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
OUT="${1:-$ROOT/accept-out}"
BLENDER="${BLENDER:-/home/box/.local/bin/blender}"
V2="${V2_ROOT:-$ROOT/sources/v2}"
V3="${V3_ROOT:-$ROOT/sources/v3}"
mkdir -p "$OUT"
python3 "$ROOT/build_base.py" "$V2" "$V3" "$OUT"
python3 "$ROOT/fix_mech.py" "$OUT"
python3 "$ROOT/fix_mounts.py" "$OUT"
python3 "$ROOT/mirror_driver.py" "$OUT"
"$BLENDER" -b -t 6 --python-exit-code 1 --python "$ROOT/qa_and_export.py" -- "$OUT"
"$BLENDER" -b -t 6 --python-exit-code 1 --python "$ROOT/tyre_sweep.py" -- "$OUT" "$OUT/tyre_sweep.json"
"$BLENDER" -b -t 6 --python-exit-code 1 --python "$ROOT/mech_sweep.py" -- "$OUT" "$OUT/mech_sweep.json" 5 10 0.13
"$BLENDER" -b -t 6 --python-exit-code 1 --python "$ROOT/sample_surface.py" -- "$OUT" "$OUT/samples.npy"
"$BLENDER" -b -t 6 --python-exit-code 1 --python "$ROOT/build_collision_v5.py" -- "$OUT/samples.npy" "$OUT"
python3 - "$OUT" << 'PY'
import json, sys
from pathlib import Path
out = Path(sys.argv[1])
bad = 0
tyre = json.loads((out / 'tyre_sweep.json').read_text())
for lod in tyre:
    for s in lod['samples']:
        print(f"tyre {lod['lod']} g{s['group']} poses={s['poses']} clip={s['clipPoses']} minClear={s['minClearanceM']}")
        bad += s['clipPoses']
mech = json.loads((out / 'mech_sweep.json').read_text())
for lod, corners in mech.items():
    for name, rec in corners.items():
        print(f"mech {lod} {name} poses={rec['poses']} hitPairs={len(rec['hits'])}")
        bad += len(rec['hits'])
qa = json.loads((out / 'binary-qa.json').read_text())
for lod, x in qa.items():
    print(lod, 'verts', x['vertices'], 'tris', x['triangles'], 'role12', 12 in x['roles'], 'badgeo', x['zero_normals'] + x['degenerate_tris'])
    if x['vertices'] > 65535 or 12 in x['roles'] or x['zero_normals'] or x['degenerate_tris']:
        bad += 1
col = json.loads((out / 'M2-collision.json').read_text())
print('collision pieces', col['npieces'], 'verts', col['total_verts'], 'tris', col['total_tris'])
for p in col['pieces']:
    bad += p['envelope_hits']
print('ACCEPT', 'PASS' if bad == 0 else 'FAIL', bad)
sys.exit(0 if bad == 0 else 1)
PY
