#!/usr/bin/python3
"""Apply deterministic lightweight CORSA DUE fixes to the extracted baseline."""
import argparse, collections, hashlib, json, struct
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parent.parent
DT=np.dtype([('p','<i2',(3,)),('n','i1',(3,)),('role','u1'),('group','u1'),('spare','u1')])

def read(path):
 b=Path(path).read_bytes()
 n,c=struct.unpack_from('<II',b,0)
 stride=(len(b)-20-12*n)//c
 if stride!=2 or c%3:raise ValueError('Expected uint16 triangle mesh')
 v=np.frombuffer(b,DT,n,20).copy()
 idx=np.frombuffer(b,'<u2',c,20+12*n).astype(np.int64).reshape(-1,3)
 if idx.min()<0 or idx.max()>=n:raise ValueError('Bad index')
 return b,v,idx

def crosses(v,idx):
 p=v['p'].astype(np.float64)/10000
 t=p[idx]
 return np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])

def unit(a):
 a=np.asarray(a,dtype=float);l=np.linalg.norm(a)
 return a/l if l>1e-15 else np.zeros(3)

def counts(b,v,idx):
 cr=crosses(v,idx)
 roles=v['role'][idx[:,0]]
 return dict(
  vertices=int(len(v)),triangles=int(len(idx)),bytes=len(b),index_type='uint16',
  role12_vertices=int((v['role']==12).sum()),role12_triangles=int((roles==12).sum()),
  role12_vertices_by_group={str(int(g)):int(((v['role']==12)&(v['group']==g)).sum()) for g in np.unique(v['group'][v['role']==12])},
  zero_normals=int((np.all(v['n']==0,axis=1)&(v['role']!=28)).sum()),
  degenerate_triangles=int((np.linalg.norm(cr,axis=1)<1e-10).sum()),
  plate_vertices=int((v['role']==28).sum()),plate_triangles=int((roles==28).sum()),
  role_vertices={str(int(r)):int((v['role']==r).sum()) for r in np.unique(v['role'])},
  role_triangles={str(int(r)):int((roles==r).sum()) for r in np.unique(roles)},
  role12_triangles_by_group={str(g):int(((roles==12)&(v['group'][idx[:,0]]==g)).sum()) for g in range(9)},
  assembly_triangles_by_group={str(g):{str(int(r)):int(((roles==r)&(v['group'][idx[:,0]]==g)).sum()) for r in np.unique(roles[v['group'][idx[:,0]]==g])} for g in range(1,9)},
  groups=sorted(int(g) for g in np.unique(v['group'])),
  bounds_int=[v['p'].min(0).astype(int).tolist(),v['p'].max(0).astype(int).tolist()],
  sha256=hashlib.sha256(b).hexdigest())

def fix(path):
 b,v,idx=read(path)
 before=counts(b,v,idx)
 original=v.copy();original_idx=idx.copy()
 # Release 6f4e82f: role 12 is fixed orange-red metallic paint with clearcoat.
 # Preserve fixed calipers (groups 5-8) and original fixed body details,
 # including the red seatbelts. Only replace it on rotating wheel parts.
 rotating=[]
 for j in np.flatnonzero(v['role']==12):
  g=int(v['group'][j])
  if 1<=g<=4:
   neighbours=np.unique(idx[np.any(idx==j,axis=1)])
   neighbours=[int(k) for k in neighbours if int(v['role'][k]) not in (10,12,28)]
   choices=collections.Counter(int(original['role'][k]) for k in neighbours)
   new=min(choices,key=lambda r:(-choices[r],r)) if choices else 7
   v['role'][j]=new
   rotating.append(dict(vertex=int(j),group=g,role=new))
 # Every fixed caliper group must correspond to its own wheel.
 for g in range(5,9):
  p=v['p'][v['group']==g].astype(float)/10000
  if not len(p):raise ValueError(f'Missing caliper group {g}')
  w=g-4
  if not np.all(p[:,0]<0 if w%2 else p[:,0]>0):raise ValueError('Caliper on wrong side')
  if not np.all(p[:,1]<0 if w<=2 else p[:,1]>0):raise ValueError('Caliper on wrong axle')

 cr=crosses(v,idx)
 deg=np.linalg.norm(cr,axis=1)<1e-10
 # Every baseline degenerate triangle has two coincident positions.
 # Remove only such zero-area triangles; never move visible vertices.
 idx=idx[~deg].copy()
 removed=[int(i) for i in np.flatnonzero(deg)]
 cr=crosses(v,idx)
 initial_idx=idx.copy()

 zero=np.flatnonzero(np.all(original['n']==0,axis=1)&(original['role']!=28))
 incident=collections.defaultdict(list)
 zs=set(int(j) for j in zero)
 for i,t in enumerate(idx):
  for j in t:
   if int(j) in zs:incident[int(j)].append(i)

 added=[]
 split=[]
 methods=collections.Counter()
 for jj in zero:
  j=int(jj)
  faces=sorted(incident[j],key=lambda i:(-float(np.linalg.norm(cr[i])),i))
  # Orient each face consistently with its existing neighbouring normals.
  oriented={}
  for i in faces:
   f=cr[i].copy()
   neigh=sum((original['n'][int(k)].astype(float) for k in initial_idx[i] if int(k)!=j),np.zeros(3))
   if np.dot(f,neigh)<0:f=-f
   oriented[i]=f
  total=sum((oriented[i] for i in faces),np.zeros(3))
  weight=sum(float(np.linalg.norm(oriented[i])) for i in faces)
  if weight>0 and np.linalg.norm(total)>=.25*weight:
   clusters=[[i for i in faces]]
  elif faces:
   # Opposite shading directions meet at this vertex: preserve both by splitting.
   clusters=[]
   for i in faces:
    f=unit(oriented[i])
    best=None;score=-2.
    for ci,c in enumerate(clusters):
     d=float(np.dot(f,unit(sum((oriented[k] for k in c),np.zeros(3)))))
     if d>score:best=ci;score=d
    if best is not None and score>=0:clusters[best].append(i)
    else:clusters.append([i])
  else:
   clusters=[[]]

  for ci,c in enumerate(clusters):
   f=sum((oriented[i] for i in c),np.zeros(3))
   method='incident faces'
   if np.linalg.norm(f)<1e-15:
    f=sum((original['n'][int(k)].astype(float) for i in c for k in initial_idx[i]),np.zeros(3))
    method='neighbours'
   if np.linalg.norm(f)<1e-15:
    raise ValueError(f'Cannot reconstruct normal for vertex {j}')
   encoded=np.rint(unit(f)*127).astype(np.int8)
   if not np.any(encoded):raise ValueError('Zero encoded normal')
   methods[method]+=1
   if ci==0:v['n'][j]=encoded
   else:
    nv=v[j].copy();nv['n']=encoded
    new=len(v)+len(added);added.append(nv)
    for i in c:idx[i][idx[i]==j]=new
  if len(clusters)>1:split.append(dict(vertex=j,added=len(clusters)-1))

 if added:v=np.concatenate([v,np.array(added,dtype=DT)])
 # Plate normal bytes encode UV in x/z and the outward direction in y.
 # Align only the triangle winding; preserve all encoded plate vertices.
 flipped=[]
 plates=[]
 cr=crosses(v,idx)
 for i in np.flatnonzero(v['role'][idx[:,0]]==28):
  t=idx[i]
  signs=np.sign(v['n'][t,1].astype(int))
  if not np.all(signs==signs[0]) or signs[0]==0:raise ValueError('Invalid plate orientation')
  outward=-1 if float(v['p'][t,1].mean())<0 else 1
  if signs[0]!=outward:raise ValueError('Plate normal points inward')
  if cr[i,1]*outward<0:
   idx[i]=[t[0],t[2],t[1]]
   flipped.append(int(i))
  plates.append(int(i))

 if len(v)>65536:raise ValueError('uint16 index limit exceeded')
 header=bytearray(b[:20])
 struct.pack_into('<II',header,0,len(v),int(idx.size))
 out=bytes(header)+v.tobytes()+idx.astype('<u2').tobytes()
 changes=dict(removed_degenerate_triangles=removed,repaired_normal_vertices=[int(j) for j in zero],
  split_normal_vertices=split,normal_methods=dict(methods),rotating_role12_vertices_changed=rotating,moved_caliper_vertices=[],
  flipped_plate_triangles_in_output=flipped)
 return out,before,changes,original,original_idx

