#!/usr/bin/env python3
"""從原始 6f4e82f 基準網格重建 F40 里程碑 1 候選檔 (car16.bin + far16.bin)。"""
import argparse, hashlib, json, shutil, subprocess, tempfile
from pathlib import Path
import numpy as np
from build_f40 import ROOT, REPO, NAMES, decode, positions, build_near, sha

BLENDER = '/home/box/.local/bin/blender'

def fix_all(raw_near: bytes, out_dir: Path):
    near_bytes, near_info = build_near(raw_near)
    out_dir.mkdir(parents=True, exist_ok=True)
    near_path = out_dir / NAMES['near']
    far_path = out_dir / NAMES['far']
    near_path.write_bytes(near_bytes)
    subprocess.run(
        [BLENDER, '-b', '--factory-startup', '-P', str(ROOT / 'tools/build_far_blender.py'),
         '--', str(near_path), str(far_path)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    far_bytes = far_path.read_bytes()
    vf, idxf, sf, _ = decode(far_bytes)
    pf = positions(vf)
    role12f = {int(g): int(((vf[idxf[:, 0], 9] == 12) & (vf[idxf[:, 0], 10] == g)).sum()) for g in range(9)}
    far_info = dict(
        vertices=len(vf), triangles=len(idxf), indexBits=sf * 8,
        bboxMin=pf.min(0).round(4).tolist(), bboxMax=pf.max(0).round(4).tolist(),
        spanMm=((pf.max(0) - pf.min(0)) * 1000.0).round(1).tolist(),
        role12Triangles={g: c for g, c in role12f.items() if c},
        sha256=sha(far_bytes), bytes=len(far_bytes),
    )
    return near_bytes, far_bytes, dict(near=near_info, far=far_info)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path, default=ROOT / 'media')
    ap.add_argument('--extracted', type=Path, help='另存為 QA 使用的 near.bin／far.bin')
    args = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix='f40-build-') as td:
        subprocess.run(['node', str(ROOT / 'tools/extract.mjs'), str(REPO), td], check=True, stdout=subprocess.DEVNULL)
        src_near = (Path(td) / 'near.bin').read_bytes()
        baseline_near = (ROOT / 'baseline/f40_near.bin').read_bytes()
        if src_near != baseline_near:
            raise ValueError('near 來源不等於基準 6f4e82f')
        near_bytes, far_bytes, log = fix_all(src_near, args.out)
        if args.extracted:
            args.extracted.mkdir(parents=True, exist_ok=True)
            (args.extracted / 'near.bin').write_bytes(near_bytes)
            (args.extracted / 'far.bin').write_bytes(far_bytes)
            shutil.copyfile(Path(td) / 'extract.json', args.extracted / 'extract.json')
    print('near', args.out / NAMES['near'], log['near']['sha256'])
    print('far', args.out / NAMES['far'], log['far']['sha256'])
    if args.out.resolve() == (ROOT / 'media').resolve():
        (ROOT / 'fix').mkdir(exist_ok=True)
        (ROOT / 'fix/build.json').write_text(json.dumps(log, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

if __name__ == '__main__':
    main()
