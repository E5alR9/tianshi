#!/usr/bin/env python3
"""Repair only zero normals in the decoded KAIRO S6 TA far mesh, then verify."""
import sys, csv, json, hashlib, subprocess, tempfile, struct
sys.dont_write_bytecode=True
from pathlib import Path
import numpy as np
from format_check import parse

ROOT=Path(__file__).resolve().parents[1]
REPO=ROOT.parents[1]
OUT=ROOT/'fixed'
ORIGINAL='2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea'

def sha(b):return hashlib.sha256(b).hexdigest()
def unit(v):
 l=np.linalg.norm(v)
 if l<1e-12:raise RuntimeError('Cannot determine normal')
 return v/l

def repair(M):
 p=M['p'];F=M['idx'].reshape(-1,3);n=M['normals']
 zero=np.flatnonzero(~n.any(axis=1))
 out=bytearray(M['b']);rows=[]
 T=p[F];cr=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0])
 for i in zero:
  i=int(i)
  if M['m'][i]==28 or M['g'][i]!=0 or p[i,0]!=0:
   raise RuntimeError(f'Unexpected zero-normal vertex {i}')
  faces=np.flatnonzero((F==i).any(axis=1))
  if not len(faces):raise RuntimeError(f'Unused vertex {i}')
  # Sign-independent area-weighted average: each centre vertex is shared by
  # opposite sides of a thin strip, so a direct vector sum cancels.
  tensor=np.zeros((3,3))
  for f in faces:
   if np.any(M['m'][F[f]]!=M['m'][i]) or np.any(M['g'][F[f]]!=M['g'][i]):
    raise RuntimeError(f'Unexpected adjacent material or group at {i}')
   a=float(np.linalg.norm(cr[f]))
   if a==0:raise RuntimeError(f'Degenerate face {f}')
   u=cr[f]/a
   tensor+=a*np.outer(u,u)
  vals,vecs=np.linalg.eigh(tensor)
  v=vecs[:,-1].copy()
  v[0]=0.0  # Mirror symmetry at x=0, also seen in the near LOD.
  v=unit(v)
  outward=p[i]-np.array([0.0,0.0,.45])
  if np.dot(v,outward)<0:v=-v
  q=np.rint(v*127).astype(np.int8)
  off=20+12*i+6
  out[off:off+3]=q.tobytes()
  rows.append(dict(vertex=i,role=int(M['m'][i]),group=int(M['g'][i]),
   old_normal='0 0 0',new_nx=int(q[0]),new_ny=int(q[1]),new_nz=int(q[2]),
   adjacent_faces=len(faces),
   min_abs_dot_adjacent=round(min(abs(float(unit(q.astype(float))@unit(cr[f]))) for f in faces),6)))
 return bytes(out),rows

def verify(src,dst,shared_before):
 A=parse(src);B=parse(dst);a=A['b'];b=B['b']
 assert len(a)==len(b)
 assert sha(a)==ORIGINAL
 za=np.flatnonzero(~A['normals'].any(1))
 zb=np.flatnonzero(~B['normals'].any(1))
 allowed=np.zeros(len(a),bool)
 for i in za:
  off=20+12*int(i)+6
  allowed[off:off+3]=True
 diff=np.frombuffer(a,np.uint8)!=np.frombuffer(b,np.uint8)
 changed_vertices=np.flatnonzero((A['raw']!=B['raw']).any(1))
 end=20+12*A['n']
 plate=A['m']==28
 wheels=(A['g']!=0)
 cal=(A['g']>=5)&(A['g']<=8)
 lengths=np.linalg.norm(B['normals'][za].astype(float),axis=1)/127
 result=dict(
  car_slot=20,mesh='media/far20.bin',
  original_sha256=sha(a),fixed_sha256=sha(b),bytes=len(b),
  vertices=B['n'],index_count=B['c'],index_type='uint32' if B['width']==4 else 'uint16',
  zero_normals_before=int(len(za)),zero_normals_after=int(len(zb)),
  changed_vertices=int(len(changed_vertices)),changed_bytes=int(diff.sum()),
  changed_bytes_outside_original_zero_normals=int((diff&~allowed).sum()),
  header_unchanged=a[:20]==b[:20],
  positions_unchanged=bool(np.array_equal(A['raw'][:,:6],B['raw'][:,:6])),
  indices_unchanged=a[end:]==b[end:],
  material_roles_unchanged=bool(np.array_equal(A['m'],B['m'])),
  groups_unchanged=bool(np.array_equal(A['g'],B['g'])),
  extra_byte11_unchanged=bool(np.array_equal(A['raw'][:,11],B['raw'][:,11])),
  plate_uv_unchanged=bool(np.array_equal(A['raw'][plate],B['raw'][plate])),
  all_wheels_unchanged=bool(np.array_equal(A['raw'][wheels],B['raw'][wheels])),
  calipers_unchanged=bool(np.array_equal(A['raw'][cal],B['raw'][cal])),
  existing_nonzero_normals_unchanged=bool(np.array_equal(A['normals'][A['normals'].any(1)],B['normals'][A['normals'].any(1)])),
  repaired_normal_length_range=[round(float(lengths.min()),6),round(float(lengths.max()),6)],
  bbox_change_mm=(np.abs(np.array(bb2(A))-np.array(bb2(B)))*1000).max().item(),
  bad_indices=int(((B['idx']<0)|(B['idx']>=B['n'])).sum()),
  shared_files_sha256={k:sha((REPO/k).read_bytes()) for k in shared_before},
 )
 result['shared_files_unchanged']=result['shared_files_sha256']==shared_before
 checks=[result['zero_normals_before']==65,result['zero_normals_after']==0,
  np.array_equal(changed_vertices,za),result['changed_bytes_outside_original_zero_normals']==0,
  result['bad_indices']==0,np.all((lengths>.99)&(lengths<1.01))]
 checks += [v for v in result.values() if isinstance(v,bool)]
 assert all(checks),result
 result['passed']=True
 return result

def bb2(M):return [M['p'].min(0).tolist(),M['p'].max(0).tolist()]

def main():
 OUT.mkdir(exist_ok=True)
 shared=['Mesh-4.bin','Start-20.bin','packages.js','index.html']
 before={k:sha((REPO/k).read_bytes()) for k in shared}
 with tempfile.TemporaryDirectory() as t:
  subprocess.run(['node',str(ROOT/'tools/extract.mjs'),str(REPO),t],check=True,stdout=subprocess.DEVNULL)
  src=Path(t)/'far.bin';dst=OUT/'far20.bin'
  if len(sys.argv)<2 or sys.argv[1]!='--verify':
   M=parse(src)
   assert sha(M['b'])==ORIGINAL
   data,rows=repair(M)
   dst.write_bytes(data)
   with open(OUT/'far20_normals.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
   result=verify(src,dst,before)
   (OUT/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
  else:
   result=verify(src,dst,before)
 print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
