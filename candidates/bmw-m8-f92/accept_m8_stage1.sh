#!/usr/bin/env bash
# Stage-1 acceptance for BMW M8 F92 measurement report.
# Default: reuse stored envelope. Pass --recompute to regenerate the 1 mm sweep.
set -euo pipefail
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
PY
echo "== done =="
