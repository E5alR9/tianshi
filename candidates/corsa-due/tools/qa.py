#!/usr/bin/python3
"""CORSA DUE baseline QA. Measurement only; no geometry or shared physics changes."""
import os, sys, json, struct, math, csv, subprocess, tempfile, ctypes, hashlib, time
from pathlib import Path
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parent.parent
REPO=ROOT.parent.parent
DATA=ROOT/'data'; RENDERS=ROOT/'renders'
DATA.mkdir(exist_ok=True); RENDERS.mkdir(exist_ok=True)
TMP=tempfile.TemporaryDirectory(prefix='corsa-due-')
libpath=Path(TMP.name)/'geom.so'
subprocess.run([os.environ.get('CC','cc'),'-O3','-shared','-fPIC',str(ROOT/'tools/geom.c'),'-o',str(libpath),'-lm'],check=True)
L=ctypes.CDLL(str(libpath))
P=ctypes.c_void_p; I=ctypes.c_int
L.cylinder.argtypes=[P,I,P,P,P,P]
L.triangles.argtypes=[P,I,P,I,P,I,P,P]; L.triangles.restype=I
L.render.argtypes=[P,P,I,I,I,P,P,P,P]

def arr(a,dt=np.float64): return np.ascontiguousarray(a,dtype=dt)
def ptr(a): return a.ctypes.data_as(P)
def save(name,obj):
    p=DATA/name; t=p.with_suffix(p.suffix+'.tmp')
    t.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n');t.replace(p)
