#!/usr/bin/env bash
# Reproducible self-acceptance script for BMW i8 Coupe (2014) v2.
# Rebuilds near/mid/far PBR GLBs, game .bin files, and 47-piece I8CH v2 collision hull
# from source into a fresh temp directory and verifies byte-for-byte SHA256 identity
# against the delivered files in v2/out/, then runs full geometric/envelope/binary QA.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
PRIV_DIR="${PRIV_DIR:-/workspace/tianshi/private-handoff/bmw-i8-coupe}"
SRC_GLB="${PRIV_DIR}/v1-source/BMW-i8-original-v1-editable.glb"
MEAS_DIR="${REPO_ROOT}/candidates/bmw-i8-coupe/measure"
BLENDER="${BLENDER:-/home/box/.local/bin/blender}"
PY="${PY:-/usr/bin/python3}"

VERIFY_DIR="${1:-$(mktemp -d /tmp/i8-v2-accept-XXXXXX)}"
trap 'if [[ -z "${1:-}" ]]; then rm -rf "${VERIFY_DIR}"; fi' EXIT
mkdir -p "${VERIFY_DIR}/out" "${VERIFY_DIR}/data"

echo "[accept_v2] 1/4 Rebuilding near/mid/far GLB + parts.json into ${VERIFY_DIR}/out ..."
"${BLENDER}" -b --disable-autoexec --factory-startup -t 4 --python-exit-code 1 \
  --python "${SCRIPT_DIR}/tools/build_v2.py" -- \
  "${SRC_GLB}" "${VERIFY_DIR}/out" > "${VERIFY_DIR}/build.log" 2>&1
grep '\[build_v2\]' "${VERIFY_DIR}/build.log"

echo "[accept_v2] 2/4 Exporting near/mid/far .bin + binary QA ..."
"${PY}" "${SCRIPT_DIR}/tools/export_bin.py" "${VERIFY_DIR}/out" "${VERIFY_DIR}/data"

echo "[accept_v2] 3/4 Building 47-piece I8CH v2 collision hull ..."
"${BLENDER}" -b --disable-autoexec --factory-startup -t 4 --python-exit-code 1 \
  --python "${SCRIPT_DIR}/tools/build_collision.py" -- \
  "${VERIFY_DIR}/out" > "${VERIFY_DIR}/collision.log" 2>&1
grep '\[build_collision\]' "${VERIFY_DIR}/collision.log"

echo "[accept_v2] 4/4 Byte-for-byte SHA256 parity check vs delivered v2/out/ ..."
for f in BMW-i8-v2-near.bin BMW-i8-v2-mid.bin BMW-i8-v2-far.bin BMW-i8-v2-collision.bin; do
  h_del="$(sha256sum "${SCRIPT_DIR}/out/${f}" | awk '{print $1}')"
  h_new="$(sha256sum "${VERIFY_DIR}/out/${f}" | awk '{print $1}')"
  if [[ "${h_del}" != "${h_new}" ]]; then
    echo "FAIL: SHA256 mismatch for ${f}: delivered=${h_del} rebuilt=${h_new}" >&2
    exit 1
  fi
  echo "  PASS ${f}  sha256=${h_del}"
done

echo "[accept_v2] Running full geometric / interference / wheel-arch envelope QA ..."
"${PY}" "${SCRIPT_DIR}/tools/qa_v2.py" "${SCRIPT_DIR}" "${MEAS_DIR}"

echo "[accept_v2] ALL CHECKS PASSED."
