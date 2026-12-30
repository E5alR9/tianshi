#!/usr/bin/env python3
"""F40 mesh QA. Measurement only; no Blender and no changes to game assets."""
import os, sys, json, struct, math, ctypes, subprocess, tempfile, time, csv, hashlib, re, io
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parent.parent
REPO=ROOT.parent.parent
DATA=Path(os.environ.get('F40_QA_DATA',str(ROOT/'data')))
DATA.mkdir(exist_ok=True)
TMP=tempfile.TemporaryDirectory(prefix='f40qa-')
LIBPATH=Path(TMP.name)/'geom.so'
subprocess.run(['gcc','-O2','-shared','-fPIC',str(ROOT/'tools/geom.c'),'-lm','-o',str(LIBPATH)],check=True)
LIB=ctypes.CDLL(str(LIBPATH))
def arr(a,dt=np.float64): return np.ascontiguousarray(a,dtype=dt)
def ptr(a): return ctypes.c_void_p(a.ctypes.data)

def parse(b):
 n,c=struct.unpack_from('<II',b,0)
 ax=struct.unpack_from('<fff',b,8)
 width=(len(b)-20-n*12)/c
 assert width in (2,4), 'invalid mesh length'
 width=int(width)
 raw=np.frombuffer(b,np.uint8,n*12,20).reshape(n,12).copy()
 p=np.frombuffer(b,'<i2',n*6,20).reshape(n,6)[:,:3].astype(float)/10000
 idx=np.frombuffer(b,'<u2' if width==2 else '<u4',c,20+n*12).astype(np.int64).reshape(-1,3)
 assert idx.min()>=0 and idx.max()<n
 return dict(ax=ax,p=p,raw=raw,m=raw[:,9].astype(int),g=raw[:,10].astype(int),I=idx,width=width,header=b[:20])

def write(M):
 return M['header']+M['raw'].tobytes()+M['I'].astype('<u2' if M['width']==2 else '<u4').tobytes()

def save(name,obj):
 p=DATA/name
 tmp=p.with_suffix(p.suffix+'.tmp')
 tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
 tmp.replace(p)

def ack(rack,x,L):
 t=math.tan(rack)
 return math.atan(t/(1-x*t/L))

def transform(T,hub,yaw=0,bump=0,spin=0,out_fix=None):
 P=np.array(T,dtype=float,copy=True)
 d=P-np.asarray(hub)
 # Wheel spin around engine X axis (coach.vert).
 cs,ss=math.cos(spin),math.sin(spin)
 y=d[...,1].copy();z=d[...,2].copy()
 d[...,1]=cs*y-ss*z
 d[...,2]=ss*y+cs*z
 c,s=math.cos(yaw),math.sin(yaw)
 x=d[...,0].copy();y=d[...,1].copy()
 d[...,0]=c*x-s*y
 d[...,1]=s*x+c*y
 P=d+np.asarray(hub)
 P[...,2]+=bump
 return P

def bounds(T):
 return arr(np.concatenate([T.min(1),T.max(1)],axis=1)) if len(T) else np.zeros((0,6))

def intersect(A,B,BB=None,hist=False):
 A=arr(A);B=arr(B)
 if not len(A) or not len(B): return (0,np.zeros(len(B),np.int32)) if hist else 0
 BB=bounds(B) if BB is None else BB
 lo=A.reshape(-1,3).min(0);hi=A.reshape(-1,3).max(0)
 m=np.all(BB[:,3:]>=lo-1e-8,axis=1)&np.all(BB[:,:3]<=hi+1e-8,axis=1)
 ids=np.flatnonzero(m)
 H=np.zeros(len(B),np.int32)
 if len(ids):
  bb=arr(B[ids]);bbb=arr(BB[ids]);hh=np.zeros(len(ids),np.int32)
  n=LIB.intersections(ptr(A),ctypes.c_int(len(A)),ptr(bb),ctypes.c_int(len(bb)),ptr(bbb),ptr(hh))
  H[ids]=hh
 else:n=0
 return (int(n),H) if hist else int(n)

def cylinder(T,w,yaw=0,bump=0):
 T=arr(T)
 out=np.empty((len(T),3),np.float64)
 if len(T):
  LIB.cylinder(ptr(T),ctypes.c_int(len(T)),*[ctypes.c_double(float(v)) for v in
    [w['pivot'],w['hy'],w['hz']+bump,yaw,w['halfw'],w['R']]],ptr(out))
 return out

def rays(T,O,D,labels=None):
 T=arr(T);O=arr(O);D=arr(D)
 dist=np.empty(len(O),np.float64);hit=np.empty(len(O),np.int32)
 lab=arr(np.ones(len(T),np.int32) if labels is None else labels,np.int32)
 LIB.rays(ptr(T),ctypes.c_int(len(T)),ptr(O),ptr(D),ctypes.c_int(len(O)),ptr(lab),
          ctypes.c_int(-1 if labels is None else 1),ptr(dist),ptr(hit))
 return dist,hit

