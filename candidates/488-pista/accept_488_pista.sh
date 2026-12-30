#!/usr/bin/env bash
set -euo pipefail

# Ferrari 488 Pista (car17) deterministic rebuild + ACCEPTANCE 1-8 verification script
# Rebuilds mesh/car17-near.bin and mesh/far17.bin from baseline qa/meshes/car17-near.bin
# and asserts bit-identical SHA256 + all format/role12/role28/headroom gates.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
PYTHON="/usr/bin/python3"

EXPECTED_ORIG_SHA="1efe3de2806d035e392cbe015d16170b05720cc6aa425ff4fe9247995a558bd0"
EXPECTED_NEAR_SHA="7c9c6626417ea217ecccf18405bc455e289132d93c54a6871570be7c73a2d2b1"
EXPECTED_FAR_SHA="4ed335499159e1299798f4f5dfc0091cb100f97ab2702c1aa00b47becbe852a3"

echo "=== [1/5] Verify baseline source SHA256 ==="
ORIG_SHA="$(sha256sum "${SCRIPT_DIR}/qa/meshes/car17-near.bin" | awk '{print $1}')"
if [[ "${ORIG_SHA}" != "${EXPECTED_ORIG_SHA}" ]]; then
  echo "FAIL: baseline near SHA mismatch: ${ORIG_SHA}" >&2
  exit 1
fi
echo "OK: baseline car17-near.bin SHA256 = ${ORIG_SHA}"

echo "=== [2/5] Deterministic rebuild into temp dir & bit-identical SHA256 check ==="
TMP_DIR="$(mktemp -d /tmp/accept_488_pista_XXXXXX)"
trap 'rm -rf "${TMP_DIR}"' EXIT

"${PYTHON}" "${SCRIPT_DIR}/tools/build_488_pista.py" \
  "${SCRIPT_DIR}/qa/meshes/car17-near.bin" \
  "${TMP_DIR}/car17-near.bin" \
  "${TMP_DIR}/far17.bin" \
  "${TMP_DIR}/export_settings.json"

REBUILT_NEAR_SHA="$(sha256sum "${TMP_DIR}/car17-near.bin" | awk '{print $1}')"
REBUILT_FAR_SHA="$(sha256sum "${TMP_DIR}/far17.bin" | awk '{print $1}')"
DELIVERED_NEAR_SHA="$(sha256sum "${SCRIPT_DIR}/mesh/car17-near.bin" | awk '{print $1}')"
DELIVERED_FAR_SHA="$(sha256sum "${SCRIPT_DIR}/mesh/far17.bin" | awk '{print $1}')"

if [[ "${REBUILT_NEAR_SHA}" != "${DELIVERED_NEAR_SHA}" || "${DELIVERED_NEAR_SHA}" != "${EXPECTED_NEAR_SHA}" ]]; then
  echo "FAIL: near SHA mismatch (rebuilt=${REBUILT_NEAR_SHA}, delivered=${DELIVERED_NEAR_SHA}, expected=${EXPECTED_NEAR_SHA})" >&2
  exit 1
fi
if [[ "${REBUILT_FAR_SHA}" != "${DELIVERED_FAR_SHA}" || "${DELIVERED_FAR_SHA}" != "${EXPECTED_FAR_SHA}" ]]; then
  echo "FAIL: far SHA mismatch (rebuilt=${REBUILT_FAR_SHA}, delivered=${DELIVERED_FAR_SHA}, expected=${EXPECTED_FAR_SHA})" >&2
  exit 1
fi
echo "OK: car17-near.bin bit-identical SHA256 = ${DELIVERED_NEAR_SHA}"
echo "OK: far17.bin      bit-identical SHA256 = ${DELIVERED_FAR_SHA}"

echo "=== [3/5] Format QA & GPT 5 mandatory pitfalls check ==="
"${PYTHON}" "${SCRIPT_DIR}/qa/tools/format_qa.py" \
  "${SCRIPT_DIR}/mesh/car17-near.bin" \
  "${SCRIPT_DIR}/mesh/far17.bin" "${TMP_DIR}/qa.json"

