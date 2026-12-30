#!/usr/bin/env python3
"""Turn data/*.json into CSV tables. Usage: python3 make_tables.py"""
import csv, json
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
D = ROOT / 'data'
env = json.loads((D / 'envelope.json').read_text())
prof = json.loads((D / 'profile.json').read_text())
split = json.loads((D / 'orbit_split.json').read_text())
W = {'g1': 'FL', 'g2': 'FR', 'g3': 'RL', 'g4': 'RR'}

with open(D / 'dynamic_envelope.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['mesh', 'lod', 'wheel', 'steer_deg_signed', 'max_compression_before_contact_mm', 'clearance_at_rest_mm', 'limiting_part', 'limiting_angle_deg'])
    for key, v in env.items():
        car, mesh, lod = key.split('_')
        for g, x in v.items():
            for r in x['rows']:
                lim = r['limiting'] or {}
                w.writerow([f'{car}_{mesh}', lod, W[g], round(r['steerDeg'] * r['yawSign'], 2), r['maxCompressionMm'] if r['maxCompressionMm'] is not None else 'contact_at_rest',
                            r['restClearMm'], (lim.get('part') or '').split('|')[0], lim.get('angleDeg', '')])

with open(D / 'static_profile.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['mesh', 'lod', 'wheel', 'angle_deg', 'lip_gap_mm', 'lip_height_above_centre_mm', 'lip_part', 'well_gap_mm', 'well_part'])
    for key, v in prof.items():
        car, mesh, lod = key.split('_')
        for g, x in v.items():
            for r in x['rows']:
                lip = r['lip'] or {}; well = r['well'] or {}
                w.writerow([f'{car}_{mesh}', lod, W[g], r['angleDeg'], lip.get('gapMm', ''), lip.get('heightAboveCentreMm', ''), (lip.get('part') or '').split('|')[0],
                            well.get('gapMm', ''), (well.get('part') or '').split('|')[0]])

with open(D / 'orbit_arch_zone.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['mesh', 'lod', 'wheel', 'end_zone_rest_clear_mm', 'end_zone_part', 'steer_deg_signed', 'arch_zone_max_compression_mm', 'arch_zone_rest_clear_mm', 'limiting_part'])
    for key, v in split.items():
        car, mesh, lod = key.split('_')
        for g, x in v.items():
            for r in x['rows']:
                lim = r['limiting'] or {}
                w.writerow([f'{car}_{mesh}', lod, W[g], x['endZoneRestClearMm'], (x['endZonePart'] or '').split('|')[0], round(r['steerDeg'] * r['yawSign'], 2),
                            r['archMaxCompressionMm'] if r['archMaxCompressionMm'] is not None else 'not_cleared_within_-80mm_droop', r['archRestClearMm'], (lim.get('part') or '').split('|')[0]])
print('csv written')