def csvout(name,rows):
    if not rows:return
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with open(DATA/name,'w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)
def mm(x): return None if x is None or abs(x)>100 else round(float(x)*1000,2)

NAMES={1:'烤漆車身',2:'前擋玻璃',3:'深色件／輪組件',4:'黑色飾件',5:'內襯／深色面',6:'亮金屬',7:'合金',8:'前燈',9:'尾燈',10:'輪胎',12:'橘紅漆（卡鉗等）',14:'黑色亮面',15:'燈罩',16:'黑色塑膠',19:'底盤',25:'深色材質',27:'金屬',28:'車牌'}

def parse(path):
    b=Path(path).read_bytes()
    n,c=struct.unpack_from('<II',b,0)
    ax=np.array(struct.unpack_from('<fff',b,8))
    stride=(len(b)-20-12*n)/c
    assert stride in (2,4) and c%3==0
    dt=np.dtype([('p','<i2',(3,)),('normal','i1',(3,)),('role','u1'),('group','u1'),('spare','u1')])
    v=np.frombuffer(b,dt,n,20)
    idx=np.frombuffer(b,'<u2' if stride==2 else '<u4',c,20+12*n).astype(np.int64).reshape(-1,3)
    assert idx.min()>=0 and idx.max()<n
    p=v['p'].astype(np.float64)/10000
    mixed=np.any((v['role'][idx]!=v['role'][idx[:,:1]]) | (v['group'][idx]!=v['group'][idx[:,:1]]),axis=1)
    assert not mixed.any(),'Mixed triangle attributes'
    return dict(b=b,p=p,v=v,idx=idx,ax=ax,T=arr(p[idx]),role=v['role'][idx[:,0]].astype(int),
                group=v['group'][idx[:,0]].astype(int),stride=int(stride))

def ack(rack,x,wb):
    t=math.tan(rack)
    return math.atan(t/(1-x*t/wb))

def forward(T,h,yaw=0,bump=0):
    o=np.array(T,dtype=float,copy=True)
    d=o-h;c=math.cos(yaw);s=math.sin(yaw)
    o[...,0]=h[0]+c*d[...,0]-s*d[...,1]
    o[...,1]=h[1]+s*d[...,0]+c*d[...,1]
    o[...,2]=o[...,2]+bump
    return o

class Car:
 def __init__(self,lod,hubwidth=None):
    info=json.loads((ROOT/'mesh/manifest.json').read_text())
    n=info['car']
    self.m=m=parse(ROOT/'mesh'/f'{"car" if lod=="near" else "far"}{n}.bin')
    self.lod=lod
    v=m['v']; sel=(v['group']==1)&(v['role']==10)
    xs=m['p'][sel,0]
    self.ownhub=abs((xs.min()+xs.max())/2)
    self.hubwidth=float(self.ownhub if hubwidth is None else hubwidth)
    self.body=np.flatnonzero(m['group']==0)
    self.w={}
    for g in range(1,5):
      tyre=m['T'][(m['group']==g)&(m['role']==10)]
      pts=tyre.reshape(-1,3)
      sign=1 if pts[:,0].mean()>0 else -1
      h=np.array([sign*self.hubwidth,-m['ax'][0] if g<=2 else m['ax'][1],m['ax'][2]])
      xlo,xhi=pts[:,0].min(),pts[:,0].max()
      R=np.hypot(pts[:,1]-h[1],pts[:,2]-h[2]).max()
      label=('F' if g<=2 else 'R')+('L' if sign>0 else 'R')
      # Conservative AABB overlap; retains large triangles whose centroids are distant.
      B=m['T'];lo=B.min(1);hi=B.max(1)
      reach=R+abs((xlo+xhi)/2-h[0])+(xhi-xlo)+.12
      near=(m['group']!=g)&(m['group']!=g+4)
      near &= (hi[:,0]>=h[0]-reach)&(lo[:,0]<=h[0]+reach)&(hi[:,1]>=h[1]-reach)&(lo[:,1]<=h[1]+reach)&(hi[:,2]>=h[2]-R-.12)&(lo[:,2]<=h[2]+R+.12+.23)
      bi=np.flatnonzero(near&(m['group']==0))
      self.w[g]=dict(g=g,label=label,h=h,sign=sign,cy=arr([xlo,xhi,h[1],h[2],R]),R=float(R),
                    tx=float((xlo+xhi)/2),bi=bi,B=arr(B[bi]))

 def cylinder(self,g,yaw=0,bump=0):
    w=self.w[g];out=np.empty(len(w['B']))
    q=arr([*w['h'],yaw,bump,0])
    L.cylinder(ptr(w['B']),len(w['B']),ptr(q),ptr(w['cy']),ptr(out),None)
    return out

 def intersections(self,amask,B,g=None,yaw=0,bump=0,spin=0):
    A=arr(self.m['T'][amask]);B=arr(B)
    hits=np.zeros(len(B),np.int32)
    if not len(A) or not len(B):return 0,hits
    q=arr([0,0,0,0,0,0] if g is None else [*self.w[g]['h'],yaw,bump,spin])
    n=L.triangles(ptr(A),len(A),ptr(B),len(B),ptr(q),int(g is not None),ptr(hits),None)
    return int(n),hits

def parts(car,indices,weights=None):
 d={}
 for j,i in enumerate(indices):
   val=1 if weights is None else int(weights[j])
   if val:
     k=f"g{int(car.m['group'][i])}/r{int(car.m['role'][i])}"
     d[k]=d.get(k,0)+val
 return dict(sorted(d.items(),key=lambda x:-x[1]))

def inventory(cars):
 rows=[];summary={}
 for lod,c in cars.items():
   m=c.m;v=m['v'];T=m['T']
   area2=np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1)
   normals=v['normal'].astype(int)
   zero=np.all(normals==0,axis=1)&(v['role']!=28)
   for g in range(int(v['group'].max())+1):
    for r in np.unique(v['role'][v['group']==g]):
      r=int(r);sel=(m['group']==g)&(m['role']==r)
      pts=T[sel].reshape(-1,3)
      rows.append(dict(lod=lod,group=g,group_name=('車身' if g==0 else c.w[(g-1)%4+1]['label']+(' 卡鉗' if g>4 else ' 輪組' if g<5 else ' 其他')),
        role=r,description=NAMES.get(r,'未命名'),vertices=int(((v['group']==g)&(v['role']==r)).sum()),triangles=int(sel.sum()),
        min_m=np.round(pts.min(0),4).tolist() if len(pts) else '',max_m=np.round(pts.max(0),4).tolist() if len(pts) else ''))
   summary[lod]=dict(vertices=len(v),triangles=len(T),index_bytes=m['stride'],bytes=len(m['b']),
      axle_m=m['ax'].round(5).tolist(),bounds_min_m=m['p'].min(0).round(4).tolist(),bounds_max_m=m['p'].max(0).round(4).tolist(),
      size_m=np.ptp(m['p'],axis=0).round(4).tolist(),
      body_triangles=int((m['group']==0).sum()),wheel_triangles=int(((m['group']>=1)&(m['group']<=4)).sum()),
      caliper_triangles=int(((m['group']>=5)&(m['group']<=8)).sum()),
      degenerate_triangles=int((area2<1e-10).sum()),zero_normal_vertices=int(zero.sum()),
      unused_vertices=int(len(v)-len(np.unique(m['idx']))),
      role12_vertices=int((v['role']==12).sum()),role12_triangles=int((m['role']==12).sum()),
      other_group_vertices=int((v['group']>8).sum()),spare_values=np.unique(v['spare']).astype(int).tolist(),
      engine_pivot_halfwidth_m=round(c.hubwidth,5),own_lod_halfwidth_m=round(float(c.ownhub),5),
      wheels={str(g):dict(label=w['label'],engine_hub_m=w['h'].round(5).tolist(),tyre_center_x_m=round(w['tx'],5),
          tyre_x_range_m=w['cy'][:2].round(5).tolist(),radius_mm=mm(w['R']),width_mm=mm(w['cy'][1]-w['cy'][0]),
          tyre_bottom_mm=mm(m['T'][(m['group']==g)&(m['role']==10)][:,:,2].min())) for g,w in c.w.items()})
 csvout('roles.csv',rows);save('inventory.json',summary)
 return summary

