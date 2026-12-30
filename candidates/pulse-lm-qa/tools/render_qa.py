#!/usr/bin/env python3
"""Low-cost CPU preview and visible side-view arch measurements. No Blender."""
import json,sys,math,argparse
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path.insert(0,str(HERE))
from analyze import Mesh,WHEEL,transform,ackermann,mm
import geometry as geo

FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
def font(n):return ImageFont.truetype(FONT,n)

COLORS={1:(250,56,136),2:(35,55,78),3:(65,68,76),4:(60,63,72),5:(25,26,30),
6:(190,197,207),7:(125,130,140),8:(190,230,255),9:(235,40,35),10:(35,35,38),
11:(135,138,143),12:(255,155,20),13:(255,135,30),16:(20,21,24),19:(65,65,70),
25:(25,25,28),26:(225,228,232),27:(155,158,165),28:(240,240,240)}

def camera(direction):
 d=np.asarray(direction,float);d/=np.linalg.norm(d)
 up=np.array([0.,0.,1.])
 right=np.cross(up,d);right/=np.linalg.norm(right)
 vertical=np.cross(d,right)
 return right,vertical,d

def render(mesh,direction,size=(1000,480),center=(0,0,.62),scale=180,hide=None,overrides=None,highlight=None):
 right,up,d=camera(direction)
 mask=np.ones(len(mesh.T),bool)
 if hide is not None:mask &= ~np.isin(mesh.g,hide)
 ids=np.flatnonzero(mask)
 T=mesh.T.copy()
 if overrides:
  for g,P in overrides.items():T[mesh.g==g]=P
 T=T[ids]
 Q=T-np.asarray(center)
 S=np.stack([size[0]/2+(Q@right)*scale,size[1]/2-(Q@up)*scale,Q@d],axis=2)
 normal=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0])
 length=np.linalg.norm(normal,axis=1)
 normal/=np.maximum(length[:,None],1e-20)
 light=d*.65+up*.55-right*.30;light/=np.linalg.norm(light)
 shade=.38+.62*np.abs(normal@light)
 col=np.array([COLORS.get(int(r),(120,120,120)) for r in mesh.m[ids]],float)
 col*=shade[:,None]
 if highlight is not None:col[np.isin(ids,highlight)]=[0,220,255]
 img,zb=geo.raster(S,np.clip(col,0,255),*size)
 def project(p):
  q=np.asarray(p)-np.asarray(center)
  return (size[0]/2+(q@right)*scale,size[1]/2-(q@up)*scale)
 return Image.fromarray(img),project

def side_direction(sign):
 # Camera on +X sees the driver's left; front (-Y) must appear on the left.
 return (sign,0,0)

def render_visible(mesh,g,scale,size,center):
 w=mesh.wheels[g];sign=w['sign']
 # Project only the near-side body. Hide moving parts and the opposite side,
 # otherwise the opposite body panel would be mistaken for this arch opening.
 import copy
 local=copy.copy(mesh)
 mask=(mesh.g==0)&(sign*mesh.T[:,:,0].max(1)>.65)
 local.T=mesh.T[mask];local.g=mesh.g[mask];local.m=mesh.m[mask]
 img,project=render(local,side_direction(sign),size=size,center=center,scale=scale)
 a=np.asarray(img)
 bg=np.all(a==[238,239,241],axis=2)
 rows=[]
 for ang in range(0,181,10):
  theta=math.radians(ang);found=None
  # Start at 60% of tyre radius to ignore unrelated central background.
  for dist in range(int(w['R']*1000*.60),851):
   y=w['hy']+math.cos(theta)*dist/1000
   z=w['hz']+math.sin(theta)*dist/1000
   xpix,ypix=project([0,y,z]);ix=int(math.floor(xpix));iy=int(math.floor(ypix))
   if 0<=ix<size[0] and 0<=iy<size[1] and not bg[iy,ix]:
    found=dist;break
  rows.append(dict(angleDeg=ang,radiusMm=found,gapMm=None if found is None else round(found-w['R']*1000,2)))
 return rows

