#!/usr/bin/env python3
"""Light side-view drawings of the wheel arches with the tyre envelope overlaid (PIL only, no GPU).
Reads meshes and data/envelope.json. Usage: python3 render_envelope.py <out_dir>
"""
import json, sys, math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
src = (ROOT / 'tools/arch_sweep.py').read_text().split("if __name__")[0]
exec(src)
setup()
ENV = json.loads((ROOT / 'data/envelope.json').read_text())
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
fnt = ImageFont.truetype(FONT, 15); fnt_s = ImageFont.truetype(FONT, 13)

def dashed_circle(dr, cx, cy, r, color, width, dash=14, gap=9):
    circ = 2 * math.pi * r
    n = max(8, int(circ / (dash + gap)))
    step = 360 / n
    frac = dash / (dash + gap)
    for i in range(n):
        a0 = i * step
        dr.arc([cx - r, cy - r, cx + r, cy + r], a0, a0 + step * frac, fill=color, width=width)

def dotted_circle(dr, cx, cy, r, color, width):
    dashed_circle(dr, cx, cy, r, color, width, dash=3, gap=7)

class Panel:
    def __init__(self, w, h, ylim, zlim, title):
        self.w, self.h = w, h
        self.img = Image.new('RGB', (w, h), 'white')
        self.dr = ImageDraw.Draw(self.img)
        self.top = 34; self.bottom = 26; self.left = 40
        sy = (w - self.left - 10) / (ylim[1] - ylim[0])
        sz = (h - self.top - self.bottom) / (zlim[1] - zlim[0])
        self.s = min(sy, sz)
        self.ylim, self.zlim = ylim, zlim
        self.dr.text((10, 8), title, fill='black', font=fnt)
    def P(self, y, z):
        return (self.left + (y - self.ylim[0]) * self.s, self.top + (self.zlim[1] - z) * self.s)
    def grid(self):
        y = math.ceil(self.ylim[0] * 2) / 2
        while y <= self.ylim[1]:
            x0, _ = self.P(y, 0); self.dr.line([(x0, self.top), (x0, self.h - self.bottom)], fill=(230, 230, 230))
            self.dr.text((x0 + 2, self.h - self.bottom + 4), f'{y:.1f}', fill=(120, 120, 120), font=fnt_s)
            y += 0.5
        z = 0.0
        while z <= self.zlim[1]:
            _, y0 = self.P(0, z); self.dr.line([(self.left, y0), (self.w - 10, y0)], fill=(230, 230, 230))
            self.dr.text((4, y0 - 7), f'{z:.1f}', fill=(120, 120, 120), font=fnt_s)
            z += 0.25
    def body(self, key):
        C = CARS[key]; T = C['T']
        cen = T.mean(1)
        sel = cen[:, 0] < -0.35
        for t in T[sel]:
            pts = [self.P(v[1], v[2]) for v in t]
            self.dr.line(pts + [pts[0]], fill=(170, 176, 184), width=1)
    def wheels(self, key, phys):
        C = CARS[key]
        for g in (1, 3):
            cyl = wheel_frame(C, g)
            rows = ENV[key][f'g{g}']['rows']
            vals = [r['maxCompressionMm'] for r in rows if r['maxCompressionMm'] is not None]
            allowed = min(vals) if vals else -1.0
            cx, cy = self.P(cyl['hy'], cyl['hz'])
            R = cyl['R'] * self.s
            self.dr.ellipse([cx - R, cy - R, cx + R, cy + R], outline='black', width=2)
            _, gy = self.P(0, cyl['hz'] + allowed / 1000)
            dashed_circle(self.dr, cx, gy, R, (26, 158, 60), 2)
            p = phys[0] if g <= 2 else phys[1]
            _, ry = self.P(0, cyl['hz'] + p / 1000)
            dotted_circle(self.dr, cx, ry, R, (214, 39, 40), 2)
            self.dr.line([(cx - 5, cy), (cx + 5, cy)], fill='black', width=2)
            self.dr.line([(cx, cy - 5), (cx, cy + 5)], fill='black', width=2)
            lab = f"{'F' if g <= 2 else 'R'}: " + (f"max allowed {allowed:.0f} mm" if allowed >= 0 else "contact at rest")
            tx, ty = self.P(cyl['hy'], min(self.zlim[1] - 0.05, cyl['hz'] + cyl['R'] + p / 1000 + 0.08))
            self.dr.text((tx - 60, ty), lab, fill=(26, 120, 50), font=fnt)

