#!/usr/bin/env python3
"""F40 里程碑四項檢查：檔案可開可匯出、格式正確、符合 role 12 規則、範圍正確。"""
import sys, struct, subprocess
from pathlib import Path
import numpy as np
from build_f40 import ROOT, REPO, NAMES, BASE, decode, positions

folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'media'
failed = False

for lod, name in NAMES.items():
    data = (folder / name).read_bytes()
    v, idx, stride, ax = decode(data)
    base_data = (ROOT / 'baseline' / f'f40_{lod}.bin').read_bytes()
    bv, bi, _, bax = decode(base_data)
    p = positions(v)
    zero = int(np.count_nonzero(np.all(v[:, 6:9] == 0, axis=1)))
    bad = int(np.count_nonzero((idx < 0) | (idx >= len(v))))
    T = p[idx]
    area = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) * 0.5
    degenerate = int((area < 1e-12).sum())
    groups = sorted(set(v[idx.ravel(), 10].tolist()))
    plate = (v[idx[:, 0], 10] == 0) & (v[idx[:, 0], 9] == 28)
    plate_tris = int(plate.sum())
    plate_verts = int(len(np.unique(idx[plate])))
    unique_v = int(len(np.unique(v.view('V12').ravel())))
    rotating_r12 = int(np.count_nonzero((v[:, 9] == 12) & np.isin(v[:, 10], [1, 2, 3, 4])))
    r12_counts = {int(g): int(np.count_nonzero((v[idx[:, 0], 9] == 12) & (v[idx[:, 0], 10] == g))) for g in range(9)}
    r12_counts = {g: c for g, c in r12_counts.items() if c}
    caliper_ok = all(r12_counts.get(g, 0) > 0 for g in [5, 6, 7, 8])
    u16_ok = (stride == 2 and len(v) <= 65535 and unique_v <= 65535) if lod == 'far' else True
    header_ok = (data[8:20] == base_data[8:20])
    fmt_ok = bool(header_ok and groups == list(range(9)) and plate_tris == 4 and plate_verts == 8
                  and zero == 0 and degenerate == 0 and bad == 0 and u16_ok)
    r12_ok = bool(rotating_r12 == 0 and caliper_ok)
    span_mm = ((p.max(0) - p.min(0)) * 1000.0).round(1).tolist()
    print(f'{lod} {name}: verts={len(v)} tris={len(idx)} uint{stride*8} spanMm={span_mm}')
    print(f'  format={fmt_ok} (header={header_ok}, groups={len(groups)==9}, plate={plate_verts}v/{plate_tris}t, zeroN={zero}, degen={degenerate}, badIdx={bad})')
    print(f'  role12={r12_ok} (counts={r12_counts}, rotating={rotating_r12})')
    failed |= (not fmt_ok) or (not r12_ok)

if len(sys.argv) <= 1:
    def git(*a):
        return subprocess.check_output(['git', '-C', str(REPO), *a], text=True).splitlines()
    changed = set(git('diff', '--name-only', BASE)) | set(git('ls-files', '--others', '--exclude-standard'))
    outside = sorted(x for x in changed if x and x not in {'REPORT.md', 'PROGRESS.md'} and not x.startswith('candidates/f40/'))
    branch = git('branch', '--show-current')
    # 確認共用封裝與物理檔與基準逐位元相同
    protected = ['Mesh-3.bin', 'Start-16.bin', 'packages.js', 'index.html', 'track.js', 'practice-worker.js', 'coach.frag', 'coach.vert']
    prot_ok = True
    for pf in protected:
        orig = subprocess.check_output(['git', '-C', str(REPO), 'show', f'{BASE}:{pf}'])
        if orig != (REPO / pf).read_bytes():
            prot_ok = False
            print('  PROTECTED MODIFIED:', pf)
    scope_ok = bool(branch == ['candidate/f40-grok'] and not outside and prot_ok)
    print(f'scope={scope_ok} (branch={branch}, outside={outside}, protectedUnchanged={prot_ok})')
    failed |= not scope_ok

sys.exit(1 if failed else 0)
