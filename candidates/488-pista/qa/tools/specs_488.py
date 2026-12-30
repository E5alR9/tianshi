#!/usr/bin/env python3
"""488 Pista spec comparison: model measurements vs official Ferrari specs. Writes data/spec_compare.csv.
Official source: https://www.ferrari.com/en-EN/auto/ferrari-488-pista (Dimensions and weight, Tyres)."""
import csv, sys
sys.path.insert(0, '.')
from arch_sweep import parse_bin
import numpy as np
rows = []
def add(item, official, unit, near, far, kind, note=''):
    def d(v):
        return '' if v is None or official is None else round(v - official, 1)
    rows.append(dict(item=item, unit=unit, official=official, officialKind=kind, modelNear=near, modelFar=far,
                     nearMinusOfficial=d(near), farMinusOfficial=d(far), note=note))
meas = {}
for lod, p in (('near', 'meshes/car17-near.bin'), ('far', 'meshes/far17-far.bin')):
    M = parse_bin(p); P = M['p']
    lo, hi = P.min(0), P.max(0)
    q = P[P[:, 2] < 0.8]
    w = {}
    for g in (1, 2, 3, 4):
        tv = P[(M['g'] == g) & (M['m'] == 10)]
        w[g] = dict(cx=(tv[:, 0].min() + tv[:, 0].max()) / 2, cy=(tv[:, 1].min() + tv[:, 1].max()) / 2,
                    width=tv[:, 0].max() - tv[:, 0].min(), r=np.hypot(tv[:, 1] - (tv[:, 1].min() + tv[:, 1].max()) / 2, tv[:, 2] - (tv[:, 2].min() + tv[:, 2].max()) / 2).max())
    meas[lod] = dict(length=(hi[1] - lo[1]) * 1000, widthMirrors=(hi[0] - lo[0]) * 1000, widthBody=(q[:, 0].max() - q[:, 0].min()) * 1000,
                     height=(hi[2] - min(lo[2], 0)) * 1000, wheelbase=(abs(w[1]['cy']) + abs(w[3]['cy'])) * 1000,
                     headerWheelbase=(M['ax'][0] + M['ax'][1]) * 1000,
                     frontTrack=abs(w[1]['cx'] - w[2]['cx']) * 1000, rearTrack=abs(w[3]['cx'] - w[4]['cx']) * 1000,
                     frontTyreW=(w[1]['width'] + w[2]['width']) / 2 * 1000, rearTyreW=(w[3]['width'] + w[4]['width']) / 2 * 1000,
                     frontTyreD=(w[1]['r'] + w[2]['r']) * 1000, rearTyreD=(w[3]['r'] + w[4]['r']) * 1000)
fd = 20 * 25.4 + 2 * 245 * 0.35; rd = 20 * 25.4 + 2 * 305 * 0.30
N, F = meas['near'], meas['far']
r = lambda v: round(float(v), 1)
add('車長 length', 4605, 'mm', r(N['length']), r(F['length']), 'official', 'bbox Y 全長')
add('車寬 width（含後視鏡）', 1975, 'mm', r(N['widthMirrors']), r(F['widthMirrors']), 'official', '官方寬度不含後視鏡，故此列不可直接比較')
add('車寬 width（z<0.8 m 以下，不含後視鏡）', 1975, 'mm', r(N['widthBody']), r(F['widthBody']), 'official', '以 z<0.8 m 排除後視鏡，屬模型量測方式的工程處理')
add('車高 height', 1206, 'mm', r(N['height']), r(F['height']), 'official', '')
add('軸距 wheelbase（輪胎中心）', 2650, 'mm', r(N['wheelbase']), r(F['wheelbase']), 'official', f"header axle {r(N['headerWheelbase'])}/{r(F['headerWheelbase'])}")
add('前輪距 front track（胎面中心）', 1679, 'mm', r(N['frontTrack']), r(F['frontTrack']), 'official', '')
add('後輪距 rear track（胎面中心）', 1649, 'mm', r(N['rearTrack']), r(F['rearTrack']), 'official', '')
add('前胎寬 front tyre width', 245, 'mm', r(N['frontTyreW']), r(F['frontTyreW']), 'official (245/35 ZR20)', '模型為 role 10 胎面 X 寬')
add('後胎寬 rear tyre width', 305, 'mm', r(N['rearTyreW']), r(F['rearTyreW']), 'official (305/30 ZR20)', '模型為 role 10 胎面 X 寬')
add('前胎外徑 front tyre diameter', r(fd), 'mm', r(N['frontTyreD']), r(F['frontTyreD']), 'derived from official size', '20*25.4+2*245*0.35')
add('後胎外徑 rear tyre diameter', r(rd), 'mm', r(N['rearTyreD']), r(F['rearTyreD']), 'derived from official size', '20*25.4+2*305*0.30')
add('整備質量 kerb weight', 1385, 'kg', 1385, 1385, 'official (含選配輕量化)', '模型本身無質量；此為遊戲物理 fleet[17].mass（physics0，唯讀），與官方整備質量相同')
add('乾重 dry weight', 1280, 'kg', None, None, 'official (含選配輕量化)', '遊戲未使用')
with open('data/spec_compare.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
for x in rows: print(x)
