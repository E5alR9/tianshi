#!/usr/bin/env bash
# BMW M2 G87 v6 minimal acceptance (division of labour, GPT 2026-12-30 14:14):
#   1. rebuild near/far from sources and compare byte-for-byte (SHA256) with the delivered bins
#   2. format checks, including the near-vs-v5 difference list (only the steering column may be added)
#   role 12 rule (only misuse on rotating wheel parts fails)
#   7. same-camera, same-light v5/v6 far comparison renders, plus .blend/.glb export and reopen check
#   8. scope: only candidates/bmw-m2-g87/v6 on candidate/bmw-m2-grok
# Items 3, 4, 6, collision, LOD performance and near/far contour engineering checks are left to Dot
# and are NOT run here.
#
# Usage: bash accept_v6.sh [output_dir]
# Environment (optional):
#   BLENDER   blender binary (default /home/box/.local/bin/blender)
#   V5_ROOT   v5 delivery dir (default <this dir>/../v5 if it has the bins, else <this dir>/v5ref)
#   GIT_WT    git work tree for the scope check (item 8); without it item 8 is reported as not run
#   SKIP_RENDER=1  skip item 7 renders (reported as not run, exit non-zero)
set -uo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
OUT="${1:-$ROOT/accept-out}"
BLENDER="${BLENDER:-/home/box/.local/bin/blender}"
PY=/usr/bin/python3
if [ -z "${V5_ROOT:-}" ]; then
  if [ -f "$ROOT/../v5/BMW-M2-G87-far.bin" ]; then V5_ROOT="$ROOT/../v5"; else V5_ROOT="$ROOT/v5ref"; fi
fi
mkdir -p "$OUT"
FAIL=0
note() { echo "$*"; }
fail() { echo "FAIL: $*"; FAIL=1; }

# ---------- rebuild ----------
RB="$OUT/rebuild"
rm -rf "$RB"; mkdir -p "$RB"
/usr/bin/python3 "$ROOT/build_base.py" "$ROOT/sources/v2" "$ROOT/sources/v3" "$RB" > "$OUT/build.log" 2>&1 || fail "build_base"
/usr/bin/python3 "$ROOT/fix_mech.py" "$RB" >> "$OUT/build.log" 2>&1 || fail "fix_mech"
/usr/bin/python3 "$ROOT/fix_mounts.py" "$RB" >> "$OUT/build.log" 2>&1 || fail "fix_mounts"
/usr/bin/python3 "$ROOT/mirror_driver.py" "$RB" >> "$OUT/build.log" 2>&1 || fail "mirror_driver"
cmp -s "$RB/far/parts.json" "$V5_ROOT/far/parts.json" && note "v5 far parts reproduced before v6 steps" || fail "pre-v6 far differs from v5"
cmp -s "$RB/near/parts.json" "$V5_ROOT/near/parts.json" && note "v5 near parts reproduced before v6 steps" || fail "pre-v6 near differs from v5"
/usr/bin/python3 "$ROOT/add_column.py" "$RB" > "$OUT/column.log" 2>&1 || fail "add_column"
cat "$OUT/column.log"
/usr/bin/python3 "$ROOT/reduce_far.py" "$RB" > "$OUT/reduce.log" 2>&1 || fail "reduce_far"
tail -1 "$OUT/reduce.log"
"$BLENDER" -b -t 4 --python-exit-code 1 --python "$ROOT/qa_and_export.py" -- "$RB" > "$OUT/qa.log" 2>&1 || fail "qa_and_export"

# ---------- item 1 ----------
note "== item 1 rebuild"
for lod in near far; do
  a="$RB/BMW-M2-G87-$lod.bin"; d="$ROOT/BMW-M2-G87-$lod.bin"
  sa=$(sha256sum "$a" | cut -d' ' -f1); sd=$(sha256sum "$d" | cut -d' ' -f1)
  if cmp -s "$a" "$d"; then note "item1 $lod IDENTICAL sha256 $sd"; else fail "item1 $lod differs rebuilt $sa delivered $sd"; fi
done

# ---------- near difference vs v5 ----------
note "== near/far differences vs v5"
$PY "$ROOT/near_diff.py" "$V5_ROOT" "$RB" "$OUT/near_diff.json" | grep -v '^    {' || fail "near changed beyond steering column"

