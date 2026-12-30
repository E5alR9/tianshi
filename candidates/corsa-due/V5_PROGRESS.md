# CORSA DUE v5 Progress Notes (Shut Lines, Hood Vents, A-Pillar Micro-Intersections)

- Base: v4 (`bcfc483`)
- Proportions spec search: Searched repo root, `candidates/corsa-due/REPORT.md`, `/workspace/tianshi/originals/`, and sibling car handoff/spec docs. Confirmed CORSA DUE is an original fictional car with no original design spec or concept art; proportions left untouched.
- Chunk plan (blind build):
  1. Replace stacked/occluding hood vent louver sets (`role 4` + `role 16` floating up to 54 mm above paint) with surface-conforming flush carbon extractor vents (5 louvers/side on near, 3 louvers/side on far).
  2. Add 3D shut-line grooves (~3.6 mm wide, dark recessed floor + chamfered bevel walls) on near LOD visible seams: doors, hood (bonnet), rear lid, and fuel cap. Keep near vertex headroom >= 1,500 (<= 64,035 verts).
  3. Clear A-pillar glass/body micro intersections without deforming glass (bounded `role 1` vertex clearance); report remaining pairs for Dot.
  4. End-of-chunk only: 4 milestone checks, deterministic SHA256, same-camera v4 vs v5 renders (near & far), REPORT section, commit & push.