def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--output',type=Path,default=ROOT/'mesh/v1')
 args=ap.parse_args()
 args.output.mkdir(parents=True,exist_ok=True)
 manifest=json.loads((ROOT/'mesh/manifest.json').read_text())
 result={}
 for lod,name in [('near','car23.bin'),('far','far23.bin')]:
  src=ROOT/'mesh'/name
  expected=manifest['assets']['media/'+name]['sha256']
  if hashlib.sha256(src.read_bytes()).hexdigest()!=expected:raise ValueError('Baseline SHA256 mismatch: '+name)
  out,before,changes,ov,oi=fix(src)
  dst=args.output/name
  dst.write_bytes(out)
  b,v,idx=read(dst)
  after=counts(b,v,idx)
  assert not np.any((v['role']==12)&(v['group']>=1)&(v['group']<=4))
  fixed=(ov['role']==12)&((ov['group']==0)|((ov['group']>=5)&(ov['group']<=8)))
  assert np.all(v['role'][:len(ov)][fixed]==12)
  assert after['zero_normals']==after['degenerate_triangles']==0
  assert np.array_equal(v['p'][:len(ov)],ov['p'])
  assert np.array_equal(v['group'][:len(ov)],ov['group'])
  assert np.array_equal(v['spare'][:len(ov)],ov['spare'])
  plate=ov['role']==28
  assert v[:len(ov)][plate].tobytes()==ov[plate].tobytes()
  keep=~np.isin(np.arange(len(oi)),changes['removed_degenerate_triangles'])
  oldp=ov['p'][oi[keep]];newp=v['p'][idx]
  nonplate=ov['role'][oi[keep,0]]!=28
  assert np.array_equal(oldp[nonplate],newp[nonplate])
  for a,c in zip(oldp[~nonplate],newp[~nonplate]):
   assert sorted(map(tuple,a.tolist()))==sorted(map(tuple,c.tolist()))
  assert not np.any(np.any(v['role'][idx]!=v['role'][idx[:,:1]],axis=1))
  assert not np.any(np.any(v['group'][idx]!=v['group'][idx[:,:1]],axis=1))
  result[lod]=dict(file=str(dst.name),before=before,after=after,changes=changes)
  print(lod,'triangles',before['triangles'],'->',after['triangles'],
        'vertices',before['vertices'],'->',after['vertices'],
        'role12',before['role12_triangles'],'->',after['role12_triangles'],
        'zero normals',before['zero_normals'],'->',after['zero_normals'],
        'degenerate',before['degenerate_triangles'],'->',after['degenerate_triangles'],
        'rotating role12 changed',len(changes['rotating_role12_vertices_changed']))
 (args.output/'manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+chr(10),encoding='utf-8')

if __name__=='__main__':main()
