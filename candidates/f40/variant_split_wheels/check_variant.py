#!/usr/bin/env python3
"""只檢查格式、輪心與輪拱尺寸；不執行碰撞或掃掠。"""
import sys, json, hashlib, subprocess
from pathlib import Path
import numpy as np
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
from build_variant import ROOT, SOURCE, RADII, decode, positions, NAMES

def sha(b): return hashlib.sha256(b).hexdigest()

def section_arch(v, idx, p, cy, side=1):
    """側視：在各方位角尋找外側車漆輪拱的內緣半徑。"""
    mask = (v[idx[:, 0], 10] == 0) & (v[idx[:, 0], 9] == 1)
    T = p[idx[mask]]
    T = T[(T[:, :, 0].max(1) > .80) if side > 0 else (T[:, :, 0].min(1) < -.80)]
    if side < 0:
        T = T * np.array([-1., 1., 1.])
    vals = []
    # 取輪心正上方的垂直截面，回傳外側車漆最低高度。
    y = cy
    sel = (T[:, :, 1].min(1) <= y) & (T[:, :, 1].max(1) >= y)
    for tri in T[sel]:
        pts = []
        for a, b in [(0, 1), (1, 2), (2, 0)]:
            A, B = tri[a], tri[b]
            if (A[1] - y) * (B[1] - y) <= 0 and abs(B[1] - A[1]) > 1e-12:
                pts.append(A + (y - A[1]) / (B[1] - A[1]) * (B - A))
        if len(pts) != 2:
            continue
        A, B = pts
        for t in np.linspace(0, 1, 21):
            P = A + t * (B - A)
            if P[0] >= .85 and .30 < P[2] < 1.0:
                vals.append(float(P[2]))
    return round(min(vals) * 1000, 2) if vals else None

def measure(data):
    v, idx, stride, ax = decode(data)
    p = positions(v)
    wheels = {}
    for g, label in [(2, '左前'), (1, '右前'), (4, '左後'), (3, '右後')]:
        P = p[(v[:, 10] == g) & (v[:, 9] == 10)]
        lo, hi = P.min(0), P.max(0)
        c = (lo + hi) / 2
        rad = np.hypot(P[:, 1] - c[1], P[:, 2] - c[2])
        arch = section_arch(v, idx, p, c[1], 1 if c[0] > 0 else -1)
        wheels[str(g)] = dict(
            label=label, center=np.round(c, 5).tolist(),
            tireBottomMm=round(float(lo[2]) * 1000, 2),
            tireTopMm=round(float(hi[2]) * 1000, 2),
            verticalRadiusMm=round(float(hi[2] - lo[2]) * 500, 3),
            maxRadialMm=round(float(rad.max()) * 1000, 3),
            widthMm=round(float(hi[0] - lo[0]) * 1000, 2),
            archTopMm=arch,
            archGapMm=None if arch is None else round(arch - float(hi[2]) * 1000, 2),
        )
    return wheels

