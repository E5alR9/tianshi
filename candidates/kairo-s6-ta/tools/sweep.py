#!/usr/bin/env python3
"""Sampled suspension/steering audit. +compression moves wheels upward relative to body."""
import sys, os, json, csv, ctypes, math, time, subprocess, tempfile
sys.dont_write_bytecode=True
from pathlib import Path
from collections import Counter, defaultdict
from multiprocessing import Pool
import numpy as np
from format_check import parse
from components import components

ROOT=Path(__file__).resolve().parents[3]
LABEL={1:'FR_g1',2:'FL_g2',3:'RR_g3',4:'RL_g4'}
from travel import definitions, samples
LIB=None

def arr(a):return np.ascontiguousarray(a,dtype=np.float64)
def ptr(a):return ctypes.c_void_p(a.ctypes.data)
def library(path):
 global LIB
 LIB=ctypes.CDLL(str(path))
 LIB.tree_new.restype=ctypes.c_void_p
 LIB.tree_new.argtypes=[ctypes.c_void_p,ctypes.c_int]
 LIB.tree_free.argtypes=[ctypes.c_void_p]
 LIB.tree_test.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_int]
 LIB.cylinder_hits.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_double,ctypes.c_double,ctypes.c_void_p]
 return LIB

class Tree:
 def __init__(self,T):
  T=arr(T);self.n=len(T);self.h=LIB.tree_new(ptr(T),self.n)
 def close(self):
  if self.h:LIB.tree_free(self.h);self.h=None

def rx(a):
 c,s=math.cos(a),math.sin(a)
 return np.array([[1.,0,0],[0,c,-s],[0,s,c]])
def rz(a):
 c,s=math.cos(a),math.sin(a)
 return np.array([[c,-s,0],[s,c,0],[0,0,1.]])
def matrix(R,t):return arr(np.r_[np.asarray(R).ravel(),t])
def inverse(hub,yaw=0,bump=0,spin=0):
 hub=np.asarray(hub,float);R=rz(yaw)@rx(spin)
 inv=R.T
 return inv,hub-inv@(hub+np.array([0.,0,bump]))

def test(A,B,M,distance=True):
 h=np.zeros(B.n,np.int32);o=np.zeros(11,np.float64)
 R,t=M;mat=matrix(R,t)
 LIB.tree_test(A.h,B.h,ptr(mat),ptr(h),ptr(o),int(distance))
 return o,h

def ack(rack,x,L):
 t=math.tan(rack)
 return math.atan(t/(1-x*t/L))

