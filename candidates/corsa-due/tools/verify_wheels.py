#!/usr/bin/python3
"""Independent low-CPU verification of rest poses and the deepest dynamic pose.
Uses edge/triangle intersections, independent of tools/geom.c."""
import sys,struct,json,math,collections,time
sys.dont_write_bytecode=True
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np
from pathlib import Path
ROOT=Path('/workspace/tianshi/corsa-due/candidates/corsa-due')
start=time.time()

def load(kind):
 b=(ROOT/'mesh'/f'{kind}23.bin').read_bytes()
 n,c=struct.unpack_from('<II',b,0)
 ax=struct.unpack_from('<fff',b,8)
 raw=np.frombuffer(b,np.uint8,n*12,20).reshape(n,12)
 p=raw[:,:6].copy().view('<i2').reshape(n,3).astype(float)*.0001
 idx=np.frombuffer(b,'<u2',c,20+12*n).reshape(-1,3)
 return p[idx],raw[idx[:,0],9].astype(int),raw[idx[:,0],10].astype(int),np.array(ax),p,raw

def segtri(a,b,T):
 d=b-a
 e1=T[:,1]-T[:,0];e2=T[:,2]-T[:,0]
 h=np.cross(d,e2);det=np.einsum('ij,ij->i',e1,h)
 ok=np.abs(det)>1e-14
 inv=np.divide(1.,det,out=np.zeros_like(det),where=ok)
 s=a-T[:,0]
 u=np.einsum('ij,ij->i',s,h)*inv
 q=np.cross(s,e1)
 v=np.einsum('ij,ij->i',d,q)*inv
 t=np.einsum('ij,ij->i',e2,q)*inv
 eps=1e-9
 return ok&(u>=-eps)&(v>=-eps)&(u+v<=1+eps)&(t>=-eps)&(t<=1+eps)

def edges(A,i,B,j):
 A=A[i];B=B[j]
 hit=np.zeros(len(A),bool)
 for k in range(3):
  hit|=segtri(A[:,k],A[:,(k+1)%3],B)
  hit|=segtri(B[:,k],B[:,(k+1)%3],A)
 return hit

def clip(poly,axis,val,sg):
 out=[]
 for i,a in enumerate(poly):
  b=poly[(i+1)%len(poly)]
  ia=sg*(a[axis]-val)>=0;ib=sg*(b[axis]-val)>=0
  if ia:out.append(a)
  if ia!=ib:out.append(a+(b-a)*(val-a[axis])/(b[axis]-a[axis]))
 return out

def radial(t,xlo,xhi,cy,cz):
 p=clip(clip(list(t),0,xlo,1),0,xhi,-1)
 if not p:return None,None
 best=(1e9,None)
 for i,a in enumerate(p):
  b=p[(i+1)%len(p)]
  v=b[1:]-a[1:];w=np.array([cy,cz])-a[1:]
  den=v@v
  u=0 if den==0 else np.clip((w@v)/den,0,1)
  q=a+u*(b-a)
  d=np.linalg.norm(q[1:]-np.array([cy,cz]))
  if d<best[0]:best=(float(d),q)
 return best

near=load('car');far=load('far')
raw=near[4]
sel=(near[5][:,10]==1)&(near[5][:,9]==10)
half=abs((raw[sel,0].min()+raw[sel,0].max())/2)

def inverse(B,h,ang,bump):
 o=B.copy();dx=B[...,0]-h[0];dy=B[...,1]-h[1]
 o[...,0]=h[0]+math.cos(ang)*dx+math.sin(ang)*dy
 o[...,1]=h[1]-math.sin(ang)*dx+math.cos(ang)*dy
 o[...,2]-=bump
 return o

def forward(A,h,ang,bump):
 o=A.copy();dx=A[...,0]-h[0];dy=A[...,1]-h[1]
 o[...,0]=h[0]+math.cos(ang)*dx-math.sin(ang)*dy
 o[...,1]=h[1]+math.sin(ang)*dx+math.cos(ang)*dy
 o[...,2]+=bump
 return o

