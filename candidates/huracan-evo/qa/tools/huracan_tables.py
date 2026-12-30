#!/usr/bin/env python3
"""Build CSV + markdown tables for the Huracan EVO QA baseline from data/*.json.
Usage: python3 tools/huracan_tables.py
"""
import csv, json
from pathlib import Path
QA = Path(__file__).resolve().parent.parent
D = QA / 'data'
J = lambda n: json.loads((D / n).read_text())
fmt, prof, env, spl, mech, inv = J('format_qa.json'), J('profile.json'), J('envelope.json'), J('split.json'), J('mech.json'), J('inventory.json')
ms = J('mech_sweep.json') if (D / 'mech_sweep.json').exists() else None
W = {'g1': 'FL 左前', 'g2': 'FR 右前', 'g3': 'RL 左後', 'g4': 'RR 右後'}
md = []

def table(header, rows):
    md.append('| ' + ' | '.join(header) + ' |')
    md.append('|' + '---|' * len(header))
    for r in rows:
        md.append('| ' + ' | '.join('' if v is None else str(v) for v in r) + ' |')
    md.append('')

def writecsv(name, header, rows):
    with open(D / name, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)

# ---- format
md.append('## A. 格式與面數\n')
rows = []
for lod in ('near', 'far'):
    r = fmt[lod]
    rows.append([lod, r['vertices'], r['uniqueVertexRecords'], r['triangles'], r['indexType'], '/'.join(map(str, r['headerAx'])),
                 ','.join(map(str, r['groups'])), f"{r['plate28']['vertices']} 頂點/{r['plate28']['triangles']} 面",
                 r['zeroNormals'], r['degenerateTris'], r['badIndices'], ('role12 groups ' + ','.join(sorted(r['role12']['byGroup']))), r['bytes'], r['sha256'][:16]])
H = ['LOD', '頂點', '唯一頂點記錄', '三角面', '索引', 'header ax (前/後/輪心高, m)', 'groups', '車牌 role28', '零/短法線', '退化面', '壞索引', 'role12 頂點', 'bytes', 'sha256 前16']
table(H, rows); writecsv('format.csv', H, rows)

# role 12 detail
rows = []
for lod in ('near', 'far'):
    for g, v in fmt[lod]['role12']['byGroup'].items():
        rows.append([lod, g, v['verts'], v['tris'], v['bbox']])
writecsv('role12.csv', ['lod', 'group', 'verts', 'tris', 'bbox'], rows)

# ---- dimensions
md.append('## B. 尺寸 vs 真車（官方）\n')
O = inv['official']
rows = []
items = [('長 mm', 'lengthMm', O['length']), ('寬（含後視鏡）mm', 'widthInclMirrorsMm', O['widthMirrors']), ('寬（不含後視鏡，車側主面）mm', 'bodyWidthMainSideMm', O['width']),
         ('高 mm', 'heightMm', O['height']), ('軸距 mm', 'wheelbaseMm', O['wheelbase']), ('前輪距 mm', 'trackFrontMm', O['trackFront']), ('後輪距 mm', 'trackRearMm', O['trackRear']),
         ('前胎外徑 mm', 'tyreDiaFrontMm', O['tyreDiaFront']), ('後胎外徑 mm', 'tyreDiaRearMm', O['tyreDiaRear']), ('前胎寬 mm', 'tyreWidthFrontMm', 245), ('後胎寬 mm', 'tyreWidthRearMm', 305)]
for label, key, off in items:
    n = inv['model']['near'][key]; f = inv['model']['far'][key]
    rows.append([label, off, n, round(n - off, 1), f, round(f - off, 1), '官方' if '胎' not in label else '官方輪胎規格計算' if '外徑' in label else '官方輪胎規格'])
H = ['項目', '真車', '模型 near', '差 near', '模型 far', '差 far', '真車數值類別']
table(H, rows); writecsv('dimensions.csv', H, rows)

# ---- static profile
md.append('## C. 靜態輪拱剖面（間隙 mm；0° 車尾側水平、90° 正上方、180° 車頭側水平；負值 = 車身已進入輪胎）\n')
angles = [0, 30, 60, 90, 120, 150, 180]
rows = []
csvrows = []
for lod in ('near', 'far'):
    for g in ('g1', 'g2', 'g3', 'g4'):
        x = prof['huracan_' + lod][g]
        by = {r['angleDeg']: r for r in x['rows']}
        rows.append([lod, W[g]] + [(by[a]['lip'] or {}).get('gapMm', '') for a in angles])
        for r in x['rows']:
            csvrows.append([lod, W[g], r['angleDeg'], (r['lip'] or {}).get('gapMm', ''), ((r['lip'] or {}).get('part') or '').split('|')[0],
                            (r['well'] or {}).get('gapMm', ''), ((r['well'] or {}).get('part') or '').split('|')[0]])
H = ['LOD', '車輪'] + [f'{a}°' for a in angles]
table(H, rows)
writecsv('static_profile.csv', ['lod', 'wheel', 'angle_deg', 'lip_gap_mm', 'lip_part', 'well_gap_mm', 'well_part'], csvrows)