def hist_roles(h,roles):
 return {str(int(r)):int(h[roles==r].sum()) for r in np.unique(roles[h>0])}

def mm(x): return None if x is None or abs(float(x))>1e6 else round(float(x)*1000,2)
def rnd(x): return round(float(x),4)

def first(out,col):
 v=out[:,col]
 if not len(v):return 1e9,-1
 k=int(np.argmin(v))
 return float(v[k]),k

def travel_limits(w,front):
 # Flat-road suspension-only envelope from track.js / engine.js bodyPitch.
 # Body displacement at the hub; vertical approximation used by the sweep.
 best=-1e9;droop=1e9;args=None
 h=w['hz']-.48
 for heave in [-.105,.072]:
  for pitch in np.linspace(-.045,.029,15):
   for roll in np.linspace(-.064,.064,9):
    zp=-math.sin(pitch)*w['hy']+math.cos(pitch)*h
    z=.48+heave+math.sin(roll)*w['pivot']+math.cos(roll)*zp
    comp=w['hz']-z
    if comp>best:best=comp;args=dict(heave=heave,pitch=float(pitch),roll=float(roll))
    droop=min(droop,comp)
 return dict(compressionMm=mm(best),reboundMm=mm(droop),at=args)

def load(lod):
 b=(ROOT/'extracted'/f'{lod}.bin').read_bytes()
 M=parse(b)
 assert write(M)==b,'roundtrip mismatch'
 M['bytes']=b
 I=M['I'];p=M['p']
 M['G']=M['g'][I[:,0]];M['R']=M['m'][I[:,0]]
 tyre1=p[(M['g']==1)&(M['m']==10),0]
 base=abs((tyre1.min()+tyre1.max())/2)
 M['engineHalfTrack']=float(base)
 wheels={}
 for g in range(1,5):
  mask=(M['G']==g)&(M['R']==10)
  v=p[np.unique(I[mask])]
  sign=1 if v[:,0].mean()>0 else -1
  hy=-M['ax'][0] if g<=2 else M['ax'][1]
  hz=M['ax'][2]
  xlo,xhi=float(v[:,0].min()),float(v[:,0].max())
  cx=(xlo+xhi)/2
  pivot=sign*base if g<=2 else cx
  rad=np.hypot(v[:,1]-hy,v[:,2]-hz)
  label=('左' if sign>0 else '右')+('前' if g<=2 else '後')
  wheels[g]=dict(g=g,label=label,sign=sign,cx=cx,pivot=float(pivot),hy=float(hy),hz=float(hz),
    xlo=xlo,xhi=xhi,halfw=(xhi-xlo)/2,R=float(rad.max()),
    zmin=float(v[:,2].min()),zmax=float(v[:,2].max()))
 M['wheels']=wheels
 return M

def textures(cid):
 from PIL import Image
 s=(REPO/'packages.js').read_text()
 man=json.JSONDecoder().raw_decode(s[s.index('const manifest=')+15:])[0]
 out=[]
 for k,(f,o,n) in man.items():
  if not re.search(r'(?:/|[a-z])'+str(cid)+r'\.webp$',k):continue
  # Exclude finish/019 etc. Those are other assets unless explicitly matching.
  if re.search(r'/0\d+\.webp$|/1\d\d\.webp$|/2\d\d\.webp$',k):continue
  with open(REPO/f,'rb') as fh:
   fh.seek(o);b=fh.read(n)
  with Image.open(io.BytesIO(b)) as im:
   out.append(dict(key=k,package=f,bytes=n,width=im.width,height=im.height))
 c=REPO/f'card{cid}.webp'
 if c.exists():
  with Image.open(c) as im:out.append(dict(key=c.name,package=c.name,bytes=c.stat().st_size,width=im.width,height=im.height))
 return out