def label(img,text,sub=None):
 d=ImageDraw.Draw(img)
 d.rectangle((0,0,img.width,60 if sub else 38),fill=(238,239,241))
 d.text((14,6),text,fill=(20,22,28),font=font(23))
 if sub:d.text((14,36),sub,fill=(70,73,82),font=font(15))
 return img

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument('--data',default=str(BASE/'data'))
 ap.add_argument('--near',default=str(BASE/'baseline/car8.bin'))
 ap.add_argument('--far',default=str(BASE/'baseline/far8.bin'))
 ap.add_argument('--out',default=str(BASE/'renders'))
 args=ap.parse_args()
 data=Path(args.data);out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
 meshes={'near':Mesh(args.near),'far':Mesh(args.far)}
 analysis=json.loads((data/'analysis.json').read_text())

 # Full overview of both LODs.
 panels=[]
 for lod in ['near','far']:
  m=meshes[lod]
  for title,d,c,sc in [
    ('front three-quarter',(1.4,-1.8,.85),(0,0,.62),145),
    ('driver-left side',(1,0,0),(0,0,.62),180),
    ('rear three-quarter',(-1.4,1.8,.85),(0,0,.62),145)]:
   im,_=render(m,d,size=(1000,440),center=c,scale=sc)
   panels.append(label(im,f'PULSE LM - {lod} - {title}','CPU diagnostic render; approximate material colours'))
 sheet=Image.new('RGB',(2000,1320),(255,255,255))
 for k,p in enumerate(panels):
  lod=k//3;j=k%3;sheet.paste(p,(lod*1000,j*440))
 sheet.save(out/'overview.png')

 # Arch close-ups.
 sheet=Image.new('RGB',(1600,1320),(255,255,255))
 for row,(lod,g) in enumerate([('near',2),('near',4),('far',2),('far',4)]):
  m=meshes[lod];w=m.wheels[g];name=WHEEL[g]
  _,_=row,None
  col=row%2;rr=row//2
  scale=680
  im,pr=render(m,(1,0,0),size=(800,660),center=(0,w['hy'],w['hz']+.12),scale=scale)
  dr=ImageDraw.Draw(im)
  def circle(b,color,width=2):
   cx,cy=pr([0,w['hy'],w['hz']+b]);r=w['R']*scale
   dr.ellipse((cx-r,cy-r,cx+r,cy+r),outline=color,width=width)
  circle(0,(10,10,10),2)
  circle(.030,(0,180,80),3)
  circle(.105,(220,30,30),2)
  v=analysis['lods'][lod]['wheels'][name]['profile'][9]['outer']['gapMm']
  label(im,f'{lod} {name}: outer-band top gap {v:.0f} mm','Black: rest / green: +30 mm / red: +105 mm (side projection)')
  sheet.paste(im,(col*800,rr*660))
 sheet.save(out/'arch_envelope.png')

 # Steering and highlighted intersections, viewed from outside and above.
 panels=[]
 m=meshes['near']
 for g in [2,4]:
  w=m.wheels[g];name=WHEEL[g];T,ids=m.local_body(g)
  _,_,hits=geo.cylinder(T,w,0,[0],hit_pose=0)
  im,_=render(m,(1.0,-.65,-.35),size=(800,600),center=(w['hx'],w['hy'],w['hz']),scale=620,highlight=ids[hits< -1e-7])
  panels.append(label(im,f'near {name} - rest','Cyan: body triangles entering the tyre cylinder'))
  rack=.52 if g<=2 else 0.
  yaw=ackermann(rack,w['hx'],m.L)
  ov={g:transform(m.T[m.g==g],w,yaw,.03),g+4:transform(m.T[m.g==g+4],w,yaw,.03)}
  _,_,hits=geo.cylinder(T,w,yaw,[.03],hit_pose=0)
  im,_=render(m,(1.0,-1.0,.65),size=(800,600),center=(w['hx'],w['hy'],w['hz']),scale=620,overrides=ov,highlight=ids[hits< -1e-7])
  panels.append(label(im,f'near {name} - steer {math.degrees(yaw):.1f} deg, +30 mm','Cyan: body triangles entering the tyre cylinder'))
 sheet=Image.new('RGB',(1600,1200),(255,255,255))
 for k,p in enumerate(panels):sheet.paste(p,((k%2)*800,(k//2)*600))
 sheet.save(out/'intersection_steering.png')

 # Same camera and lighting: original vs delivered baseline. No visual change this round.
 original=Mesh(BASE/'baseline/car8.bin')
 sheet=Image.new('RGB',(2000,550),(255,255,255))
 for k,(title,m) in enumerate([('Before - main baseline',original),('After - delivered QA baseline (unchanged)',meshes['near'])]):
  im,_=render(m,(1.4,-1.8,.85),size=(1000,550),scale=160)
  sheet.paste(label(im,title,'Identical camera and lighting; diagnostic CPU render'),(k*1000,0))
 sheet.save(out/'before_after.png')
 print('Rendered',out)
if __name__=='__main__':main()
