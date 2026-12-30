#!/usr/bin/env python3
"""從原始遊戲封裝重建 F40：保留正確的 role 12，修補零法線。不改幾何。"""
import argparse, hashlib, json, shutil, struct, subprocess, tempfile
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parent.parent
REPO=ROOT.parent.parent
NAMES={'near':'car16.bin','far':'far16.bin'}

def sha(b):return hashlib.sha256(b).hexdigest()

def decode(b):
 n,c=struct.unpack_from('<II',b,0)
 if c==0 or c%3:raise ValueError('索引數量錯誤')
 stride=(len(b)-20-12*n)/c
 if stride not in (2,4):raise ValueError('網格長度錯誤')
 v=np.frombuffer(b,np.uint8,n*12,20).reshape(n,12).copy()
 idx=np.frombuffer(b,'<u2' if stride==2 else '<u4',c,20+12*n).astype(np.int64).reshape(-1,3).copy()
 return v,idx,int(stride)

def positions(v):
 return np.ascontiguousarray(v[:,:6]).view('<i2').reshape(-1,3).astype(np.float64)/10000.0

def encode_normal(a):
 a=np.asarray(a,dtype=float)
 l=float(np.linalg.norm(a))
 if l<=1e-15:raise ValueError('無法計算有效法線')
 q=np.rint(a/l*127).astype(np.int8)
 if not np.any(q):raise ValueError('量化後法線為零')
 return q.view(np.uint8)

def fix(b,lod):
 v,idx,stride=decode(b)
 original=v.copy();original_idx=idx.copy()
 if idx.min()<0 or idx.max()>=len(v):raise ValueError('原始索引損壞')
 # 2026-12-30 更正：原版 role 12 是固定橘紅金屬漆／清漆。
 # F40 原版只有車身固定尾燈細節、後反光片細節，以及 group 5–8 卡鉗使用此材質。
 # 全部保留；若來源出現旋轉件上的 role 12，停止建置，交由人工判斷。
 role=v[:,9]==12
 role_faces=0
 rotating=role&np.isin(v[:,10],[1,2,3,4])
 if np.any(rotating):raise ValueError('旋轉件上發現 role 12，需逐件判斷')
 zero=np.flatnonzero(np.all(v[:,6:9]==0,axis=1))
 p=positions(v)
 added=[]
 repairs=[]
 for jj in zero:
  j=int(jj)
  faces=np.flatnonzero(np.any(original_idx==j,axis=1))
  clusters=[]
  for ff in faces:
   f=int(ff);t=original_idx[f]
   cr=np.cross(p[t[1]]-p[t[0]],p[t[2]]-p[t[0]])
   length=float(np.linalg.norm(cr))
   if length<=1e-15:continue
   neigh=sum((original[int(k),6:9].view(np.int8).astype(float) for k in t if int(k)!=j),np.zeros(3))
   if np.dot(cr,neigh)<0:cr=-cr
   place=None
   for ci,cl in enumerate(clusters):
    if np.dot(cr,cl['sum'])>0:
     place=ci;break
   if place is None:clusters.append(dict(sum=cr.copy(),faces=[f]))
   else:
    clusters[place]['sum']+=cr
    clusters[place]['faces'].append(f)
  if not clusters:raise ValueError(f'頂點 {j} 沒有可用的相鄰面')
  result=[]
  for ci,cl in enumerate(clusters):
   normal=encode_normal(cl['sum'])
   if ci==0:
    target=j
    v[j,6:9]=normal
   else:
    # 正反兩面共用同一頂點時，複製同位頂點，讓兩側各自有正確法線。
    target=len(original)+len(added)
    nv=v[j].copy();nv[6:9]=normal;added.append(nv)
    for f in cl['faces']:
     idx[f,original_idx[f]==j]=target
   result.append(dict(vertex=target,normal=normal.view(np.int8).tolist(),faces=cl['faces']))
  repairs.append(dict(sourceVertex=j,result=result))
 if added:v=np.concatenate([v,np.stack(added)],axis=0)
 header=bytearray(b[:20])
 struct.pack_into('<I',header,0,len(v))
 if idx.min()<0 or idx.max()>=len(v):raise ValueError('修正後索引損壞')
 if lod=='far' and (stride!=2 or len(v)>65535 or idx.max()>=65536):raise ValueError('far 必須為 uint16')
 if stride==2 and len(v)>65535:raise ValueError('uint16 頂點數超出限制')
 out=bytes(header)+v.tobytes()+idx.astype('<u2' if stride==2 else '<u4').tobytes()
 # 展開後每個三角形的位置必須完全相同。
 if not np.array_equal(v[idx,:6],original[original_idx,:6]):raise ValueError('三角形幾何改變')
 if not np.array_equal(v[:len(original),[0,1,2,3,4,5,10,11]],original[:,[0,1,2,3,4,5,10,11]]):raise ValueError('頂點位置或分組改變')
 if bytes(header[4:])!=b[4:20]:raise ValueError('header 軸距或尺寸改變')
 return out,dict(changedRoleVertices=0,changedRoleTriangles=role_faces,
   retainedRole12Vertices=int(role.sum()),retainedRole12Triangles=int(np.count_nonzero(v[idx[:,0],9]==12)),
   originalVertices=len(original),vertices=len(v),addedVertices=len(added),repairs=repairs)

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument('--out',type=Path,default=ROOT/'media')
 ap.add_argument('--package',action='store_true',help='同時寫回 candidate 分支的遊戲封裝')
 ap.add_argument('--extracted',type=Path,help='另存為 QA 使用的 near.bin／far.bin')
 args=ap.parse_args()
 args.out.mkdir(parents=True,exist_ok=True)
 log={}
 with tempfile.TemporaryDirectory(prefix='f40-build-') as td:
  subprocess.run(['node',str(ROOT/'tools/extract.mjs'),str(REPO),td],check=True,stdout=subprocess.DEVNULL)
  built={}
  for lod,name in NAMES.items():
   src=(Path(td)/(lod+'.bin')).read_bytes()
   baseline=(ROOT/'baseline'/f'f40_{lod}.bin').read_bytes()
   if src!=baseline:raise ValueError(f'{lod} 來源不等於基準')
   out,info=fix(src,lod)
   info.update(sourceSha256=sha(src),sha256=sha(out),bytes=len(out))
   built[lod]=out;log[lod]=info
  for lod,name in NAMES.items():
   (args.out/name).write_bytes(built[lod])
   if args.extracted:
    args.extracted.mkdir(parents=True,exist_ok=True)
    (args.extracted/(lod+'.bin')).write_bytes(built[lod])
   print(lod,args.out/name,log[lod]['sha256'])
  if args.extracted:
   shutil.copyfile(Path(td)/'extract.json',args.extracted/'extract.json')
 if args.out.resolve()==(ROOT/'media').resolve():
  (ROOT/'fix').mkdir(exist_ok=True)
  (ROOT/'fix/build.json').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

 if args.package:
  subprocess.run(['/usr/bin/python3','-B',str(ROOT/'tools/package_fix.py')],check=True)

if __name__=='__main__':
 main()
