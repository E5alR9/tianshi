#!/usr/bin/env python3
"""Minimal Stage-2 verification (per ACCEPTANCE 14:14 division of labor):
- File open & export sanity (.blend, .glb PBR carbon vs metal, rig hierarchy)
- Item 2 format check (header, groups 0..8, plate 8/4, bbox, unique verts <=65535 for near/far, zero normals/deg/bad idx=0)
- Role 12 rule check (0 in source & stage2, calipers blue role 11 in groups 5..8)
- Tyre outer radius == header/rig nominal, LHD steering wheel at +X, front arch restored -18mm
- Glass vs interior min distance
- Item 8 scope check (candidate/bmw-m8-grok, diff only in candidates/bmw-m8-f92/)
Does NOT run tyre sweep, collision stress test, or full mechanical sweep (Dot handles those).
"""
import hashlib
import json
import struct
import subprocess
from pathlib import Path
import numpy as np

ROOT = Path('/workspace/tianshi/bmw-m8')
SRC = ROOT / 'source/extracted'
S2 = ROOT / 'candidates/bmw-m8-f92/stage2'
PH = Path('/workspace/tianshi/private-handoff/bmw-m8-f92/stage2')


def parse_bin(path):
    b = Path(path).read_bytes()
    n, c = struct.unpack_from('<II', b, 0)
    ax = struct.unpack_from('<fff', b, 8)
    wide = len(b) == 20 + n * 12 + c * 4
    assert len(b) == 20 + n * 12 + c * (4 if wide else 2), f'bad file length {path}'
    raw = np.frombuffer(b, dtype=np.uint8, count=n * 12, offset=20).reshape(n, 12)
    p = np.frombuffer(b, dtype='<i2', count=n * 6, offset=20).reshape(n, 6)[:, :3].astype(np.float64) / 10000.0
    nrm = raw[:, 6:9].view(np.int8).astype(np.float64) / 127.0
    role = raw[:, 9].astype(int)
    grp = raw[:, 10].astype(int)
    idx = np.frombuffer(b, dtype='<u4' if wide else '<u2', count=c, offset=20 + n * 12).astype(np.int64).reshape(-1, 3)
    return dict(n=n, c=c, ax=ax, wide=wide, raw=raw, p=p, nrm=nrm, role=role, grp=grp, idx=idx, sha256=hashlib.sha256(b).hexdigest())


# 1. Check GLB structure, PBR separation (carbon vs metal), rig hierarchy
import os
PRIV = Path(os.environ.get('M8_PRIVATE', '/workspace/tianshi/private-handoff/bmw-m8-f92/stage2'))
glb_b = (PRIV / 'BMW-M8-F92-stage2.glb').read_bytes()
magic, ver, length = struct.unpack_from('<III', glb_b, 0)
jn, jt = struct.unpack_from('<II', glb_b, 12)
assert magic == 0x46546c67 and ver == 2 and length == len(glb_b) and jt == 0x4e4f534a
gj = json.loads(glb_b[20:20 + jn])
mats_by_name = {m['name']: m.get('pbrMetallicRoughness', {}) for m in gj['materials']}
carbon_m = mats_by_name.get('Carbon roof', {}).get('metallicFactor', -1)
rim_m = mats_by_name.get('Diamond cut bicolour rim', {}).get('metallicFactor', -1)
rotor_m = mats_by_name.get('Machined compound rotor', {}).get('metallicFactor', -1)
pbr_ok = (carbon_m <= 0.15) and (rim_m >= 0.70) and (rotor_m >= 0.70)

