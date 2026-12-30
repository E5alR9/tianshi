#!/usr/bin/env bash
# BMW i8 Coupe (2014) v4 major body panel rebuild: rebuild from private source and run minimal checks.
# Rebuilds near/mid/far GLB (compared against private-handoff/v4) and game .bin (compared against v4/out/),
# verifies byte-for-byte SHA256 parity, then runs GLB open/PBR, ACCEPTANCE item 2 format, role 12,
# and verifies no .blend or .glb files exist inside the public v4/ directory.
# Does NOT run wheel sweeps, collision, interference or LOD performance (Dot).
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PRIV_DIR="${PRIV_DIR:-/workspace/tianshi/private-handoff/bmw-i8-coupe}"
SRC_GLB="${PRIV_DIR}/v1-source/BMW-i8-original-v1-editable.glb"
BLENDER="${BLENDER:-/home/box/.local/bin/blender}"
PY="${PY:-/usr/bin/python3}"
VERIFY_DIR="${1:-$(mktemp -d /tmp/i8-v4-accept-XXXXXX)}"
trap 'if [[ -z "${1:-}" ]]; then rm -rf "${VERIFY_DIR}"; fi' EXIT
mkdir -p "${VERIFY_DIR}/out" "${VERIFY_DIR}/glb" "${VERIFY_DIR}/data"

echo "[accept_v4] 1/4 Rebuilding near/mid/far GLB + parts.json ..."
"${BLENDER}" -b --disable-autoexec --factory-startup -t 4 --python-exit-code 1 \
  --python "${SCRIPT_DIR}/tools/build_v4.py" -- "${SRC_GLB}" "${VERIFY_DIR}/out" "${VERIFY_DIR}/glb" > "${VERIFY_DIR}/build.log" 2>&1
grep 'parts=' "${VERIFY_DIR}/build.log"

echo "[accept_v4] 2/4 Exporting near/mid/far .bin ..."
"${PY}" "${SCRIPT_DIR}/tools/export_bin.py" "${VERIFY_DIR}/out" "${VERIFY_DIR}/data"

echo "[accept_v4] 3/4 Byte-for-byte SHA256 parity check ..."
for f in BMW-i8-v4-near.glb BMW-i8-v4-mid.glb BMW-i8-v4-far.glb; do
  h_del="$(sha256sum "${PRIV_DIR}/v4/${f}" | awk '{print $1}')"
  h_new="$(sha256sum "${VERIFY_DIR}/glb/${f}" | awk '{print $1}')"
  if [[ "${h_del}" != "${h_new}" ]]; then
    echo "FAIL: SHA256 mismatch for ${f}: delivered=${h_del} rebuilt=${h_new}" >&2
    exit 1
  fi
  echo "  PASS ${f} (private-handoff)  sha256=${h_del}"
done
for f in BMW-i8-v4-near.bin BMW-i8-v4-mid.bin BMW-i8-v4-far.bin; do
  h_del="$(sha256sum "${SCRIPT_DIR}/out/${f}" | awk '{print $1}')"
  h_new="$(sha256sum "${VERIFY_DIR}/out/${f}" | awk '{print $1}')"
  if [[ "${h_del}" != "${h_new}" ]]; then
    echo "FAIL: SHA256 mismatch for ${f}: delivered=${h_del} rebuilt=${h_new}" >&2
    exit 1
  fi
  echo "  PASS ${f} (public v4/out)    sha256=${h_del}"
done

echo "[accept_v4] 4/4 Minimal checks + public-repo .blend/.glb guard ..."
"${PY}" "${SCRIPT_DIR}/tools/check_v4.py" "${SCRIPT_DIR}" "${PRIV_DIR}/v4"
bad_pub="$(find "${SCRIPT_DIR}" -type f \( -name '*.glb' -o -name '*.blend' \))"
if [[ -n "${bad_pub}" ]]; then
  echo "FAIL: private .glb/.blend found in public v4/: ${bad_pub}" >&2
  exit 1
fi
echo "[accept_v4] ALL MINIMAL CHECKS PASSED."
