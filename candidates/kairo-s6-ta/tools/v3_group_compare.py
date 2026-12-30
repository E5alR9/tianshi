#!/usr/bin/env python3
"""Per-group / per-role (g0) comparison: 0cea55e baseline vs v2 vs 41f11a6 v3 (wrong g0) vs rebuilt v3."""
import struct, json, hashlib
from pathlib import Path
import numpy as np
R = Path('/workspace/tianshi/kairo-s6-ta')
def parse(p):
    b = Path(p).read_bytes(); n, c = struct.unpack_from('<II', b, 0); w = (len(b)-20-12*n)//c
    raw = np.frombuffer(b, np.uint8, n*12, 20).reshape(n, 12)
    idx = np.frombuffer(b, '<u2' if w == 2 else '<u4', c, 20+12*n).astype(np.int64).reshape(-1, 3)
    return b, raw, idx
F = {'baseline_0cea55e': R/'audit/baseline_0cea55e/near.bin',
     'v2_clean': R/'candidates/kairo-s6-ta/v2-clean/car20.bin',
     'v3_41f11a6_wrong_g0': R/'audit/v3-clean_wrong_g0_backup/car20.bin',
     'v3_clean_rebuilt': R/'candidates/kairo-s6-ta/v3-clean/car20.bin'}
out = {'groups': {}, 'roles_g0': {}, 'files': {}}
D = {}
for k, p in F.items():
    b, raw, idx = parse(p); D[k] = (raw, idx)
    out['files'][k] = dict(path=str(p.relative_to(R)), sha256=hashlib.sha256(b).hexdigest(), bytes=len(b), vertices=len(raw), triangles=len(idx))
for g in range(9):
    out['groups'][f'g{g}'] = {}
    for k, (raw, idx) in D.items():
        vg = raw[:, 10]
        out['groups'][f'g{g}'][k] = dict(vertices=int((vg == g).sum()), triangles=int((vg[idx[:, 0]] == g).sum()))
roles = sorted(set(int(x) for raw, idx in D.values() for x in raw[:, 9][raw[:, 10] == 0]))
for r in roles:
    out['roles_g0'][f'role{r}'] = {}
    for k, (raw, idx) in D.items():
        m = raw[:, 10] == 0
        tm = (raw[:, 10][idx[:, 0]] == 0) & (raw[:, 9][idx[:, 0]] == r)
        out['roles_g0'][f'role{r}'][k] = dict(vertices=int((m & (raw[:, 9] == r)).sum()), triangles=int(tm.sum()))
raw0, idx0 = D['baseline_0cea55e']; raw3, idx3 = D['v3_clean_rebuilt']
ident = {}
for g in range(9):
    a = sorted(bytes(x) for x in raw0[raw0[:, 10] == g]); b = sorted(bytes(x) for x in raw3[raw3[:, 10] == g])
    ta = sorted(bytes(x) for x in raw0[idx0[raw0[:, 10][idx0[:, 0]] == g]].reshape(-1, 36))
    tb = sorted(bytes(x) for x in raw3[idx3[raw3[:, 10][idx3[:, 0]] == g]].reshape(-1, 36))
    ident[f'g{g}'] = (a == b and ta == tb)
ident['role28'] = sorted(bytes(x) for x in raw0[raw0[:, 9] == 28]) == sorted(bytes(x) for x in raw3[raw3[:, 9] == 28])
out['rebuilt_vs_baseline_records_identical'] = ident
out['rebuilt_near_file_byte_identical'] = F['baseline_0cea55e'].read_bytes() == F['v3_clean_rebuilt'].read_bytes()
out['rebuilt_far_file_byte_identical'] = (R/'audit/baseline_0cea55e/far.bin').read_bytes() == (R/'candidates/kairo-s6-ta/v3-clean/far20.bin').read_bytes()
(R/'candidates/kairo-s6-ta/v3-clean/v3_group_compare.json').write_text(json.dumps(out, indent=2) + '\n')
print(json.dumps(out['files']))
print(ident, out['rebuilt_near_file_byte_identical'], out['rebuilt_far_file_byte_identical'])
for g, v in out['groups'].items(): print(g, [(k, x['vertices'], x['triangles']) for k, x in v.items()])
for g, v in out['roles_g0'].items(): print(g, [(k, x['vertices'], x['triangles']) for k, x in v.items()])
