#!/usr/bin/env python3
"""role 12 audit under the corrected rule (GPT 2026-12-30 14:01):
role 12 is the official orange-red metallic paint, not an error. Only role 12 on
rotating wheel parts (groups 1-4: rim, hub, barrel, ...) counts as misuse.
Usage: python3 role12_check.py <root> <sources_v2_root>
<root> has near/parts.json and far/parts.json. Exit 1 if misuse found.
"""
import json, sys
from pathlib import Path
root, src = Path(sys.argv[1]), Path(sys.argv[2])
bad = 0
for lod in ('near', 'far'):
    p = json.loads((root / lod / 'parts.json').read_text())
    s = json.loads((src / lod / 'parts.json').read_text())
    r12 = [(o['name'], o['group']) for o in p if o['role'] == 12]
    misuse = [(n, g) for n, g in r12 if 1 <= g <= 4]
    src12 = sorted(set((o['name'], o['group'], o.get('category')) for o in s if o['role'] == 12))
    src_rot = [x for x in src12 if 1 <= x[1] <= 4]
    print(f'{lod}: role12 parts now {len(r12)}; role12 on rotating groups 1-4 now {len(misuse)}; '
          f'source v2 role12 distinct {len(src12)}, of which on groups 1-4: {len(src_rot)}')
    for n, g, c in src12:
        print(f'   source role12: g{g} {c} {n}')
    bad += len(misuse)
print('ROLE12', 'PASS' if bad == 0 else 'FAIL', '(misuse on rotating parts:', bad, ')')
sys.exit(0 if bad == 0 else 1)