# ---- dynamic envelope
md.append('## D. 動態包絡：靜止 + 各轉向角（負值 = 需下沉多少 mm 才離開車身；「未脫離」= 下沉到 -80 mm 仍接觸）\n')
rows = []
csvrows = []
for lod in ('near', 'far'):
    for g in ('g1', 'g2', 'g3', 'g4'):
        x = env['huracan_' + lod][g]
        for r in x['rows']:
            lim = r['limiting'] or {}
            v = r['maxCompressionMm']
            csvrows.append([lod, W[g], round(r['steerDeg'] * r['yawSign'], 2), v if v is not None else 'not_cleared_within_-80mm_droop', r['restClearMm'],
                            (lim.get('part') or '').split('|')[0], lim.get('angleDeg', ''), lim.get('x', ''), lim.get('y', ''), lim.get('z', '')])
writecsv('dynamic_envelope.csv', ['lod', 'wheel', 'steer_deg_signed', 'max_compression_before_contact_mm', 'clearance_at_pose_mm', 'limiting_part', 'limiting_angle_deg', 'x', 'y', 'z'], csvrows)

# summary per steer: worst of both wheels and both directions
steer_vals = [0, 5, 10, 15, 20, 25, 30, 34.98]
rows = []
for lod in ('near', 'far'):
    for axle, gs in (('前軸', ('g1', 'g2')), ('後軸', ('g3', 'g4'))):
        for sd in (steer_vals if axle == '前軸' else [0]):
            sel = [r for g in gs for r in env['huracan_' + lod][g]['rows'] if abs(r['steerDeg'] - sd) < 0.01]
            if not sel: continue
            worst = min(sel, key=lambda r: r['restClearMm'])
            lim = worst['limiting'] or {}
            coll = sum(1 for r in sel if r['restClearMm'] < 0)
            mc = [('未脫離' if r['maxCompressionMm'] is None else r['maxCompressionMm']) for r in sel]
            rows.append([lod, axle, sd, len(sel), coll, worst['restClearMm'], ', '.join(str(m) for m in sorted(set(mc), key=str)),
                         (lim.get('part') or '').split('|')[0], lim.get('angleDeg', ''), f"({lim.get('x')}, {lim.get('y')}, {lim.get('z')})"])
H = ['LOD', '軸', '輪胎轉角 °', '姿態數(左右×兩方向)', '接觸姿態數', '最深穿透/最小間隙 mm', '接觸前最大壓縮 mm', '限制零件', '角度 °', '位置 (x,y,z) m']
table(H, rows); writecsv('envelope_summary.csv', H, rows)

# ---- split
md.append('## E. 前後端干涉 vs 拱頂區可壓縮量\n')
rows = []; csvrows = []
for lod in ('near', 'far'):
    for g in ('g1', 'g2', 'g3', 'g4'):
        x = spl['huracan_' + lod][g]
        for r in x['rows']:
            lim = r['limiting'] or {}
            csvrows.append([lod, W[g], x['endZoneRestClearMm'], (x['endZonePart'] or '').split('|')[0], round(r['steerDeg'] * r['yawSign'], 2),
                            r['archMaxCompressionMm'] if r['archMaxCompressionMm'] is not None else 'not_cleared', r['archRestClearMm'], (lim.get('part') or '').split('|')[0]])
        a0 = [r for r in x['rows'] if r['steerDeg'] == 0][0]
        worst = min(x['rows'], key=lambda r: r['archRestClearMm'])
        rows.append([lod, W[g], x['endZoneRestClearMm'], (x['endZonePart'] or '').split('|')[0], a0['archRestClearMm'],
                     '未脫離' if a0['archMaxCompressionMm'] is None else a0['archMaxCompressionMm'], worst['archRestClearMm'],
                     sum(1 for r in x['rows'] if r['archRestClearMm'] < 0), len(x['rows'])])
H = ['LOD', '車輪', '前後端區靜止間隙 mm', '前後端零件', '拱頂區靜止間隙 mm (0°)', '拱頂區可壓縮 mm (0°)', '拱頂區最差靜止間隙 mm (全轉向)', '拱頂區接觸姿態數', '姿態數']
table(H, rows); writecsv('arch_zone_split.csv', ['lod', 'wheel', 'end_zone_rest_clear_mm', 'end_zone_part', 'steer_deg_signed', 'arch_zone_max_compression_mm', 'arch_zone_rest_clear_mm', 'limiting_part'], csvrows)

# ---- mechanical
md.append('## F. 機械件\n')
rows = []
for lod in ('near', 'far'):
    for g in ('g1', 'g2', 'g3', 'g4'):
        x = mech['huracan_' + lod][g]
        c = x['caliperVsBody']
        line = [lod, W[g], c['poses'], c['hitPoses'], c['firstHitBumpMm'], c['restHits'], x['caliperVsWheelRestPairs'], x['wheelVsBodyRestPairs']]
        if ms:
            m = ms['huracan_' + lod][g]
            line += [m['poses'], m['hitPoses']]
        rows.append(line)
H = ['LOD', '車輪', '卡鉗-車身姿態數', '卡鉗-車身接觸姿態數', '卡鉗首次碰車身壓縮 mm', '卡鉗靜止碰車身對數', '卡鉗-旋轉件靜止相交對數', '旋轉件-車身靜止相交對數']
if ms: H += ['旋轉件掃掠姿態數', '旋轉件(非輪胎)對固定件接觸姿態數']
table(H, rows); writecsv('mechanical.csv', H, rows)

(D / 'tables.md').write_text('\n'.join(md))
print('\n'.join(md))
