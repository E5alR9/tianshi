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

def orange_faces(M):
    """Classify original fixed-orange faces. Role 12 is production paint,
    preserved on calipers and other fixed parts; only rotating wheel parts change."""
    v = M['v']; I = M['idx'].astype(int); p = M['p']
    wheels = {}
    for g in range(1, 5):
        tp = p[(v['group'] == g) & (v['role'] == 10)]
        if not len(tp):
            continue
        cy = -float(M['ax'][0]) if g <= 2 else float(M['ax'][1])
        cz = float(M['ax'][2])
        wheels[g] = dict(
            sign=np.sign(tp[:, 0].mean()), cy=cy, cz=cz,
            radius=float(np.hypot(tp[:, 1] - cy, tp[:, 2] - cz).max()),
            lo=float(tp[:, 0].min()) - .03, hi=float(tp[:, 0].max()) + .03)

    def in_caliper(q, cg):
        cp = p[v['group'] == cg]
        if not len(cp):
            return False
        return bool(np.all(q >= cp.min(axis=0) - .001) and np.all(q <= cp.max(axis=0) + .001))

    result = []
    for f in np.flatnonzero(np.any(v['role'][I] == 12, axis=1)):
        t = I[f]; q = p[t]
        if not np.all(v['role'][t] == 12):
            raise ValueError(f'Mixed material on orange face {f}')
        g = int(v['group'][t[0]])
        if not np.all(v['group'][t] == g):
            raise ValueError(f'Mixed groups on orange face {f}')
        if 5 <= g <= 8:
            category, role, target = 'fixedCaliper', 12, g
        elif 1 <= g <= 4:
            w = wheels.get(g)
            if in_caliper(q, g + 4):
                category, role, target = 'fixedCaliper', 12, g + 4
            elif w and np.all(np.sign(q[:, 0]) == w['sign']) and \
                    np.all(np.hypot(q[:, 1] - w['cy'], q[:, 2] - w['cz']) <= w['radius']) and \
                    np.all((q[:, 0] >= w['lo']) & (q[:, 0] <= w['hi'])):
                category, role, target = 'rotatingWheel', 3, g
            else:
                raise ValueError(f'Cannot classify orange face {f} in wheel group {g}')
        elif g == 0:
            # The chassis is already non-rotating. Moving chassis details to a
            # caliper group would incorrectly attach them to suspension/steering.
            category, role, target = 'otherFixedOrange', 12, 0
        else:
            raise ValueError(f'Unknown group {g} on orange face {f}')
        result.append((int(f), category, g, role, target))
    return result

def apply_orange(M, v, classification):
    """Apply face classifications, splitting only vertices with conflicting uses."""
    I = M['idx'].copy()
    uses = defaultdict(list)
    orange = {f: (role, group) for f, _, _, role, group in classification}
    for f, target in orange.items():
        for k in I[f]:
            uses[int(k)].append(target)

    primary = {}
    for k, targets in uses.items():
        primary[k] = sorted(set(targets))[0]
        v[k]['role'], v[k]['group'] = primary[k]

    added = []
    duplicates = {}
    for f, target in orange.items():
        for j in range(3):
            k = int(I[f, j])
            if target == primary[k]:
                continue
            key = (k, target)
            if key not in duplicates:
                nv = v[k].copy()
                nv['role'], nv['group'] = target
                duplicates[key] = len(v) + len(added)
                added.append(nv)
            I[f, j] = duplicates[key]
    if added:
        v = np.concatenate([v, np.array(added, dtype=v.dtype)])
    return v, I, duplicates

def summarize_orange(classification):
    summary = {}
    for category in ['rotatingWheel', 'fixedCaliper', 'otherFixedOrange']:
        summary[category] = dict(faces=0, byGroups=[])
    counts = Counter((cat, g, target, role) for _, cat, g, role, target in classification)
    for (cat, g, target, role), n in sorted(counts.items()):
        summary[cat]['faces'] += n
        summary[cat]['byGroups'].append(dict(originalGroup=g, outputGroup=target, outputRole=role, faces=n))
    return summary

def fix(M):
    v = M['v'].copy()
    original = M['v']
    I = M['idx'].astype(int)
    c, a = areas(M)
    keep = a > 5e-11
    classification = orange_faces(M)
    v, indices, duplicates = apply_orange(M, v, classification)
    if len(indices) and int(indices.max()) > np.iinfo(M['index_dtype']).max:
        M = dict(M, index_dtype='<u4')
        indices = indices.astype('<u4')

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

    for (k, _), new in duplicates.items():
        v[new]['nor'] = v[k]['nor']

    out = dict(M)
    out['v'] = v
    out['idx'] = indices[keep].copy()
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
        report[fn] = dict(before=stats(M), after=stats(parse(path)), normalFixes=methods,
                          originalRole12Faces=summarize_orange(orange_faces(M)))
    text = json.dumps(report, ensure_ascii=False, indent=2) + '\n'
    (args.out / 'counts.json').write_text(text)
    print(text, end='')

if __name__ == '__main__':
    main()