"${PYTHON}" - "${SCRIPT_DIR}/qa/meshes/car17-near.bin" "${SCRIPT_DIR}/mesh/car17-near.bin" "${SCRIPT_DIR}/mesh/far17.bin" "${TMP_DIR}/qa.json" <<'PY'
import json, sys, numpy as np
sys.path.insert(0, "/workspace/tianshi/488-pista/repo/candidates/488-pista/qa/tools")
from format_qa import parse

orig_p, near_p, far_p, qa_p = sys.argv[1:5]
qa = json.load(open(qa_p))
M0, M1, MF = parse(orig_p), parse(near_p), parse(far_p)

for label, key in [("near", "near"), ("far", "far")]:
    q = qa[key]
    assert q["zeroNormals"] == 0, f"{label} zeroNormals != 0"
    assert q["degenerateTris"] == 0, f"{label} degenerateTris != 0"
    assert q["badIndices"] == 0, f"{label} badIndices != 0"
    assert q["mixedAttributeTris"] == 0, f"{label} mixedAttributeTris != 0"
    assert q["indexType"] == "uint16", f"{label} indexType != uint16"
    assert q["headerAx"] == [1.325, 1.325, 0.345], f"{label} header changed"
    assert q["vertices"] <= 65535, f"{label} verts > 65535"
    # Role 12 must not appear in rotating groups 1..4
    for g in ("1", "2", "3", "4"):
        assert g not in (q["role12"].get("groups") or q["role12"].get("byGroup") or {}), f"{label} has role 12 on rotating group {g}"

# Pitfall #5: crash-damage headroom >= 3000 (engine.js:610 maxAdded=3000, maxVertices=65535)
headroom = 65535 - qa["near"]["vertices"]
assert headroom >= 3000, f"near crash-damage headroom {headroom} < 3000"

# Pitfall #4: role 28 plate bit-identical to original
p0 = M0["p"][M0["m"] == 28]
p1 = M1["p"][M1["m"] == 28]
pf = MF["p"][MF["m"] == 28]
assert np.array_equal(p0, p1), "near role 28 coordinates not bit-identical to original"
assert np.array_equal(p0, pf), "far role 28 coordinates not bit-identical to original"

# Wheel outer diameter == header*2 (0.6900 m) & widths (front ~245 mm, rear ~305 mm)
for label, M in [("near", M1), ("far", MF)]:
    for g, target_w in [(1, 0.245), (2, 0.245), (3, 0.305), (4, 0.305)]:
        pts = M["p"][(M["g"] == g) & (M["m"] == 10)]
        w = float(pts[:, 0].max() - pts[:, 0].min())
        cy = -1.325 if g in (1, 2) else 1.325
        r = float(np.sqrt((pts[:, 1] - cy)**2 + (pts[:, 2] - 0.345)**2).max())
        assert abs(r * 2.0 - 0.690) < 0.001, f"{label} g{g} tire D={r*2:.4f} != 0.690"
        assert abs(w - target_w) < 0.002, f"{label} g{g} tire W={w:.4f} != {target_w}"

print(f"OK: QA passed | near={qa['near']['vertices']} verts (headroom={headroom}) | far={qa['far']['vertices']} verts | plate28 bit-identical | wheels exact 0.690m / 245mm / 305mm")
PY

echo "=== [4/5] Verify no shared/protected files touched ==="
cd "${REPO_ROOT}"
BAD_FILES="$(git status --porcelain | awk '{print $2}' | grep -v '^candidates/488-pista/' || true)"
if [[ -n "${BAD_FILES}" ]]; then
  echo "FAIL: files modified outside candidates/488-pista/:" >&2
  echo "${BAD_FILES}" >&2
  exit 1
fi
echo "OK: working tree changes strictly under candidates/488-pista/"

echo "=== [5/5] ALL ACCEPTANCE CHECKS PASSED ==="
