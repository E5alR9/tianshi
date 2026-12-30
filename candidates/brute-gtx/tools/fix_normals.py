#!/usr/bin/env python3
"""BRUTE GTX (21)：修復零法線並移除退化面。只讀原始抽出檔，輸出至 candidates/brute-gtx/mesh/。"""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import argparse, collections, hashlib, json, struct
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parent.parent
BASE={
 'near':'c72eeca1162e3abb08a504f575ad2fcbf40709f1ec628ede6288c18a3e8d3e6f',
 'far':'527da8026255cb4a04de9ead5a96fb1eef3f7bfc6f941d3b248a238c00874d5a',
}
def sha(b):return hashlib.sha256(b).hexdigest()

def parse(b):
 n,c=struct.unpack_from('<II',b,0)
 assert c%3==0
 width=(len(b)-20-n*12)//c if c else 0
 assert width in (2,4) and len(b)==20+n*12+c*width,'invalid mesh length'
 raw=np.frombuffer(b,np.uint8,n*12,20).reshape(n,12).copy()
 dt='<u2' if width==2 else '<u4'
 I=np.frombuffer(b,dt,c,20+n*12).astype(np.int64).reshape(-1,3).copy()
 p=raw[:,:6].copy().view('<i2').reshape(n,3).astype(np.int64)
 return raw,p,I,dt

def geometry(p,I):
 assert not np.any((I<0)|(I>=len(p))),'bad indices'
 cr=np.cross(p[I[:,1]]-p[I[:,0]],p[I[:,2]]-p[I[:,0]]).astype(np.float64)
 deg=np.linalg.norm(cr,axis=1)/2/1e8<1e-12
 return cr,deg

def stats(b):
 raw,p,I,dt=parse(b)
 cr,deg=geometry(p,I)
 N=raw[:,6:9].copy().view(np.int8)
 return dict(sha256=sha(b),bytes=len(b),vertices=len(raw),triangles=len(I),
  indexBits=2*8 if dt=='<u2' else 32,
  zeroNormals=int(np.all(N==0,axis=1).sum()),degenerateTriangles=int(deg.sum()),
  badIndices=int(np.sum((I<0)|(I>=len(raw)))),
  unusedVertices=int(len(raw)-len(np.unique(I))),
  bboxMin=p.min(0).tolist(),bboxMax=p.max(0).tolist())

def nonzero(v,scale=0):
 return float(np.linalg.norm(v))>max(1e-9,scale*1e-6)

