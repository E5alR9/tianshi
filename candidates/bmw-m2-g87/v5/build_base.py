#!/usr/bin/env python3
"""v4 base = v2 arches/wheels (b1f5975) with the v3 continuous bumper treatment (26bd255).
- drop the separate painted bumper pieces that v3 replaced by the continuous skins
- add the two v3 continuous bumper skins
- role 12 -> role 3 (compat), labels L/R and FL/FR/RL/RR swapped so +X = driver's left
Usage: python3 build_base.py <v2_root> <v3_root> <out_root>
"""
import json, sys
from pathlib import Path
v2root, v3root, out = map(Path, sys.argv[1:4])
DROP = {'Frameless angular kidney perimeter', 'Front center narrow painted partition', 'Front nose bonnet lip',
        'Front painted headlamp aperture', 'Painted lower corner intake frame', 'Rear middle paint bumper',
        'Rear quarter lamp perimeter', 'True broad central lower intake surround', 'Trunk back below plate',
        'Trunk back main upper'}
BUMP = {'Front bumper continuous painted skin', 'Rear bumper continuous painted skin'}

def swap(n):
    for a, b in (('FL', 'FR'), ('RL', 'RR')):
        if n.startswith(a + ' '):
            return b + n[2:]
        if n.startswith(b + ' '):
            return a + n[2:]
    if n.startswith('L '):
        return 'R ' + n[2:]
    if n.startswith('R '):
        return 'L ' + n[2:]
    return n

for lod in ('near', 'far'):
    v2 = json.loads((v2root / lod / 'parts.json').read_text())
    v3 = json.loads((v3root / lod / 'parts.json').read_text())
    parts = [o for o in v2 if o['name'] not in DROP] + [o for o in v3 if o['name'] in BUMP]
    r12 = 0
    for o in parts:
        if o['role'] == 12:
            o['role'] = 3; r12 += 1
        o['name'] = swap(o['name'])
    (out / lod).mkdir(parents=True, exist_ok=True)
    (out / lod / 'parts.json').write_text(json.dumps(parts, separators=(',', ':')))
    print(lod, 'parts', len(parts), 'role12->3', r12)
