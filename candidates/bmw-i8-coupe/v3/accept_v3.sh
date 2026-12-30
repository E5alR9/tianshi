#!/usr/bin/env bash
# BMW i8 Coupe (2014) v3 appearance candidate: rebuild from source and run minimal checks.
# Rebuilds near/mid/far GLB + parts.json and game .bin into a temp dir, checks byte-for-byte
# SHA256 against v3/out/, then checks GLB open/PBR, ACCEPTANCE item 2 format and role 12.
# Does NOT run wheel sweeps, collision, interference or LOD performance (Dot).
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
PRIV_DIR="${PRIV_DIR:-/workspace/tianshi/private-handoff/bmw-i8-coupe}"
SRC_GLB="${PRIV_DIR}/v1-source/BMW-i8-original-v1-editable.glb"
BLENDER="${BLENDER:-/home/box/.local/bin/blender}"
PY="${PY:-/usr/bin/python3}"
VERIFY_DIR="${1:-$(mktemp -d /tmp/i8-v3-accept-XXXXXX)}"
trap 'if [[ -z "${1:-}" ]]; then rm -rf "${VERIFY_DIR}"; fi' EXIT
mkdir -p "${VERIFY_DIR}/out" "${VERIFY_DIR}/data"

echo "[accept_v3] 1/3 Rebuilding near/mid/far GLB + parts.json ..."
"${BLENDER}" -b --disable-autoexec --factory-startup -t 4 --python-exit-code 1 \
  --python "${SCRIPT_DIR}/tools/build_v3.py" -- "${SRC_GLB}" "${VERIFY_DIR}/out" > "${VERIFY_DIR}/build.log" 2>&1
grep 'parts=' "${VERIFY_DIR}/build.log"

echo "[accept_v3] 2/3 Exporting near/mid/far .bin ..."
"${PY}" "${SCRIPT_DIR}/tools/export_bin.py" "${VERIFY_DIR}/out" "${VERIFY_DIR}/data"

echo "[accept_v3] SHA256 parity vs delivered v3/out/ ..."
for f in BMW-i8-v3-near.glb BMW-i8-v3-mid.glb BMW-i8-v3-far.glb BMW-i8-v3-near.bin BMW-i8-v3-mid.bin BMW-i8-v3-far.bin; do
  if [[ "${f}" == *.glb ]]; then del_path="${PRIV_DIR}/v3/${f}"; else del_path="${SCRIPT_DIR}/out/${f}"; fi
  h_del="$(sha256sum "${del_path}" | awk '{print $1}')"
  h_new="$(sha256sum "${VERIFY_DIR}/out/${f}" | awk '{print $1}')"
  if [[ "${h_del}" != "${h_new}" ]]; then
    echo "FAIL: SHA256 mismatch for ${f}: delivered=${h_del} rebuilt=${h_new}" >&2
    exit 1
  fi
  echo "  PASS ${f}  sha256=${h_del}"
done

echo "[accept_v3] 3/3 Minimal checks on delivered files ..."
"${PY}" "${SCRIPT_DIR}/tools/check_v3.py" "${SCRIPT_DIR}" "${PRIV_DIR}/v3"
echo "[accept_v3] ALL MINIMAL CHECKS PASSED."
