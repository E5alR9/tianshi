# CORSA DUE v4 Heavy Aesthetic Refinement Progress

- Base commit: 5879d58 (v3), merged origin/main at 1a3bc2e (no force-push)
- Branch: candidate/corsa-due-grok
- Output: candidates/corsa-due/mesh/v4/{car23.bin,far23.bin,manifest.json}
- Script: candidates/corsa-due/tools/aesthetic_v4.py (deterministic from v3)

## Chunk Plan (Blind-Build Single Pass)
1. **Wheels & Rims (near + far)**:
   - Near (groups 1–4): Upgrade brake rotor disc from role 3 to role 11 (brushed steel); add sculpted center-lock hub nut + 5 lock pins (role 6 chrome / role 27 titanium / role 4 carbon collar) on all 4 wheels; keep role 12 calipers in groups 5–8 untouched.
   - Far (groups 1–4): Replace jagged decimated non-tyre rim geometry with clean parametric 28-segment outer lip (role 6) + 10-spoke twin-blade sculpted face (role 7) + dark recessed inner barrel (role 25) + brushed steel brake rotor (role 11) + center-lock cap (role 6/27); keep role 10 tyre and groups 5–8 role 12 calipers untouched.
2. **Interior (near + far, group 0)**:
   - Refine PBR material roles on cockpit seats/dash/steering wheel (role 19 matte leather bolsters/dash pad, role 16 matte charcoal Alcantara seat centers & wheel grip, keeping role 4 carbon & role 12 red seatbelts untouched).
   - Add procedural open-top cockpit details: digital instrument binnacle + soft-white emissive gauge arc (role 26) + titanium bezel (role 27), steering wheel 12-o'clock accent (role 20) + titanium paddle shifters (role 27) + chrome horn ring (role 6), center console gated shift plate & chrome toggle switches & drive-mode dial, dual circular dash AC vents, and brushed titanium door sill scuff plates (role 27).
3. **Lights (near + far, group 0)**:
   - Front headlights: Add amber side-marker/turn-signal LED accent strips (role 13) tucked cleanly at outer headlight housing corners + crisp chrome projector bezel rings (role 6) sampled to existing projector pods.
   - Rear taillights: Add 3D recessed piano-black outer turbine rings (role 14) + thin chrome inner rings (role 6) around all 4 round tail lights, amber turn-signal center dots (role 13) in outer pair, crisp white reverse-light cores (role 26) in inner pair, and subtle rear plate LED bar (role 26) above untouched role 28 plate.
4. **Exterior Details, Panel Splits & Surface Normals (near + far, group 0)**:
   - Double-walled brushed titanium exhaust tips (role 27 outer sleeve + role 6 chrome inner bevel + role 5 deep matte bore).
   - Surface-sampled flush titanium fuel filler cap (role 27/14/6) on driver-side rear fender deck.
   - Mirror glass reflection faces (role 6) on rearward side of both side mirrors.
   - Far door side black-liner poke-through fix (recess dark role 4/5 backing triangles that protrude outside role 1 door paint).
   - Crease-aware area-weighted smooth normals on role 1 paint (near 36°, far 42°), preserving sharp aero creases, real wheel-arch line (never raising arch opening), windscreen glass, and role 28 license plates.