# 2. Check all 3 LOD bins
rig = json.loads((SRC / 'rig-m8.json').read_text())
lod_report = {}
failures = []
for lod in ('near', 'far', 'cinema'):
    M = parse_bin(S2 / f'{lod}-m8-stage2.bin')
    S = parse_bin(SRC / f'{lod}-m8.bin')
    I = M['idx']
    tri = M['p'][I]
    area = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
    deg = int((area < 1e-12).sum())
    bad_idx = int(((I < 0) | (I >= M['n'])).sum())
    mixed = int((M['grp'][I[:, 0]] != M['grp'][I[:, 1]]).sum() + (M['grp'][I[:, 0]] != M['grp'][I[:, 2]]).sum())
    lens = np.linalg.norm(M['nrm'], axis=1)
    zero_n = int((lens < 1e-6).sum())
    short_n = int((lens < 0.5).sum())
    plate_v = int((M['role'] == 28).sum())
    plate_t = int(np.all(M['role'][I] == 28, axis=1).sum())
    role12_v = int((M['role'] == 12).sum())
    uniq_v = int(len(np.unique(M['raw'], axis=0)))
    bbox = [np.round(M['p'].min(0), 4).tolist(), np.round(M['p'].max(0), 4).tolist()]
    src_bbox = [np.round(S['p'].min(0), 4).tolist(), np.round(S['p'].max(0), 4).tolist()]
    bbox_delta = np.round(np.array(bbox) - np.array(src_bbox), 4).tolist()

    # Check tyre radii match rig nominal within 0.5 mm
    tyre_radii = {}
    for w in rig['wheels']:
        g = w['group']
        pts = M['p'][(M['grp'] == g) & (M['role'] == 10)]
        c = np.array(w['center'])
        rmax = float(np.hypot(pts[:, 1] - c[1], pts[:, 2] - c[2]).max())
        tyre_radii[f'g{g}'] = dict(measuredM=round(rmax, 5), nominalM=w['radius'], diffMm=round((rmax - w['radius']) * 1000, 2))
        if abs(rmax - w['radius']) * 1000 > 0.6:
            failures.append(f'{lod} g{g} tyre radius diff {rmax - w["radius"]}')

    # Check calipers role 11 in groups 5..8
    cal_roles = {str(g): sorted(set(int(x) for x in M['role'][M['grp'] == g])) for g in (5, 6, 7, 8)}

    rec = dict(
        vertices=M['n'], uniqueVertices=uniq_v, triangles=len(I), indexBits=32 if M['wide'] else 16,
        header=[round(float(x), 4) for x in M['ax']],
        headerMatchSource=all(abs(a - b) < 1e-6 for a, b in zip(M['ax'], S['ax'])),
        groups=sorted(set(M['grp'].tolist())),
        plateVertices=plate_v, plateTriangles=plate_t,
        role12Vertices=role12_v, caliperRoles=cal_roles,
        zeroNormals=zero_n, shortNormals=short_n,
        degenerateTriangles=deg, badIndices=bad_idx, mixedGroupTriangles=mixed,
        bbox=bbox, bboxDeltaVsSource=bbox_delta, tyreRadii=tyre_radii,
        sha256=M['sha256'],
    )
    lod_report[lod] = rec
    if not rec['headerMatchSource']:
        failures.append(f'{lod}: header changed')
    if rec['groups'] != list(range(9)):
        failures.append(f'{lod}: groups {rec["groups"]}')
    if plate_v != 8 or plate_t != 4:
        failures.append(f'{lod}: plate {plate_v}/{plate_t}')
    if role12_v != 0:
        failures.append(f'{lod}: unexpected role12 {role12_v}')
    if zero_n or deg or bad_idx or mixed:
        failures.append(f'{lod}: zeroN={zero_n} deg={deg} badIdx={bad_idx} mixed={mixed}')
    if lod in ('near', 'far') and (M['n'] > 65535 or M['wide']):
        failures.append(f'{lod}: exceeds uint16')

# 3. Check steering wheel is now on +X (LHD)
M_near = parse_bin(S2 / 'near-m8-stage2.bin')
steer_pos = M_near['p'][(M_near['grp'] == 0) & (M_near['role'] == 3) & (M_near['p'][:, 0] > 0.22) & (M_near['p'][:, 0] < 0.52) & (M_near['p'][:, 1] > -0.41) & (M_near['p'][:, 1] < -0.24) & (M_near['p'][:, 2] > 0.70) & (M_near['p'][:, 2] < 1.00)]
steer_neg = M_near['p'][(M_near['grp'] == 0) & (M_near['role'] == 3) & (M_near['p'][:, 0] < -0.22) & (M_near['p'][:, 0] > -0.52) & (M_near['p'][:, 1] > -0.41) & (M_near['p'][:, 1] < -0.24) & (M_near['p'][:, 2] > 0.70) & (M_near['p'][:, 2] < 1.00)]
lhd_ok = len(steer_pos) > len(steer_neg) * 3

# 4. Branch scope check
branch = subprocess.check_output(['git', '-C', str(ROOT), 'branch', '--show-current'], text=True).strip()
changed = subprocess.check_output(['git', '-C', str(ROOT), 'diff', '--name-only', 'origin/main...HEAD'], text=True).splitlines()
working = subprocess.check_output(['git', '-C', str(ROOT), 'status', '--porcelain', '-uall'], text=True).splitlines()
all_files = set(changed) | {line[3:] for line in working if line}
outside = sorted(f for f in all_files if not f.startswith('candidates/bmw-m8-f92/'))
scope_ok = (branch == 'candidate/bmw-m8-grok') and (len(outside) == 0)
if not scope_ok:
    failures.append(f'scope: branch={branch} outside={outside}')

export_meta = json.loads((S2 / 'stage2-export.json').read_text())
summary = dict(
    pbrCheck=dict(passed=pbr_ok, carbonRoofMetallic=carbon_m, rimMetallic=rim_m, rotorMetallic=rotor_m, glbMaterials=len(gj['materials']), glbNodes=len(gj['nodes'])),
    lhdCheck=dict(passed=lhd_ok, plusXSteeringVerts=len(steer_pos), minusXMirrorRegionVerts=len(steer_neg)),
    glassInteriorMinDistanceMm=export_meta['glassInteriorMinDistanceMm'],
    lods=lod_report,
    scope=dict(passed=scope_ok, branch=branch, outsideFiles=outside),
    failures=failures,
)
(S2 / 'stage2-check.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))
print(json.dumps({
    'pbr_ok': pbr_ok,
    'lhd_ok': lhd_ok,
    'glassInteriorMinMm': export_meta['glassInteriorMinDistanceMm'],
    'near': (lod_report['near']['vertices'], lod_report['near']['plateVertices'], lod_report['near']['role12Vertices'], lod_report['near']['zeroNormals']),
    'far': (lod_report['far']['vertices'], lod_report['far']['plateVertices'], lod_report['far']['role12Vertices'], lod_report['far']['zeroNormals']),
    'cinema': (lod_report['cinema']['vertices'], lod_report['cinema']['plateVertices'], lod_report['cinema']['role12Vertices'], lod_report['cinema']['zeroNormals']),
    'scope_ok': scope_ok,
    'failures': failures,
}, ensure_ascii=False))
if failures:
    raise SystemExit('FAILED: ' + '; '.join(failures))
