# CORSA DUE v5 Progress Notes (Shut Lines, Hood Vents, A-Pillar Micro-Intersections)

- Status: COMPLETED
- Base: v4 (`bcfc483`)
- Script: `candidates/corsa-due/tools/aesthetic_v5.py` (deterministic, verified bit-identical SHA256 on rerun)
- Outputs: `candidates/corsa-due/mesh/v5/{car23.bin,far23.bin,manifest.json}`
  - near: 61,234 -> 61,746 verts (uint16 headroom 3,789 >= 1,500 OK), 82,672 -> 83,316 tris, SHA256 `8217b33a5a8e7c7618a1615766e21d1c50432f19114cfde263aeca4781dd38ff`
  - far: 17,472 -> 17,552 verts (uint16 headroom 47,983), 24,700 -> 24,728 tris, SHA256 `57bc075ffe0e61afe08a08800d70cf670582c9d969ee1cf3c90d2b46438e12f9`
- A-pillar remaining pairs (zero glass deformation): near 15 -> 11, far 43 -> 2.
- All 4 milestone checks PASSED (`data/v5_checks.json`, `data/v5_garage.json`), 20 same-camera v4 vs v5 renders (near & far) captured and verified.