def legend(dr, x, y):
    dr.line([(x, y + 7), (x + 30, y + 7)], fill='black', width=2); dr.text((x + 36, y), 'tyre at rest', fill='black', font=fnt_s)
    dr.line([(x + 150, y + 7), (x + 180, y + 7)], fill=(26, 158, 60), width=2); dr.text((x + 186, y), 'tyre at max allowed compression (worst steer)', fill=(26, 120, 50), font=fnt_s)
    dr.line([(x + 520, y + 7), (x + 550, y + 7)], fill=(214, 39, 40), width=2); dr.text((x + 556, y), 'tyre at physics max compression', fill=(214, 39, 40), font=fnt_s)

def compose(panels, path, legend_on=True):
    w = max(p.w for p in panels); h = sum(p.h for p in panels) + (26 if legend_on else 0)
    img = Image.new('RGB', (w, h), 'white')
    y = 0
    for p in panels:
        img.paste(p.img, (0, y)); y += p.h
    if legend_on:
        legend(ImageDraw.Draw(img), 12, y + 3)
    img.save(path)

M2PHYS = (151.0, 159.0)
OPHYS = (174.7, 177.0)

def side(key, title, phys):
    p = Panel(1200, 330, (-2.5, 2.5), (-0.05, 1.25), title)
    p.grid(); p.body(key); p.wheels(key, phys); return p

def close(key, g, title, phys):
    C = CARS[key]; cyl = wheel_frame(C, g)
    p = Panel(600, 520, (cyl['hy'] - 0.62, cyl['hy'] + 0.62), (-0.03, 1.05), title)
    p.grid(); p.body(key)
    # draw only this wheel
    rows = ENV[key][f'g{g}']['rows']
    vals = [r['maxCompressionMm'] for r in rows if r['maxCompressionMm'] is not None]
    allowed = min(vals) if vals else -1.0
    cx, cy = p.P(cyl['hy'], cyl['hz']); R = cyl['R'] * p.s
    p.dr.ellipse([cx - R, cy - R, cx + R, cy + R], outline='black', width=2)
    _, gy = p.P(0, cyl['hz'] + allowed / 1000); dashed_circle(p.dr, cx, gy, R, (26, 158, 60), 2)
    pp = phys[0] if g <= 2 else phys[1]
    _, ry = p.P(0, cyl['hz'] + pp / 1000); dotted_circle(p.dr, cx, ry, R, (214, 39, 40), 2)
    lab = f"max allowed {allowed:.0f} mm" if allowed >= 0 else f"already in contact at rest ({rows[0]['restClearMm']:.0f} mm)"
    p.dr.text((10, p.h - 22), lab + f"; physics {pp:.0f} mm", fill=(40, 40, 40), font=fnt_s)
    return p

compose([side('m2_faithful_near', 'M2 G87 faithful shape (v2 arches + v3 bumpers), near, left side', M2PHYS),
         side('m2_v3_near', 'M2 G87 v3 (raised arches), near, left side', M2PHYS)], out / 'm2_side_envelope.png')

W = 1200
img = Image.new('RGB', (W, 1040), 'white')
ps = [close('m2_faithful_near', 1, 'M2 faithful front arch (near)', M2PHYS), close('m2_faithful_near', 3, 'M2 faithful rear arch (near)', M2PHYS),
      close('m2_v3_near', 1, 'M2 v3 front arch (near)', M2PHYS), close('m2_v3_near', 3, 'M2 v3 rear arch (near)', M2PHYS)]
for i, p in enumerate(ps): img.paste(p.img, ((i % 2) * 600, (i // 2) * 520))
legend(ImageDraw.Draw(img), 12, 1040 - 0)
img.save(out / 'm2_arch_close_envelope.png')

img = Image.new('RGB', (W, 1040), 'white')
ps = [close('orbit_orig_near', 1, 'ORBIT Z original front arch (near)', OPHYS), close('orbit_orig_near', 3, 'ORBIT Z original rear arch (near)', OPHYS),
      close('orbit_v9_near', 1, 'ORBIT Z v9 front arch (near)', OPHYS), close('orbit_v9_near', 3, 'ORBIT Z v9 rear arch (near)', OPHYS)]
for i, p in enumerate(ps): img.paste(p.img, ((i % 2) * 600, (i // 2) * 520))
img.save(out / 'orbitz_arch_close_envelope.png')

compose([side('orbit_orig_near', 'ORBIT Z original, near, left side', OPHYS),
         side('orbit_v9_near', 'ORBIT Z v9, near, left side', OPHYS)], out / 'orbitz_side_envelope.png')
print('rendered', sorted(p.name for p in out.glob('*.png')))
