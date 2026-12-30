#!/usr/bin/env python3
"""ORBIT Z m1: role 12 fix on NEAR.
Role 12 (fixed orange-red metallic paint) on rotating wheel groups 1..4 (hub centre caps)
is changed to the rim body's most common existing material in that group.
Fixed caliper groups 5..8 keep role 12. Only material byte (offset 9) of those vertices changes.
Usage: python fix_role12_near.py <v10_near.bin> <out.bin> [report.json]
"""
import sys, json, struct, hashlib
from collections import Counter

src, dst = sys.argv[1], sys.argv[2]
rep = sys.argv[3] if len(sys.argv) > 3 else None
b = bytearray(open(src, 'rb').read())
n, c = struct.unpack_from('<II', b, 0)
wide = len(b) == 20 + n * 12 + c * 4
assert wide or len(b) == 20 + n * 12 + c * 2, 'bad size'
fmt = '<%d%s' % (c, 'I' if wide else 'H')
idx = struct.unpack_from(fmt, b, 20 + n * 12)
M = [b[20 + i * 12 + 9] for i in range(n)]
G = [b[20 + i * 12 + 10] for i in range(n)]
# triangles per (group, material); no mixed triangles expected
tri = Counter()
for t in range(0, c, 3):
    k = idx[t]
    tri[(G[k], M[k])] += 1
# tyre (10) and sidewall (5) are not rim body; role 12 itself is excluded
NOT_RIM = {5, 10, 12}
report = {'source': src, 'source_sha256': hashlib.sha256(open(src, 'rb').read()).hexdigest(), 'groups': {}}
for g in (1, 2, 3, 4):
    cand = {m: v for (gg, m), v in tri.items() if gg == g and m not in NOT_RIM}
    best = max(cand.values())
    top = sorted(m for m, v in cand.items() if v == best)
    assert len(top) == 1, ('tie', g, cand)
    target = top[0]
    assert target not in (9, 13), 'forbidden target role'
    changed = [i for i in range(n) if G[i] == g and M[i] == 12]
    for i in changed:
        b[20 + i * 12 + 9] = target
    report['groups'][g] = {'rim_body_tris_by_material': dict(sorted(cand.items())), 'target_material': target,
                           'changed_vertices': len(changed), 'changed_triangles': tri[(g, 12)]}
kept = {g: sum(1 for i in range(n) if G[i] == g and M[i] == 12) for g in (5, 6, 7, 8)}
report['caliper_role12_vertices_kept'] = kept
report['body_role12_vertices'] = sum(1 for i in range(n) if G[i] == 0 and M[i] == 12)
open(dst, 'wb').write(bytes(b))
report['output_sha256'] = hashlib.sha256(bytes(b)).hexdigest()
if rep:
    json.dump(report, open(rep, 'w'), indent=1, ensure_ascii=False)
print(json.dumps(report, ensure_ascii=False))
