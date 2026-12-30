#!/usr/bin/env bash
# ORBIT Z v10 near-LOD wheel-arch acceptance. Rebuilds the near mesh from v9 and checks sweep, validation, silhouette.
# Usage: bash accept_v10.sh [path/to/car9_v9_near.bin]
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
V9="${1:-/workspace/tianshi/orbit-z/v9/car9_v9_near.bin}"
export ORBIT_V9_NEAR="$V9"
PY="${PY:-/home/box/apps/blender-5.3.1/5.3/python/bin/python3.13}"
T="$HERE/tools"
W="$(mktemp -d)"
trap 'rm -rf "$W"' EXIT
cd "$W"
"$PY" "$T/floor_rebuild.py" "$V9" s1.bin
"$PY" "$T/pushverts.py" s1.bin s2.bin
"$PY" "$T/subdiv.py" s2.bin s3.bin 1
"$PY" "$T/pushverts.py" s3.bin s4.bin
"$PY" "$T/subdiv.py" s4.bin s5.bin 1
"$PY" "$T/pushverts.py" s5.bin s6.bin
"$PY" "$T/inboard_fix.py" s6.bin s7.bin
"$PY" "$T/inboard_fix2.py" s7.bin s8.bin 0.010
"$PY" "$T/nudge.py" s8.bin s9.bin
"$PY" - "$W" "$T" <<'EOF'
import sys
sys.path.insert(0, sys.argv[2])
from fixlib import *
w=sys.argv[1]
M=load(w+'/s9.bin'); P=pos(M); I=M['idx'].reshape(-1,3)
T=P[I]
area=np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1)/2
M['idx']=I[area>=1e-10].reshape(-1)
save(M,w+'/rebuilt.bin')
print('removed degenerate', int((area<1e-10).sum()))
EOF
if cmp -s rebuilt.bin "$HERE/car9_v10_near.bin"; then echo REBUILD_IDENTICAL; else echo REBUILD_DIFFERS; sha256sum rebuilt.bin "$HERE/car9_v10_near.bin"; fi
echo '== rest sweep v9 near =='
"$PY" "$T/sweepchk.py" "$V9" 38 0 1
echo '== rest sweep v10 near =='
"$PY" "$T/sweepchk.py" "$HERE/car9_v10_near.bin" 38 0 0.5
echo '== compression vs steer, v10 near =='
"$PY" "$T/envelope.py" "$HERE/car9_v10_near.bin"
echo '== far v9 unchanged =='
"$PY" "$T/sweepchk.py" "$HERE/far9_v10_far.bin" 38 0 1
echo '== validation vs v9 near =='
node "$HERE/../orbit-z-v9/tools/validate_v9.mjs" "$V9" "$HERE/car9_v10_near.bin" | tr -d ' \n'; echo
echo '== silhouette =='
"$PY" "$T/silhouette.py" "$V9" "$HERE/car9_v10_near.bin"
