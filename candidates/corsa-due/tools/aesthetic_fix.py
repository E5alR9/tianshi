#!/usr/bin/python3
"""Build deterministic CORSA DUE v2 aesthetic meshes from v1."""
import collections, hashlib, json, struct, sys
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'tools'))
from light_fix import read, crosses, DT

CLEAR_STRIP=0.0014
CLEAR_GLASS=0.0006


def seg_tri(p0,p1,tri):
 d=p1-p0
 e1=tri[1]-tri[0]; e2=tri[2]-tri[0]
 h=np.cross(d,e2)
 a=np.dot(e1,h)
 if abs(a)<1e-14: return False
 f=1/a
 s=p0-tri[0]
 u=f*np.dot(s,h)
 if u< -1e-8 or u>1+1e-8: return False
 q=np.cross(s,e1)
 vv=f*np.dot(d,q)
 if vv< -1e-8 or u+vv>1+1e-8: return False
 t=f*np.dot(e2,q)
 return 1e-6<t<1-1e-6

def tri_hits(A,B):
 for i in range(3):
  if seg_tri(A[i],A[(i+1)%3],B) or seg_tri(B[i],B[(i+1)%3],A): return True
 return False

def glass_paint_faces(v,idx):
 p=v['p'].astype(float)/10000
 role=v['role'][idx[:,0]]; grp=v['group'][idx[:,0]]
 glass=np.flatnonzero(role==2)
 paint=np.flatnonzero((role==1)&(grp==0))
 G=p[idx[glass]]; O=p[idx[paint]]
 gmin=G.min(1); gmax=G.max(1); omin=O.min(1); omax=O.max(1)
 bad=[]
 for i in range(len(glass)):
  cand=np.flatnonzero(np.all(omax>=gmin[i]-1e-6,axis=1)&np.all(omin<=gmax[i]+1e-6,axis=1))
  if any(tri_hits(G[i],O[j]) for j in cand): bad.append(int(glass[i]))
 return bad

def separate_glass_sides(v,idx):
 steps=[]
 for extra in (0.006,0.004,0.004,0.006,0.004):
  bad=glass_paint_faces(v,idx)
  if not bad: break
  cr=crosses(v,idx)
  fn=cr/np.maximum(np.linalg.norm(cr,axis=1)[:,None],1e-15)
  glass=np.flatnonzero(v['role'][idx[:,0]]==2)
  vn=collections.defaultdict(lambda: np.zeros(3))
  for t in glass:
   n=fn[t].copy()
   if n[2]<0: n=-n
   for j in idx[t]: vn[tuple(int(x) for x in v['p'][int(j)])]+=n
  keys=set()
  for t in bad:
   for j in idx[t]: keys.add(tuple(int(x) for x in v['p'][int(j)]))
  moved=0
  for j in np.unique(idx[glass]):
   key=tuple(int(x) for x in v['p'][int(j)])
   if key not in keys: continue
   n=vn[key]; ln=np.linalg.norm(n)
   if ln<1e-9: continue
   n=n/ln
   q=v['p'][j].astype(float)/10000+n*extra
   v['p'][j]=np.clip(np.rint(q*10000),-32768,32767).astype(np.int16)
   moved+=1
  steps.append(dict(extra_mm=round(extra*1000,2),intersecting_faces_before=len(bad),moved_vertices=moved))
 return dict(steps=steps,remaining_intersecting_faces=len(glass_paint_faces(v,idx)))

def encode(path,v,idx):
 header=bytearray(path.read_bytes()[:20])
 struct.pack_into('<II',header,0,len(v),int(idx.size))
 return bytes(header)+v.tobytes()+idx.astype('<u2').tobytes()

def zhits(tris,x,y):
 a=tris[:,0]; b=tris[:,1]; c=tris[:,2]
 d=(b[:,1]-c[:,1])*(a[:,0]-c[:,0])+(c[:,0]-b[:,0])*(a[:,1]-c[:,1])
 ok=np.abs(d)>1e-14
 w1=np.zeros(len(tris)); w2=np.zeros(len(tris))
 w1[ok]=((b[ok,1]-c[ok,1])*(x-c[ok,0])+(c[ok,0]-b[ok,0])*(y-c[ok,1]))/d[ok]
 w2[ok]=((c[ok,1]-a[ok,1])*(x-c[ok,0])+(a[ok,0]-c[ok,0])*(y-c[ok,1]))/d[ok]
 w3=1-w1-w2
 inside=ok&(w1>=-1e-7)&(w2>=-1e-7)&(w3>=-1e-7)
 z=w1*a[:,2]+w2*b[:,2]+w3*c[:,2]
 return z[inside]