def radial_rays(T,h,x,angles):
 """Intersect 3D rays at constant x with triangles; return all positive distances."""
 out=[]
 for a in angles:
   d=np.array([0.,math.cos(math.radians(a)),math.sin(math.radians(a))])
   o=np.array([x,h[1],h[2]])
   # 2D line x = constant, intersect each triangle with plane, then ray in YZ.
   hits=[]
   lo=T[:,:,0].min(1);hi=T[:,:,0].max(1)
   S=T[(lo<=x)&(hi>=x)]
   edges=[]
   segments=np.full((len(S),3,3),np.nan)
   counts=np.zeros(len(S),int)
   for k in range(3):
      p=S[:,k];q=S[:,(k+1)%3]
      den=q[:,0]-p[:,0]
      cross=((p[:,0]-x)*(q[:,0]-x)<=0)&(np.abs(den)>1e-15)
      t=np.divide(x-p[:,0],den,out=np.zeros_like(den),where=np.abs(den)>1e-15)
      pt=p+t[:,None]*(q-p)
      jj=np.flatnonzero(cross)
      segments[jj,counts[jj]]=pt[jj];counts[jj]+=1
      const=(np.abs(den)<=1e-15)&(np.abs(p[:,0]-x)<1e-10)
   # Triangles lying exactly on the plane: collect all their edges separately.
   starts=list(segments[counts>=2,0]);ends=list(segments[counts>=2,1])
   flat=np.all(np.abs(S[:,:,0]-x)<1e-10,axis=1)
   for k in range(3):
      starts.extend(S[flat,k]);ends.extend(S[flat,(k+1)%3])
   if starts:
      p=np.array(starts);q=np.array(ends)
      e=q-p; f=p-o
      den=d[1]*e[:,2]-d[2]*e[:,1]
      good=np.abs(den)>1e-14
      t=np.divide(f[:,1]*e[:,2]-f[:,2]*e[:,1],den,out=np.zeros_like(den),where=good)
      u=np.divide(f[:,1]*d[2]-f[:,2]*d[1],den,out=np.zeros_like(den),where=good)
      valid=good&(t>0)&(u>=-1e-8)&(u<=1+1e-8)
      hits=sorted(t[valid].tolist())
   out.append(hits)
 return out

def profiles(cars):
 rows=[];tops=[]
 angles=list(range(0,181,15))
 for lod,c in cars.items():
  m=c.m
  for g,w in c.w.items():
   h=w['h'];s=w['sign'];B=w['B'];bi=w['bi']
   outer=w['cy'][1] if s>0 else w['cy'][0]
   # Outer visible-side band: from 30 mm inside outer tyre face to the body exterior.
   bodylo=np.minimum(s*B[:,:,0].min(1),s*B[:,:,0].max(1))
   bodyhi=np.maximum(s*B[:,:,0].min(1),s*B[:,:,0].max(1))
   # Use a fixed outer section 15 mm inboard of the outer tyre face.
   x=outer-s*.015
   # Exclude anything entirely below? Keep all body geometry.
   allhits=radial_rays(B,h,x,angles)
   paint=B[m['role'][bi]==1]
   # Paint lip may lie outboard of tyre. Sample several outer sections and use the
   # representative section; also determine outer painted silhouette by side projection later.
   for ai,a in enumerate(angles):
      hits=allhits[ai]
      ph=radial_rays(paint,h,x,[a])[0] if len(paint) else []
      first=hits[0] if hits else None
      rows.append(dict(lod=lod,wheel=w['label'],group=g,angle_deg=a,section_x_m=round(float(x),4),
        body_radius_mm=mm(first),body_gap_mm=mm(None if first is None else first-w['R']),
        paint_radius_mm=mm(ph[0] if ph else None),paint_gap_mm=mm(ph[0]-w['R'] if ph else None)))
   # Vertical line directly above tyre centre.
   xcenter=w['tx']
   center=radial_rays(B,h,xcenter,[90])[0]
   print(lod,w['label'],'profile top',rows[-7], 'center',mm(center[0]-w['R']) if center else None,flush=True)
 csvout('static_profile.csv',rows)
 return rows
