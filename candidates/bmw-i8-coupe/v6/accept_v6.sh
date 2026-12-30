#!/usr/bin/env bash
set -euo pipefail
V6_DIR="$(cd "$(dirname "$0")" && pwd)"
PRIV_DIR="/workspace/tianshi/private-handoff/bmw-i8-coupe/v6"
TMP_OUT="/tmp/v6_repro_check"
rm -rf "$TMP_OUT"
mkdir -p "$TMP_OUT/data" "$TMP_OUT/glb"

echo "[accept_v6] 1. Rebuilding v6 near/mid/far from scratch..."
blender -b --disable-autoexec --factory-startup -t 4 --python-exit-code 1 \
  --python "$V6_DIR/tools/build_v6.py" -- "$TMP_OUT" "$TMP_OUT/glb" >/tmp/v6_repro_build.log 2>&1

echo "[accept_v6] 2. Exporting deterministic .bin files..."
/home/box/apps/blender-5.3.1/5.3/python/bin/python3.13 "$V6_DIR/tools/export_bin_v6.py" "$TMP_OUT" "$TMP_OUT/data"

echo "[accept_v6] 3. Verifying byte-for-byte SHA256 reproducibility..."
for lod in near mid far; do
  H1="$(sha256sum "$V6_DIR/BMW-i8-v6-$lod.bin" | awk '{print $1}')"
  H2="$(sha256sum "$TMP_OUT/BMW-i8-v6-$lod.bin" | awk '{print $1}')"
  echo "  $lod: delivered=$H1 rebuilt=$H2"
  if [ "$H1" != "$H2" ]; then
    echo "FAIL: SHA256 mismatch on $lod!"
    exit 1
  fi
done

echo "[accept_v6] 4. Running binary format, role 12, and scope checks..."
/home/box/apps/blender-5.3.1/5.3/python/bin/python3.13 "$V6_DIR/tools/check_v6.py" "$V6_DIR"

echo "[accept_v6] ALL MINIMAL CHECKS PASSED."
