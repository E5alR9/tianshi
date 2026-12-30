#!/usr/bin/env python3
"""Lightweight deterministic edits to the GPT M4 handoff; no Blender."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import argparse,struct,json,hashlib,re
from pathlib import Path
import numpy as np

V1=Path(__file__).resolve().parents[1]
BASE=V1.parent/'baseline'

def decode(b):
 n,c=struct.unpack_from('<II',b)
 if len(b)!=20+n*12+c*2:raise ValueError('Expected uint16 mesh')
 return (np.frombuffer(b,np.uint8,count=n*12,offset=20).reshape(n,12).copy(),
         np.frombuffer(b,'<u2',count=c,offset=20+n*12).reshape(-1,3).copy())

def encode(b,a,f):
 if len(a)>65535:raise ValueError('uint16 vertex limit exceeded')
 return struct.pack('<II',len(a),f.size)+b[8:20]+a.tobytes()+f.astype('<u2').tobytes()

def plates(b):
 a,f=decode(b)
 p=a[:,:6].copy().view('<i2').reshape(-1,3)
 pv=np.flatnonzero(a[:,9]==28)
 if len(pv)!=4 or not np.all(p[pv,1]>0):raise ValueError('Expected original rear plate only')
 rear=p[pv]
 xmin,xmax=int(rear[:,0].min()),int(rear[:,0].max())
 z0=2730;z1=z0+int(rear[:,2].max()-rear[:,2].min())
 # Common plane for both variants and LODs, 2.5 mm ahead of stock nose.
 y=-24000
 corners=[(xmin,y,z0),(xmax,y,z0),(xmax,y,z1),(xmin,y,z1)]
 uv=[(-127,-127,127),(127,-127,127),(127,-127,-127),(-127,-127,-127)]
 new=np.zeros((4,12),np.uint8)
 new[:,:6]=np.array(corners,dtype='<i2').view(np.uint8).reshape(4,6)
 new[:,6:9]=np.array(uv,dtype='i1').view(np.uint8).reshape(4,3)
 new[:,9]=28
 n=len(a)
 faces=np.array([[n,n+1,n+2],[n,n+2,n+3]],dtype='<u2')
 return encode(b,np.concatenate([a,new]),np.concatenate([f,faces]))

def normals(b):
 a,f=decode(b)
 zero=np.flatnonzero(np.all(a[:,6:9]==0,axis=1)&(a[:,9]!=28))
 ns=a[:,6:9].copy().view('i1')
 for i in zero:
  adjacent=set(int(k) for row in f[np.any(f==i,axis=1)] for k in row if int(k)!=int(i))
  total=np.zeros(3)
  for k in sorted(adjacent):
   if a[k,9]==a[i,9] and a[k,10]==a[i,10]:
    total+=ns[k].astype(float)
  length=np.linalg.norm(total)
  if length==0:raise ValueError(f'Cannot repair normal {i}')
  a[i,6:9]=np.rint(total/length*127).astype('i1').view(np.uint8)
 return encode(b,a,f)

def relabel(s):
 swap={'FL':'FR','FR':'FL','RL':'RR','RR':'RL'}
 return re.sub(r'\b(FL|FR|RL|RR)\b',lambda m:swap[m.group(0)],s)

def fix_rig(rig):
 for w in rig['wheels']:
  x,y,z=w['center']
  tag=('F' if y<0 else 'R')+('L' if x>0 else 'R')
  w['name']=tag
  w['hub']='Hub suspension '+tag
  w['knuckle']='Steer knuckle '+tag
  w['spin']='Spin '+tag
 rig['coordinateSystem']={'positiveX':'driver left','forward':'-Y','up':'+Z'}
 return rig

def fix_glb(b):
 magic,version,length=struct.unpack_from('<III',b)
 if magic!=0x46546c67 or version!=2 or length!=len(b):raise ValueError('Invalid GLB')
 jl,jt=struct.unpack_from('<II',b,12)
 if jt!=0x4e4f534a:raise ValueError('Missing GLB JSON')
 d=json.loads(b[20:20+jl])
 parent={c:i for i,n in enumerate(d['nodes']) for c in n.get('children',[])}
 original=[n.get('name') for n in d['nodes']]
 for i,n in enumerate(d['nodes']):
  name=n.get('name','')
  if re.search(r'\b(FL|FR|RL|RR)\b',name):
   j=i
   while not original[j].startswith('Hub suspension '):
    j=parent[j]
   x=d['nodes'][j]['translation'][0]
   tag=('F' if ' F' in original[j][-3:] else 'R')+('L' if x>0 else 'R')
   # GLB uses Y-up; engine forward -Y corresponds to GLB +Z.
   tag=('F' if d['nodes'][j]['translation'][2]>0 else 'R')+('L' if x>0 else 'R')
   n['name']=re.sub(r'\b(FL|FR|RL|RR)\b',tag,name)
   if 'mesh' in n:
    mesh=d['meshes'][n['mesh']]
    if mesh.get('name'):mesh['name']=re.sub(r'\b(FL|FR|RL|RR)\b',tag,mesh['name'])
 js=json.dumps(d,ensure_ascii=False,separators=(',',':')).encode('utf8')
 js+=b' '*((-len(js))%4)
 rest=b[20+jl:]
 return struct.pack('<III',magic,version,20+len(js)+len(rest))+struct.pack('<II',len(js),jt)+js+rest

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument('step',choices=['plates','normals','labels','labels-glb','all'])
 ap.add_argument('--handoff',type=Path,default=Path('/workspace/tianshi/bmw-m4/handoff/extracted'))
 args=ap.parse_args()
 for v in ['stock','widebody']:
  out=V1/v;out.mkdir(exist_ok=True)
  inp=BASE/v/'input'
  if args.step in ('plates','all'):
   for l in ['near','far']:
    name=f'{l}-g82.bin'
    (out/name).write_bytes(plates((inp/name).read_bytes()))
  if args.step in ('normals','all'):
   p=out/'near-g82.bin';p.write_bytes(normals(p.read_bytes()))
  if args.step in ('labels','all'):
   rig=json.loads((inp/'rig-g82.json').read_text())
   (out/'rig-g82.json').write_text(json.dumps(fix_rig(rig),ensure_ascii=False,indent=2)+'\n')
  if args.step in ('labels-glb','all'):
   p=args.handoff/v/'G82-original.glb'
   (out/'G82-corrected-labels.glb').write_bytes(fix_glb(p.read_bytes()))
 print('saved',args.step)

if __name__=='__main__':main()
