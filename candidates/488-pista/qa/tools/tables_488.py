#!/usr/bin/env python3
"""Build summary CSVs for REPORT.md from the sweep outputs.
Usage: /usr/bin/python3 tables_488.py"""
import csv, json
D = 'data/'
up = list(csv.DictReader(open(D + 'tyre_sweep.csv')))
dn = list(csv.DictReader(open(D + 'droop_sweep.csv')))
mech = list(csv.DictReader(open(D + 'mech_sweep.csv')))
prof = json.load(open(D + 'profile.json'))
RANGES = [('generic_pm220', 220), ('estimate_pm50', 50)]

def tyre_rows(lod, g):
    a = [r for r in up if r['lod'] == lod and r['wheel'] == g and int(r['compressionMm']) > 0]
    b = [r for r in dn if r['lod'] == lod and r['wheel'] == g]  # includes 0
    return a + b

out = []
for lod in ('near', 'far'):
    for g in ('g1', 'g2', 'g3', 'g4'):
        rows = tyre_rows(lod, g)
        rest = [r for r in rows if int(r['compressionMm']) == 0]
        for label, lim in RANGES:
            sub = [r for r in rows if abs(int(r['compressionMm'])) <= lim]
            hits = [r for r in sub if r['collision'] == '1']
            w = min(sub, key=lambda r: float(r['clearanceMm']))
            straight = [r for r in sub if float(r['steerDeg']) == 0]
            fh = [abs(int(r['compressionMm'])) for r in straight if r['collision'] == '1' and int(r['compressionMm']) > 0]
            out.append(dict(lod=lod, wheel=g, range=label, travelLimitMm=lim, poses=len(sub), collisionPoses=len(hits),
                            restStraightClearMm=[r['clearanceMm'] for r in rest if float(r['steerDeg']) == 0][0],
                            minRestClearOverSteerMm=min(float(r['clearanceMm']) for r in rest),
                            minClearMm=w['clearanceMm'], minAtSteerDeg=w['steerDeg'], minAtCompressionMm=w['compressionMm'], minPart=w['part'],
                            firstCollisionBumpStraightMm=min(fh) if fh else '',
                            hitSteerAnglesDeg=' '.join(str(x) for x in sorted(set(float(r['steerDeg']) for r in hits)))))
with open(D + 'clearance_summary.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
for r in out: print(r)

out = []
for lod in ('near', 'far'):
    for g in ('g1', 'g2', 'g3', 'g4'):
        sel = [r for r in mech if r['lod'] == lod and r['wheel'] == g]
        for label, lim in RANGES:
            sub = [r for r in sel if abs(int(r['compressionMm'])) <= lim]
            rb = [r for r in sub if int(r['rigidVsBodyPairs']) > 0]
            wc = [r for r in sub if int(r['wheelVsCaliperPairs']) > 0]
            kinds = {}
            for r in sub:
                for k, v in json.loads(r['kinds']).items(): kinds[k] = max(kinds.get(k, 0), v)
            top = sorted(kinds.items(), key=lambda kv: -kv[1])[:4]
            out.append(dict(lod=lod, wheel=g, range=label, travelLimitMm=lim, poses=len(sub), rigidVsBodyHitPoses=len(rb),
                            wheelVsCaliperHitPoses=len(wc),
                            firstRigidVsBodyAbsCompressionMm=min((abs(int(r['compressionMm'])) for r in rb), default=''),
                            restStraightRigidVsBody=[r['rigidVsBodyPairs'] for r in sel if r['compressionMm'] == '0' and r['steerDeg'] == '0.0'][0],
                            restStraightWheelVsCaliper=[r['wheelVsCaliperPairs'] for r in sel if r['compressionMm'] == '0' and r['steerDeg'] == '0.0'][0],
                            topKinds='; '.join(f'{k}:{v}' for k, v in top)))
with open(D + 'mechanical_summary.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
for r in out: print(r)

out = []
for key, v in prof.items():
    lod = key.split('_')[1]
    for g, x in v.items():
        for r in x['rows']:
            out.append(dict(lod=lod, wheel=g, angleDeg=r['angleDeg'], tyreRadiusMm=x['tyreRadiusMm'],
                            lipGapMm=r['lip']['gapMm'] if r['lip'] else '', lipPart=r['lip']['part'].split('|')[0] if r['lip'] else '',
                            wellGapMm=r['well']['gapMm'] if r['well'] else '', wellPart=r['well']['part'].split('|')[0] if r['well'] else ''))
with open(D + 'arch_profile.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
for lod in ('near', 'far'):
    for g in ('g1', 'g2', 'g3', 'g4'):
        t = [r for r in out if r['lod'] == lod and r['wheel'] == g and r['angleDeg'] == 90][0]
        print(lod, g, 'top lip', t['lipGapMm'], t['lipPart'], 'well', t['wellGapMm'])
