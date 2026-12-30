#!/usr/bin/env python3
"""Add category labels to existing stage-1 data without recomputing any sweep."""
import csv
import io
import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1]
DATA = OUT / 'data'
DROOP = '掃掠範圍內沒有接觸；真實下跳行程待定，要等 GPT/Dot 提供'
CATEGORIES = {
    'measured': '實測數據',
    'recommended': '暫定工程基線',
    'official': '官方規格',
    'photo': '暫定工程基線（照片估算，非正式規格）',
}
SWEEP_NOTE = '±220 mm 只是通用掃掠範圍，不是真實懸吊行程。'

def load(name):
    return json.loads((DATA / name).read_text())

def save(name, obj):
    (DATA / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2))

def apply():
    s = load('stage1-summary.json')
    s['dataCategories'] = {
        'geometryPlateNormalsRestoredVertices': CATEGORIES['measured'],
        'suggestions.measuredContactLimits': CATEGORIES['measured'],
        'suggestions.suggestedCompressionAndMargin': CATEGORIES['recommended'],
        'progressiveBumpStop': CATEGORIES['recommended'],
        'photo': CATEGORIES['photo'],
        'officialSpecs': '官方規格見 REPORT.md，附出處',
    }
    s['bumpRangeNote'] = SWEEP_NOTE
    s['marginCategory'] = CATEGORIES['recommended']
    s['photo']['category'] = CATEGORIES['photo']
    s['photo']['method'] = s['photo']['method'].replace('作為工程估計。', '作為暫定工程基線（照片估算）。')
    s['suspension'] = {'actualTravel': '待定，要等 GPT/Dot 提供'}
    for v in s['suggestions'].values():
        v['categories'] = {
            'minMaxCompressionMm': CATEGORIES['measured'],
            'minMaxDroopMm': CATEGORIES['measured'],
            'suggestedCompressionMm': CATEGORIES['recommended'],
            'marginMm': CATEGORIES['recommended'],
        }
        v['suggestedDroopMm'] = None
        v['droopRecommendation'] = DROOP
        v.pop('physics0TravelLimitMm', None)
        v['genericSweepRangeMm'] = [-220, 220]
        v['steeringCategory'] = '引擎轉向取樣範圍，不是官方規格'
    s['progressiveBumpStop']['category'] = CATEGORIES['recommended']
    s['progressiveBumpStop']['note'] = '暫定工程基線，非官方。緩衝塊在建議行程前開始漸進介入，到建議行程時限制繼續壓縮。'
    s['fleetAssignment'] = 'M8 不自己指定車隊編號，等獨立驗收後再分配'
    s['sharedPhysics'] = '共用物理不改，由 Dot 獨立驗證'
    save('stage1-summary.json', s)

    e = load('stage1-envelope.json')
    for lod in ('near', 'far'):
        e[lod]['category'] = CATEGORIES['measured']
        e[lod]['sweepRangeNote'] = SWEEP_NOTE
        for variant in e[lod]['variants'].values():
            for rows in variant['dynamic'].values():
                for row in rows:
                    row['category'] = CATEGORIES['measured']
                    d = row['firstDroopContact']
                    if not d.get('contact'):
                        d['note'] = DROOP
    save('stage1-envelope.json', e)

    for name in ('stage1-envelope.csv', 'normals-short.csv'):
        p = DATA / name
        raw = p.read_bytes()
        text = raw.decode()
        rows = list(csv.DictReader(io.StringIO(text, newline='')))
        fields = list(rows[0].keys())
        # Preserve original CSV bytes for existing columns.
        lines = text.splitlines(keepends=True)
        if 'category' not in fields:
            out = []
            for i, line in enumerate(lines):
                content = line.rstrip('\r\n')
                ending = line[len(content):]
                out.append(content + ',' + ('category' if i == 0 else CATEGORIES['measured']) + ending)
            p.write_bytes(''.join(out).encode())

    n = load('normals-short.json')
    for v in n.values():
        v['category'] = CATEGORIES['measured']
    save('normals-short.json', n)

if __name__ == '__main__':
    apply()
