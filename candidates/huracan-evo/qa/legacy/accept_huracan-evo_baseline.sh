#!/usr/bin/env bash
# Huracan EVO (car 13) QA baseline acceptance, stage 1 (inventory / QA preparation, no model change).
# Rebuilds near/far from the repo source packages, compares SHA256 with the delivered meshes, then runs
# format, tyre-vs-body (static + full steer), mechanical, arch-zone and dimension checks, and writes tables.
# Usage: bash candidates/huracan-evo/qa/accept_huracan-evo.sh [out_dir]
# Optional: INGAME=1 also runs the isolated garage screenshot check (headless Chrome, swiftshader).
set -uo pipefail
QA="$(cd "$(dirname "$0")/.." && pwd)"
REPO="$(cd "$QA/../../.." && pwd)"
OUT="${1:-$QA/accept-out}"
PY=/usr/bin/python3
mkdir -p "$OUT" "$QA/data"
cd "$QA"
echo "repo: $REPO  branch: $(git -C "$REPO" rev-parse --abbrev-ref HEAD)  HEAD: $(git -C "$REPO" rev-parse --short HEAD)"

echo '== [1] rebuild near/far from source packages and compare SHA256 =='
node tools/extract_huracan.mjs "$REPO" "$OUT/rebuilt" > "$OUT/extract.log"
ok1=1
for pair in car13-near.bin far13-far.bin; do
  a=$(sha256sum "$OUT/rebuilt/$pair" | cut -d' ' -f1); b=$(sha256sum "meshes/$pair" | cut -d' ' -f1)
  if [ "$a" = "$b" ]; then echo "IDENTICAL $pair $a"; else echo "DIFFERENT $pair rebuilt=$a delivered=$b"; ok1=0; fi
done

echo '== [2] format =='
$PY tools/format_qa.py meshes/car13-near.bin meshes/far13-far.bin data/format_qa.json

echo '== inventory / dimensions =='
$PY tools/huracan_inventory.py "$REPO" data/inventory.json > "$OUT/inventory.log"

echo '== [3] tyre vs body: static profile, dynamic envelope, end/arch split =='
if [ "${REUSE:-0}" = 1 ]; then echo 'REUSE=1: reusing data/*.json from the previous full run'; else
$PY - "$QA" <<'PY'
import sys, json
from pathlib import Path
qa = Path(sys.argv[1]); sys.path.insert(0, str(qa / 'tools'))
from huracan_setup import *
(qa / 'data/profile.json').write_text(json.dumps(run_profile(list(CARS)), indent=1))
(qa / 'data/envelope.json').write_text(json.dumps(run_envelope(list(CARS)), indent=1))
PY
$PY tools/huracan_split.py data/split.json > data/split.log
fi

echo '== [4] mechanical parts =='
if [ "${REUSE:-0}" != 1 ]; then
$PY tools/huracan_mech.py data/mech.json > data/mech.log
$PY tools/huracan_mech_sweep.py data/mech_sweep.json > data/mech_sweep.log
fi

echo '== tables =='
$PY tools/huracan_tables.py > /dev/null

if [ "${INGAME:-0}" = 1 ]; then
  echo '== [6] isolated in-game garage =='
  node tools/garage_shots.cjs "$REPO" "$QA/renders/ingame" | tee "$OUT/ingame.log"
fi

echo '== summary =='
$PY - "$ok1" <<'PY'
import json, sys
from pathlib import Path
D = Path('data')
ok1 = sys.argv[1] == '1'
f = json.loads((D / 'format_qa.json').read_text())
res = {'1_rebuild_identical': ok1}
bad2 = []
for lod, r in f.items():
    r12rot = [g for g in r['role12']['byGroup'] if g in ('g1', 'g2', 'g3', 'g4')]
    print(f"[2] {lod}: role12 on rotating groups {r12rot or 'none'}; role12 on caliper groups {[g for g in r['role12']['byGroup'] if g in ('g5','g6','g7','g8')]}")
    if r['zeroNormals'] or r['degenerateTris'] or r['badIndices'] or r12rot or r['plate28'] != {'vertices': 8, 'triangles': 4} or r['groups'] != list(range(9)):
        bad2.append(lod)
    if lod == 'far' and (r['vertices'] > 65535 or r['indexType'] != 'uint16'):
        bad2.append('far-index')
    print(f"[2] {lod}: verts {r['vertices']} tris {r['triangles']} {r['indexType']} ax {r['headerAx']} groups {r['groups']} plate {r['plate28']} zeroN {r['zeroNormals']} degen {r['degenerateTris']} badIdx {r['badIndices']} role12 verts {r['role12']['vertices']}")
res['2_format'] = not bad2
env = json.loads((D / 'envelope.json').read_text())
c3 = 0; n3 = 0
for k, v in env.items():
    for g, x in v.items():
        for r in x['rows']:
            n3 += 1; c3 += r['restClearMm'] < 0
print(f'[3] tyre-vs-body poses {n3}, poses with contact {c3}')
res['3_tyre_body'] = c3 == 0
m = json.loads((D / 'mech_sweep.json').read_text())
c4 = sum(x['hitPoses'] for v in m.values() for x in v.values())
print(f'[4] rotating-vs-fixed contact poses {c4}')
res['4_mechanical'] = c4 == 0
for k, v in res.items():
    print(k, 'PASS' if v else 'FAIL')
(D / 'acceptance_summary.json').write_text(json.dumps(res, indent=1))
PY
echo ACCEPT_DONE
