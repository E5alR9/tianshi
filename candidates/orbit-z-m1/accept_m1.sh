#!/usr/bin/env bash
# ORBIT Z m1 (aesthetic milestone 1): role 12 fix on NEAR v10 (614631d) and FAR v10b (d0e2a6f).
# Rebuilds near and far bins from their committed sources and checks byte-identity with the delivered files.
# Minimal checks only: open/export, format (item 2), role 12 rule, scope (item 8). No sweep/collision/LOD checks (Dot).
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(git -C "$HERE" rev-parse --show-toplevel)"
NEAR_SHA=c5ae6fb58f1acb161261def9627b4d2b015218496445ac8a666b796535a42592
FAR_SHA=7ba1edd295f5822ae511866045ed90fa25c8fd3dc1d24b21583bc70f194ef449
PY="${PY:-/home/box/apps/blender-5.3.1/5.3/python/bin/python3.13}"
BLENDER="${BLENDER:-/home/box/apps/blender-5.3.1/blender}"
PRIV_M1="${PRIV_M1:-/workspace/tianshi/private-handoff/orbit-z/m1}"
W="$(mktemp -d)"; trap 'rm -rf "$W"' EXIT
git -C "$REPO" show 614631d:candidates/orbit-z-v10/car9_v10_near.bin > "$W/near_src.bin"
git -C "$REPO" show d0e2a6f:candidates/orbit-z-v10b/far/far9_v10_far.bin > "$W/far_src.bin"
echo '== sources (from git objects) =='
sha256sum "$W/near_src.bin" "$W/far_src.bin"
[ "$(sha256sum "$W/near_src.bin" | cut -d' ' -f1)" = "$NEAR_SHA" ] && echo NEAR_SOURCE_SHA_OK || echo NEAR_SOURCE_SHA_MISMATCH
[ "$(sha256sum "$W/far_src.bin" | cut -d' ' -f1)" = "$FAR_SHA" ] && echo FAR_SOURCE_SHA_OK || echo FAR_SOURCE_SHA_MISMATCH
for lod in near far; do
  if [ $lod = near ]; then SRC="$W/near_src.bin"; OUT=car9_m1_near.bin; else SRC="$W/far_src.bin"; OUT=far9_m1_far.bin; fi
  echo "== 1. rebuild $lod =="
  "$PY" "$HERE/tools/fix_role12_near.py" "$SRC" "$W/rebuilt_$lod.bin" "$W/fix_$lod.json" >/dev/null
  if cmp -s "$W/rebuilt_$lod.bin" "$HERE/$OUT"; then echo "${lod^^}_REBUILD_IDENTICAL"; else echo "${lod^^}_REBUILD_DIFFERS"; fi
  sha256sum "$W/rebuilt_$lod.bin" "$HERE/$OUT"
  echo "== 1b. GLB export $lod =="
  node "$HERE/tools/bin2glb.mjs" "$W/rebuilt_$lod.bin" "$W/rebuilt_$lod.glb" >/dev/null
  if [ -f "$PRIV_M1/orbit-z_m1_$lod.glb" ]; then
    if cmp -s "$W/rebuilt_$lod.glb" "$PRIV_M1/orbit-z_m1_$lod.glb"; then echo "${lod^^}_GLB_IDENTICAL"; else echo "${lod^^}_GLB_DIFFERS"; fi
    sha256sum "$W/rebuilt_$lod.glb" "$PRIV_M1/orbit-z_m1_$lod.glb"
  else
    echo "${lod^^}_GLB_REBUILT_OK (private handoff dir not present: $PRIV_M1)"
    sha256sum "$W/rebuilt_$lod.glb"
  fi
  echo "== open .blend $lod =="
  cat > "$W/open.py" <<'PYEOF'
import bpy, sys
f=sys.argv[sys.argv.index('--')+1]
bpy.ops.wm.open_mainfile(filepath=f)
obs=[o for o in bpy.data.objects if o.type=='MESH']
print('BLEND_OPEN_OK mesh_objects=%d wheel_m12_objects=%d caliper_m12_objects=%d' % (len(obs), sum(1 for o in obs if o.name.startswith('wheel_') and '__m12' in o.name), sum(1 for o in obs if o.name.startswith('caliper_') and '__m12' in o.name)))
PYEOF
  if [ -f "$PRIV_M1/orbit-z_m1_$lod.blend" ]; then
    "$BLENDER" -b --python "$W/open.py" -- "$PRIV_M1/orbit-z_m1_$lod.blend" 2>/dev/null | grep BLEND_OPEN_OK
  else
    echo "BLEND_OPEN_SKIPPED (moved to private-handoff: $PRIV_M1/orbit-z_m1_$lod.blend)"
  fi
  echo "== 2. format + role 12 ($lod, vs its source) =="
  node "$HERE/tools/check_m1.mjs" "$SRC" "$HERE/$OUT" > "$W/check_$lod.json"
  node -e "const j=require('$W/check_$lod.json');const v=j.vertices,m=j.meshIntegrity;console.log(JSON.stringify({ax:j.headerAx.equal,groups:j.groups.present.join(','),plate:j.plate28,bboxDeltaPct:j.bbox.sizeDeltaPct,verts:v.stored,tris:v.triangles,index:v.indexWidth,maxIndex:v.maxIndex,zeroNormals:m.zeroNormals,degenerate:m.degenerateTris,badIndices:m.badIndices,diff:j.diffVsV10,role12:j.role12.after_vertices_by_group,role12ok:j.role12.ok,pass:j.pass}))"
  cmp -s "$W/check_$lod.json" "$HERE/check_$lod.json" && echo "check_$lod.json matches stored" || echo "check_$lod.json differs from stored"
done
echo '== role 12 audit: earlier committed far 614631d (superseded by v10b), read-only =='
git -C "$REPO" show 614631d:candidates/orbit-z-v10/far9_v10_far.bin > "$W/far_old.bin"
sha256sum "$W/far_old.bin"
node "$HERE/tools/audit_role12.mjs" "$W/far_old.bin" "far committed 614631d" | node -e "let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{const j=JSON.parse(s);for(const [g,e] of Object.entries(j.groups))console.log(g,'role12 verts',e.role12_vertices,'tris',e.role12_triangles,'|',e.classification)})"
echo '== 8. scope: files changed by commits since d0e2a6f =='
git -C "$REPO" diff --name-only d0e2a6f HEAD | sed 's/^/  /'
if git -C "$REPO" diff --name-only d0e2a6f HEAD | grep -v '^candidates/orbit-z-m1/' | grep -q .; then echo 'SCOPE_FAIL'; else echo SCOPE_OK_COMMITS; fi
echo "branch: $(git -C "$REPO" branch --show-current)"
