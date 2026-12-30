#!/usr/bin/env python3
"""488 Pista role-12 inventory (role 12 = official fixed orange-red metallic paint).
Lists role-12 usage by group, clusters connected components into parts, and flags
role 12 on rotating groups 1-4. Also lists caliper groups 5-8 roles.
Usage: /usr/bin/python3 role12_audit.py <out.csv> <out.json>"""
import sys, json, csv, struct
import numpy as np
sys.path.insert(0, '.')
from arch_sweep import parse_bin

def comps(I):
    parent = {}
    def f(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for t in I:
        for v in t: parent.setdefault(int(v), int(v))
        for v in t[1:]:
            ra, rb = f(int(t[0])), f(int(v))
            if ra != rb: parent[ra] = rb
    groups = {}
    for t in I:
        groups.setdefault(f(int(t[0])), []).append(t)
    return list(groups.values())

rows = []; out = {}
for lod, path in (('near', 'meshes/car17-near.bin'), ('far', 'meshes/far17-far.bin')):
    M = parse_bin(path)
    I = M['idx'].reshape(-1, 3); G = M['g'][I[:, 0]]; MM = M['m'][I[:, 0]]
    info = {'byGroup': {}, 'parts': [], 'caliperGroups': {}}
    for g in range(9):
        sel = (G == g) & (MM == 12)
        if sel.any():
            P = M['p'][I[sel]]
            info['byGroup'][f'g{g}'] = dict(tris=int(sel.sum()), verts=int(len(np.unique(I[sel]))),
                bbox=[[round(float(v), 4) for v in P.reshape(-1, 3).min(0)], [round(float(v), 4) for v in P.reshape(-1, 3).max(0)]],
                rotating=g in (1, 2, 3, 4))
    for g in range(5, 9):
        sel = G == g
        roles = {}
        for m in MM[sel]: roles[f'role{m}'] = roles.get(f'role{m}', 0) + 1
        P = M['p'][I[sel]].reshape(-1, 3)
        info['caliperGroups'][f'g{g}'] = dict(tris=int(sel.sum()), roles=roles,
            bbox=[[round(float(v), 4) for v in P.min(0)], [round(float(v), 4) for v in P.max(0)]] if len(P) else None)
    sel = MM == 12
    for comp in comps(I[sel]):
        C = np.array(comp); P = M['p'][C].reshape(-1, 3)
        gs = sorted(set(int(x) for x in M['g'][C[:, 0]]))
        lo, hi = P.min(0), P.max(0); c = (lo + hi) / 2
        # describe location
        side = '+X(左)' if c[0] > 0.05 else ('-X(右)' if c[0] < -0.05 else '中央')
        lon = '前段' if c[1] < -1.0 else ('後段' if c[1] > 1.0 else '中段')
        info['parts'].append(dict(groups=gs, tris=len(C), bboxLo=[round(float(v), 3) for v in lo], bboxHi=[round(float(v), 3) for v in hi],
                                  centre=[round(float(v), 3) for v in c], where=f'{lon} {side}'))
    info['parts'].sort(key=lambda p: -p['tris'])
    out[lod] = info
    for g, v in info['byGroup'].items():
        rows.append([lod, 'group', g, v['tris'], v['verts'], *v['bbox'][0], *v['bbox'][1], '', 'rotating-FAIL' if v['rotating'] else 'fixed'])
    for i, p in enumerate(info['parts']):
        rows.append([lod, 'part', '/'.join(f'g{x}' for x in p['groups']), p['tris'], '', *p['bboxLo'], *p['bboxHi'], p['where'], ''])
    for g, v in info['caliperGroups'].items():
        rows.append([lod, 'caliperGroup', g, v['tris'], '', *(v['bbox'][0] if v['bbox'] else [''] * 3), *(v['bbox'][1] if v['bbox'] else [''] * 3), json.dumps(v['roles']), ''])
with open(sys.argv[1], 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['lod', 'kind', 'group', 'tris', 'verts', 'xlo', 'ylo', 'zlo', 'xhi', 'yhi', 'zhi', 'note', 'flag']); w.writerows(rows)
open(sys.argv[2], 'w').write(json.dumps(out, indent=1, ensure_ascii=False))
for lod, info in out.items():
    print(lod, 'byGroup', json.dumps(info['byGroup']))
    print(lod, 'calipers', json.dumps(info['caliperGroups']))
    for p in info['parts'][:40]: print(lod, 'part', p)
    print(lod, 'nparts', len(info['parts']))