def check(lod, name):
    src = (ROOT / 'media' / name).read_bytes()
    data = (HERE / 'media' / name).read_bytes()
    v, idx, stride, ax = decode(data)
    sv, si, _, _ = decode(src)
    p, sp = positions(v), positions(sv)
    n = len(v)
    bad = int(np.count_nonzero((idx < 0) | (idx >= n)))
    if bad:
        raise SystemExit(f'{lod}: 壞索引 {bad}')
    T, S = p[idx], sp[si]
    def cross(A): return np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0])
    fn = cross(T)
    area = np.linalg.norm(fn, axis=1) * .5
    same_topology = bool(np.array_equal(idx, si) and len(v) == len(sv))
    flipped = int(np.count_nonzero(np.sum(fn * cross(S), axis=1) <= 0)) if same_topology else -1
    mixed = int(np.count_nonzero(np.any(v[idx][:, :, 9:11] != v[idx[:, 0]][:, None, 9:11], axis=(1, 2))))
    zero = int(np.count_nonzero(np.all(v[:, 6:9] == 0, axis=1)))
    degen = int(np.count_nonzero(area < 1e-12))
    rotating = np.isin(v[:, 10], [1, 2, 3, 4])
    r12v = int(np.count_nonzero((v[:, 9] == 12) & rotating))
    r12t = int(np.count_nonzero((v[idx[:, 0], 9] == 12) & np.isin(v[idx[:, 0], 10], [1, 2, 3, 4])))
    unique = int(len(np.unique(v.view('V12').ravel())))
    groups = sorted(set(v[:, 10].tolist()))
    plate = int(np.count_nonzero((v[idx[:, 0], 9] == 28)))
    calipers = {str(g): int(np.count_nonzero((v[idx[:, 0], 9] == 12) & (v[idx[:, 0], 10] == g))) for g in range(5, 9)}

    before, after = measure(src), measure(data)
    parts = {}
    for g in range(1, 5):
        axle = 'front' if g <= 2 else 'rear'
        cy = -1.225 if g <= 2 else 1.225
        oldrad = np.hypot(sp[:, 1] - cy, sp[:, 2] - .335)
        # 碟盤：group 1–4 的 role 11，中心點或半徑約 165 mm 的碟盤外圈。
        rotor_x = {1: [-.8212, -.7932], 2: [.8212, .7932], 3: [-.8378, -.8098], 4: [.8378, .8098]}[g]
        disc = (sv[:, 10] == g) & (sv[:, 9] == 11) & np.isclose(np.abs(sp[:, 0][:, None] - np.array(rotor_x)[None, :]), 0, atol=.00001).any(1)
        cal = sv[:, 10] == g + 4
        result = {}
        for label, m in [('disc', disc), ('caliper', cal), ('rimAndOther', (sv[:, 10] == g) & (sv[:, 9] != 10))]:
            delta = qdiff = (p[m] - sp[m])
            result[label] = dict(
                vertices=int(m.sum()),
                deltaMinMm=np.round(qdiff.min(0) * 1000, 2).tolist(),
                deltaMaxMm=np.round(qdiff.max(0) * 1000, 2).tolist(),
                beforeCenterMm=np.round((sp[m].min(0) + sp[m].max(0)) * 500, 3).tolist(),
                afterCenterMm=np.round((p[m].min(0) + p[m].max(0)) * 500, 3).tolist(),
            )
        parts[str(g)] = result

    body = v[:, 10] == 0
    plates = body & np.isin(v[:, 9], [25, 27, 28])
    passed = bool(
        stride == 2 and n <= 65535 and unique <= 65535 and zero == 0 and degen == 0 and bad == 0
        and r12v == 0 and r12t == 0 and groups == list(range(9)) and mixed == 0
        and all(calipers.values()) and data[8:20] == src[8:20] and sha(src) == SOURCE[name]
        and same_topology and flipped == 0
        and np.array_equal(v[:, 9:], sv[:, 9:])
        and np.array_equal(v[plates], sv[plates])
        and np.array_equal(p[body, 0], sp[body, 0])
        and all(after[str(g)]['tireBottomMm'] == 0 for g in range(1, 5))
    )
    return dict(
        passed=passed, sha256=sha(data), bytes=len(data), vertices=n, uniqueVertices=unique,
        triangles=len(idx), indexType=f'uint{stride*8}', header=list(ax),
        headerBytesUnchanged=data[:20] == src[:20],
        zeroNormals=zero, degenerate=degen, badIndices=bad, flippedFaces=flipped,
        mixedGroupOrRoleFaces=mixed, rotatingRole12Vertices=r12v, rotatingRole12Faces=r12t,
        caliperRole12Faces=calipers, plateFaces=plate, groups=groups,
        bboxMin=p.min(0).round(4).tolist(), bboxMax=p.max(0).round(4).tolist(),
        before=before, after=after, movingParts=parts,
    )

def main():
    report = {lod: check(lod, name) for lod, name in NAMES.items()}
    diffs = {}
    for g in ['2', '1', '4', '3']:
        a = np.array(report['near']['after'][g]['center'])
        b = np.array(report['far']['after'][g]['center'])
        diffs[g] = round(float(np.max(np.abs(a - b))) * 1000, 4)
    report['nearFarCenterDifferenceMm'] = diffs
    repo = ROOT.parent.parent
    changed = subprocess.check_output(['git', '-C', str(repo), 'diff', '--name-only', '7152e205d47298d2f4ce6d4ae27e50eeeced8696'], text=True).splitlines()
    untracked = subprocess.check_output(['git', '-C', str(repo), 'ls-files', '--others', '--exclude-standard'], text=True).splitlines()
    outside = sorted(x for x in set(changed + untracked)
                     if x != 'candidates/f40/HANDOFF.md' and not x.startswith('candidates/f40/variant_split_wheels/'))
    report['outsideScope'] = outside
    report['passed'] = bool(all(report[l]['passed'] for l in NAMES) and all(d == 0 for d in diffs.values()) and not outside)
    (HERE / 'check.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for lod in NAMES:
        r = report[lod]
        print(lod, {k: r[k] for k in ['passed','vertices','triangles','indexType','headerBytesUnchanged','zeroNormals','degenerate','badIndices','flippedFaces','rotatingRole12Vertices','bboxMin','bboxMax']})
        for g in ['2','1','4','3']:
            print(' ', r['after'][g], 'before arch', r['before'][g]['archTopMm'])
            if lod == 'near':
                print('   parts', {k: (x['vertices'], x['deltaMinMm'], x['deltaMaxMm']) for k,x in r['movingParts'][g].items()})
    print('near/far differences mm', diffs, 'outside', outside, 'passed', report['passed'])
    sys.exit(0 if report['passed'] else 1)

if __name__ == '__main__':
    main()