def ray_hits(tris,o,d,lim=0.04):
 e1=tris[:,1]-tris[:,0]; e2=tris[:,2]-tris[:,0]
 h=np.cross(d,e2)
 a=np.einsum('ij,ij->i',e1,h)
 ok=np.abs(a)>1e-12
 f=np.zeros(len(tris)); f[ok]=1.0/a[ok]
 s=o-tris[:,0]
 u=f*np.einsum('ij,ij->i',s,h)
 q=np.cross(s,e1)
 vv=f*np.einsum('j,ij->i',d,q)
 t=f*np.einsum('ij,ij->i',e2,q)
 hit=ok&(u>=-1e-7)&(vv>=-1e-7)&(u+vv<=1+1e-7)&(np.abs(t)<lim)
 return t[hit]

def components(v,idx,faces):
 parent={int(t):int(t) for t in faces}
 def find(a):
  while parent[a]!=a:
   parent[a]=parent[parent[a]]; a=parent[a]
  return a
 owner={}
 for t in faces:
  for j in idx[t]:
   key=tuple(int(x) for x in v['p'][int(j)])
   if key in owner: parent[find(int(t))]=find(owner[key])
   else: owner[key]=int(t)
 groups=collections.defaultdict(list)
 for t in faces: groups[find(int(t))].append(int(t))
 return list(groups.values())

def strip_faces(v,idx):
 role=v['role'][idx[:,0]]; grp=v['group'][idx[:,0]]
 p=v['p'].astype(float)/10000
 cen=p[idx].mean(1)
 chosen=[]
 faces=np.flatnonzero((role==5)&(grp==0))
 for comp in components(v,idx,faces):
  pp=p[np.unique(idx[comp])]
  c=pp.mean(0)
  if abs(c[0])>0.34 and abs(c[0])<0.56 and c[1]<-0.85 and c[1]>-2.20 and pp[:,2].min()>0.48 and pp[:,0].max()-pp[:,0].min()<0.20:
   chosen.extend(comp)
 # far strips are short fragments; include role 5 faces inside the strip corridor
 corridor=np.flatnonzero((role==5)&(grp==0)&(np.abs(cen[:,0])>0.37)&(np.abs(cen[:,0])<0.50)&(cen[:,1]<-1.30)&(cen[:,1]>-2.16)&(cen[:,2]>0.52))
 chosen=sorted(set(chosen)|set(int(t) for t in corridor))
 return chosen

def fix_strips(v,idx):
 p=v['p'].astype(float)/10000
 role=v['role'][idx[:,0]]; grp=v['group'][idx[:,0]]
 paint=p[idx[(role==1)&(grp==0)]]
 faces=strip_faces(v,idx)
 moved=[]
 for side in (-1,1):
  sf=[t for t in faces if np.sign(p[idx[t]].mean(0)[0])==side]
  vs=np.unique(idx[sf]) if sf else []
  worst=0.0
  samples=[]
  for j in vs:
   x,y,z=p[j]
   zs=zhits(paint,x,y)
   zs=zs[np.abs(zs-z)<0.05]
   if len(zs)==0: continue
   pz=zs[np.argmin(np.abs(zs-z))]
   samples.append((int(j),z-pz))
   worst=min(worst,z-pz)
  lift=0.0 if worst>=CLEAR_STRIP else (CLEAR_STRIP-worst)
  for j,dz in samples:
   if lift<=0: break
   v['p'][j,2]=np.int16(np.clip(np.rint((p[j,2]+lift)*10000),-32768,32767))
   moved.append(int(j))
  print(' strip side',side,'faces',len(sf),'verts',len(vs),'min dz mm',round(worst*1000,2),'lift mm',round(lift*1000,2))
 return dict(faces=len(faces),moved_vertices=len(moved))

