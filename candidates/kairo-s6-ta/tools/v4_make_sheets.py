#!/usr/bin/env python3
"""Compose hashed in-game comparison sheets for KAIRO S6 TA v4-lamps-seams (rebuilt on 0cea55e)."""
import hashlib, subprocess
from pathlib import Path
R = Path('/workspace/tianshi/kairo-s6-ta')
S = R / 'audit/v4_shots'
V3 = R / 'candidates/kairo-s6-ta/v4-lamps-seams'
OUT = V3 / 'renders'
FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
bn, bf = sha(R/'audit/baseline_0cea55e/near.bin'), sha(R/'audit/baseline_0cea55e/far.bin')
cn, cf = sha(V3/'car20.bin'), sha(V3/'far20.bin')
W, H = 800, 450

def tile(src, label):
    return f"scale={W}:{H},drawtext=fontfile={FONT}:text='{label}':x=8:y=6:fontsize=17:fontcolor=white:box=1:boxcolor=black@0.65:boxborderw=4"

def sheet(name, tiles, header, cols):
    inputs, fc = [], []
    for i, (src, label) in enumerate(tiles):
        inputs += ['-i', str(S / src)]
        fc.append(f"[{i}:v]{tile(src, label)}[t{i}]")
    if len(tiles) > 1:
        layout = '|'.join(f"{(i % cols)*W}_{(i // cols)*(H+0)}" for i in range(len(tiles)))
        fc.append(''.join(f"[t{i}]" for i in range(len(tiles))) + f"xstack=inputs={len(tiles)}:layout={layout}[g]")
    else:
        fc.append("[t0]copy[g]")
    lines = header if isinstance(header, list) else [header]
    pad = 12 + 26*len(lines)
    chain = f"[g]pad=iw:ih+{pad}:0:{pad}:black"
    for j, ln in enumerate(lines):
        chain += f",drawtext=fontfile={FONT}:text='{ln}':x=8:y={8 + 26*j}:fontsize=18:fontcolor=yellow"
    fc.append(chain + "[o]")
    cmd = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', *inputs, '-filter_complex', ';'.join(fc), '-map', '[o]', '-frames:v', '1', str(OUT / name)]
    subprocess.run(cmd, check=True)
    print(name, sha(OUT / name))

sheet('compare_near_v4.png', [
    ('orig_near_front.png', f'0cea55e NEAR ({bn[:12]}) Front 3/4'),
    ('v4_near_front.png',   f'v4-lamps-seams NEAR ({cn[:12]}) Front 3/4'),
    ('orig_near_side.png',  f'0cea55e NEAR ({bn[:12]}) Side'),
    ('v4_near_side.png',    f'v4-lamps-seams NEAR ({cn[:12]}) Side'),
    ('orig_near_rear.png',  f'0cea55e NEAR ({bn[:12]}) Rear 3/4'),
    ('v4_near_rear.png',    f'v4-lamps-seams NEAR ({cn[:12]}) Rear 3/4'),
], ['KAIRO S6 TA (slot 20) v4-lamps-seams NEAR — multi-layer lamps & panel seams on 0cea55e body', f'baseline 0cea55e near.bin SHA256 = {bn}', f'v4-lamps-seams car20.bin SHA256 = {cn}'], 2)

sheet('compare_far_v4.png', [
    ('orig_far_front.png', f'0cea55e FAR ({bf[:12]}) Front 3/4'),
    ('v4_far_front.png',   f'v4-lamps-seams FAR ({cf[:12]}) Front 3/4'),
    ('orig_far_side.png',  f'0cea55e FAR ({bf[:12]}) Side'),
    ('v4_far_side.png',    f'v4-lamps-seams FAR ({cf[:12]}) Side'),
], ['KAIRO S6 TA (slot 20) v4-lamps-seams FAR', f'baseline 0cea55e far.bin SHA256 = {bf}', f'v4-lamps-seams far20.bin SHA256 = {cf}'], 2)

sheet('caliper_verify_v4.png', [
    ('v4_near_blue_spin90.png', f'v4-lamps-seams NEAR ({cn[:12]}) Blue Paint, Spin 90 deg'),
    ('v4_far_blue_spin90.png',  f'v4-lamps-seams FAR ({cf[:12]}) Blue Paint, Spin 90 deg'),
], ['KAIRO S6 TA (slot 20) v4-lamps-seams Calipers / wheel spin 90 deg', f'v4-lamps-seams car20.bin SHA256 = {cn}', f'v4-lamps-seams far20.bin SHA256 = {cf}'], 2)