def write_csv(path,rows):
 if not rows:raise ValueError('empty CSV '+str(path))
 with open(path,'w',newline='') as f:
  w=csv.DictWriter(f,lineterminator=chr(10),fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def selftest():
 A=Tree([[[0,0,0],[1,0,0],[0,1,0]]])
 tests=[
  ([[[0,0,.1],[1,0,.1],[0,1,.1]]],0,.1),
  ([[[.2,.2,-1],[.2,.2,1],[.8,.1,0]]],1,0),
  ([[[2,0,0],[3,0,0],[2,1,0]]],0,1),
 ]
 # Last separation is 1 m; distance is capped at .30 m.
 tests[2]=([[[1.2,0,0],[2,0,0],[2,1,0]]],0,.2)
 for b,hit,d in tests:
  B=Tree(b);o,_=test(A,B,(np.eye(3),np.zeros(3)));B.close()
  assert bool(o[0])==bool(hit),(o,hit)
  assert abs(o[2]-d)<1e-6,(o,d)
 # Transformed parallel planes
 B=Tree([[[0,0,0],[1,0,0],[0,1,0]]])
 o,_=test(A,B,(rz(.3),np.array([0,0,.05])));B.close()
 assert abs(o[2]-.05)<1e-6,o
 A.close()
 C=arr([[[0,-1,-1],[0,1,-1],[0,0,1]],[[.5,-1,-1],[.5,1,-1],[.5,0,1]],[[0,1,0],[0,2,0],[0,1,1]]])
 h=np.zeros(3,np.int32);LIB.cylinder_hits(ptr(C),3,.13,.345,ptr(h))
 assert h.tolist()==[1,0,0],h

def init_worker(path):library(path)

def run(job):
 src,lod,g,mode=job;src=Path(src);start=time.time()
 axle='front' if g<=2 else 'rear'
 limit=next(r for r in definitions() if r['mode']==mode and r['axle']==axle)
 travels=samples(limit['min_mm'],limit['max_mm'])
 M=parse(src/(lod+'.bin'));N=parse(src/'near.bin')
 F=M['idx'].reshape(-1,3);T=M['p'][F];G=M['g'][F[:,0]];R=M['m'][F[:,0]]
 C=components(M)
 tx=N['p'][(N['g']==1)&(N['m']==10),0]
 pivot=abs((tx.min()+tx.max())/2)
 sign=-1 if g in (1,3) else 1
 hub=np.array([sign*pivot,-M['ax'][0] if g<=2 else M['ax'][1],M['ax'][2]])
 L=sum(M['ax'][:2])
 masks=dict(tire=(G==g)&(R==10),rim=(G==g)&(R!=10),wheel=(G==g),caliper=(G==g+4))
 trees={k:Tree(T[m]) for k,m in masks.items()}
 tp=M['p'][(M['g']==g)&(M['m']==10)]
 cx=(tp[:,0].min()+tp[:,0].max())/2;hw=(tp[:,0].max()-tp[:,0].min())/2
 radius=float(np.hypot(tp[:,1]-hub[1],tp[:,2]-hub[2]).max())
 lo=T.min(1);hi=T.max(1)
 reach=float(np.hypot(*(T[(G==g)|(G==g+4)].reshape(-1,3)[:,:2]-hub[:2]).T).max())+.32
 bl=hub+[-reach,-reach,-.344-1.0]
 bh=hub+[reach,reach,1.1]
 bodyids=np.flatnonzero((G==0)&np.all(hi>=bl,axis=1)&np.all(lo<=bh,axis=1))
 body=Tree(T[bodyids]);BT=T[bodyids]
 tire_rows=[];mech_rows=[];contacts=defaultdict(lambda:dict(poses=0,pairs=0,first=None))
 racks=np.linspace(-.52,.52,9) if g<=2 else np.array([0.])

 def record(pair,o,h,ids,pose):
  loc=o[3:6] if o[0] else o[6:9]
  if o[0]:
   ii=int(o[1]);fi=int(ids[ii]);role=int(R[fi]);comp=int(C[fi])
  elif o[10]>=0:
   fi=int(ids[int(o[10])]);role=int(R[fi]);comp=int(C[fi])
  else:role=-1;comp=-1
  hr=Counter()
  seen=set()
  for j in np.flatnonzero(h):
   fi2=int(ids[j]);hr[int(R[fi2])]+=int(h[j])
   key=(pair,int(G[fi2]),int(R[fi2]),int(C[fi2]))
   a=contacts[key];a['poses']+=int(key not in seen);seen.add(key);a['pairs']+=int(h[j])
   if a['first'] is None:
    a['first']=(pose['rack_rad'],pose['travel_mm'],pose['spin_deg'],*[round(float(v),4) for v in T[fi2].mean(0)])
  return dict(triangle_pairs=int(o[0]),distance_mm=round(float(o[2])*1000,3),
    distance_capped=int(o[2]>=.299999),location_x_m=round(float(loc[0]),4) if role>=0 else '',
    location_y_m=round(float(loc[1]),4) if role>=0 else '',location_z_m=round(float(loc[2]),4) if role>=0 else '',
    target_role=role,target_component=comp,hit_roles=json.dumps(dict(sorted(hr.items())),separators=(',',':')))

 for rack in racks:
  yaw=ack(float(rack),hub[0],L) if g<=2 else 0.
  for tm in travels:
   bump=tm/1000
   inv=inverse(hub,yaw,bump)
   pose=dict(mode=mode,lod=lod,group=g,wheel=LABEL[g],rack_rad=round(float(rack),4),
             wheel_angle_deg=round(math.degrees(yaw),3),travel_mm=tm,spin_deg=0)
   LBT=arr(BT@inv[0].T+inv[1])
   LBT[...,0]-=cx;LBT[...,1]-=hub[1];LBT[...,2]-=hub[2]
   # Restrict to triangles whose bounding boxes overlap the tire envelope.
   ll=LBT.min(1);hh=LBT.max(1)
   sel=np.flatnonzero((hh[:,0]>=-hw)&(ll[:,0]<=hw)&(hh[:,1]>=-radius)&(ll[:,1]<=radius)&(hh[:,2]>=-radius)&(ll[:,2]<=radius))
   ch=np.zeros(len(sel),np.int32);sub=arr(LBT[sel])
   nc=LIB.cylinder_hits(ptr(sub),len(sel),hw,radius,ptr(ch)) if len(sel) else 0
   o,h=test(trees['tire'],body,inv)
   tire_rows.append(dict(**pose,**record('tire_body',o,h,bodyids,pose),solid_envelope_body_triangles=int(nc)))
   for pair,a,b,ids,mat in [
      ('rotating_rim_body','rim',body,bodyids,inv),
      ('caliper_body','caliper',body,bodyids,inv),
      ('rotating_wheel_caliper','wheel',trees['caliper'],np.flatnonzero(masks['caliper']),(np.eye(3),np.zeros(3)))]:
    o,h=test(trees[a],b,mat)
    q=o[6:9].copy()
    rec=record(pair,o,h,ids,pose)
    # The caliper target moves with the assembly; convert its coordinates back to body space.
    if pair=='rotating_wheel_caliper' and rec['target_role']>=0:
     p=np.array([rec['location_x_m'],rec['location_y_m'],rec['location_z_m']])
     p=rz(yaw)@(p-hub)+hub+[0,0,bump]
     rec.update(location_x_m=round(float(p[0]),4),location_y_m=round(float(p[1]),4),location_z_m=round(float(p[2]),4))
    mech_rows.append(dict(**pose,pair=pair,**rec))
   # Additional wheel rotations at the principal travel and steering limits.
   if tm in (travels[0],0,travels[-1]) and (g>2 or abs(abs(float(rack))-.52)<1e-8 or abs(float(rack))<1e-8):
    for deg in (45,90):
     sp=math.radians(deg);pose2=dict(pose,spin_deg=deg)
     spun=inverse(hub,yaw,bump,sp)
     calmat=(rx(sp).T,hub-rx(sp).T@hub)
     for pair,a,b,ids,mat in [
       ('tire_body','tire',body,bodyids,spun),
       ('rotating_rim_body','rim',body,bodyids,spun),
       ('rotating_wheel_caliper','wheel',trees['caliper'],np.flatnonzero(masks['caliper']),calmat)]:
      o,h=test(trees[a],b,mat)
      rec=record(pair,o,h,ids,pose2)
      if pair=='rotating_wheel_caliper' and rec['target_role']>=0:
        p=np.array([rec['location_x_m'],rec['location_y_m'],rec['location_z_m']])
        p=rz(yaw)@(p-hub)+hub+[0,0,bump]
        rec.update({k:round(float(v),4) for k,v in zip(['location_x_m','location_y_m','location_z_m'],p)})
      if pair=='tire_body':tire_rows.append(dict(**pose2,**rec,solid_envelope_body_triangles=int(nc)))
      else:mech_rows.append(dict(**pose2,pair=pair,**rec))
 for t in [*trees.values(),body]:t.close()
 cr=[]
 for (pair,gg,role,comp),a in sorted(contacts.items()):
  f=a['first']
  cr.append(dict(mode=mode,lod=lod,wheel=LABEL[g],pair=pair,target_group=gg,target_role=role,target_component=comp,
    tested_poses=a['poses'],triangle_pairs_sum=a['pairs'],first_rack_rad=f[0],first_travel_mm=f[1],first_spin_deg=f[2],
    target_triangle_center_x_m=f[3],target_triangle_center_y_m=f[4],target_triangle_center_z_m=f[5]))
 print(f'{lod} {LABEL[g]} done in {time.time()-start:.1f}s',flush=True)
 return tire_rows,mech_rows,cr

def main():
 src=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
 with tempfile.TemporaryDirectory(prefix='kairo-audit-') as td:
  lib=Path(td)/'geometry.so'
  subprocess.run(['gcc','-O3','-shared','-fPIC',str(Path(__file__).with_name('geometry.c')),'-lm','-o',str(lib)],check=True)
  library(lib);selftest()
  jobs=[(str(src),lod,g,mode) for mode in ('rigid','classic') for lod in ('near','far') for g in range(1,5)]
  with Pool(min(8,os.cpu_count() or 1),initializer=init_worker,initargs=(str(lib),)) as pool:
   res=pool.map(run,jobs,chunksize=1)
 for i,name in enumerate(['tire_sweep.csv','mechanical_sweep.csv','contact_components.csv']):
  write_csv(out/name,[r for result in res for r in result[i]])

if __name__=='__main__':main()