def profile(M,w,body,BR):
 rows=[]
 sign=w['sign']
 # Exact radial rays at lateral sections, plus a side-view marching measurement.
 sections={
  'inner':w['cx']-sign*.40*(w['xhi']-w['xlo']),
  'center':w['cx'],
  'outer':w['cx']+sign*.40*(w['xhi']-w['xlo'])}
 angles=list(range(0,181,15))
 dirs=np.array([[0,math.cos(math.radians(a)),math.sin(math.radians(a))] for a in angles])
 results={}
 for sec,x in sections.items():
  O=np.tile([x,w['hy'],w['hz']],(len(angles),1)).astype(float)
  d,h=rays(body,O,dirs)
  dp,hp=rays(body,O,dirs,np.isin(BR,[1]))
  results[sec]=(d,h,dp,hp)

 # Side silhouette: cast from outside along -sign X toward the car.
 # Count only outer body surfaces within 100 mm inward of the tyre outer edge,
 # or outside it. This avoids treating deep internal liners as the visible lip.
 outer=w['xhi'] if sign>0 else w['xlo']
 near_outer=np.max(sign*body[:,:,0],axis=1)>=abs(outer)-.100
 silhouette=body[near_outer]
 sil_roles=BR[near_outer]
 steps=np.arange(.20,w['R']+.351,.002)
 for j,a in enumerate(angles):
  row=dict(angle=a)
  for sec,(d,h,dp,hp) in results.items():
   row[sec]=None if h[j]<0 else dict(gapMm=mm(d[j]-w['R']),role=int(BR[h[j]]))
   if sec in ('outer','center'):
    row[sec+'Paint']=None if hp[j]<0 else dict(gapMm=mm(dp[j]-w['R']),role=int(BR[hp[j]]))
  O=np.zeros((len(steps),3));O[:,0]=sign*2
  O[:,1]=w['hy']+steps*dirs[j,1];O[:,2]=w['hz']+steps*dirs[j,2]
  D=np.tile([-sign,0,0],(len(steps),1)).astype(float)
  d,h=rays(silhouette,O,D)
  ks=np.flatnonzero(h>=0)
  if len(ks):
   k=int(ks[0]);x=2-d[k]
   row['side']=dict(gapMm=mm(steps[k]-w['R']),role=int(sil_roles[h[k]]),outwardMm=mm(sign*(sign*x-outer)))
   row['side']['outwardMm']=mm(x-abs(outer))
  else:row['side']=None
  rows.append(row)
 return rows

def run():
 start=time.time()
 ext=json.loads((ROOT/'extracted/extract.json').read_text())
 result=dict(extract=ext,textures=textures(ext['car']),lods={})
 for lod in ['near','far']:
  M=load(lod);p=M['p'];I=M['I'];G=M['G'];R=M['R']
  tri=p[I];body=arr(tri[G==0]);BR=R[G==0]
  areas=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)/2
  stats=dict(vertices=len(p),triangles=len(I),indexBytes=M['width'],bytes=len(M['bytes']),
   sha256=hashlib.sha256(M['bytes']).hexdigest(),roundtripExact=True,
   axle=[float(x) for x in M['ax']],min=p.min(0).tolist(),max=p.max(0).tolist(),
   size=(p.max(0)-p.min(0)).tolist(),engineHalfTrack=M['engineHalfTrack'],
   bodyMinZ=float(body[:,:,2].min()),degenerateTriangles=int((areas<1e-12).sum()),
   mixedGroupTriangles=int(np.any(M['g'][I]!=M['g'][I[:,0,None]],axis=1).sum()),
   mixedRoleTriangles=int(np.any(M['m'][I]!=M['m'][I[:,0,None]],axis=1).sum()),
   unknownGroups=[int(x) for x in np.unique(G) if x>8],
   roles={str(int(r)):{str(int(g)):int(((R==r)&(G==g)).sum()) for g in np.unique(G[R==r])} for r in np.unique(R)},
   groups={str(int(g)):int((G==g).sum()) for g in np.unique(G)},
   role12Vertices=int((M['m']==12).sum()))
  out=dict(stats=stats,wheels={})
  result['lods'][lod]=out
  bb=bounds(body)
  for g,w in M['wheels'].items():
   sectionSel=(bb[:,3]>=min(w['xlo'],w['pivot'])-.4)&(bb[:,0]<=max(w['xhi'],w['pivot'])+.4)&(bb[:,4]>=w['hy']-.8)&(bb[:,1]<=w['hy']+.8)&(bb[:,5]>=w['hz']-.8)&(bb[:,2]<=w['hz']+1)
   steering=[]
   for rack in (np.linspace(-.52,.52,9) if g<=2 else [0.]):
    yaw=ack(float(rack),w['pivot'],float(sum(M['ax'][:2]))) if g<=2 else 0.
    co=cylinder(body,w,yaw,0)
    up,ku=first(co,0);down,kd=first(co,1)
    bi=np.flatnonzero(G==0)
    def contact(k):
     return dict(triangle=int(bi[k]),role=int(BR[k]),center=[rnd(x) for x in body[k].mean(0)]) if k>=0 else None
    steering.append(dict(rackRad=round(float(rack),4),yawDeg=round(math.degrees(yaw),3),
      firstCompressionMm=0. if up<0 else mm(up),
      compressionContact=contact(ku) if up<1e8 else None,
      firstReboundMm=0. if down<0 else (-mm(down) if down<1e8 else None),
      reboundContact=contact(kd) if down<1e8 else None))
   out['wheels'][str(g)]=dict(geometry=w,limits=travel_limits(w,g<=2),
     profile=profile(M,w,body[sectionSel],BR[sectionSel]),continuous=steering)
  save('qa.json',result)
  print(lod,'profiles done',round(time.time()-start,1),'s',flush=True)

if __name__=='__main__':
 run()
