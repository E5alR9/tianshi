#!/usr/bin/env bash
set -euo pipefail
# ION RX4 (Car ID 22) deterministic rebuild & format acceptance script (ACCEPTANCE #1 & #2)
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BLENDER="${BLENDER:-/home/box/.local/bin/blender}"
SOURCE_GLB="${SOURCE_GLB:-/workspace/tianshi/ion-rx4/source/ION-RX4.glb}"

EXPECTED_SRC_SHA="9792462d7f0dc8d67b01ebec54f3f9346edbd1a3e27196a36efea8ab2f2d9fb2"
EXPECTED_NEAR_SHA="4d223023be8c323ca9f5205958ff70e71aaea145b40cff2fdca0f4aa84ffaeb1"
EXPECTED_FAR_SHA="829b600f3c52ac0ff6903adaaa961c1c04bc907adf2f5d6415e0c6086cdffa1d"
EXPECTED_FAR_PACKED_SHA="aa31d85e97d5361e6f107a9caebc8321b06f9d08c7112b592ae31dd61a16f4ed"

echo "[1/4] Verifying private source GLB SHA256..."
SRC_SHA="$(sha256sum "$SOURCE_GLB" | awk '{print $1}')"
test "$SRC_SHA" = "$EXPECTED_SRC_SHA"

echo "[2/4] Rebuilding via Blender headless..."
"$BLENDER" --background --python "$SCRIPT_DIR/build_rx4_v1.py" >/dev/null

echo "[3/4] Checking byte-for-byte SHA256 reproducibility..."
NEAR_SHA="$(sha256sum "$SCRIPT_DIR/rx4_near.bin" | awk '{print $1}')"
FAR_SHA="$(sha256sum "$SCRIPT_DIR/rx4_far.bin" | awk '{print $1}')"
PACKED_SHA="$(sha256sum "$SCRIPT_DIR/rx4_far.packed.bin" | awk '{print $1}')"
echo "  rx4_near.bin:       $NEAR_SHA"
echo "  rx4_far.bin:        $FAR_SHA"
echo "  rx4_far.packed.bin: $PACKED_SHA"
test "$NEAR_SHA" = "$EXPECTED_NEAR_SHA"
test "$FAR_SHA" = "$EXPECTED_FAR_SHA"
test "$PACKED_SHA" = "$EXPECTED_FAR_PACKED_SHA"

echo "[4/4] Verifying far unpackMesh round-trip & FNV-1a..."
node "$SCRIPT_DIR/unpack_check.cjs" "$SCRIPT_DIR/rx4_far.packed.bin" "$SCRIPT_DIR/rx4_far.bin"
echo "PASS: ION RX4 accept_rx4.sh"
