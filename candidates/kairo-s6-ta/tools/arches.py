#!/usr/bin/env python3
"""Radial arch profiles and penetration into the tire envelope."""
import sys, json, csv, math
sys.dont_write_bytecode=True
from pathlib import Path
import numpy as np
from format_check import parse
from components import components

def rays(T,O,D):
 # O and D: (nr,3); return nearest hit and triangle index.
 out=np.full(len(O),np.inf);hit=np.full(len(O),-1,int)
 if not len(T):return out,hit
 a=T[:,0];e1=T[:,1]-a;e2=T[:,2]-a
 for k,(o,d) in enumerate(zip(O,D)):
  p=np.cross(np.broadcast_to(d,e2.shape),e2)
  det=np.einsum('ij,ij->i',e1,p)
  ok=np.abs(det)>1e-12
  inv=np.zeros(len(T));inv[ok]=1/det[ok]
  s=o-a;u=np.einsum('ij,ij->i',s,p)*inv
  q=np.cross(s,e1);v=(q@d)*inv;t=np.einsum('ij,ij->i',e2,q)*inv
  good=ok&(u>=-1e-8)&(v>=-1e-8)&(u+v<=1+1e-8)&(t>=0)
  if good.any():
   tt=np.where(good,t,np.inf);j=int(np.argmin(tt));out[k]=tt[j];hit[k]=j
 return out,hit

def clip_x(poly,b,sign):
 out=[]
 if not len(poly):return out
 for i in range(len(poly)):
  a=poly[i];c=poly[(i+1)%len(poly)]
  ia=sign*(a[0]-b)>=0;ic=sign*(c[0]-b)>=0
  if ia:out.append(a)
  if ia!=ic:
   t=(b-a[0])/(c[0]-a[0]);out.append(a+t*(c-a))
 return out

def penetration(poly):
 """Minimum radial distance of a clipped polygon from local wheel axis."""
 if not poly:return np.inf
 best=np.inf;pos=neg=False
 for i in range(len(poly)):
  a=np.asarray(poly[i])[1:];b=np.asarray(poly[(i+1)%len(poly)])[1:]
  d=b-a;ll=d@d;t=np.clip(-(a@d)/ll,0,1) if ll else 0
  best=min(best,float(np.linalg.norm(a+t*d)))
  cr=a[0]*b[1]-a[1]*b[0]
  if cr>1e-12:pos=True
  if cr< -1e-12:neg=True
 if len(poly)>=3 and (pos!=neg):
  # A projected triangle with consistent winding can enclose the origin.
  angles=np.arctan2([p[2] for p in poly],[p[1] for p in poly])
  total=0
  for i in range(len(angles)):
   total+=(angles[(i+1)%len(angles)]-angles[i]+np.pi)%(2*np.pi)-np.pi
  if abs(total)>np.pi:best=0
 return best