# ---------- item 2 ----------
note "== item 2 format"
$PY "$ROOT/format_check.py" "$RB" "$V5_ROOT" "$OUT/format_check.json" || fail "format_check"
$PY - "$OUT/format_check.json" << 'PY' || fail "item2 format"
import json, sys
d = json.load(open(sys.argv[1])); bad = 0
for lod in ('near', 'far'):
    r = d[lod]
    ok = (r['groups'] == list(range(9)) and r['registration_vertices'] == 8 and r['registration_triangles'] == 4
          and r['zero_normals'] == 0 and r['degenerate_tris'] == 0 and r['bad_indices'] == 0 and r['index_count_mod3'] == 0
          and r['sizeConsistent'] and r['vertices'] <= 65535 and r['header_axles_m'] == [1.3735, 1.3735]
          and abs(r['header_radius_m'] - 0.338525) < 1e-6 and r['bbox_same_as_v5'])
    print(lod, 'verts', r['vertices'], 'tris', r['triangles'], 'format', 'ok' if ok else 'BAD', 'bboxSame', r['bbox_same_as_v5'])
    bad += not ok
f = d['far']
if not (12000 <= f['triangles'] <= 21000): print('far triangles out of 12000..21000:', f['triangles']); bad += 1
if not d['far_wheel_groups_1_8_identical']: print('wheel groups changed'); bad += 1
if d['far_protected_parts_changed']: print('protected parts changed', d['far_protected_parts_changed']); bad += 1
sys.exit(1 if bad else 0)
PY
note "== role 12 rule (only misuse on rotating wheel parts fails)"
$PY "$ROOT/role12_check.py" "$RB" "$ROOT/sources/v2" > "$OUT/role12_check.txt" 2>&1 || fail "role 12 misuse on rotating parts"
grep ROLE12 "$OUT/role12_check.txt"

# ---------- item 7 + export ----------
note "== item 7 renders and blend/glb export"
if [ "${SKIP_RENDER:-0}" = 1 ]; then
  fail "item7 renders skipped"
else
  mkdir -p "$OUT/renders"
  "$BLENDER" -b -t 4 --python-exit-code 1 --python "$ROOT/render_m2.py" -- "$V5_ROOT/far/parts.json" "$OUT/renders" v5_far 0 front34 rear34 side close_arch > "$OUT/render_v5.log" 2>&1 || fail "render v5"
  "$BLENDER" -b -t 4 --python-exit-code 1 --python "$ROOT/render_m2.py" -- "$RB/far/parts.json" "$OUT/renders" v6_far 1 front34 rear34 side close_arch > "$OUT/render_v6.log" 2>&1 || fail "render v6 far"
  "$BLENDER" -b -t 4 --python-exit-code 1 --python "$ROOT/render_m2.py" -- "$RB/near/parts.json" "$OUT/renders" v6_near 1 interior front34 > "$OUT/render_v6_near.log" 2>&1 || fail "render v6 near"
  $PY "$ROOT/compare_renders.py" "$OUT/renders" || fail "compare renders"
  "$BLENDER" -b -t 2 --python-exit-code 1 --python "$ROOT/reopen_check.py" -- "$OUT/renders" > "$OUT/reopen.log" 2>&1 || fail "blend/glb reopen"
  grep REOPEN "$OUT/reopen.log"
fi

# ---------- item 8 ----------
note "== item 8 scope"
if [ -n "${GIT_WT:-}" ]; then
  br=$(git -C "$GIT_WT" rev-parse --abbrev-ref HEAD)
  note "branch $br"
  [ "$br" = candidate/bmw-m2-grok ] || fail "not on candidate/bmw-m2-grok"
  BASE=$(git -C "$GIT_WT" merge-base HEAD origin/candidate/bmw-m2-grok 2>/dev/null || echo 7c3ecd0)
  { git -C "$GIT_WT" diff --name-only 7c3ecd0 HEAD; git -C "$GIT_WT" diff --name-only HEAD; git -C "$GIT_WT" ls-files --others --exclude-standard; } | sed '/^$/d' | sort -u > "$OUT/scope_changed.txt"
  cat "$OUT/scope_changed.txt"
  if sed '/^$/d' "$OUT/scope_changed.txt" | grep -v '^candidates/bmw-m2-g87/v6/'; then fail "changes outside candidates/bmw-m2-g87/v6"; fi
else
  note "GIT_WT not set: scope check not run"
  fail "item8 scope not checked"
fi

note "ACCEPT_V6_MINIMAL $([ $FAIL = 0 ] && echo PASS || echo FAIL)"
exit $FAIL