def fix_glass(v,idx):
 p=v['p'].astype(float)/10000
 role=v['role'][idx[:,0]]; grp=v['group'][idx[:,0]]
 cr=crosses(v,idx)
 fn=cr/np.maximum(np.linalg.norm(cr,axis=1)[:,None],1e-15)
 glass=np.flatnonzero(role==2)
 vn=collections.defaultdict(lambda: np.zeros(3))
 for t in glass:
  n=fn[t].copy()
  if n[2]<0: n=-n
  for j in idx[t]: vn[tuple(int(x) for x in v['p'][int(j)])]+=n
 paint=p[idx[(role==1)&(grp==0)]]
 bypos=collections.defaultdict(list)
 for j in np.unique(idx[glass]):
  bypos[tuple(int(x) for x in v['p'][int(j)])].append(int(j))
 moved=0; depths=[]
 for key,ids in bypos.items():
  n=vn[key]; ln=np.linalg.norm(n)
  if ln<1e-12: continue
  n=n/ln
  q=np.array(key,float)/10000
  hs=ray_hits(paint,q,n,0.035)
  if len(hs)==0: continue
  nearest=hs[np.argmin(np.abs(hs))]
  if nearest<=0.0003: continue
  shift=nearest+CLEAR_GLASS
  new=q+n*shift
  enc=np.clip(np.rint(new*10000),-32768,32767).astype(np.int16)
  for j in ids: v['p'][j]=enc
  moved+=len(ids); depths.append(float(nearest*1000))
 return dict(moved_vertices=moved,positions=len(depths),depth_mm=[round(min(depths),2),round(float(np.median(depths)),2),round(max(depths),2)] if depths else [])

def smooth_far(v,idx):
 p=v['p'].astype(float)/10000
 role=v['role'][idx[:,0]]; grp=v['group'][idx[:,0]]
 cr=crosses(v,idx)
 fn=cr/np.maximum(np.linalg.norm(cr,axis=1)[:,None],1e-15)
 cen=p[idx].mean(1)
 centers=[(0.90,-1.30,0.348),(-0.90,-1.30,0.348),(0.90,1.29,0.348),(-0.90,1.29,0.348)]
 arch=[]
 for t in np.flatnonzero(grp==0):
  if int(role[t]) not in (1,4,5): continue
  c=cen[t]
  for cx,cy,cz in centers:
   rad=np.hypot(c[1]-cy,c[2]-cz)
   if 0.28<rad<0.58 and abs(c[0])>0.70 and c[2]>0.12:
    arch.append(int(t)); break
 rim=[int(t) for t in np.flatnonzero(np.isin(grp,[1,2,3,4]) & np.isin(role,[3,6,7]))]
 changed={'arch':0,'rim':0}
 for name,faces,limit in (('arch',arch,55),('rim',rim,80)):
  inc=collections.defaultdict(list)
  for t in faces:
   for j in idx[t]: inc[int(j)].append(int(t))
  for j,ts in inc.items():
   if int(v['role'][j])==28: continue
   n=v['n'][j].astype(float)
   ref=n/np.linalg.norm(n) if np.linalg.norm(n)>1 else fn[ts[0]]
   acc=np.zeros(3)
   for t in ts:
    f=fn[t].copy()
    if np.dot(f,ref)<0: f=-f
    acc+=f*np.linalg.norm(cr[t])
   if np.linalg.norm(acc)<1e-12: continue
   acc/=np.linalg.norm(acc)
   enc=np.rint(acc*127).astype(np.int8)
   if not np.any(enc): continue
   if not np.array_equal(enc,v['n'][j]):
    v['n'][j]=enc; changed[name]+=1
 return dict(arch_faces=len(arch),rim_faces=len(rim),changed_vertices=changed)

def main():
 outdir=ROOT/'mesh/v2'; outdir.mkdir(parents=True,exist_ok=True)
 manifest={}
 for lod,name in (('near','car23.bin'),('far','far23.bin')):
  src=ROOT/'mesh/v1'/name
  b,v,idx=read(src)
  before=(len(v),len(idx))
  strips=fix_strips(v,idx)
  glass=fix_glass(v,idx)
  glass['sides']=dict(skipped=True,reason='iterative outward offsets pulled the side edges off the pillars')
  smooth=smooth_far(v,idx) if lod=='far' else None
  out=encode(src,v,idx)
  (outdir/name).write_bytes(out)
  manifest[lod]=dict(source_sha256=hashlib.sha256(b).hexdigest(),sha256=hashlib.sha256(out).hexdigest(),
   vertices=before[0],triangles=before[1],strips=strips,glass=glass,smooth=smooth)
  print(lod,manifest[lod])
 (outdir/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+chr(10),encoding='utf-8')

if __name__=='__main__': main()