def save(path,rows):
 with open(path,'w',newline='') as f:
  w=csv.DictWriter(f,lineterminator=chr(10),fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def measure(path,car,lod):
 M=parse(path);F=M['idx'].reshape(-1,3);T=M['p'][F]
 G=M['g'][F[:,0]];R=M['m'][F[:,0]];C=components(M)
 rows=[];summary=[]
 for g in range(1,5):
  sg=-1 if g in (1,3) else 1
  hy=-M['ax'][0] if g<=2 else M['ax'][1];hz=M['ax'][2]
  tp=M['p'][(M['g']==g)&(M['m']==10)]
  lo,hi=tp[:,0].min(),tp[:,0].max();cx=(lo+hi)/2
  outer=hi if sg>0 else lo
  rad=float(np.hypot(tp[:,1]-hy,tp[:,2]-hz).max())
  tiretop=float(tp[:,2].max())
  near=(G==0)&(T[:,:,0].max(1)>=min(lo,hi)-.03)&(T[:,:,0].min(1)<=max(lo,hi)+.3 if sg>0 else T[:,:,0].min(1)<=hi+.03)
  near &= (T[:,:,1].max(1)>hy-.9)&(T[:,:,1].min(1)<hy+.9)&(T[:,:,2].min(1)<1.5)
  if sg<0:near &= T[:,:,0].max(1)>=lo-.3
  ids=np.flatnonzero(near);B=T[ids]
  xs={'inner':cx-sg*(hi-lo)*.4,'center':cx,'outer':cx+sg*(hi-lo)*.4}
  angles=list(range(0,181,15))
  values={}
  for name,x in xs.items():
   O=np.tile([x,hy,hz],(len(angles),1)).astype(float)
   D=np.array([[0,math.cos(math.radians(a)),math.sin(math.radians(a))] for a in angles])
   for kind in ['any','paint']:
    sel=np.arange(len(B)) if kind=='any' else np.flatnonzero(R[ids]==1)
    dist,h=rays(B[sel],O,D)
    for k,a in enumerate(angles):
     fi=int(ids[sel[h[k]]]) if h[k]>=0 else -1
     # 0 degrees points rearward (+Y), 180 forward (-Y).
     point=O[k]+D[k]*dist[k] if fi>=0 else [np.nan]*3
     gap=(dist[k]-rad)*1000 if fi>=0 else ''
     row=dict(car=car,lod=lod,group=g,lateral_section=name,surface=kind,angle_deg=a,
       x_m=round(float(x),4),gap_mm=round(float(gap),2) if fi>=0 else '',
       hit_y_m=round(float(point[1]),4) if fi>=0 else '',hit_z_m=round(float(point[2]),4) if fi>=0 else '',
       role=int(R[fi]) if fi>=0 else '',component=int(C[fi]) if fi>=0 else '')
     rows.append(row);values[name,kind,a]=row

  # Side-view outer fender: cast vertically near/outside the outer tire edge.
  # Report coverage of the tire by sampling lateral rays inward above the wheel.
  # Penetration depth: minimum radial clearance among body surfaces within axial tire slab.
  local=B.copy();local[:,:,1]-=hy;local[:,:,2]-=hz
  minrad=np.inf;worst=-1;inside=0
  for j,tri in enumerate(local):
   if tri[:,0].max()<lo or tri[:,0].min()>hi:continue
   poly=clip_x(list(tri),lo,1);poly=clip_x(poly,hi,-1)
   d=penetration(poly)
   if d<=rad:inside+=1
   if d<minrad:minrad=d;worst=int(ids[j])

  # Lateral coverage by painted fender vertices around this wheel.
  paint=M['p'][(M['g']==0)&(M['m']==1)]
  band=paint[(sg*paint[:,0]>0)&(np.abs(paint[:,1]-hy)<.45)&(paint[:,2]>.25)&(paint[:,2]<.85)]
  coverage=round(float(np.max(sg*band[:,0])-abs(outer))*1000,2) if len(band) else ''

  def val(sec,kind):
   v=values[sec,kind,90]
   if v['hit_z_m']=='':return ''
   return round((v['hit_z_m']-tiretop)*1000,2)
  summary.append(dict(car=car,lod=lod,group=g,wheel={1:'FR',2:'FL',3:'RR',4:'RL'}[g],
    tire_radius_mm=round(rad*1000,2),tire_width_mm=round((hi-lo)*1000,2),
    tire_center_x_m=round(float(cx),4),tire_top_z_m=round(tiretop,4),
    top_inner_any_mm=val('inner','any'),top_center_any_mm=val('center','any'),top_outer_any_mm=val('outer','any'),
    top_inner_paint_mm=val('inner','paint'),top_center_paint_mm=val('center','paint'),top_outer_paint_mm=val('outer','paint'),
    rest_envelope_triangles=inside,rest_radial_penetration_mm=round(max(0,rad-minrad)*1000,2),
    worst_role=int(R[worst]) if worst>=0 else '',worst_component=int(C[worst]) if worst>=0 else '',
    lateral_fender_coverage_mm=coverage))
 return rows,summary

if __name__=='__main__':
 src,out,cmp=map(Path,sys.argv[1:4]);out.mkdir(parents=True,exist_ok=True)
 rows=[];summary=[]
 for car,folder in [('KAIRO S6 TA',src),('KAIRO S6',cmp)]:
  for lod in ['near','far']:
   r,s=measure(folder/(lod+'.bin'),car,lod);rows+=r;summary+=s
 save(out/'arch_profiles.csv',rows);save(out/'arches.csv',summary)
 for s in summary:print(json.dumps(s))
