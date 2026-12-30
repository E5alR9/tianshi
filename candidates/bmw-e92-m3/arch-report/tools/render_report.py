#!/usr/bin/env python3
"""Lightweight orthographic illustrations of the unchanged E92 mesh; no Blender."""
import csv, json, sys, tempfile, zipfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from measure_e92 import ROOT, REPO, load, base_name

def font(n):
 for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
           "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"]:
  if Path(p).exists():return ImageFont.truetype(p,n)
 return ImageFont.load_default()

def draw_mesh(im, box, T, G, M, axes, center, scale):
 x0,y0,x1,y1=box
 layer=Image.new("RGB",(x1-x0,y1-y0),(248,248,246))
 dr=ImageDraw.Draw(layer)
 if len(T)==0:
  im.paste(layer,(x0,y0));return
 h,v,d=axes
 normal=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0])
 ln=np.linalg.norm(normal,axis=1)
 nn=normal/np.maximum(ln[:,None],1e-20)
 light=np.array([.35,-.45,.82]);light/=np.linalg.norm(light)
 shade=.48+.52*np.abs(nn@light)
 depth=(T.mean(1)*d).sum(1)
 pix=np.empty((len(T),3,2))
 pix[:,:,0]=(x1-x0)/2+(T@h-center[0])*scale
 pix[:,:,1]=(y1-y0)/2-(T@v-center[1])*scale
 for i in np.argsort(depth,kind="stable"):
  p=pix[i]
  if p[:,0].max()<0 or p[:,0].min()>x1-x0 or p[:,1].max()<0 or p[:,1].min()>y1-y0:continue
  base=np.array([171,190,204])
  if M[i] in (10,5):base=np.array([48,51,55])
  elif G[i]>=5:base=np.array([220,65,48])
  elif G[i]>0:base=np.array([125,132,140])
  elif M[i]==2:base=np.array([91,119,137])
  elif M[i] in (3,4,16,19):base=np.array([85,90,96])
  col=tuple(int(c) for c in np.clip(base*shade[i]+25,0,255))
  dr.polygon([tuple(q) for q in p],fill=col)
 im.paste(layer,(x0,y0))

def render(P):
 M,I,G,N=load(P,"near")
 T=M["p"][I];roles=M["m"][I[:,0]]
 out=ROOT/"renders";out.mkdir(exist_ok=True)
 S=json.loads((ROOT/"data/summary.json").read_text())
 with (ROOT/"data/suspension_recommendation.csv").open() as f:
  rec={r["axle"]:r for r in csv.DictReader(f)}

 im=Image.new("RGB",(1500,1050),"white");dr=ImageDraw.Draw(im)
 dr.text((25,18),"BMW E92 M3 - original near LOD - orthographic views",font=font(28),fill="#222")
 dr.text((25,56),"Unchanged handoff model. Diagram only; not a game screenshot. Red = brake calipers.",font=font(18),fill="#444")
 views=[
  ("Front (viewed from -Y)",np.array([1.,0,0]),np.array([0.,0,1]),np.array([0.,-1,0]),(20,100,490,530),180),
  ("Rear (viewed from +Y)",np.array([-1.,0,0]),np.array([0.,0,1]),np.array([0.,1,0]),(510,100,980,530),180),
  ("Top (+X driver left)",np.array([0.,1,0]),np.array([1.,0,0]),np.array([0.,0,1]),(1000,100,1480,530),-1),
 ]
 # Three clear views: front and rear above, full side below.
 for title,h,v,d,box,scale in views[:2]:
  draw_mesh(im,box,T,G,roles,(h,v,d),(0,.72),scale)
  dr.text((box[0]+12,box[1]+10),title,font=font(20),fill="#222")
 draw_mesh(im,(1000,100,1480,1020),T,G,roles,
   (np.array([1.,0,0]),np.array([0.,-1,0]),np.array([0.,0,1.])),(0,0),185)
 dr.text((1012,112),"Top view (front at top)",font=font(20),fill="#222")
 dr.text((1012,980),"Driver left (+X) is on the right",font=font(16),fill="#444")
 draw_mesh(im,(20,550,980,1020),T,G,roles,
   (np.array([0.,1,0]),np.array([0.,0,1.]),np.array([1.,0,0.])),(.1,.72),190)
 dr.text((32,562),"Driver left side (front at left)",font=font(20),fill="#222")
 im.save(out/"model_views.png")

 im=Image.new("RGB",(1400,800),"white");dr=ImageDraw.Draw(im)
 dr.text((24,18),"BMW E92 M3 - driver-left wheel envelopes - near LOD",font=font(27),fill="#222")
 for j,(key,axle,title) in enumerate([("near_LF","front","Front left"),("near_LR","rear","Rear left")]):
  w=S["wheels"][key];cx,cy,cz=w["center_m"];R=w["tyre_radius_m"]
  box=(20+j*690,90,690+j*690,700)
  # Transparent side panel plotting: yellow/gray outlines reveal underlying intersections.
  layer=Image.new("RGB",(670,610),(248,248,246));ld=ImageDraw.Draw(layer)
  sc=650
  def pt(y,z):return (335+(y-cy)*sc,320-(z-cz)*sc)
  mask=(T[:,:,1].max(1)>cy-.6)&(T[:,:,1].min(1)<cy+.6)&(T[:,:,0].max(1)>.35)
  mask &= (G==0)
  for i in np.flatnonzero(mask):
   name=base_name(N[i])
   if name in ("fixed floor","rolled arch lip","front fender","rear quarter","long door","rocker"):
    col=(220,65,48) if name=="fixed floor" else (175,180,185)
    poly=[pt(p[1],p[2]) for p in T[i]]
    ld.polygon(poly,fill=(242,190,180) if name=="fixed floor" else None,outline=col)
  def circle(b,col,width=3):
   x,y=pt(cy,cz+b);r=R*sc
   ld.ellipse((x-r,y-r,x+r,y+r),outline=col,width=width)
  circle(w["reference_compression_mm"]/1000,(210,50,40),3)
  circle(float(rec[axle]["recommended_compression_mm"])/1000,(20,140,65),3)
  circle(0,(25,35,45),4)
  circle(float(rec[axle]["recommended_droop_mm"])/1000,(45,100,190),2)
  ld.text((14,12),title,font=font(23),fill="#222")
  if axle=="rear":
   ld.text((14,44),"Current state: intersects fixed floor",font=font(17),fill=(180,35,30))
  else:
   ld.text((14,44),"Steering angle: 0 degrees",font=font(17),fill="#444")
  im.paste(layer,(box[0],box[1]))
 dr.text((25,718),"Black: neutral   Green: proposed compression (rear conditional)   Blue: proposed droop",font=font(19),fill="#222")
 dr.text((25,750),"Red circle: theoretical maximum compression from handoff   Pink: fixed floor   Projection is 2D",font=font(19),fill="#222")
 im.save(out/"wheel_envelopes.png")

if __name__=="__main__":
 p=Path(sys.argv[1]) if len(sys.argv)>1 else REPO/"BMW-E92-original-Grok-handoff.zip"
 if p.is_file():
  with tempfile.TemporaryDirectory(prefix="e92-render-") as t:
   t=Path(t)
   with zipfile.ZipFile(p) as z:
    for name in ("near.bin","near-components.json"):(t/name).write_bytes(z.read(name))
   render(t)
 else:render(p)
