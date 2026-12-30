#!/usr/bin/env python3
"""Low-resolution SVG diagrams from stored stage-1 tables. Does not rerun the sweep."""
import csv
from pathlib import Path
OUT = Path('/workspace/tianshi/bmw-m8/candidates/bmw-m8-f92')
FIG = OUT / 'figures'
FIG.mkdir(exist_ok=True)
rows = list(csv.DictReader(open(OUT / 'data/stage1-envelope.csv')))

def chart(path, title, series):
    W, H = 720, 360
    L, R, T, B = 54, 16, 36, 42
    xs = sorted({s[0] for pts in series.values() for s in pts})
    ymin, ymax = 60, 120
    def X(x):
        return L + (x - min(xs)) / (max(xs) - min(xs) or 1) * (W - L - R)
    def Y(y):
        return T + (ymax - y) / (ymax - ymin) * (H - T - B)
    colors = ['#1f4e79', '#c45911', '#548235', '#7030a0']
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
             '<rect width="100%" height="100%" fill="white"/>',
             f'<text x="{L}" y="22" font-size="14" font-family="sans-serif">{title}</text>']
    for gy in range(60, 121, 10):
        y = Y(gy)
        parts.append(f'<line x1="{L}" y1="{y:.1f}" x2="{W-R}" y2="{y:.1f}" stroke="#ddd"/>')
        parts.append(f'<text x="8" y="{y+4:.1f}" font-size="11" font-family="sans-serif">{gy}</text>')
    parts.append(f'<line x1="{L}" y1="{T}" x2="{L}" y2="{H-B}" stroke="#333"/>')
    parts.append(f'<line x1="{L}" y1="{H-B}" x2="{W-R}" y2="{H-B}" stroke="#333"/>')
    for x in xs:
        parts.append(f'<text x="{X(x)-8:.1f}" y="{H-18}" font-size="10" font-family="sans-serif">{x:g}</text>')
    parts.append(f'<text x="{W/2-40}" y="{H-4}" font-size="11" font-family="sans-serif">steer deg</text>')
    for i, (name, pts) in enumerate(series.items()):
        col = colors[i % len(colors)]
        d = ' '.join(f'{"M" if k==0 else "L"}{X(x):.1f},{Y(y):.1f}' for k, (x, y) in enumerate(pts))
        parts.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="2"/>')
        parts.append(f'<text x="{W-170}" y="{48+i*16}" font-size="11" fill="{col}" font-family="sans-serif">{name}</text>')
    parts.append('</svg>')
    Path(path).write_text('\n'.join(parts))

def series_for(lod, variant, label, sign):
    pts = []
    for r in rows:
        if r['lod']==lod and r['variant']==variant and r['sourceLabel']==label and int(r['yawSign'])==sign:
            pts.append((float(r['steerDeg']), float(r['maxCompressionMm'])))
    return sorted(pts)

chart(FIG/'near-front-compression.svg', 'near front max compression mm', {
    'R2 FL +': series_for('near','R2','FL',1),
    'R2 FL -': series_for('near','R2','FL',-1),
    'restored FL +': series_for('near','restored18','FL',1),
    'restored FL -': series_for('near','restored18','FL',-1),
})

# static gap bars
bars = [
    ('photo front', 40.0, '#888'),
    ('R2 front', 104.2, '#1f4e79'),
    ('restored front', 86.4, '#c45911'),
    ('photo rear', 29.0, '#bbb'),
    ('R2 rear', 88.0, '#548235'),
]
W, H = 640, 320
parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}">',
         '<rect width="100%" height="100%" fill="white"/>',
         '<text x="20" y="24" font-size="14" font-family="sans-serif">near arch-top gap mm, photo vs model</text>']
base = 270
scale = 2.0
for i, (name, val, col) in enumerate(bars):
    x = 40 + i * 115
    h = val * scale
    parts.append(f'<rect x="{x}" y="{base-h:.1f}" width="70" height="{h:.1f}" fill="{col}"/>')
    parts.append(f'<text x="{x}" y="{base-h-6:.1f}" font-size="12" font-family="sans-serif">{val:g}</text>')
    parts.append(f'<text x="{x-6}" y="{base+18}" font-size="11" font-family="sans-serif">{name}</text>')
parts.append('</svg>')
(FIG/'static-arch-gap.svg').write_text('\n'.join(parts))
print('svg written')
