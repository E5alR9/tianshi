#!/usr/bin/env python3
"""Reproduce the light PULSE LM mesh fixes without changing the baseline."""
import argparse, json, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
from meshcodec import parse, write

def areas(M):
    T = M['p'][M['idx'].astype(int)]
    c = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    return c, np.linalg.norm(c, axis=1) / 2

def bad_normals(v):
    return (np.linalg.norm(v['nor'].astype(float), axis=1) / 127 < .5) & (v['role'] != 28)

def stats(M):
    v = M['v']; I = M['idx']
    _, a = areas(M)
    return dict(
        vertices=len(v), triangles=len(I),
        roleFaces={str(k): n for k, n in sorted(Counter(v['role'][I[:, 0]].tolist()).items())},
        roleVertices={str(k): n for k, n in sorted(Counter(v['role'].tolist()).items())},
        degenerateFaces=int((a <= 5e-11).sum()),
        zeroOrShortNormals=int(bad_normals(v).sum()),
        exactZeroNormals=int(((~v['nor'].any(axis=1)) & (v['role'] != 28)).sum()))

def norm(x):
    return float(np.linalg.norm(x))

def fix(M):
    v = M['v'].copy()
    original = M['v']
    I = M['idx'].astype(int)
    c, a = areas(M)
    keep = a > 5e-11
    hub = v['role'] == 12
    if np.any(hub & ~np.isin(v['group'], [1, 2, 3, 4])):
        raise ValueError('role 12 found outside wheels')
    v['role'][hub] = 3

    adj = defaultdict(list)
    neighbors = defaultdict(set)
    for f in np.flatnonzero(keep):
        for k in I[f]:
            adj[int(k)].append(int(f))
            neighbors[int(k)].update(int(q) for q in I[f] if q != k)

    methods = Counter()
    for k in np.flatnonzero(bad_normals(original)):
        k = int(k)
        old = original['nor'][k].astype(float)
        fs = adj[k]
        s = c[fs].sum(axis=0) if fs else np.zeros(3)
        total = sum(norm(c[f]) for f in fs)
        # Mirrored/double-sided faces can nearly cancel. Preserve a nonzero
        # original direction in that case, or use neighboring stored normals.
        # Use adjacent faces when their summed normal is reliable. Preserve
        # an existing direction if recomputation would substantially change it.
        if norm(s) > 1e-10 and (
            (norm(old) > 0 and np.dot(s, old) / (norm(s) * norm(old)) >= .95)
            or (norm(old) == 0 and norm(s) >= .2 * total)):
            n = s
            method = 'adjacentFaces'
        elif norm(old) > 0:
            n = old
            method = 'normalizedOriginal'
        else:
            n = sum((original['nor'][q].astype(float) for q in sorted(neighbors[k])
                     if original['role'][q] != 28), np.zeros(3))
            method = 'neighborNormals'
            if norm(n) < 1e-9:
                if norm(s) < 1e-12:
                    raise ValueError(f'Cannot determine normal for vertex {k}')
                n = s
                method = 'adjacentFacesResidual'
        v['nor'][k] = np.clip(np.rint(n / norm(n) * 127), -127, 127).astype(np.int8)
        methods[method] += 1

    out = dict(M)
    out['v'] = v
    out['idx'] = M['idx'][keep].copy()
    return out, dict(methods)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path, default=BASE / 'fixed')
    args = ap.parse_args()
    if args.out.resolve() == (BASE / 'baseline').resolve():
        ap.error('output must not overwrite the baseline')
    args.out.mkdir(parents=True, exist_ok=True)
    report = {}
    for fn in ['car8.bin', 'far8.bin']:
        M = parse(BASE / 'baseline' / fn)
        out, methods = fix(M)
        path = args.out / fn
        write(path, out)
        report[fn] = dict(before=stats(M), after=stats(parse(path)), normalFixes=methods)
    print(json.dumps(report, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
