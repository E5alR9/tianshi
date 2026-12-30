#!/usr/bin/env bash
# Stage-1 acceptance for BMW M8 F92 measurement report.
# Default: reuse stored envelope. Pass --recompute to regenerate the 1 mm sweep.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
ROOT=/workspace/tianshi/bmw-m8
OUT=$ROOT/candidates/bmw-m8-f92
PY=/usr/bin/python3
cd "$ROOT"
RECOMPUTE=0
if [[ "${1:-}" == "--recompute" ]]; then RECOMPUTE=1; fi

echo "== rebuild plate candidates from source originals =="
$PY - <<'PY'
import hashlib, importlib.util, json, struct
from pathlib import Path
import numpy as np
ROOT=Path('/workspace/tianshi/bmw-m8')
spec=importlib.util.spec_from_file_location('m', ROOT/'candidates/bmw-m8-f92/tools/measure_stage1.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
SRC=ROOT/'source/extracted'
OUT=ROOT/'candidates/bmw-m8-f92'
tmp=OUT/'data'/'_rebuild'
tmp.mkdir(exist_ok=True)
ok=True
for lod in ('near','far','cinema'):
    dst=tmp/f'{lod}-m8-plate.bin'
    info=m.add_front_plate(SRC/f'{lod}-m8.bin', dst)
    delivered=OUT/'models'/f'{lod}-m8-plate.bin'
    same=dst.read_bytes()==delivered.read_bytes()
    print(lod, 'rebuild_match', same, 'sha', hashlib.sha256(delivered.read_bytes()).hexdigest())
    ok = ok and same
    src_sha=hashlib.sha256((SRC/f'{lod}-m8.bin').read_bytes()).hexdigest()
    print(lod, 'source_sha', src_sha)
if not ok:
    raise SystemExit('plate rebuild mismatch')
PY

if [[ "$RECOMPUTE" == "1" ]]; then
  echo "== recompute envelope =="
  $PY "$OUT/tools/measure_stage1.py"
else
  echo "== reuse stored envelope, no resweep =="
fi

echo "== format, envelope, scope checks =="
$PY - <<'PY'
import csv, json, struct, hashlib, subprocess
from pathlib import Path
import numpy as np
ROOT=Path('/workspace/tianshi/bmw-m8')
OUT=ROOT/'candidates/bmw-m8-f92'
SRC=ROOT/'source/extracted'

def parse(path):
    b=Path(path).read_bytes()
    n,c=struct.unpack_from('<II', b, 0)
    ax=struct.unpack_from('<fff', b, 8)
    wide=len(b)==20+n*12+c*4
    raw=np.frombuffer(b, dtype=np.uint8, count=n*12, offset=20).reshape(n,12)
    p=np.frombuffer(b, dtype='<i2', count=n*6, offset=20).reshape(n,6)[:,:3].astype(np.float64)/10000
    nrm=raw[:,6:9].view(np.int8).astype(np.float64)/127.0
    role=raw[:,9].astype(int); grp=raw[:,10].astype(int)
    idx=np.frombuffer(b, dtype='<u4' if wide else '<u2', count=c, offset=20+n*12).astype(np.int64).reshape(-1,3)
    return dict(n=n,c=c,ax=ax,wide=wide,p=p,nrm=nrm,role=role,grp=grp,idx=idx,b=b)

report={}
for lod in ('near','far','cinema'):
    M=parse(OUT/'models'/f'{lod}-m8-plate.bin')
    I=M['idx']
    plate_v=int((M['role']==28).sum())
    plate_t=int(np.all(M['role'][I]==28, axis=1).sum())
    lens=np.linalg.norm(M['nrm'], axis=1)
    deg=0
    tri=M['p'][I]
    area=np.linalg.norm(np.cross(tri[:,1]-tri[:,0], tri[:,2]-tri[:,0]), axis=1)
    deg=int((area<1e-12).sum())
    bad=int(((I<0)|(I>=M['n'])).sum())
    mixed=int((M['grp'][I[:,0]]!=M['grp'][I[:,1]]).sum()+(M['grp'][I[:,0]]!=M['grp'][I[:,2]]).sum())
    report[lod]=dict(
        vertices=M['n'], triangles=len(I), indexBits=32 if M['wide'] else 16,
        groups=sorted(set(M['grp'].tolist())),
        role12=int((M['role']==12).sum()),
        plateVertices=plate_v, plateTriangles=plate_t,
        zeroNormals=int((lens<1e-6).sum()),
        shortNormals=int((lens<0.5).sum()),
        degenerate=deg, badIndices=bad, mixedGroupTriangles=mixed,
        bbox=[np.round(M['p'].min(0),4).tolist(), np.round(M['p'].max(0),4).tolist()],
        sha256=hashlib.sha256(M['b']).hexdigest(),
        header=[round(float(x),4) for x in M['ax']],
    )
    print(lod, json.dumps(report[lod], ensure_ascii=False))

rig=json.loads((SRC/'rig-m8.json').read_text())
glb=(SRC/'BMW-M8-F92-original.glb').read_bytes()
gl=struct.unpack_from('<I',glb,12)[0]
gj=json.loads(glb[20:20+gl])
glb_calipers={}
for node in gj['nodes']:
    if 'caliper' in node.get('name','').lower():
        mats=[]
        if 'mesh' in node:
            for prim in gj['meshes'][node['mesh']]['primitives']:
                mat=gj['materials'][prim['material']]
                mats.append(dict(name=mat.get('name'),baseColorFactor=mat.get('pbrMetallicRoughness',{}).get('baseColorFactor')))
        g=node.get('extras',{}).get('gameGroup')
        glb_calipers[g]=dict(name=node.get('name'),materials=mats)

failures=[]
for lod in ('near','far','cinema'):
    M=parse(OUT/'models'/f'{lod}-m8-plate.bin')
    S=parse(SRC/f'{lod}-m8.bin')
    def role12(D):
        ids=np.flatnonzero(D['role']==12)
        return dict(
            vertices=int(len(ids)),
            triangles=int(np.any(D['role'][D['idx']]==12,axis=1).sum()),
            byGroup={str(int(g)):int((D['role'][ids]==12)[D['grp'][ids]==g].sum()) for g in sorted(set(D['grp'][ids].tolist()))},
            retainedOnBodyOrCalipers=int(np.isin(D['grp'][ids],[0,5,6,7,8]).sum()),
            misusedOnRotatingGroups=[dict(index=int(i),group=int(D['grp'][i]),position=np.round(D['p'][i],4).tolist()) for i in ids if 1<=int(D['grp'][i])<=4],
        )
    src12=S['role']==12
    kept=bool(M['n']>=S['n'] and np.array_equal(M['role'][:S['n']][src12],S['role'][src12]) and np.array_equal(M['grp'][:S['n']][src12],S['grp'][src12]))
    # Every original vertex and triangle must remain unchanged; only a front plate was appended.
    start_s=20+S['n']*12; start_m=20+M['n']*12
    index_bytes=(4 if S['wide'] else 2)*S['c']
    original_kept=bool(M['n']>=S['n'] and M['wide']==S['wide'] and
        M['b'][20:20+S['n']*12]==S['b'][20:20+S['n']*12] and
        M['b'][start_m:start_m+index_bytes]==S['b'][start_s:start_s+index_bytes])
    calipers=[]
    for w in rig['wheels']:
        g=w['caliperGroup']
        mask=M['grp']==g
        calipers.append(dict(group=g,rotatingGroup=w['group'],knuckle=w['knuckle'],
            roles={str(int(r)):int((mask&(M['role']==r)).sum()) for r in sorted(set(M['role'][mask].tolist()))},
            glb=glb_calipers.get(g)))
    report[lod].update(
        category='實測數據',
        sourceRole12=role12(S),
        candidateRole12=role12(M),
        role12Preserved=kept,
        originalGeometryPreserved=original_kept,
        role12Rule='正式版 6f4e82f 的 role 12 是固定橘紅金屬漆／清漆，不是錯誤。正確使用者保留；旋轉件 group 1–4 上誤用者只列出，本階段不改。',
        calipers=calipers,
        bboxDeltaM=np.round(np.array(report[lod]['bbox'])-np.array([S['p'].min(0),S['p'].max(0)]),4).tolist(),
    )
    raw=np.frombuffer(M['b'],dtype=np.uint8,count=M['n']*12,offset=20).reshape(M['n'],12)
    report[lod]['uniqueVertices']=int(len(np.unique(raw,axis=0)))
    if not (kept and original_kept):
        failures.append(lod+': original vertices or role 12 changed')
    D=report[lod]
    if D['plateVertices']!=8 or D['plateTriangles']!=4 or D['zeroNormals'] or D['degenerate'] or D['badIndices'] or D['mixedGroupTriangles']:
        failures.append(lod+': format error')
    if lod=='far' and (D['vertices']>65535 or D['indexBits']!=16):
        failures.append('far: uint16 limit exceeded')
    print(lod,'role12 source',D['sourceRole12']['vertices'],'candidate',D['candidateRole12']['vertices'],
          'preserved',kept,'rotating misuse',len(D['candidateRole12']['misusedOnRotatingGroups']),
          'original geometry preserved',original_kept)
    for c in calipers:
        print(lod,'caliper',json.dumps(c,ensure_ascii=False))

summary=json.loads((OUT/'data/stage1-summary.json').read_text())
for v,d in summary['suggestions'].items():
    if d.get('suggestedDroopMm') is not None:
        failures.append(v+': unsupported droop recommendation')
    if d.get('categories',{}).get('suggestedCompressionMm')!='暫定工程基線':
        failures.append(v+': missing provisional category')
if summary.get('progressiveBumpStop',{}).get('category')!='暫定工程基線':
    failures.append('bump-stop category missing')
text=(OUT/'REPORT.md').read_text()
for required in ['實測數據','暫定工程基線','官方規格','只是通用掃掠範圍','M8 不自己指定車隊編號','由 Dot 獨立驗證']:
    if required not in text:
        failures.append('REPORT missing: '+required)
for old in ['physics0 懸吊行程上限','physics0 的 0.22 m']:
    if old in text:
        failures.append('REPORT outdated wording: '+old)
for name in ['stage1-envelope.csv','normals-short.csv']:
    with (OUT/'data'/name).open() as f:
        if any(r.get('category')!='實測數據' for r in csv.DictReader(f)):
            failures.append(name+': missing category')

rows=list(csv.DictReader(open(OUT/'data/stage1-envelope.csv')))
print('envelope_rows', len(rows))
base=json.loads((ROOT/'inventory/m2-adapted-baseline.json').read_text())
for lod in ('near','far'):
    full=base['lods'][lod]['full']
    print('baseline', lod, 'full', full)

mech=json.loads((ROOT/'inventory/mechanical-glb-crosscheck.json').read_text())
print('mechanical_pairs', len(mech), sorted(mech))

# branch scope
st=subprocess.check_output(['git','-C',str(ROOT),'status','--porcelain'], text=True)
print('git_status:')
print(st)
branch=subprocess.check_output(['git','-C',str(ROOT),'branch','--show-current'], text=True).strip()
print('branch', branch)
(OUT/'data/acceptance-format.json').write_text(json.dumps(report, indent=2))
changed=subprocess.check_output(['git','-C',str(ROOT),'diff','--name-only','origin/main...HEAD'],text=True).splitlines()
working=subprocess.check_output(['git','-C',str(ROOT),'status','--porcelain','-uall'],text=True).splitlines()
changed += [line[3:] for line in working]
outside=sorted(set(f for f in changed if not f.startswith('candidates/bmw-m8-f92/')))
if branch!='candidate/bmw-m8-grok' or outside:
    failures.append('scope: '+str(dict(branch=branch,outside=outside)))
temps=OUT/'data'/'_rebuild'
for f in temps.iterdir():
    f.unlink()
temps.rmdir()
print('item 1:', '不適用（本階段不從來源完整重建原始模型）；車牌候選重建逐位元相同')
print('item 2:', '通過' if not any('format' in f or 'role 12' in f or 'uint16' in f for f in failures) else '未通過',
      'role 12 依新規則檢查是否保留及使用位置，不要求為 0')
print('item 3:', '沿用已存掃掠，未重算')
print('item 4:', '未通過' if mech else '無靜態機械相交', '機械相交',len(mech),'組，列為第二階段第一優先')
print('item 5:', '已對照實測數據、暫定工程基線與官方規格')
print('item 6:', '不適用（測量階段，未載入遊戲）')
print('item 7:', '不適用（測量階段，未修改外觀）')
print('item 8:', '通過' if branch=='candidate/bmw-m8-grok' and not outside else '未通過')
if failures:
    raise SystemExit('; '.join(failures))

PY
echo "== done =="
