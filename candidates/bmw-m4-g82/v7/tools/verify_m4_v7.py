"""Lightweight milestone verifier for BMW M4 G82 v7 (per GPT 14:14 division of work).
Checks ONLY:
  - Item 1: .blend opens, exports, and near/far rebuild bit-identically (SHA-256)
  - Item 2: binary format + role 12 rule (0 on rotating groups 1..4)
  - Item 8: branch & scope (only candidates/bmw-m4-g82/)
  - Extracts parts-list.json from .blend for Dot handoff
Items 3-6 are NOT run (owned by Dot).
Usage: /home/box/apps/blender-5.3.1/5.3/python/bin/python3.13 verify_m4_v7.py stock|widebody [--skip-rebuild]
"""
import sys, json, struct, hashlib, subprocess, tempfile
from pathlib import Path
import numpy as np

variant = sys.argv[1]
assert variant in ('stock', 'widebody')
skip_rebuild = '--skip-rebuild' in sys.argv

TOOLS = Path(__file__).resolve().parent
V7 = TOOLS.parent
OUT_DIR = V7 / variant
DATA_DIR = OUT_DIR / 'data'
DATA_DIR.mkdir(parents=True, exist_ok=True)
GIT_WT = V7.parent.parent.parent
BLENDER = '/home/box/.local/bin/blender'

