#!/usr/bin/env python3
"""List every difference between v5 and v6 near. Only appended steering-column parts are allowed.
Usage: python3 near_diff.py <v5_root> <v6_root> <out.json>
"""
import json, sys
from pathlib import Path
v5, v6, outp = map(Path, sys.argv[1:4])
ALLOWED = {'Steering column', 'Steering column shroud'}
res = {}
bad = 0
for lod in ('near', 'far'):
    a = json.loads((v5 / lod / 'parts.json').read_text())
    b = json.loads((v6 / lod / 'parts.json').read_text())
    changed = []
    for i, o in enumerate(a):
        if i >= len(b):
            changed.append(dict(index=i, name=o['name'], change='removed')); continue
        q = b[i]
        if o != q:
            keys = sorted(k for k in set(o) | set(q) if o.get(k) != q.get(k))
            changed.append(dict(index=i, name=o['name'], change='modified', fields=keys,
                                faces=[len(o['faces']), len(q['faces'])]))
    added = [dict(index=i, name=b[i]['name'], group=b[i]['group'], role=b[i]['role'], faces=len(b[i]['faces']), vertices=len(b[i]['vertices'])) for i in range(len(a), len(b))]
    res[lod] = dict(v5_parts=len(a), v6_parts=len(b), existing_parts_changed=changed, appended=added)
    if lod == 'near':
        bad += len(changed) + sum(1 for x in added if x['name'] not in ALLOWED)
        if sorted(x['name'] for x in added) != sorted(ALLOWED): bad += 1
    print(lod, 'v5 parts', len(a), 'v6 parts', len(b), 'existing changed', len(changed), 'appended', [x['name'] for x in added])
    for c in changed:
        print('   ', c)
res['near_only_column_added'] = bad == 0
outp.write_text(json.dumps(res, indent=1))
print('NEAR DIFF', 'PASS' if bad == 0 else 'FAIL')
sys.exit(0 if bad == 0 else 1)
