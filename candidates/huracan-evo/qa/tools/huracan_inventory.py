#!/usr/bin/env python3
"""Inventory of Huracan EVO (car id 13) assets and references in the repo, plus dimension comparison.
Usage: python3 tools/huracan_inventory.py <repo_root> data/inventory.json
"""
import json, sys, re, struct, hashlib
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from format_qa import parse
repo = Path(sys.argv[1]); out = Path(sys.argv[2])
QA = HERE.parent

# car list from track.js
tj = (repo / 'track.js').read_text()
entries = re.findall(r"^ \['([^']*)','([^']*)','([^']*)','([^']*)'", tj, re.M)
car = None
for i, e in enumerate(entries):
    if 'HURAC' in e[0]:
        car = dict(index=i, name=e[0], id=e[1], style=e[2], drive=e[3], displayPosition=f'{i+1} / {len(entries)}')

pkg = (repo / 'packages.js').read_text()
manifest = {}
for m in re.finditer(r'"(media/[^"]*13[^"]*)":\["([^"]+)",(\d+),(\d+)\]', pkg):
    manifest[m.group(1)] = dict(package=m.group(2), offset=int(m.group(3)), bytes=int(m.group(4)))

refs = []
for f in ['game.js', 'engine.js', 'lounge.js', 'track.js', 'world.js', 'practice-worker.js', 'coach.vert', 'coach.frag', 'index.html']:
    p = repo / f
    if not p.exists():
        continue
    for ln, line in enumerate(p.read_text(errors='ignore').splitlines(), 1):
        for pat, why in ((r'HURAC', 'carlist entry'),
                         (r'ID13/19|id!==13&&id!==19', 'car id 13 special case'),
                         (r'CUSTOM_RIM_IDS=new Set\(\[[^\]]*\b13\b', 'custom rim support list')):
            if re.search(pat, line):
                j = max(0, (re.search(pat, line).start()) - 90)
                refs.append(dict(file=f, line=ln, why=why, excerpt=line[j:j + 220].strip()))
                break

# official specs: Lamborghini Huracan EVO press kit (thenewsmarket.com/Previews/lamb/DocumentAssets/529455_v3.pdf)
OFF = dict(length=4520, width=1933, widthMirrors=2236, height=1165, wheelbase=2620, trackFront=1668, trackRear=1620,
           tyreFront='245/30 R20', tyreRear='305/30 R20', rimFront='8.5J x 20 ET42', rimRear='11J x 20 ET40')
def tyre_d(w, a, rim): return rim * 25.4 + 2 * w * a / 100
OFF['tyreDiaFront'] = round(tyre_d(245, 30, 20), 1); OFF['tyreDiaRear'] = round(tyre_d(305, 30, 20), 1)

def dims(path):
    M = parse(path); P = M['p']; body = M['g'] == 0
    lo, hi = P.min(0), P.max(0)
    # mirrors: body vertices outside the body half-width and located at the mirror station (y -0.9..-0.6, z > 0.8)
    mir = body & (np.abs(P[:, 0]) > 0.9685) & (P[:, 1] > -0.95) & (P[:, 1] < -0.55) & (P[:, 2] > 0.80)  # exterior mirrors
    width_no_mirror = float(np.abs(P[body & ~mir, 0]).max() * 2)
    r = dict(lengthMm=round(float(hi[1] - lo[1]) * 1000, 1), widthInclMirrorsMm=round(float(hi[0] - lo[0]) * 1000, 1),
             widthExclMirrorsMm=round(width_no_mirror * 1000, 1), heightMm=round(float(hi[2]) * 1000, 1),
             bodyMinZMm=round(float(P[body, 2].min()) * 1000, 1))
    for g, key in ((1, 'Front'), (3, 'Rear')):
        tv = P[(M['g'] == g) & (M['m'] == 10)]
        cx = float((tv[:, 0].min() + tv[:, 0].max()) / 2)
        cy = float((tv[:, 1].min() + tv[:, 1].max()) / 2); cz = float((tv[:, 2].min() + tv[:, 2].max()) / 2)
        r['track' + key + 'Mm'] = round(abs(cx) * 2000, 1)
        r['tyreWidth' + key + 'Mm'] = round(float(tv[:, 0].max() - tv[:, 0].min()) * 1000, 1)
        r['tyreDia' + key + 'Mm'] = round(float(np.hypot(tv[:, 1] - cy, tv[:, 2] - cz).max()) * 2000, 1)
        r['wheelCentreY' + key] = round(cy, 4)
    r['widthExclMirrorsInclRearLowerTrimMm'] = r['widthExclMirrorsMm']
    side = body & ~mir & (P[:, 2] > 0.25)
    r['bodyWidthMainSideMm'] = round(float(np.abs(P[side, 0]).max() * 2) * 1000, 1)
    r['wheelbaseMm'] = round(abs(r['wheelCentreYFront'] - r['wheelCentreYRear']) * 1000, 1)
    return r

res = dict(car=car, manifest=manifest, references=refs, official=OFF,
           officialSource='Lamborghini Huracan EVO press kit (preview.thenewsmarket.com/Previews/lamb/DocumentAssets/529455_v3.pdf), DIMENSIONS section; rim offsets ET42/ET40 from wheel-size.com / Lamborghini Talk fitment guide (third-party)',
           model={lod: dims(QA / 'meshes' / f) for lod, f in (('near', 'car13-near.bin'), ('far', 'far13-far.bin'))})
out.write_text(json.dumps(res, indent=1, ensure_ascii=False))
print(json.dumps(res['car'], ensure_ascii=False)); print(json.dumps(manifest, ensure_ascii=False))
for x in refs: print(x['file'], x['line'], x['why'], '|', x['excerpt'][:150])
for lod, d in res['model'].items(): print(lod, d)