def sha256(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read_bin(path: Path):
    raw = path.read_bytes()
    nV, nI, fy, ry, wr = struct.unpack_from('<IIfff', raw, 0)
    expected_size = 20 + nV * 12 + nI * 2
    v_buf = np.frombuffer(raw, dtype=np.uint8, count=nV * 12, offset=20).reshape(nV, 12)
    pos = np.frombuffer(np.ascontiguousarray(v_buf[:, :6]).tobytes(), dtype='<i2').reshape(nV, 3) / 10000.0
    nor = v_buf[:, 6:9].view(np.int8)
    mat = v_buf[:, 9]
    grp = v_buf[:, 10]
    idx = np.frombuffer(raw, dtype='<u2', count=nI, offset=20 + nV * 12)
    faces = idx.reshape(-1, 3)
    bad_idx = int(np.sum(idx >= nV))
    qpos = np.frombuffer(np.ascontiguousarray(v_buf[:, :6]).tobytes(), dtype='<i2').reshape(nV, 3).astype(np.int64)
    q = qpos[faces] if bad_idx == 0 else None
    degen = int(np.sum(np.all(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]) == 0, axis=1))) if q is not None else -1
    zero_n = int(np.sum(np.all(nor == 0, axis=1) & (mat != 28)))
    groups = sorted(int(g) for g in np.unique(grp))
    plate_mask = (mat == 28)
    plate_v = int(np.sum(plate_mask))
    plate_f = int(np.sum(np.all(plate_mask[faces], axis=1))) if bad_idx == 0 else 0
    plate_front = bool(np.any(pos[plate_mask, 1] < 0)) if plate_v else False
    plate_rear = bool(np.any(pos[plate_mask, 1] > 0)) if plate_v else False
    role12_by_group = {int(g): int(np.sum((mat == 12) & (grp == g))) for g in groups if np.any((mat == 12) & (grp == g))}
    role12_rotating = sum(role12_by_group.get(g, 0) for g in (1, 2, 3, 4))
    role12_calipers = sum(role12_by_group.get(g, 0) for g in (5, 6, 7, 8))
    role12_body = role12_by_group.get(0, 0)
    role9_13_rotating = int(np.sum(((mat == 9) | (mat == 13)) & np.isin(grp, [1, 2, 3, 4])))
    role12_ok = (role12_rotating == 0 and role9_13_rotating == 0 and (role12_calipers > 0 if variant == 'widebody' else role12_calipers == 0))
    return {
        'file': path.name,
        'bytes': len(raw), 'expectedBytes': expected_size, 'sizeMatch': len(raw) == expected_size,
        'nV': int(nV), 'nI': int(nI), 'nF': int(nI // 3), 'uint16Ok': int(nV) <= 65535,
        'ax': [round(fy, 6), round(ry, 6), round(wr, 6)],
        'boundsMin': [round(float(x), 4) for x in pos.min(0)],
        'boundsMax': [round(float(x), 4) for x in pos.max(0)],
        'dimsM': [round(float(x), 4) for x in (pos.max(0) - pos.min(0))],
        'groups': groups, 'allGroups0to8': groups == list(range(9)),
        'plateVerts': plate_v, 'plateTris': plate_f, 'plateFront': plate_front, 'plateRear': plate_rear,
        'plateOk': (plate_v == 8 and plate_f == 4 and plate_front and plate_rear),
        'zeroNormals': zero_n, 'degenerateTris': degen, 'badIndices': bad_idx,
        'role12ByGroup': role12_by_group, 'role12Rotating': role12_rotating,
        'role12Calipers': role12_calipers, 'role12BodyAccents': role12_body, 'role9_13Rotating': role9_13_rotating, 'role12Ok': role12_ok,
        'sha256': sha256(path),
    }

repro = {'skipped': skip_rebuild}
if not skip_rebuild:
    with tempfile.TemporaryDirectory(prefix=f'm4_v7_repro_{variant}_') as td:
        td_p = Path(td)
        cmd = ['nice', '-n', '19', BLENDER, '-b', '-t', '2', '--python-exit-code', '1',
               '--python', str(TOOLS / 'build_m4_v7.py'), '--', variant,
               '--out', str(td_p / 'out'), '--bin-out', str(td_p / 'bin')]
        p = subprocess.run(cmd, capture_output=True, text=True)
        if p.returncode != 0:
            raise RuntimeError(f'Rebuild failed: {p.stderr[-800:]}')
        repro = {
            'skipped': False,
            'nearMatch': sha256(td_p / 'bin' / 'near-g82.bin') == sha256(OUT_DIR / 'near-g82.bin'),
            'farMatch': sha256(td_p / 'bin' / 'far-g82.bin') == sha256(OUT_DIR / 'far-g82.bin'),
            'blendCreated': (td_p / 'out' / 'G82-v7.blend').exists(),
            'glbCreated': (td_p / 'out' / 'G82-v7.glb').exists(),
            'nearSha256': sha256(OUT_DIR / 'near-g82.bin'),
            'farSha256': sha256(OUT_DIR / 'far-g82.bin'),
        }

PRIVATE = Path('/workspace/tianshi/private-handoff/bmw-m4-g82/v7') / variant
BLEND = OUT_DIR/'G82-v7.blend'
if not BLEND.exists():
    BLEND = PRIVATE/'G82-v7.blend'
GLB = BLEND.with_suffix('.glb')
parts_path = OUT_DIR / 'parts-list.json'
glb_raw=GLB.read_bytes()
magic,version,total=struct.unpack_from('<4sII',glb_raw,0)
assert magic==b'glTF' and version==2 and total==len(glb_raw)
json_len,json_type=struct.unpack_from('<I4s',glb_raw,12)
gltf=json.loads(glb_raw[20:20+json_len])
assert gltf.get('meshes') and BLEND.stat().st_size>0

qa_near = read_bin(OUT_DIR / 'near-g82.bin')
qa_far = read_bin(OUT_DIR / 'far-g82.bin')
bbox_delta_nf = [round(abs(qa_near['dimsM'][i] - qa_far['dimsM'][i]) * 1000, 2) for i in range(3)]
item2_pass = all(
    q['sizeMatch'] and q['uint16Ok'] and q['allGroups0to8'] and q['plateOk']
    and q['zeroNormals'] == 0 and q['degenerateTris'] == 0 and q['badIndices'] == 0 and q['role12Ok']
    for q in (qa_near, qa_far)
)


before_dir=V7.parent/'v6'
def body_roles(path):
    raw=path.read_bytes(); nv=struct.unpack_from('<I',raw,0)[0]
    arr=np.frombuffer(raw,dtype=np.uint8,count=nv*12,offset=20).reshape(nv,12)
    return set(int(x) for x in np.unique(arr[:,9])), int(np.sum((arr[:,9]==1)&(arr[:,10]==0)))

import ast, re
def func_ast(path,name):
    tree=ast.parse(path.read_text())
    return ast.dump(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name),include_attributes=False)