def verify(lod,g,rack=0,bump=0,save=False):
 T,R,G,ax,p,raw=near if lod=='near' else far
 ti=np.flatnonzero((G==g)&(R==10));A=T[ti];pts=A.reshape(-1,3)
 sign=-1 if g%2 else 1
 h=np.array([sign*half,-ax[0] if g<=2 else ax[1],ax[2]])
 ang=math.atan(math.tan(rack)/(1-h[0]*math.tan(rack)/(ax[0]+ax[1]))) if g<=2 else 0
 W=forward(A,h,ang,bump)
 lo=W.reshape(-1,3).min(0);hi=W.reshape(-1,3).max(0)
 B=T
 bi=np.flatnonzero((G==0)&np.all(B.max(1)>=lo,axis=1)&np.all(B.min(1)<=hi,axis=1))
 aa=[];bb=[]
 blo=B[bi].min(1);bhi=B[bi].max(1)
 for k in range(0,len(ti),256):
  ids=ti[k:k+256];ww=W[k:k+256]
  ov=np.all((ww.max(1)[:,None,:]>=blo[None,:,:])&(ww.min(1)[:,None,:]<=bhi[None,:,:]),axis=2)
  x,y=np.nonzero(ov);aa.extend(ids[x]);bb.extend(bi[y])
 aa=np.array(aa,int);bb=np.array(bb,int)
 hit=edges(forward(T[aa],h,ang,bump),np.arange(len(aa)),T[bb],np.arange(len(bb))) if len(aa) else np.zeros(0,bool)
 aa=aa[hit];bb=bb[hit]
 radius=np.hypot(pts[:,1]-h[1],pts[:,2]-h[2])
 xlo=pts[:,0].min();xhi=pts[:,0].max()
 # Independent radial calculation over body candidates.
 best=(1e9,None,None)
 local=inverse(B[bi],h,ang,bump)
 for j,t in zip(bi,local):
  if t[:,0].max()<xlo or t[:,0].min()>xhi:continue
  d,q=radial(t,xlo,xhi,h[1],h[2])
  if d is not None and d<best[0]:best=(d,int(j),q)
 # Compute approximate actual crossing locations by sampling intersections.
 locs=[]
 for a,b in zip(aa,bb):
  found=[]
  for X,Y in [(T[a],inverse(T[b:b+1],h,ang,bump)[0]),(inverse(T[b:b+1],h,ang,bump)[0],T[a])]:
   for k in range(3):
    u=X[k];v=X[(k+1)%3]
    if segtri(u[None,:],v[None,:],Y[None,:])[0]:
     d=v-u;e1=Y[1]-Y[0];e2=Y[2]-Y[0]
     n=np.cross(e1,e2)
     t=((Y[0]-u)@n)/(d@n)
     found.append(u+t*d)
  locs.extend(found)
 locs=np.array(locs)
 radial_locs=np.hypot(locs[:,1]-h[1],locs[:,2]-h[2]) if len(locs) else np.array([])
 q=best[2]
 world=forward(q[None,:],h,ang,bump)[0] if q is not None else None
 inner=sign*(q[0]) if q is not None else 0
 side_in=sign*(xlo if sign>0 else xhi);side_out=sign*(xhi if sign>0 else xlo)
 label=('F' if g<=2 else 'R')+('L' if g%2==0 else 'R')
 res=dict(lod=lod,wheel=label,group=g,rack_rad=rack,angle_deg=round(math.degrees(ang),2),compression_mm=round(bump*1000),
  hub_m=h.round(5).tolist(),tyre_bounds_min_m=pts.min(0).round(4).tolist(),tyre_bounds_max_m=pts.max(0).round(4).tolist(),
  tyre_inner_radius_mm=round(float(radius.min()*1000),2),outer_radius_mm=round(float(radius.max()*1000),2),
  actual_pairs=int(len(aa)),body_roles={str(int(r)):int((R[bb]==r).sum()) for r in np.unique(R[bb])},
  body_triangles=sorted(set(int(x) for x in bb)),
  min_radius_mm=round(best[0]*1000,2),radial_clearance_mm=round((best[0]-radius.max())*1000,2),
  min_triangle=best[1],min_point_world_m=None if world is None else world.round(4).tolist(),
  min_point_local_m=None if q is None else q.round(4).tolist(),
  min_point_from_inner_tyre_side_mm=round(float((inner-side_in)*1000),2),
  min_point_from_outer_tyre_side_mm=round(float((side_out-inner)*1000),2),
  actual_intersection_radius_range_mm=[round(float(radial_locs.min()*1000),2),round(float(radial_locs.max()*1000),2)] if len(locs) else [],
  actual_intersection_abs_x_range_m=[round(float(abs(locs[:,0]).min()),4),round(float(abs(locs[:,0]).max()),4)] if len(locs) else [])
 if len(aa):
  res['example_pair']=dict(tyre_triangle=int(aa[0]),body_triangle=int(bb[0]),tyre_vertices=T[aa[0]].round(4).tolist(),body_vertices=T[bb[0]].round(4).tolist())
 return res

if __name__=='__main__':
 import csv
 out=[]
 with open(ROOT/'data/static_interference.csv',encoding='utf-8') as f:
  static={(r['lod'],r['wheel']):r for r in csv.DictReader(f) if r['assembly']=='輪胎'}
 for lod in ['near','far']:
  for g in range(1,5):
   r=verify(lod,g);out.append(r)
   old=static[(lod,r['wheel'])]
   assert r['actual_pairs']==int(old['actual_intersecting_pairs'])
   assert abs(r['radial_clearance_mm']-float(old['cylinder_min_clearance_mm']))<=.02
   lo,hi=r['tyre_bounds_min_m'],r['tyre_bounds_max_m']
   if g%2: assert hi[0]<0
   else: assert lo[0]>0
   if g<=2: assert hi[1]<0
   else: assert lo[1]>0
 r=verify('far',1,-.39,-.048);out.append(r)
 with open(ROOT/'data/dynamic_envelope.csv',encoding='utf-8') as f:
  old=next(x for x in csv.DictReader(f) if x['lod']=='far' and x['wheel']=='FR' and float(x['rack_rad'])==-.39)
 assert abs(r['radial_clearance_mm']-float(old['operating_min_clearance_mm']))<=.02
 (ROOT/'data/wheel_verification.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+chr(10))
 for r in out:
  print(r['lod'],r['wheel'],r['rack_rad'],r['actual_pairs'],r['radial_clearance_mm'])
