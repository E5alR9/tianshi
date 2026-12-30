#!/usr/bin/env python3
"""Build the M2 G87 'faithful shape' analysis mesh (NOT a production model).

faithful = BMW M2 G87 v2 (candidate/bmw-m2-grok b1f5975, realistic v2 wheel arches)
           + the two v3 continuous bumper skins (candidate/bmw-m2-grok 26bd255).
v2 and v3 wheel/rim/caliper parts are identical (checked by content hash), so the
v2 rims already are the v3 930M rims.

Usage: python3 build_faithful.py <v2_parts_root> <v3_parts_root> <out_root>
"""
import json, sys, hashlib
from pathlib import Path

v2root, v3root, out = map(Path, sys.argv[1:4])
BUMPERS = {'Front bumper continuous painted skin', 'Rear bumper continuous painted skin'}
manifest = {}
for lod in ['near', 'far']:
    v2 = json.loads((v2root / lod / 'parts.json').read_text())
    v3 = json.loads((v3root / lod / 'parts.json').read_text())
    h = lambda o: hashlib.sha256(json.dumps([o['vertices'], o['faces']]).encode()).hexdigest()
    a = {(o['name'], o['group']): h(o) for o in v2 if o['group']}
    b = {(o['name'], o['group']): h(o) for o in v3 if o['group']}
    wheel_same = a == b
    add = [o for o in v3 if o['name'] in BUMPERS]
    parts = v2 + add
    (out / lod).mkdir(parents=True, exist_ok=True)
    txt = json.dumps(parts, separators=(',', ':'))
    (out / lod / 'parts.json').write_text(txt)
    manifest[lod] = {'v2_parts': len(v2), 'added_from_v3': [o['name'] for o in add],
                     'wheel_parts_identical_v2_v3': wheel_same,
                     'sha256': hashlib.sha256(txt.encode()).hexdigest()}
    print(lod, manifest[lod])
(out / 'manifest.json').write_text(json.dumps(manifest, indent=1))