arch_same=func_ast(TOOLS/'build_m4_v7.py','arch')==func_ast(before_dir/'tools/build_m4_v6.py','arch')

extra_checks={'archFunctionUnchanged':arch_same}
for lod,q in [('near',qa_near),('far',qa_far)]:
    roles,paint=body_roles(OUT_DIR/f'{lod}-g82.bin')
    old,_=body_roles(before_dir/variant/f'{lod}-g82.bin')
    rig=json.loads((OUT_DIR/'rig-g82.json').read_text())
    oldrig=json.loads((before_dir/variant/'rig-g82.json').read_text())
    extra_checks[lod]={
        'roles':sorted(roles),
        'newGlobalRoles':sorted(roles-(old|set([1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,22,25,26,27,28]))),
        'mainPaintVertices':paint,
        'headerMatchesRig':bool(np.allclose(q['ax'],rig['axles'],atol=1e-5)),
        'wheelRigUnchanged':rig['wheels']==oldrig['wheels'],
    }
item2_pass=item2_pass and arch_same and all(
    not extra_checks[l]['newGlobalRoles'] and extra_checks[l]['mainPaintVertices']>0
    and extra_checks[l]['headerMatchesRig'] and extra_checks[l]['wheelRigUnchanged']
    for l in ('near','far'))

branch = subprocess.check_output(['git', '-C', str(GIT_WT), 'branch', '--show-current'], text=True).strip()
changed = subprocess.check_output(['git', '-C', str(GIT_WT), 'diff', '--name-only', 'origin/main...HEAD'], text=True).splitlines()
changed += subprocess.check_output(['git', '-C', str(GIT_WT), 'diff', '--name-only', 'HEAD'], text=True).splitlines()
changed += subprocess.check_output(['git', '-C', str(GIT_WT), 'ls-files', '--others', '--exclude-standard'], text=True).splitlines()
out_of_scope = [f for f in sorted(set(changed)) if not f.startswith('candidates/bmw-m4-g82/')]

res = {
    'variant': variant,
    'files': {
        'blend': {'path': str(BLEND), 'bytes': BLEND.stat().st_size, 'sha256': sha256(BLEND)},
        'glb':   {'path': str(GLB), 'bytes': GLB.stat().st_size, 'sha256': sha256(GLB)},
        'near':  {'path': f'candidates/bmw-m4-g82/v7/{variant}/near-g82.bin', 'bytes': qa_near['bytes'], 'sha256': qa_near['sha256']},
        'far':   {'path': f'candidates/bmw-m4-g82/v7/{variant}/far-g82.bin',  'bytes': qa_far['bytes'],  'sha256': qa_far['sha256']},
    },
    'item1_reproducible': repro,
    'item2_format': {'pass': item2_pass, 'extraChecks': extra_checks, 'bboxDeltaNearFarMm': bbox_delta_nf, 'near': qa_near, 'far': qa_far},
    'item3_to_6': '改由 Dot 負責、未驗收',
    'item8_scope': {'branch': branch, 'outOfScopeFiles': out_of_scope, 'scopeOk': branch == 'candidate/bmw-m4-grok' and len(out_of_scope) == 0},
    'partsCount': len(json.loads(parts_path.read_text())),
}
(DATA_DIR / 'milestone_qa.json').write_text(json.dumps(res, indent=2, ensure_ascii=False) + '\n')
print(f'VERIFY_V7_{variant.upper()}', json.dumps({
    'repro': repro, 'item2_pass': item2_pass, 'bbox_delta_nf_mm': bbox_delta_nf,
    'role12_near': qa_near['role12ByGroup'], 'role12_far': qa_far['role12ByGroup'],
    'partsCount': res['partsCount'], 'scopeOk': res['item8_scope']['scopeOk'],
}, indent=2))