def fix(b):
 raw,p,I,dt=parse(b)
 cr,deg=geometry(p,I)
 N=raw[:,6:9].copy().view(np.int8)
 protected=(raw[:,9]==12)|np.isin(raw[:,10],[5,6,7,8])
 protected_faces=np.any(protected[I],axis=1)
 assert not np.any(deg&protected_faces),'degenerate face touches protected caliper; refusing to change it'
 zero=np.flatnonzero(np.all(N==0,axis=1))
 assert not np.any(protected[zero]),'protected caliper has zero normal'

 inc=collections.defaultdict(list)
 pos=collections.defaultdict(list)
 for t in np.flatnonzero(~deg&~protected_faces).tolist():
  for v in sorted(set(I[t].tolist())):inc[v].append(t)
 for v,x in enumerate(map(tuple,p.tolist())):pos[x].append(v)

 def weighted(faces):
  faces=sorted(set(faces))
  if not faces:return None
  total=cr[faces].sum(axis=0)
  if nonzero(total,float(np.linalg.norm(cr[faces],axis=1).sum())):
   return total
  return None

 fixedN=N.copy()
 details=[]
 keep=I[~deg].copy()
 remap=np.full(len(I),-1,dtype=np.int64)
 remap[~deg]=np.arange(len(keep))
 extra=[]
 splits=[]
 for v in zero.tolist():
  same=[u for u in pos[tuple(p[v])] if not protected[u] and raw[u,10]==raw[v,10]]
  same_role=[u for u in same if raw[u,9]==raw[v,9]]
  direct=inc[v]
  coincident=[t for u in same_role for t in inc[u]]
  group=[t for u in same for t in inc[u]]
  choices=[
   ('incident_area_weighted',direct),
   ('coincident_same_role_group',coincident),
   ('coincident_same_group',group)]
  vec=None;method=None
  if direct and p[v,0]==0:
   fs=sorted(set(direct))
   coherence=float(np.linalg.norm(cr[fs].sum(axis=0))/np.linalg.norm(cr[fs],axis=1).sum())
   left=[t for t in fs if np.all(p[I[t],0]>=0)]
   right=[t for t in fs if np.all(p[I[t],0]<=0)]
   if coherence<.5 and left and right and len(left)+len(right)==len(fs):
    lv=weighted(left);rv=weighted(right)
    if lv is not None and rv is not None:
     q=np.rint(lv/np.linalg.norm(lv)*127).astype(np.int8)
     qr=np.rint(rv/np.linalg.norm(rv)*127).astype(np.int8)
     assert np.any(q!=0) and np.any(qr!=0)
     fixedN[v]=q
     nv=len(raw)+len(extra)
     nr=raw[v].copy();nr[6:9]=qr.view(np.uint8);extra.append(nr)
     for t in right:
      row=keep[remap[t]]
      row[row==v]=nv
     splits.append((v,nv))
     method='split_centerline_opposite_normals'
     details.append(dict(vertex=v,role=int(raw[v,9]),group=int(raw[v,10]),normal=q.tolist(),
       method=method,duplicateVertex=nv,duplicateNormal=qr.tolist()))
     continue
  for name,faces in choices:
   vec=weighted(faces)
   if vec is not None:
    method=name;break
  if vec is None:
   for t in sorted(set(direct+coincident+group)):
    neighbor=N[I[t]].astype(float)
    ref=neighbor.sum(axis=0)
    vec=cr[t].copy()
    if np.dot(vec,ref)<0:vec=-vec
    method='single_face_fallback'
    break
  assert vec is not None,f'no valid face for vertex {v}'
  q=np.rint(vec/np.linalg.norm(vec)*127).astype(np.int8)
  assert np.any(q!=0)
  fixedN[v]=q
  details.append(dict(vertex=v,role=int(raw[v,9]),group=int(raw[v,10]),normal=q.tolist(),method=method))

 outraw=raw.copy()
 outraw[:,6:9]=fixedN.view(np.uint8)
 if extra:outraw=np.concatenate([outraw,np.array(extra,dtype=np.uint8)],axis=0)
 if dt=='<u2':assert len(outraw)<=65535
 header=bytearray(b[:20])
 struct.pack_into('<II',header,0,len(outraw),int(keep.size))
 out=bytes(header)+outraw.tobytes()+keep.astype(dt).tobytes()

 r2,p2,I2,dt2=parse(out)
 n=len(raw)
 assert np.array_equal(r2[:n,:6],raw[:,:6]) and np.array_equal(r2[:n,9:],raw[:,9:])
 assert np.array_equal(r2[:n][protected],raw[protected])
 _,deg2=geometry(p2,I2)
 assert not deg2.any()
 prot2=np.zeros(len(r2),bool);prot2[:n]=protected
 assert np.array_equal(I2[np.any(prot2[I2],axis=1)],I[protected_faces])
 # Every retained triangle keeps exactly the same positions, roles and groups.
 assert np.array_equal(p2[I2],p[I[~deg]])
 assert np.array_equal(r2[I2][:,:,9:],raw[I[~deg]][:,:,9:])
 untouched=np.ones(n,bool);untouched[zero]=False
 assert np.array_equal(r2[:n][untouched],raw[untouched])
 assert dt2==dt and out[8:20]==b[8:20]
 before,after=stats(b),stats(out)
 assert after['zeroNormals']==after['degenerateTriangles']==after['badIndices']==0
 assert before['bboxMin']==after['bboxMin'] and before['bboxMax']==after['bboxMax']
 return out,dict(before=before,after=after,
  deltaVertices=after['vertices']-before['vertices'],
  deltaTriangles=after['triangles']-before['triangles'],
  protectedCalipersUnchanged=True,
  methods=dict(collections.Counter(d['method'] for d in details)),
  repairedNormals=details)

def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--input',type=Path,default=ROOT/'extracted')
 ap.add_argument('--output',type=Path,default=ROOT/'mesh')
 a=ap.parse_args()
 dest=a.output.resolve()
 assert dest!=a.input.resolve(),'output must differ from input'
 assert dest==ROOT/'mesh' or ROOT/'mesh' in dest.parents,'output must be inside candidates/brute-gtx/mesh'
 result=dict(car=21,name='BRUTE GTX',baseline='6f4e82f95481a1f1e4507478b2afa3917fc6cd7a',
  format='原始解碼後的遊戲網格 bin；far 亦為解碼後格式，待 Dot 整合封裝',meshes={})
 outputs={}
 for lod in ['near','far']:
  b=(a.input/f'{lod}.bin').read_bytes()
  assert sha(b)==BASE[lod],f'{lod}: input is not the original baseline mesh'
  out,info=fix(b)
  outputs[lod]=out;result['meshes'][lod]=info
 dest.mkdir(parents=True,exist_ok=True)
 for lod,out in outputs.items():(dest/f'{lod}.bin').write_bytes(out)
 (dest/'checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
 (dest/'SHA256SUMS').write_text(''.join(f'{sha(out)}  {lod}.bin\n' for lod,out in outputs.items()),encoding='utf8')
 for lod,info in result['meshes'].items():
  print(lod,json.dumps({k:v for k,v in info.items() if k!='repairedNormals'},ensure_ascii=False))

if __name__=='__main__':main()
