# CORSA DUE v4 Heavy Aesthetic Refinement Progress

- Status: COMPLETED
- Base: v3 (`5879d58`) merged with latest `origin/main` (`42b503c`) at `1a3bc2e` (no force-push).
- Script: `candidates/corsa-due/tools/aesthetic_v4.py` (deterministic, verified bit-identical SHA256 on rerun).
- Outputs: `candidates/corsa-due/mesh/v4/{car23.bin,far23.bin,manifest.json}`
  - near: 56,840 -> 61,234 verts (<= 65,535 OK), 78,688 -> 82,672 tris, SHA256 `2db20720fcb89ebf77d0f204ddf0d8ae11a65d477e4b29518e594eb07772c432`
  - far: 12,100 -> 17,472 verts (<= 65,535 OK), 21,508 -> 24,700 tris, SHA256 `4ebcee0a95fe56af10a9f2934703365ed32a08dab6d6d8ccd9f586d07203fb89`
- Checks: All 4 milestone checks PASSED (`data/v4_checks.json`, `data/v4_garage.json`), 28 same-camera v3 vs v4 renders (near + far) captured and visually verified.
- Note on shader constraint caught during render check: `coach.frag` interpolates `vMat` across triangle vertices; fixed via `reassign_tris_role_clean` with strict assertion (`mixed_role_tris`: near 0->0, far 1->1).
